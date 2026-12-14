from urllib.parse import quote, urlencode

from .compliance import SOCIAL_LABEL, label_post
from .llm import LLMProvider, inline_refs
from .models import BriefingEvent, SharePack, SocialPosts

X_URL_LEN = 23  # t.co counts every link as 23 chars
X_LIMIT = 280

SYSTEM = """You write social media news updates in Greek, in the style of a news site posting a short update.

Rules:
- Use only the facts in the event summary and developments you are given. Add nothing.
- Present estimates and unconfirmed reports as such ("σύμφωνα με", "εκτιμάται").
- Do not include your own opinion. Do not copy sentences from the source articles.
- Name the source outlet when stating a fact ("όπως μεταδίδει η ΕΡΤ").
- Do not include any URL; the link is added automatically.
- Do not add an AI disclosure; it is appended automatically.
- Neutral, factual tone. No clickbait, no emojis except at most one in the Facebook post."""


def _event_brief(ev: BriefingEvent) -> str:
    s = ev.synthesis
    names = {r.article_id: r.source_name for r in ev.sources}
    devs = "\n".join(
        f"- [{d.kind}] {d.text} (πηγές: {', '.join(names.get(i, '?') for i in d.article_ids)})"
        for d in s.key_developments
    )
    return f"Τίτλος: {s.title}\nΠερίληψη: {s.summary}\nΕξελίξεις:\n{devs}"


def primary_source_url(ev: BriefingEvent) -> str:
    # earliest cited article = the outlet that broke it
    cited = set(ev.synthesis.source_article_ids)
    refs = [r for r in ev.sources if r.article_id in cited] or ev.sources
    return min(refs, key=lambda r: r.published_at).url


def fit_x(text: str, reserve: int = 0) -> str:
    room = X_LIMIT - X_URL_LEN - 1 - reserve
    return text if len(text) <= room else text[: room - 1].rstrip() + "…"


def share_intents(posts: SocialPosts, url: str) -> dict[str, str]:
    return {
        "x": "https://x.com/intent/tweet?" + urlencode({"text": fit_x(posts.x), "url": url}),
        # LinkedIn and Facebook ignore prefilled text for shared links: copy the text, then paste
        "linkedin": "https://www.linkedin.com/sharing/share-offsite/?url=" + quote(url, safe=""),
        "facebook": "https://www.facebook.com/sharer/sharer.php?u=" + quote(url, safe=""),
    }


def build_share_pack(llm: LLMProvider, ev: BriefingEvent) -> SharePack:
    raw = llm.generate_json(SYSTEM, _event_brief(ev), inline_refs(SocialPosts.model_json_schema()), "submit_posts")
    posts = SocialPosts.model_validate(raw)
    # AI label on every post (AI Act Art. 50(4)); X text is trimmed to leave room for it
    posts = SocialPosts(
        linkedin=label_post(posts.linkedin),
        facebook=label_post(posts.facebook),
        x=label_post(fit_x(posts.x, reserve=len(SOCIAL_LABEL) + 1)),
    )
    url = primary_source_url(ev)
    return SharePack(url=url, posts=posts, intents=share_intents(posts, url))
