from contextlib import asynccontextmanager
from functools import lru_cache
from html import escape
from urllib.parse import urlencode

from typing import Annotated, Literal
from urllib.parse import urlparse
from zoneinfo import ZoneInfo

from fastapi import Depends, FastAPI, HTTPException, Query, Request, Response
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import HTMLResponse
from pydantic import BaseModel, Field

from .ask import Answer, AskError, answer_question, search
from .auth import LOCAL_USER, MFA_COOKIE, MFA_TTL, SESSION_COOKIE, SESSION_TTL, Auth, AuthError, User, user_export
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
from .render import render_html, render_markdown
from .rerank import get_reranker
from .repo import MongoRepo
from .social import build_share_pack

@asynccontextmanager
async def lifespan(_app: FastAPI):
    sched = None
    if settings.scheduler_enabled:
        from .digest import Scheduler

        sched = Scheduler(lambda: _digest_job, repo(), settings, follow_job=_follow_job)
        sched.start()
    if settings.rerank_enabled:  # load the cross-encoder in the background so the first search isn't slow
        import threading

        threading.Thread(target=reranker, daemon=True).start()
    yield
    if sched:
        sched.stop()


# ---- Accounts: every route needs a session when AUTH is on, except these ----

PUBLIC_PATHS = {
    "/api/v1/config", "/api/v1/auth/me", "/api/v1/auth/login", "/api/v1/auth/verify", "/api/v1/auth/mfa",
    "/api/v1/auth/logout", "/api/v1/unsubscribe",
}
NO_ORIGIN_CHECK = {"/api/v1/unsubscribe"}  # RFC 8058 one-click POST comes from mail providers


def _origin(url: str) -> str:
    u = urlparse(url)
    return f"{u.scheme}://{u.netloc}" if u.scheme and u.netloc else ""


def require_user(request: Request) -> str:
    """Resolve the session to a user id. LOCAL_USER when accounts are off."""
    request.state.user = None
    if not settings.auth_on:
        return LOCAL_USER
    path = request.url.path
    # CSRF defence in depth (cookies are SameSite=Lax): browsers send Origin on cross-site writes
    origin = request.headers.get("origin")
    if request.method not in ("GET", "HEAD", "OPTIONS") and origin and path not in NO_ORIGIN_CHECK:
        if origin not in {_origin(settings.public_url), *settings.cors_origins}:
            raise HTTPException(403, "cross-origin request refused")
    user = auth().user_for_session(request.cookies.get(SESSION_COOKIE))
    request.state.user = user
    if path in PUBLIC_PATHS:
        return user.id if user else ""
    if settings.auth_missing:
        raise HTTPException(503, f"accounts are on but not configured: set {', '.join(settings.auth_missing)}")
    if user is None:
        raise HTTPException(401, "σύνδεση απαιτείται")
    return user.id


Uid = Annotated[str, Depends(require_user)]


def current_user(request: Request, _uid: Uid) -> User:
    if request.state.user is None:
        raise HTTPException(409, "accounts are off (AUTH_ENABLED)")
    return request.state.user


CurrentUser = Annotated[User, Depends(current_user)]


app = FastAPI(title="Nima API", version="0.3.0", lifespan=lifespan, dependencies=[Depends(require_user)])
app.add_middleware(
    CORSMiddleware, allow_origins=settings.cors_origins, allow_credentials=True,
    allow_methods=["*"], allow_headers=["*"], expose_headers=[AI_HEADER],
)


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


def reranker():
    return get_reranker(settings)  # cached inside; None when off or unavailable


@lru_cache
def llm():
    return make_provider(settings)


def auth() -> Auth:
    return Auth(repo(), settings, _maybe_sender())


class GenerateRequest(BaseModel):
    hours: int = Field(24, ge=1, le=168)
    topic_ids: list[str] | None = None


class AskRequest(BaseModel):
    question: str = Field(min_length=3, max_length=500)
    hours: int = Field(168, ge=1, le=24 * 30)
    source_ids: list[str] | None = None


def _get(briefing_id: str, uid: str) -> Briefing:
    b = repo().get_briefing(briefing_id, uid)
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
        "auth_enabled": settings.auth_on,
    }


def _own_recipients(p: Preferences, request: Request) -> Preferences:
    # With accounts, email goes only to the account's own verified address (no relaying to third parties)
    user = request.state.user
    if user is not None:
        p.email.recipients = [user.email] if p.email.recipients else []
    return p


