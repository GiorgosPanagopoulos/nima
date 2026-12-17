import logging
import uuid
from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

import numpy as np

from .cluster import (
    home_or_world,
    topic_evidence,
    cluster_events,
    cluster_topics,
    effective_event_threshold,
    independent_count,
    origin_groups,
    pick_representatives,
    topic_text,
)
from .config import Settings, settings
from .embed import Embedder
from .llm import LLMProvider
from .models import Article, Briefing, BriefingEvent, BriefingSection, BriefingStats, SourceRef, Topic
from .social import build_share_pack
from .synthesize import IncoherentEvent, SynthesisError, renumber_text, synthesize_event

log = logging.getLogger(__name__)
_IMPORTANCE = {"high": 2, "medium": 1, "low": 0}


@dataclass
class _Cluster:
    idx: list[int]  # indices into the briefing's article list
    articles: list[Article]
    groups: list[int]
    independent: int
    latest: datetime


def embed_text(a: Article) -> str:
    return f"{a.title}\n{a.body[:1500]}"


def ensure_embeddings(repo, embedder: Embedder, articles: list[Article]) -> None:
    missing = [a for a in articles if a.embedding is None]
    if not missing:
        return
    vecs = embedder.embed([embed_text(a) for a in missing], "passage")
    for a, v in zip(missing, vecs):
        a.embedding = v.tolist()
    repo.set_embeddings({a.id: a.embedding for a in missing})


def _meta(idx: list[int], arts: list[Article], cfg: Settings) -> _Cluster:
    groups = origin_groups(arts, cfg.near_dup_jaccard)
    return _Cluster(idx, arts, groups, independent_count(arts, groups), max(a.published_at for a in arts))


ImageFetcher = Callable[[str], str | None]
# progress(stage, info): stages are collect, embed, group, write, save
Progress = Callable[[str, dict], None]


def _pick_image(refs: list[SourceRef], fetch: ImageFetcher | None, tries: int = 2) -> SourceRef | None:
    """Photo from the earliest source that has one; fall back to og:image of the first sources."""
    by_time = sorted(refs, key=lambda r: r.published_at)
    with_img = [r for r in by_time if r.image_url]
    if with_img:
        return with_img[0]
    if fetch:
        for r in by_time[:tries]:
            if img := fetch(r.url):
                r.image_url = img
                return r
    return None


def _synthesize_coherent(llm: LLMProvider, c: _Cluster, cfg: Settings):
    """Synthesize; if the model flags articles as unrelated, drop them (with their wire copies) and retry once.
    Raises IncoherentEvent rather than publish a mix of stories as one event."""
    for attempt in range(2):
        idx = pick_representatives(c.articles, c.groups, cfg.max_articles_per_event)
        arts = [c.articles[i] for i in idx]
        synth = synthesize_event(llm, arts, [c.groups[i] for i in idx], cfg.timezone)
        bad = set(synth.unrelated_article_ids)
        if not bad:
            return c, idx, synth
        if attempt:
            raise IncoherentEvent("still mixed after removing unrelated articles")
        bad_groups = {g for a, g in zip(c.articles, c.groups) if a.id in bad}
        keep = [k for k, g in enumerate(c.groups) if g not in bad_groups]
        if not keep:
            raise IncoherentEvent("no article left after removing unrelated ones")
        log.info("event split: dropped %d unrelated articles", len(c.articles) - len(keep))
        c = _meta([c.idx[k] for k in keep], [c.articles[k] for k in keep], cfg)
    raise AssertionError("unreachable")


def _build_event(
    llm: LLMProvider, c: _Cluster, cfg: Settings, share: bool, fetch_image: ImageFetcher | None = None
) -> tuple[BriefingEvent, list[int]]:
    """Returns the event and the indices of the articles it kept."""
    c, idx, synth = _synthesize_coherent(llm, c, cfg)
    arts = [c.articles[i] for i in idx]
    refs = [
        SourceRef(
            article_id=a.id,
            source_name=a.source_name,
            title=a.title,
            url=a.url,
            published_at=a.published_at,
            image_url=a.image_url,
        )
        for a in arts
        if a.id in synth.source_article_ids
    ]
    # [n] in the text = position in the source list the reader sees
    pos = {r.article_id: n for n, r in enumerate(refs, start=1)}
    synth = renumber_text(synth, lambda k: pos.get(arts[k - 1].id) if 1 <= k <= len(arts) else None)
    # counts come from the articles actually shown, never from the model
    shown = [i for i, a in zip(idx, arts) if a.id in pos]
    shown_arts = [c.articles[i] for i in shown]
    ev = BriefingEvent(
        synthesis=synth,
        sources=refs,
        independent_sources=independent_count(shown_arts, [c.groups[i] for i in shown]),
        image=_pick_image(refs, fetch_image),
    )
    if share:
        try:
            ev.share = build_share_pack(llm, ev)
        except Exception as exc:  # sharing is optional, never fail the event
            log.warning("share pack failed: %s", exc)
    return ev, c.idx


