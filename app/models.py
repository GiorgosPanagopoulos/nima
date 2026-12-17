import re
from datetime import datetime
from typing import Annotated, Literal

from pydantic import BaseModel, Field, field_validator


class Source(BaseModel):
    id: str
    name: str
    url: str
    feed_url: str
    enabled: bool = True
    lang: str = "el"
    # Topics every article of this feed belongs to (e.g. a world-news feed -> international)
    topics: list[str] = []


class Topic(BaseModel):
    id: str
    name: str
    description: str
    keywords: list[str] = []
    match_all: bool = False  # "Γενικά": every event is a candidate, ranked by independent sources


class _Doc(BaseModel):
    id: str

    def to_doc(self) -> dict:
        d = self.model_dump()
        d["_id"] = d.pop("id")
        return d

    @classmethod
    def from_doc(cls, d: dict):
        d = dict(d)
        d["id"] = d.pop("_id")
        return cls.model_validate(d)


class Article(_Doc):
    source_id: str
    source_name: str
    title: str
    url: str
    summary: str = ""
    content: str = ""
    published_at: datetime
    collected_at: datetime
    content_hash: str
    image_url: str | None = None
    embedding: list[float] | None = None

    @property
    def body(self) -> str:
        return self.content or self.summary


# ---- LLM output contracts ----

class Development(BaseModel):
    text: str = Field(description="One development, in Greek")
    kind: Literal["fact", "estimate", "commentary"] = Field(
        description="fact: reported as having happened; estimate: forecast, assessment or unconfirmed report; "
        "commentary: opinion or framing"
    )
    article_ids: list[str] = Field(description="Ids of the articles that support this development, e.g. ['a1','a3']")


class EventSynthesis(BaseModel):
    # Decided first: the articles were grouped automatically and the grouping can be wrong
    single_event: bool = Field(
        True,
        description="true if the articles report one specific event or story; false if they are a mix of unrelated stories",
    )
    unrelated_article_ids: list[str] = Field(
        default_factory=list, description="Ids of articles that are not about the main event, e.g. ['a4']"
    )
    title: str = Field(description="Short event title in Greek")
    summary: str = Field(description="2-4 sentence synthesis in Greek, facts only")
    key_developments: list[Development]
    common_points: list[str] = Field(default_factory=list, description="Points where the sources agree")
    differences_between_sources: list[str] = Field(
        default_factory=list, description="Where sources disagree or frame the event differently, naming the sources"
    )
    analysis: str = Field(description="Context, links to prior developments, possible implications")
    assessment: str = Field(description="Your analytical judgement of significance, clearly an assessment")
    importance: Literal["low", "medium", "high"]
    source_article_ids: list[str] = Field(description="All article ids used")


class SocialPosts(BaseModel):
    linkedin: str = Field(description="LinkedIn post in Greek, professional tone, 400-900 characters, 3-5 hashtags at the end")
    facebook: str = Field(description="Facebook post in Greek, plain news-update tone, 200-500 characters, 0-2 hashtags")
    x: str = Field(description="X post in Greek, at most 240 characters, no URL, 1-2 hashtags")


# ---- Stored briefing ----

class SourceRef(BaseModel):
    article_id: str
    source_name: str
    title: str
    url: str
    published_at: datetime
    image_url: str | None = None


class SharePack(BaseModel):
    url: str  # link that goes in the post: primary source article
    posts: SocialPosts
    intents: dict[str, str]


class BriefingEvent(BaseModel):
    synthesis: EventSynthesis
    sources: list[SourceRef]
    independent_sources: int
    image: SourceRef | None = None  # photo from the primary source, hotlinked with credit
    share: SharePack | None = None


class BriefingSection(BaseModel):
    topic_id: str
    topic_name: str
    events: list[BriefingEvent]


class BriefingStats(BaseModel):
    articles_count: int
    events_count: int
    sources_count: int


class Briefing(_Doc):
    title: str
    type: Literal["manual", "scheduled"] = "manual"
    period_from: datetime
    period_to: datetime
    created_at: datetime
    llm_model: str
    embedding_model: str
    sections: list[BriefingSection]
    stats: BriefingStats
    errors: list[str] = []
    user_id: str | None = Field(None, exclude=True)  # owner; None = written before ownership (local profile)

    def to_doc(self) -> dict:
        return {**super().to_doc(), "user_id": self.user_id}


