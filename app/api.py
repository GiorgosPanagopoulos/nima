from contextlib import asynccontextmanager
from functools import lru_cache

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import HTMLResponse
from pydantic import BaseModel, Field

from .briefing import generate_briefing
from .config import load_sources, load_topics, settings
from .embed import E5Embedder
from .ingest import run_ingest
from .llm import make_provider
from .mailer import EmailNotConfigured, build_message, smtp_sender
from .models import Briefing, Preferences
from .render import render_html
from .repo import MongoRepo
from .social import build_share_pack

@asynccontextmanager
async def lifespan(_app: FastAPI):
    sched = None
    if settings.scheduler_enabled:
        from .digest import Scheduler

        sched = Scheduler(lambda: _digest_job, repo(), settings)
        sched.start()
    yield
    if sched:
        sched.stop()


app = FastAPI(title="Nima API", version="0.2.0", lifespan=lifespan)
app.add_middleware(CORSMiddleware, allow_origins=settings.cors_origins, allow_methods=["*"], allow_headers=["*"])


@lru_cache
def repo() -> MongoRepo:
    return MongoRepo(settings.mongo_uri, settings.mongo_db)


@lru_cache
def embedder() -> E5Embedder:
    return E5Embedder(settings.embedding_model)


@lru_cache
def llm():
    return make_provider(settings)


class GenerateRequest(BaseModel):
    hours: int = Field(24, ge=1, le=168)
    topic_ids: list[str] | None = None


def _get(briefing_id: str) -> Briefing:
    b = repo().get_briefing(briefing_id)
    if not b:
        raise HTTPException(404, "briefing not found")
    return b


# Sync handlers run in FastAPI's threadpool; move to a worker (ARQ) when generation gets slow.

@app.get("/api/v1/config")
def config():
    return {
        "llm_model": settings.llm_model,
        "social_sharing_enabled": settings.social_sharing_enabled,
        "email_configured": settings.email_configured,
        "scheduler_enabled": settings.scheduler_enabled,
        "timezone": settings.timezone,
    }


@app.get("/api/v1/preferences", response_model=Preferences)
def get_preferences():
    return repo().get_preferences()


@app.put("/api/v1/preferences", response_model=Preferences)
def put_preferences(p: Preferences):
    known = {t.id for t in load_topics()}
    unknown = (set(p.topic_ids) | set(p.email.topic_ids or [])) - known
    if unknown:
        raise HTTPException(422, f"unknown topics: {', '.join(sorted(unknown))}")
    repo().save_preferences(p)
    return p


class EmailRequest(BaseModel):
    to: list[str] | None = None  # default: recipients from preferences


def _sender():
    try:
        return smtp_sender(settings)
    except EmailNotConfigured as exc:
        raise HTTPException(409, str(exc))


@app.post("/api/v1/briefings/{briefing_id}/email")
def email_briefing(briefing_id: str, req: EmailRequest):
    b = _get(briefing_id)
    send = _sender()
    to = req.to if req.to is not None else repo().get_preferences().email.recipients
    try:
        to = Preferences.model_validate({"email": {"recipients": to}}).email.recipients
        msg = build_message(b, to, settings)
    except ValueError as exc:
        raise HTTPException(422, str(exc))
    try:
        send(msg)
    except Exception as exc:
        raise HTTPException(502, f"SMTP error: {exc}")
    return {"sent": True, "recipients": len(to)}


def _digest_job():
    from .digest import run_digest

    return run_digest(repo(), llm(), embedder(), load_topics(), load_sources(), settings, smtp_sender(settings))


@app.post("/api/v1/digest/run")
def run_digest_now():
    _sender()
    try:
        return _digest_job()
    except ValueError as exc:
        raise HTTPException(422, str(exc))


@app.get("/api/v1/topics")
def topics():
    return load_topics()


@app.get("/api/v1/sources")
def sources():
    return load_sources()


@app.post("/api/v1/ingest")
def ingest():
    return run_ingest(load_sources(), repo())


@app.post("/api/v1/briefings/generate", status_code=201)
def generate(req: GenerateRequest):
    try:
        b = generate_briefing(repo(), llm(), embedder(), load_topics(), hours=req.hours, topic_ids=req.topic_ids)
    except ValueError as exc:
        raise HTTPException(422, str(exc))
    return {"id": b.id, "stats": b.stats, "errors": b.errors}


@app.get("/api/v1/briefings")
def list_briefings(limit: int = 50):
    return repo().list_briefings(limit)


@app.get("/api/v1/briefings/{briefing_id}", response_model=Briefing)
def get_briefing(briefing_id: str):
    return _get(briefing_id)


@app.get("/api/v1/briefings/{briefing_id}/html", response_class=HTMLResponse)
def get_briefing_html(briefing_id: str):
    return render_html(_get(briefing_id), settings.timezone)


@app.post("/api/v1/briefings/{briefing_id}/sections/{s}/events/{e}/share")
def regenerate_share(briefing_id: str, s: int, e: int):
    if not settings.social_sharing_enabled:
        raise HTTPException(403, "social sharing is disabled")
    b = _get(briefing_id)
    try:
        ev = b.sections[s].events[e]
    except IndexError:
        raise HTTPException(404, "event not found")
    ev.share = build_share_pack(llm(), ev)
    repo().save_briefing(b)
    return ev.share
