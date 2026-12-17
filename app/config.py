from pathlib import Path
from typing import Literal
from urllib.parse import urlparse

import yaml
from pydantic_settings import BaseSettings, SettingsConfigDict

from .models import Source, Topic

ROOT = Path(__file__).resolve().parent.parent


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=ROOT / ".env", extra="ignore")

    mongo_uri: str = "mongodb://localhost:27017"
    mongo_db: str = "nima"

    llm_provider: Literal["anthropic", "openai_compat"] = "anthropic"
    llm_model: str = "claude-sonnet-5-5"
    anthropic_api_key: str | None = None
    # Ollama / vLLM / any OpenAI-compatible endpoint (on-prem)
    openai_base_url: str = "http://localhost:11434/v1"
    openai_api_key: str = "local"

    embedding_model: str = "intfloat/multilingual-e5-small"

    # Tune after a few real runs (python -m app.cli inspect). Calibrated for multilingual-e5:
    # passage-passage cosines are ~0.75-0.85 for unrelated news, ~0.88-0.95 for the same event,
    # ~0.97+ for wire copies; query-passage (topic) cosines ~0.75-0.80 unrelated, ~0.82-0.88 related.
    # First real run (17/12/2026, 674 articles): pairs median 0.772, p90 0.813, p99 0.846;
    # article-topic best median 0.827, 2nd 0.818, mean 0.794.
    topic_threshold: float = 0.84
    topic_margin: float = 0.03  # embedding match must beat the article's mean topic score by this much
    topic_gap: float = 0.015  # ...and its second-best topic by this much
    event_same_source_penalty: float = 0.03  # same-outlet pairs need this much more similarity
    topic_min_share: float = 0.5  # evidence per article an event needs for a topic (title keyword = 1)
    # An event (2+ articles) with no topic: [home, world]. World only with a foreign signal
    # (keyword or non-Greek feed) in a third of its articles, else home if mostly Greek outlets.
    topic_fallback: tuple[str, str] = ("greece", "international")
    event_threshold: float = 0.88  # mean similarity to every article of the event (raised per batch if needed)
    near_dup_jaccard: float = 0.5
    max_events_per_topic: int = 5
    max_articles_per_event: int = 8

    # Search / Q&A (e5 query-passage cosines sit around 0.7-0.9; tune with real data)
    search_min_score: float = 0.80
    search_margin: float = 0.03  # without keyword support, a hit must beat the median article by this much
    search_keyword_weight: float = 0.15
    ask_top_k: int = 12
    # Local cross-encoder over the hybrid top candidates (python -m app.cli rerank-eval to compare)
    rerank_enabled: bool = False
    rerank_model: str = "BAAI/bge-reranker-v2-m3"
    rerank_candidates: int = 50
    rerank_min_score: float = 0.2  # sigmoid relevance; below this a hit is dropped as unrelated

    # Off for local/offline deployments
    social_sharing_enabled: bool = True
    # Fetch og:image from the article page when the feed has no photo (needs internet)
    og_image_fallback: bool = True

    # Email briefings (SMTP). Empty host = email disabled.
    smtp_host: str = ""
    smtp_port: int = 587
    smtp_user: str = ""
    smtp_password: str = ""
    smtp_from: str = ""
    smtp_security: Literal["starttls", "ssl", "none"] = "starttls"
    # Public URL of the web app, used for "open in Nima" links in emails
    public_url: str = ""
    # HMAC key for one-click unsubscribe links; set it in production
    unsubscribe_secret: str = ""
    # Run the email scheduler inside the API process (single worker only)
    scheduler_enabled: bool = False
    # Web Push (mobile/desktop notifications). Generate with: python -m app.cli vapid-keys
    vapid_public_key: str = ""
    vapid_private_key: str = ""
    vapid_subject: str = "mailto:admin@localhost"

    @property
    def push_configured(self) -> bool:
        return bool(self.vapid_public_key and self.vapid_private_key)

    # Followed stories: similarity of a new article to the story centroid, and how often to check
    follow_threshold: float = 0.86
    follow_check_minutes: int = 30

    @property
    def unsub_secret(self) -> str:
        # Fallback keeps links stable across restarts without extra config
        return self.unsubscribe_secret or f"nima:{self.smtp_user}:{self.smtp_password}:{self.mongo_uri}"

    @property
    def email_configured(self) -> bool:
        return bool(self.smtp_host and (self.smtp_from or self.smtp_user))

    # Accounts (email magic link + optional 2FA). auto: on when PUBLIC_URL is not localhost.
    auth_enabled: bool | Literal["auto"] = "auto"
    # Encrypts TOTP secrets at rest; required when accounts are on
    auth_secret: str = ""
    # Who may sign in: full addresses or "@domain". Empty: anyone with an inbox.
    auth_allowed_emails: list[str] = []

    @property
    def auth_on(self) -> bool:
        if self.auth_enabled != "auto":
            return bool(self.auth_enabled)
        host = (urlparse(self.public_url).hostname or "").lower()
        return bool(host) and host not in {"localhost", "127.0.0.1", "::1"} and not host.endswith(".local")

    @property
    def auth_missing(self) -> list[str]:
        """Settings that must be set before accounts can work; empty when ready."""
        out = []
        if not self.email_configured:
            out.append("SMTP_HOST/SMTP_FROM")
        if not self.auth_secret:
            out.append("AUTH_SECRET")
        if not self.public_url:
            out.append("PUBLIC_URL")
        return out

    timezone: str = "Europe/Athens"
    cors_origins: list[str] = ["http://localhost:5173"]


settings = Settings()


def load_sources(path: Path = ROOT / "sources.yaml") -> list[Source]:
    data = yaml.safe_load(path.read_text(encoding="utf-8"))
    return [Source.model_validate(s) for s in data["sources"]]


def load_topics(path: Path = ROOT / "topics.yaml") -> list[Topic]:
    data = yaml.safe_load(path.read_text(encoding="utf-8"))
    return [Topic.model_validate(t) for t in data["topics"]]