_RANK = {"high": 2, "medium": 1, "low": 0}

# Fields list_briefings needs from each briefing to build its cover
COVER_FIELDS = (
    "sections.topic_name",
    "sections.events.synthesis.title",
    "sections.events.synthesis.importance",
    "sections.events.independent_sources",
    "sections.events.image.image_url",
    "sections.events.sources.image_url",
)


def briefing_cover(sections: list[dict]) -> dict | None:
    """Top event (same ranking as the briefing page) and the first photo found, for the briefings list."""
    events = [(s, e) for s in sections for e in s.get("events", [])]
    if not events:
        return None
    s, e = max(events, key=lambda x: (_RANK.get(x[1]["synthesis"].get("importance"), 0), x[1].get("independent_sources", 0)))
    imgs = [(e.get("image") or {}).get("image_url")] + [r.get("image_url") for r in e.get("sources", [])]
    imgs += [(o.get("image") or {}).get("image_url") for _, o in events]
    return {
        "title": e["synthesis"]["title"],
        "topic_name": s["topic_name"],
        "importance": e["synthesis"].get("importance", "medium"),
        "image_url": next((u for u in imgs if u), None),
    }


# ---- User preferences (one document per account; "default" when accounts are off) ----

HHMM = r"^([01]\d|2[0-3]):[0-5]\d$"


class EmailPrefs(BaseModel):
    enabled: bool = False
    recipients: list[str] = Field(default_factory=list, max_length=20)
    topic_ids: list[str] | None = None  # None: same as followed topics
    times: list[Annotated[str, Field(pattern=HHMM)]] = Field(default_factory=lambda: ["08:00"], max_length=12)
    hours: int = Field(24, ge=1, le=168)
    only_if_high: bool = False
    follow_alerts: bool = True  # email when a followed story has new articles

    @field_validator("recipients")
    @classmethod
    def _emails(cls, v: list[str]) -> list[str]:
        out = []
        for e in (x.strip() for x in v):
            if not re.fullmatch(r"[^@\s<>,;]+@[^@\s<>,;]+\.[^@\s<>,;]+", e):
                raise ValueError(f"invalid email: {e}")
            if e.lower() not in {o.lower() for o in out}:
                out.append(e)
        return out


class PushPrefs(BaseModel):
    follow_alerts: bool = True  # new developments on followed stories
    briefings: bool = True  # a scheduled briefing is ready


class Preferences(BaseModel):
    topic_ids: list[str] = Field(default_factory=lambda: ["general", "greece", "greek-politics", "economy", "defence"])
    email: EmailPrefs = Field(default_factory=EmailPrefs)
    push: PushPrefs = Field(default_factory=PushPrefs)


class PushKeys(BaseModel):
    p256dh: str
    auth: str


class PushSubscription(BaseModel):
    """Browser PushSubscription.toJSON(); id is derived from the endpoint."""

    endpoint: str = Field(pattern=r"^https://")
    keys: PushKeys
    expirationTime: float | None = None

    @property
    def id(self) -> str:
        import hashlib

        return hashlib.sha1(self.endpoint.encode()).hexdigest()[:20]


# ---- Followed stories ----

class StoryUpdate(BaseModel):
    article_id: str
    source_name: str
    title: str
    url: str
    published_at: datetime
    image_url: str | None = None
    similarity: float
    found_at: datetime
    seen: bool = False
    notified: bool = False


class FollowedStory(_Doc):
    user_id: str = "default"  # auth.LOCAL_USER
    event_key: str  # sorted source article ids of the followed event
    title: str
    summary: str
    topic_id: str | None = None
    briefing_id: str
    image_url: str | None = None
    centroid: list[float]
    article_ids: list[str]  # already known: original sources and found updates
    created_at: datetime
    last_checked_at: datetime
    updates: list[StoryUpdate] = []

    def public(self) -> dict:
        d = self.model_dump(exclude={"centroid", "article_ids", "user_id"})
        d["unseen"] = sum(1 for u in self.updates if not u.seen)
        return d


def event_key(article_ids) -> str:
    return ",".join(sorted(article_ids))