@app.get("/api/v1/preferences", response_model=Preferences)
def get_preferences(uid: Uid):
    return repo().get_preferences(uid)


@app.put("/api/v1/preferences", response_model=Preferences)
def put_preferences(p: Preferences, uid: Uid, request: Request):
    known = {t.id for t in load_topics()}
    unknown = (set(p.topic_ids) | set(p.email.topic_ids or [])) - known
    if unknown:
        raise HTTPException(422, f"unknown topics: {', '.join(sorted(unknown))}")
    p = _own_recipients(p, request)
    repo().save_preferences(p, uid)
    return p


class EmailRequest(BaseModel):
    to: list[str] | None = None  # default: recipients from preferences


def _sender():
    try:
        return smtp_sender(settings)
    except EmailNotConfigured as exc:
        raise HTTPException(409, str(exc))


@app.post("/api/v1/briefings/{briefing_id}/email")
def email_briefing(briefing_id: str, req: EmailRequest, uid: Uid, request: Request):
    b = _get(briefing_id, uid)
    send = _sender()
    user = request.state.user
    if user is not None:
        to = [user.email]
    else:
        to = req.to if req.to is not None else repo().get_preferences(uid).email.recipients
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


def _digest_job(user_id: str = LOCAL_USER):
    from .digest import run_digest

    return run_digest(repo(), llm(), embedder(), load_topics(), load_sources(), settings, _maybe_sender(),
                      push=maybe_sender(settings), user_id=user_id)


@app.post("/api/v1/digest/run")
def run_digest_now(uid: Uid):
    if not settings.email_configured and not settings.push_configured:
        raise HTTPException(409, "neither SMTP nor Web Push is configured")
    try:
        return _digest_job(uid)
    except ValueError as exc:
        raise HTTPException(422, str(exc))


@app.get("/api/v1/push/key")
def push_key():
    if not settings.push_configured:
        raise HTTPException(409, "Web Push is not configured")
    return {"public_key": settings.vapid_public_key}


@app.post("/api/v1/push/subscribe", status_code=201)
def push_subscribe(sub: PushSubscription, uid: Uid):
    repo().save_push(sub, uid)
    return {"id": sub.id}


class Unsubscribe(BaseModel):
    endpoint: str


@app.post("/api/v1/push/unsubscribe")
def push_unsubscribe(req: Unsubscribe, uid: Uid):
    sub_id = PushSubscription(endpoint=req.endpoint, keys={"p256dh": "-", "auth": "-"}).id
    if repo().push_owner(sub_id) != uid:
        return {"removed": False}
    return {"removed": repo().delete_push(sub_id)}


@app.post("/api/v1/push/test")
def push_test(uid: Uid):
    send = maybe_sender(settings)
    if send is None:
        raise HTTPException(409, "Web Push is not configured")
    return broadcast(repo(), send, payload("Nima", "Οι ειδοποιήσεις λειτουργούν.", "/notifications", tag="test"),
                     user_id=uid)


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
def list_follows(uid: Uid):
    return [f.public() for f in repo().list_follows(uid)]


@app.post("/api/v1/follows", status_code=201)
def follow(req: FollowRequest, uid: Uid):
    from .follow import FollowError, follow_event

    try:
        return follow_event(repo(), embedder(), _get(req.briefing_id, uid), req.section, req.event, user_id=uid).public()
    except FollowError as exc:
        raise HTTPException(404, str(exc))


def _own_follow(follow_id: str, uid: str):
    f = repo().get_follow(follow_id)
    if not f or f.user_id != uid:
        raise HTTPException(404, "not followed")
    return f


@app.delete("/api/v1/follows/{follow_id}", status_code=204)
def unfollow(follow_id: str, uid: Uid):
    _own_follow(follow_id, uid)
    repo().delete_follow(follow_id)


@app.post("/api/v1/follows/{follow_id}/seen")
def mark_seen(follow_id: str, uid: Uid):
    f = _own_follow(follow_id, uid)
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


def _notify_ready(b: Briefing, user_id: str = LOCAL_USER) -> None:
    n = b.stats.events_count
    body = f"{n} γεγονότα · Σύνοψη ΤΝ" if n else "Δεν βρέθηκαν γεγονότα για την περίοδο."
    broadcast(repo(), maybe_sender(settings), payload("Το briefing είναι έτοιμο", body, f"/briefings/{b.id}", tag="briefing-ready"),
              user_id=user_id)  # only the requester's devices


