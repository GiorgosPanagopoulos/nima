import logging
import uuid
from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

import numpy as np

from .cluster import (
    assign_topics,
    cluster_events,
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
from .synthesize import SynthesisError, synthesize_event

log = logging.getLogger(__name__)
_IMPORTANCE = {"high": 2, "medium": 1, "low": 0}


@dataclass
class _Cluster:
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


def _meta(arts: list[Article], cfg: Settings) -> _Cluster:
    groups = origin_groups(arts, cfg.near_dup_jaccard)
    return _Cluster(arts, groups, independent_count(arts, groups), max(a.published_at for a in arts))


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


def _build_event(
    llm: LLMProvider, c: _Cluster, cfg: Settings, share: bool, fetch_image: ImageFetcher | None = None
) -> BriefingEvent:
    idx = pick_representatives(c.articles, c.groups, cfg.max_articles_per_event)
    arts = [c.articles[i] for i in idx]
    synth = synthesize_event(llm, arts, [c.groups[i] for i in idx], cfg.timezone)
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
    ev = BriefingEvent(
        synthesis=synth,
        sources=refs,
        independent_sources=c.independent,
        image=_pick_image(refs, fetch_image),
    )
    if share:
        try:
            ev.share = build_share_pack(llm, ev)
        except Exception as exc:  # sharing is optional, never fail the event
            log.warning("share pack failed: %s", exc)
    return ev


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
) -> Briefing:
    report = progress or (lambda stage, info: None)
    now = now or datetime.now(timezone.utc)
    since = now - timedelta(hours=hours)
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
    tvecs = embedder.embed([topic_text(t) for t in topics], "query")
    report("group", {"articles": len(arts)})
    art_topics = assign_topics(arts, vecs, topics, tvecs, cfg.topic_threshold)
    clusters = cluster_events(arts, vecs, cfg.event_threshold)

    meta: dict[int, _Cluster] = {}
    plan: list[tuple[Topic, list[int]]] = []
    for t in topics:
        if t.match_all:
            cands = list(range(len(clusters)))
        else:
            cands = [c for c, idx in enumerate(clusters) if any(t.id in art_topics[i] for i in idx)]
        for c in cands:
            if c not in meta:
                meta[c] = _meta([arts[i] for i in clusters[c]], cfg)
        ranked = sorted(
            cands, key=lambda c: (meta[c].independent, len(clusters[c]), meta[c].latest), reverse=True
        )[: cfg.max_events_per_topic]
        plan.append((t, ranked))

    total = len({c for _, ranked in plan for c in ranked})
    built: dict[int, BriefingEvent | None] = {}  # an event can belong to several topics; synthesize once
    errors: list[str] = []
    sections: list[BriefingSection] = []
    report("write", {"articles": len(arts), "done": 0, "total": total})

    for t, ranked in plan:
        events = []
        for c in ranked:
            if c not in built:
                try:
                    built[c] = _build_event(llm, meta[c], cfg, cfg.social_sharing_enabled, fetch_image)
                except SynthesisError as exc:
                    built[c] = None
                    errors.append(f"{t.name}: {arts[clusters[c][0]].title[:80]}: {exc}")
                report("write", {"articles": len(arts), "done": len(built), "total": total})
            if built[c]:
                events.append(built[c])
        events.sort(key=lambda e: (_IMPORTANCE[e.synthesis.importance], e.independent_sources), reverse=True)
        if events:
            sections.append(BriefingSection(topic_id=t.id, topic_name=t.name, events=events))

    report("save", {"articles": len(arts), "done": len(built), "total": total})
    used = {r.article_id: r for e in built.values() if e for r in e.sources}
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
            events_count=sum(1 for e in built.values() if e),
            sources_count=len({r.source_name for r in used.values()}),
        ),
        errors=errors,
    )
    repo.save_briefing(b)
    return b
