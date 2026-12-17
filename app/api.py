from functools import lru_cache

from fastapi import FastAPI, HTTPException, Query, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import HTMLResponse
from pydantic import BaseModel, Field

from .ask import Answer, AskError, answer_question, search
from .briefing import generate_briefing
from .compliance import AI_HEADER
from .config import load_sources, load_topics, settings
from .embed import E5Embedder
from .ingest import run_ingest
from .llm import make_provider
from .models import Briefing
from .render import render_html
from .repo import MongoRepo
from .social import build_share_pack

app = FastAPI(title="Nima API", version="0.1.0")
app.add_middleware(CORSMiddleware, allow_origins=settings.cors_origins, allow_methods=["*"], allow_headers=["*"], expose_headers=[AI_HEADER])

AI_PATHS = ("/api/v1/briefings", "/api/v1/ask")


@app.middleware("http")
async def mark_ai_output(request: Request, call_next):
    # Machine-readable marking of AI-generated responses (AI Act Art. 50(2))
    resp = await call_next(request)
    if request.url.path.startswith(AI_PATHS):
        resp.headers[AI_HEADER] = "true"
    return resp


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


class AskRequest(BaseModel):
    question: str = Field(min_length=3, max_length=500)
    hours: int = Field(168, ge=1, le=24 * 30)
    source_ids: list[str] | None = None


def _get(briefing_id: str) -> Briefing:
    b = repo().get_briefing(briefing_id)
    if not b:
        raise HTTPException(404, "briefing not found")
    return b


# Sync handlers run in FastAPI's threadpool; move to a worker (ARQ) when generation gets slow.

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


@app.get("/api/v1/search")
def search_articles(q: str, hours: int = 168, limit: int = 20, source: list[str] | None = Query(None)):
    if not q.strip():
        raise HTTPException(422, "empty query")
    hits = search(repo(), embedder(), q, hours=min(max(hours, 1), 24 * 30), limit=min(max(limit, 1), 50), source_ids=source)
    return [
        {
            "article_id": h.article.id,
            "source_name": h.article.source_name,
            "title": h.article.title,
            "url": h.article.url,
            "published_at": h.article.published_at,
            "snippet": h.article.body[:280],
            "score": round(h.score, 4),
            "origin_group": h.group,
        }
        for h in hits
    ]


@app.post("/api/v1/ask", response_model=Answer)
def ask(req: AskRequest):
    try:
        return answer_question(repo(), llm(), embedder(), req.question.strip(), hours=req.hours, source_ids=req.source_ids)
    except AskError as exc:
        raise HTTPException(502, f"LLM answer failed: {exc}")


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