@app.post("/api/v1/briefings/generate", status_code=202, response_model=Job)
def generate(req: GenerateRequest, uid: Uid):
    """Starts generation in the background; poll GET /api/v1/jobs/{id}. Web Push on completion if configured."""
    topics = load_topics()
    if req.topic_ids and not {t.id for t in topics} & set(req.topic_ids):
        raise HTTPException(422, "no topics selected")
    r, model, emb = repo(), llm(), embedder()

    def work(progress):
        return generate_briefing(r, model, emb, topics, hours=req.hours, topic_ids=req.topic_ids,
                                 cfg=settings, progress=progress, user_id=uid)

    return jobs().submit(work, on_done=lambda b: _notify_ready(b, uid))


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
    hits = search(repo(), embedder(), q, hours=min(max(hours, 1), 24 * 30), limit=min(max(limit, 1), 50), source_ids=source,
                  reranker=reranker())
    return [
        {
            "article_id": h.article.id,
            "source_name": h.article.source_name,
            "title": h.article.title,
            "url": h.article.url,
            "published_at": h.article.published_at,
            "snippet": h.article.body[:280],
            "score": round(h.score, 4),
            "rerank_score": None if h.rerank is None else round(h.rerank, 4),
            "origin_group": h.group,
        }
        for h in hits
    ]


@app.post("/api/v1/ask", response_model=Answer)
def ask(req: AskRequest):
    try:
        return answer_question(repo(), llm(), embedder(), req.question.strip(), hours=req.hours, source_ids=req.source_ids,
                               reranker=reranker())
    except AskError as exc:
        raise HTTPException(502, f"LLM answer failed: {exc}")


@app.get("/api/v1/briefings")
def list_briefings(uid: Uid, limit: int = Query(50, ge=1, le=500)):
    return repo().list_briefings(limit, uid)


class DeleteBriefings(BaseModel):
    ids: list[str] = Field(min_length=1, max_length=500)


@app.post("/api/v1/briefings/delete")
def delete_briefings(req: DeleteBriefings, uid: Uid):
    """Bulk delete; ids the user does not own are skipped."""
    return {"deleted": repo().delete_briefings(req.ids, uid)}


@app.get("/api/v1/briefings/{briefing_id}", response_model=Briefing)
def get_briefing(briefing_id: str, uid: Uid):
    return _get(briefing_id, uid)


@app.delete("/api/v1/briefings/{briefing_id}", status_code=204)
def delete_briefing(briefing_id: str, uid: Uid):
    if not repo().delete_briefings([briefing_id], uid):
        raise HTTPException(404, "briefing not found")
    return Response(status_code=204)


@app.get("/api/v1/briefings/{briefing_id}/html", response_class=HTMLResponse)
def get_briefing_html(briefing_id: str, uid: Uid, print_: bool = Query(False, alias="print")):
    """print=1 opens the browser's print dialog (Save as PDF)."""
    return render_html(_get(briefing_id, uid), settings.timezone, auto_print=print_)


@app.get("/api/v1/briefings/{briefing_id}/export")
def export_briefing(briefing_id: str, uid: Uid, format: Literal["md", "json"] = "md"):
    b = _get(briefing_id, uid)
    name = f"nima-{b.created_at.astimezone(ZoneInfo(settings.timezone)):%Y%m%d-%H%M}.{format}"
    headers = {"Content-Disposition": f'attachment; filename="{name}"'}
    if format == "json":
        return Response(b.model_dump_json(indent=2), media_type="application/json", headers=headers)
    return Response(render_markdown(b, settings.timezone), media_type="text/markdown; charset=utf-8", headers=headers)


@app.post("/api/v1/briefings/{briefing_id}/sections/{s}/events/{e}/share")
def regenerate_share(briefing_id: str, s: int, e: int, uid: Uid):
    if not settings.social_sharing_enabled:
        raise HTTPException(403, "social sharing is disabled")
    b = _get(briefing_id, uid)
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
    for uid in repo().preference_owners() or [LOCAL_USER]:
        p = repo().get_preferences(uid)
        kept = [r for r in p.email.recipients if r.lower() != email.lower()]
        if kept != p.email.recipients:
            p.email.recipients = kept
            repo().save_preferences(p, uid)
    return _UNSUB_PAGE.format("<h1>Έγινε διαγραφή</h1><p>Η διεύθυνσή σας αφαιρέθηκε από τους παραλήπτες.</p>")


