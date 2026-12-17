import hashlib
import re
import logging
from datetime import datetime, timezone
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit
from urllib.request import Request, urlopen

import feedparser

from .models import Article, Source
from .text import fold, strip_html

_IMG = re.compile(r"""<img[^>]+src=["']([^"']+)["']""", re.I)

log = logging.getLogger(__name__)

USER_AGENT = "NimaBot/0.1 (+RSS reader)"
_TRACKING = ("utm_", "fbclid", "gclid", "mc_")


def canonical_url(url: str) -> str:
    p = urlsplit(url.strip())
    q = [(k, v) for k, v in parse_qsl(p.query) if not k.startswith(_TRACKING)]
    return urlunsplit((p.scheme, p.netloc.lower(), p.path, urlencode(q), ""))


def article_id(url: str) -> str:
    return hashlib.sha1(url.encode()).hexdigest()[:16]


def _published(entry) -> datetime:
    t = entry.get("published_parsed") or entry.get("updated_parsed")  # UTC struct_time
    return datetime(*t[:6], tzinfo=timezone.utc) if t else datetime.now(timezone.utc)


def _https(url: str | None) -> str | None:
    """Only https photos (no mixed content); protocol-relative URLs become https."""
    if not url:
        return None
    url = url.strip()
    if url.startswith("//"):
        url = "https:" + url
    return url if url.startswith("https://") else None


def _image(entry, html: str) -> str | None:
    """First usable photo: media:content/thumbnail, image enclosure, then <img> in the text."""
    cands: list[str | None] = []
    for key in ("media_content", "media_thumbnail"):
        cands += [m.get("url") for m in entry.get(key) or [] if m.get("medium", "image") == "image"]
    cands += [l.get("href") for l in entry.get("links", []) if l.get("rel") == "enclosure" and l.get("type", "").startswith("image/")]
    cands += _IMG.findall(html)
    return next((u for c in cands if (u := _https(c))), None)


def parse_feed(raw: bytes | str, source: Source, now: datetime | None = None) -> list[Article]:
    now = now or datetime.now(timezone.utc)
    out: list[Article] = []
    for e in feedparser.parse(raw).entries:
        link, title = e.get("link"), strip_html(e.get("title"))
        if not link or not title:
            continue
        url = canonical_url(link)
        raw_summary = e.get("summary") or ""
        raw_content = e.content[0].get("value", "") if e.get("content") else ""
        summary, content = strip_html(raw_summary), strip_html(raw_content)
        image = _image(e, raw_summary + raw_content)
        body = content or summary
        out.append(
            Article(
                id=article_id(url),
                source_id=source.id,
                source_name=source.name,
                title=title,
                url=url,
                summary=summary[:1500],
                content=content[:8000],
                published_at=_published(e),
                collected_at=now,
                image_url=image,
                content_hash=hashlib.sha1(fold(f"{title} {body[:1000]}").encode()).hexdigest(),
            )
        )
    return out


def fetch_source(source: Source, timeout: int = 20) -> list[Article]:
    req = Request(source.feed_url, headers={"User-Agent": USER_AGENT})
    with urlopen(req, timeout=timeout) as r:
        return parse_feed(r.read(), source)


def run_ingest(sources: list[Source], repo) -> dict[str, dict]:
    report: dict[str, dict] = {}
    for s in sources:
        if not s.enabled:
            continue
        try:
            arts = fetch_source(s)
            report[s.id] = {"fetched": len(arts), "new": repo.upsert_articles(arts), "error": None}
        except Exception as exc:  # one bad feed must not stop the run
            log.warning("ingest failed for %s: %s", s.id, exc)
            report[s.id] = {"fetched": 0, "new": 0, "error": str(exc)}
    return report