def generate_briefing(
    repo,
    llm: LLMProvider,
    embedder: Embedder,
    topics: list[Topic],
    *,
    hours: int = 24,
    topic_ids: list[str] | None = None,
    now: datetime | None = None,
    cfg: Settings = settings,
    kind: str = "manual",
    fetch_image: ImageFetcher | None = None,
    progress: Progress | None = None,
    user_id: str | None = None,
    source_topics: dict[str, list[str]] | None = None,
    langs: dict[str, str] | None = None,
) -> Briefing:
    report = progress or (lambda stage, info: None)
    now = now or datetime.now(timezone.utc)
    since = now - timedelta(hours=hours)
    all_topics = topics  # topic ranks are computed against every topic, not only the selected ones
    if topic_ids:
        topics = [t for t in topics if t.id in set(topic_ids)]
    if not topics:
        raise ValueError("no topics selected")
    if fetch_image is None and cfg.og_image_fallback:
        from .images import fetch_og_image

        fetch_image = fetch_og_image
    report("collect", {})
    arts = repo.articles_since(since)
    if not arts:
        raise ValueError("no articles in the period, run ingest first")

    report("embed", {"articles": len(arts)})
    ensure_embeddings(repo, embedder, arts)
    vecs = np.asarray([a.embedding for a in arts], dtype=np.float32)
    tvecs = embedder.embed([topic_text(t) for t in all_topics], "query")
    report("group", {"articles": len(arts)})
    if source_topics is None:
        from .config import load_sources

        source_topics = {s.id: s.topics for s in load_sources() if s.topics}
    if langs is None:
        from .config import load_sources

        langs = {s.id: s.lang for s in load_sources()}
    art_topics, _ = topic_evidence(
        arts, vecs, all_topics, tvecs, cfg.topic_threshold, cfg.topic_margin, cfg.topic_gap, source_topics
    )
    fallback = home_or_world(art_topics, [langs.get(a.source_id, "el") == "el" for a in arts], *cfg.topic_fallback)

    def event_topics(idx: list[int]) -> set[str]:
        return cluster_topics(idx, art_topics, cfg.topic_min_share, fallback=fallback)

    clusters = cluster_events(
        arts, vecs, effective_event_threshold(vecs, cfg.event_threshold),
        same_source_penalty=cfg.event_same_source_penalty,
    )
    cl_topics = [event_topics(idx) for idx in clusters]

    meta: dict[int, _Cluster] = {}
    plan: list[tuple[Topic, list[int]]] = []
    for t in topics:
        if t.match_all:
            cands = list(range(len(clusters)))
        else:
            cands = [c for c in range(len(clusters)) if t.id in cl_topics[c]]
        for c in cands:
            if c not in meta:
                meta[c] = _meta(clusters[c], [arts[i] for i in clusters[c]], cfg)
        ranked = sorted(cands, key=lambda c: (meta[c].independent, len(clusters[c]), meta[c].latest), reverse=True)
        plan.append((t, ranked))

    # estimate for progress; dropped events may pull in a few more candidates
    total = len({c for _, ranked in plan for c in ranked[: cfg.max_events_per_topic]})
    # an event can belong to several topics; synthesize once. Value: (event, kept article indices)
    built: dict[int, tuple[BriefingEvent, list[int]] | None] = {}
    errors: list[str] = []
    sections: list[BriefingSection] = []
    report("write", {"articles": len(arts), "done": 0, "total": total})

    for t, ranked in plan:
        events = []
        # dropped (incoherent) events make room for the next candidates, within a bounded number of tries
        for c in ranked[: cfg.max_events_per_topic * 2]:
            if len(events) >= cfg.max_events_per_topic:
                break
            if c not in built:
                try:
                    built[c] = _build_event(llm, meta[c], cfg, cfg.social_sharing_enabled, fetch_image)
                except SynthesisError as exc:
                    built[c] = None
                    errors.append(f"{t.name}: {arts[clusters[c][0]].title[:80]}: {exc}")
                report("write", {"articles": len(arts), "done": len(built), "total": max(total, len(built))})
            if not built[c]:
                continue
            ev, kept = built[c]
            # unrelated articles may have been removed: the topic must still hold for what is left
            if t.match_all or t.id in event_topics(kept):
                events.append(ev)
        events.sort(key=lambda e: (_IMPORTANCE[e.synthesis.importance], e.independent_sources), reverse=True)
        if events:
            sections.append(BriefingSection(topic_id=t.id, topic_name=t.name, events=events))

    report("save", {"articles": len(arts), "done": len(built), "total": max(total, len(built))})
    done = [b[0] for b in built.values() if b]
    used = {r.article_id: r for e in done for r in e.sources}
    local = now.astimezone(ZoneInfo(cfg.timezone))
    b = Briefing(
        id=uuid.uuid4().hex,
        title=f"Ενημέρωση {local:%d/%m/%Y %H:%M}",
        type=kind,
        period_from=since,
        period_to=now,
        created_at=now,
        llm_model=llm.model,
        embedding_model=getattr(embedder, "name", "unknown"),
        sections=sections,
        stats=BriefingStats(
            articles_count=len(used),
            events_count=len(done),
            sources_count=len({r.source_name for r in used.values()}),
        ),
        errors=errors,
        user_id=user_id,
    )
    repo.save_briefing(b)
    return b