# ---- Accounts: magic link, 2FA, GDPR ----

def _auth_call(fn, *args):
    try:
        return fn(*args)
    except AuthError as exc:
        raise HTTPException(exc.status, exc.detail)


def _cookie(resp: Response, name: str, value: str, max_age: int, path: str = "/") -> None:
    resp.set_cookie(name, value, max_age=max_age, path=path, httponly=True, samesite="lax",
                    secure=settings.public_url.startswith("https://"))


def _ready() -> None:
    if not settings.auth_on:
        raise HTTPException(409, "accounts are off (AUTH_ENABLED)")
    if settings.auth_missing:
        raise HTTPException(503, f"accounts are on but not configured: set {', '.join(settings.auth_missing)}")


class LoginRequest(BaseModel):
    email: str = Field(pattern=r"^[^@\s<>,;]+@[^@\s<>,;]+\.[^@\s<>,;]+$", max_length=254)


class VerifyRequest(BaseModel):
    token: str = Field(min_length=20, max_length=200)


class CodeRequest(BaseModel):
    code: str = Field(default="", max_length=20)


class DeleteRequest(CodeRequest):
    confirm_email: str


@app.get("/api/v1/auth/me")
def auth_me(request: Request):
    user = request.state.user
    return {"auth_enabled": settings.auth_on, "user": user.public() if user else None}


@app.post("/api/v1/auth/login", status_code=202)
def auth_login(req: LoginRequest):
    _ready()
    _auth_call(auth().request_link, req.email)
    # Same answer whether or not the address may sign in (no account enumeration)
    return {"sent": True}


@app.post("/api/v1/auth/verify")
def auth_verify(req: VerifyRequest, response: Response):
    _ready()
    token, mfa = _auth_call(auth().verify_link, req.token)
    if mfa:
        _cookie(response, MFA_COOKIE, token, int(MFA_TTL.total_seconds()), path="/api/v1/auth")
    else:
        _cookie(response, SESSION_COOKIE, token, int(SESSION_TTL.total_seconds()))
    return {"mfa_required": mfa}


@app.post("/api/v1/auth/mfa")
def auth_mfa(req: CodeRequest, request: Request, response: Response):
    _ready()
    pending = request.cookies.get(MFA_COOKIE)
    if not pending:
        raise HTTPException(401, "η σύνδεση έληξε, ζήτησε νέο σύνδεσμο")
    token = _auth_call(auth().verify_mfa, pending, req.code)
    response.delete_cookie(MFA_COOKIE, path="/api/v1/auth")
    _cookie(response, SESSION_COOKIE, token, int(SESSION_TTL.total_seconds()))
    return {"ok": True}


@app.post("/api/v1/auth/logout")
def auth_logout(request: Request, response: Response):
    if settings.auth_on:
        auth().logout(request.cookies.get(SESSION_COOKIE))
    response.delete_cookie(SESSION_COOKIE, path="/")
    return {"ok": True}


@app.post("/api/v1/auth/totp/setup")
def totp_setup(user: CurrentUser):
    return _auth_call(auth().totp_setup, user)


@app.post("/api/v1/auth/totp/enable")
def totp_enable(req: CodeRequest, user: CurrentUser):
    return {"recovery_codes": _auth_call(auth().totp_enable, user, req.code)}


@app.post("/api/v1/auth/totp/disable")
def totp_disable(req: CodeRequest, user: CurrentUser):
    _auth_call(auth().totp_disable, user, req.code)
    return {"ok": True}


@app.post("/api/v1/auth/recovery-codes")
def recovery_codes(req: CodeRequest, user: CurrentUser):
    return {"recovery_codes": _auth_call(auth().regenerate_codes, user, req.code)}


@app.get("/api/v1/auth/export")
def auth_export(user: CurrentUser):
    return user_export(repo(), user)


@app.post("/api/v1/auth/delete")
def auth_delete(req: DeleteRequest, user: CurrentUser, response: Response):
    if req.confirm_email.strip().lower() != user.email:
        raise HTTPException(422, "γράψε το email του λογαριασμού για επιβεβαίωση")
    _auth_call(auth().delete_account, user, req.code)
    response.delete_cookie(SESSION_COOKIE, path="/")
    return {"deleted": True}
