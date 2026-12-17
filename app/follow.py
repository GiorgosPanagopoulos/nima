"""Followed stories: match newly ingested articles to a story by embedding similarity. No LLM involved."""

import logging
import uuid
from datetime import datetime, timedelta, timezone
from email.message import EmailMessage
from email.utils import formatdate, make_msgid
from html import escape

import numpy as np

from .auth import LOCAL_USER
from .briefing import ensure_embeddings
from .config import Settings
from .mailer import Sender
from .models import Briefing, FollowedStory, StoryUpdate, event_key

log = logging.getLogger(__name__)


class FollowError(ValueError):
    pass


def _unit(v: np.ndarray) -> np.ndarray:
    n = float(np.linalg.norm(v))
    return v / n if n else v


def follow_event(
    repo, embedder, b: Briefing, s: int, e: int, now: datetime | None = None, user_id: str = LOCAL_USER,
) -> FollowedStory:
    try:
        sec = b.sections[s]
        ev = sec.events[e]
    except IndexError:
        raise FollowError("event not found")
    key = event_key(r.article_id for r in ev.sources)
    for f in repo.list_follows(user_id):
        if f.event_key == key:
            return f
    arts = repo.get_articles([r.article_id for r in ev.sources])
    if not arts:
        raise FollowError("source articles are no longer stored")
    ensure_embeddings(repo, embedder, arts)
    centroid = _unit(np.mean(np.asarray([a.embedding for a in arts], dtype=np.float32), axis=0))
    now = now or datetime.now(timezone.utc)
    f = FollowedStory(
        id=uuid.uuid4().hex,
        user_id=user_id,
        event_key=key,
        title=ev.synthesis.title,
        summary=ev.synthesis.summary,
        topic_id=sec.topic_id,
        briefing_id=b.id,
        image_url=ev.image.image_url if ev.image else None,
        centroid=centroid.tolist(),
        article_ids=[a.id for a in arts],
        created_at=now,
        last_checked_at=max(a.published_at for a in arts),
    )
    repo.save_follow(f)
    return f


def check_follows(repo, embedder, cfg: Settings, now: datetime | None = None) -> dict[str, list[StoryUpdate]]:
    """Attach new matching articles to every followed story. Returns the new updates per story id."""
    follows = repo.list_follows()
    if not follows:
        return {}
    now = now or datetime.now(timezone.utc)
    since = min(f.last_checked_at for f in follows) - timedelta(hours=1)  # late-arriving feed items
    arts = repo.articles_since(since)
    if not arts:
        return {}
    ensure_embeddings(repo, embedder, arts)
    vecs = np.asarray([a.embedding for a in arts], dtype=np.float32)
    found: dict[str, list[StoryUpdate]] = {}
    for f in follows:
        known = set(f.article_ids)
        sims = vecs @ np.asarray(f.centroid, dtype=np.float32)
        new = []
        for a, sim in sorted(zip(arts, sims), key=lambda x: x[0].published_at):
            if a.id in known or sim < cfg.follow_threshold or a.published_at < f.last_checked_at - timedelta(hours=1):
                continue
            new.append(StoryUpdate(
                article_id=a.id, source_name=a.source_name, title=a.title, url=a.url,
                published_at=a.published_at, image_url=a.image_url, similarity=round(float(sim), 3), found_at=now,
            ))
            known.add(a.id)
        f.last_checked_at = now
        if new:
            f.updates = (f.updates + new)[-100:]
            f.article_ids = list(known)
            found[f.id] = new
        repo.save_follow(f)
    return found


def build_alert(stories: list[tuple[FollowedStory, list[StoryUpdate]]], to: list[str], cfg: Settings) -> EmailMessage:
    n = sum(len(u) for _, u in stories)
    base = cfg.public_url.rstrip("/")
    msg = EmailMessage()
    msg["Subject"] = f"Nima · {n} νέ{'α' if n > 1 else 'ο'} για ειδήσεις που παρακολουθείς"
    msg["From"] = cfg.smtp_from or cfg.smtp_user
    msg["To"] = ", ".join(to)
    msg["Date"] = formatdate(localtime=True)
    msg["Message-ID"] = make_msgid(domain="nima.local")
    text, html = [], ["<div style='font-family:system-ui,sans-serif;max-width:640px'>"]
    for f, ups in stories:
        text += [f"■ {f.title}"] + [f"  - {u.source_name}: {u.title}\n    {u.url}" for u in ups] + [""]
        html.append(f"<h3 style='color:#0a2427;border-bottom:2px solid #d9462a'>{escape(f.title)}</h3><ul>")
        html += [
            f"<li><strong>{escape(u.source_name)}</strong> · <a href='{escape(u.url)}'>{escape(u.title)}</a></li>"
            for u in ups
        ]
        html.append("</ul>")
    if base:
        text.append(f"Όλες οι ειδήσεις που παρακολουθείς: {base}/following")
        html.append(f"<p><a href='{escape(base)}/following'>Όλες οι ειδήσεις που παρακολουθείς</a></p>")
    html.append("</div>")
    msg.set_content("\n".join(text))
    msg.add_alternative("".join(html), subtype="html")
    return msg


def _by_user(repo, found: dict[str, list[StoryUpdate]]) -> dict[str, list[tuple[FollowedStory, list[StoryUpdate]]]]:
    out: dict[str, list] = {}
    for f in repo.list_follows():
        if f.id in found:
            out.setdefault(f.user_id, []).append((f, found[f.id]))
    return out


def notify_follows(repo, found: dict[str, list[StoryUpdate]], cfg: Settings, send: Sender | None) -> bool:
    """One alert email per user, with only that user's followed stories."""
    if not found or send is None:
        return False
    sent = False
    for uid, stories in _by_user(repo, found).items():
        prefs = repo.get_preferences(uid)
        if not (prefs.email.follow_alerts and prefs.email.recipients):
            continue
        send(build_alert(stories, prefs.email.recipients, cfg))
        sent = True
        for f, ups in stories:
            ids = {u.article_id for u in ups}
            for u in f.updates:
                if u.article_id in ids:
                    u.notified = True
            repo.save_follow(f)
    return sent


def push_follows(repo, found: dict[str, list[StoryUpdate]], send) -> dict:
    """One Web Push per followed story that has new articles, to its owner's devices only."""
    from .push import broadcast, payload

    total = {"sent": 0, "removed": 0}
    if not found or send is None:
        return total
    for uid, stories in _by_user(repo, found).items():
        if not repo.get_preferences(uid).push.follow_alerts:
            continue
        for f, ups in stories:
            latest = ups[-1]
            more = f" (+{len(ups) - 1} ακόμα)" if len(ups) > 1 else ""
            r = broadcast(repo, send, payload(f"Νέα εξέλιξη: {f.title}", f"{latest.source_name}: {latest.title}{more}",
                                              "/following", tag=f"follow-{f.id}"), user_id=uid)
            total = {k: total[k] + r[k] for k in total}
    return total
