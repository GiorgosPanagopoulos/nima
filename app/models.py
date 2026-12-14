from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field


class Source(BaseModel):
    id: str
    name: str
    url: str
    feed_url: str
    enabled: bool = True


class Topic(BaseModel):
    id: str
    name: str
    description: str
    keywords: list[str] = []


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
