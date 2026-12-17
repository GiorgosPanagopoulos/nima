from contextlib import asynccontextmanager
from functools import lru_cache
from html import escape
from urllib.parse import urlencode

from fastapi import FastAPI, HTTPException, Query, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import HTMLResponse
from pydantic import BaseModel, Field

from .ask import Answer, AskError, answer_question, search
from .briefing import generate_briefing
from .compliance import AI_HEADER, read_unsub_token
from .config import load_sources, load_topics, settings
from .embed import E5Embedder
from .ingest import run_ingest
from .jobs import Job, JobRunner
from .llm import make_provider
from .mailer import EmailNotConfigured, build_message, smtp_sender
from .models import Briefing, Preferences, PushSubscription
from .push import broadcast, maybe_sender, payload
from .render import render_html
from .repo import MongoRepo
from .social import build_share_pack

@asynccontextmanager
async def lifespan(_app: FastAPI):
    sched = None
    if settings.scheduler_enabled:
        from .digest import Scheduler

        sched = Scheduler(lambda: _digest_job, repo(), settings, follow_job=_follow_job)
        sched.start()
    yield
    if sched:
        sched.stop()


app = FastAPI(title="Nima API", version="0.2.0", lifespan=lifespan)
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

@app.get("/api/v1/config")
def config():
    return {
        "llm_model": settings.llm_model,
        "social_sharing_enabled": settings.social_sharing_enabled,
        "email_configured": settings.email_configured,
        "scheduler_enabled": settings.scheduler_enabled,
        "push_configured": settings.push_configured,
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

    return run_digest(repo(), llm(), embedder(), load_topics(), load_sources(), settings, _maybe_sender(),
                      push=maybe_sender(settings))


@app.post("/api/v1/digest/run")
def run_digest_now():
    if not settings.email_configured and not settings.push_configured:
        raise HTTPException(409, "neither SMTP nor Web Push is configured")
    try:
        return _digest_job()
    except ValueError as exc:
        raise HTTPException(422, str(exc))


@app.get("/api/v1/push/key")
def push_key():
    if not settings.push_configured:
        raise HTTPException(409, "Web Push is not configured")
    return {"public_key": settings.vapid_public_key}


@app.post("/api/v1/push/subscribe", status_code=201)
def push_subscribe(sub: PushSubscription):
    repo().save_push(sub)
    return {"id": sub.id}


class Unsubscribe(BaseModel):
    endpoint: str


@app.post("/api/v1/push/unsubscribe")
def push_unsubscribe(req: Unsubscribe):
    sub_id = PushSubscription(endpoint=req.endpoint, keys={"p256dh": "-", "auth": "-"}).id
    return {"removed": repo().delete_push(sub_id)}


@app.post("/api/v1/push/test")
def push_test():
    send = maybe_sender(settings)
    if send is None:
        raise HTTPException(409, "Web Push is not configured")
    return broadcast(repo(), send, payload("Nima", "Οι ειδοποιήσεις λειτουργούν.", "/notifications", tag="test"))


@app.get("/api/v1/topics")
def topics():
    return load_topics()


@app.get("/api/v1/sources")
def sources():
    return load_sources()


def _maybe_sender():
    try:
        return smtp_sender(settings)
    except EmailNotConfigured:
        return None


def _check_follows() -> dict:
    from .follow import check_follows, notify_follows

    from .follow import push_follows

    found = check_follows(repo(), embedder(), settings)
    emailed = notify_follows(repo(), found, settings, _maybe_sender()) if found else False
    pushed = push_follows(repo(), found, maybe_sender(settings))["sent"] if found else 0
    return {"stories_updated": len(found), "new_articles": sum(map(len, found.values())), "emailed": emailed, "pushed": pushed}


def _follow_job():
    run_ingest(load_sources(), repo())
    return _check_follows()


@app.post("/api/v1/ingest")
def ingest():
    report = run_ingest(load_sources(), repo())
    return {"sources": report, "follows": _check_follows()}


class FollowRequest(BaseModel):
    briefing_id: str
    section: int
    event: int


@app.get("/api/v1/follows")
def list_follows():
    return [f.public() for f in repo().list_follows()]


@app.post("/api/v1/follows", status_code=201)
def follow(req: FollowRequest):
    from .follow import FollowError, follow_event

    try:
        return follow_event(repo(), embedder(), _get(req.briefing_id), req.section, req.event).public()
    except FollowError as exc:
        raise HTTPException(404, str(exc))


@app.delete("/api/v1/follows/{follow_id}", status_code=204)
def unfollow(follow_id: str):
    if not repo().delete_follow(follow_id):
        raise HTTPException(404, "not followed")


@app.post("/api/v1/follows/{follow_id}/seen")
def mark_seen(follow_id: str):
    f = repo().get_follow(follow_id)
    if not f:
        raise HTTPException(404, "not followed")
    for u in f.updates:
        u.seen = True
    repo().save_follow(f)
    return f.public()


@app.post("/api/v1/follows/check")
def check_follows_now():
    return _follow_job()


@lru_cache
def jobs() -> JobRunner:
    return JobRunner()


def _notify_ready(b: Briefing) -> None:
    n = b.stats.events_count
    body = f"{n} γεγονότα · Σύνοψη ΤΝ" if n else "Δεν βρέθηκαν γεγονότα για την περίοδο."
    broadcast(repo(), maybe_sender(settings), payload("Το briefing είναι έτοιμο", body, f"/briefings/{b.id}", tag="briefing-ready"))


@app.post("/api/v1/briefings/generate", status_code=202, response_model=Job)
def generate(req: GenerateRequest):
    """Starts generation in the background; poll GET /api/v1/jobs/{id}. Web Push on completion if configured."""
    topics = load_topics()
    if req.topic_ids and not {t.id for t in topics} & set(req.topic_ids):
        raise HTTPException(422, "no topics selected")
    r, model, emb = repo(), llm(), embedder()

    def work(progress):
        return generate_briefing(r, model, emb, topics, hours=req.hours, topic_ids=req.topic_ids,
                                 cfg=settings, progress=progress)

    return jobs().submit(work, on_done=_notify_ready)


@app.get("/api/v1/jobs/{job_id}", response_model=Job)
def get_job(job_id: str):
    j = jobs().get(job_id)
    if not j:
        raise HTTPException(404, "job not found")
    return j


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


# ---- One-click unsubscribe (GDPR Art. 21, RFC 8058) ----

_UNSUB_PAGE = (
    "<!DOCTYPE html><html lang='el'><head><meta charset='utf-8'><title>Nima · Διαγραφή</title></head>"
    "<body style='font-family:system-ui,sans-serif;max-width:560px;margin:3rem auto;padding:0 1rem'>{}</body></html>"
)


def _unsub_email(token: str) -> str:
    email = read_unsub_token(token, settings.unsub_secret)
    if not email:
        raise HTTPException(400, "invalid unsubscribe link")
    return email


@app.get("/api/v1/unsubscribe", response_class=HTMLResponse)
def unsubscribe_confirm(token: str):
    # GET only confirms: link scanners must not unsubscribe people
    _unsub_email(token)
    return _UNSUB_PAGE.format(
        "<h1>Διαγραφή από τα briefings</h1><p>Θα σταματήσετε να λαμβάνετε emails από το Nima.</p>"
        f"<form method='post' action='?{escape(urlencode({'token': token}))}'>"
        "<button type='submit'>Διαγραφή</button></form>"
    )


@app.post("/api/v1/unsubscribe", response_class=HTMLResponse)
def unsubscribe(token: str):
    # token in the query string for both the form and RFC 8058 one-click POST
    email = _unsub_email(token)
    p = repo().get_preferences()
    p.email.recipients = [r for r in p.email.recipients if r.lower() != email.lower()]
    repo().save_preferences(p)
    return _UNSUB_PAGE.format("<h1>Έγινε διαγραφή</h1><p>Η διεύθυνσή σας αφαιρέθηκε από τους παραλήπτες.</p>")
