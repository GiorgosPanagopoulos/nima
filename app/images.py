"""Fallback event photo: og:image / twitter:image of the original article. Hotlinked, never stored."""

import logging
import re
from html import unescape
from urllib.parse import urljoin
from urllib.request import Request, urlopen

from .ingest import USER_AGENT

log = logging.getLogger(__name__)

_META = re.compile(r"<meta\b[^>]*>", re.I)
_ATTR = re.compile(r"""([\w:-]+)\s*=\s*(?:"([^"]*)"|'([^']*)')""")
_KEYS = ("og:image:secure_url", "og:image", "og:image:url", "twitter:image", "twitter:image:src")
MAX_BYTES = 300_000  # <head> is near the top; don't download whole pages


def extract_og_image(html: str, base_url: str) -> str | None:
    found: dict[str, str] = {}
    for tag in _META.findall(html):
        attrs = {k.lower(): (a or b) for k, a, b in _ATTR.findall(tag)}
        key = (attrs.get("property") or attrs.get("name") or "").lower()
        if key in _KEYS and attrs.get("content"):
            found.setdefault(key, unescape(attrs["content"].strip()))
    for k in _KEYS:
        if k in found:
            url = urljoin(base_url, found[k])
            return url if url.startswith("https://") else None
    return None


def fetch_og_image(url: str, timeout: float = 6) -> str | None:
    try:
        req = Request(url, headers={"User-Agent": USER_AGENT, "Accept": "text/html"})
        with urlopen(req, timeout=timeout) as r:
            if "html" not in (r.headers.get("Content-Type") or ""):
                return None
            raw = r.read(MAX_BYTES)
            charset = r.headers.get_content_charset() or "utf-8"
        return extract_og_image(raw.decode(charset, errors="replace"), url)
    except Exception as exc:  # optional enrichment, never fail the briefing
        log.info("og:image fetch failed for %s: %s", url, exc)
        return None
