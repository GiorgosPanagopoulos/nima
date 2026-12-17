import re
from datetime import timedelta

import pyotp
import pytest
from fastapi.testclient import TestClient

from app import api
from app.auth import LINK_TTL, MFA_MAX_ATTEMPTS, Auth, AuthError, email_allowed
from app.config import Settings
from app.digest import Scheduler
from app.follow import check_follows, follow_event, notify_follows
from app.models import Preferences

from .conftest import NOW, FakeEmbedder, MemRepo, make_article
from .test_pipeline import WIRE, _repo


class Clock:
    def __init__(self, t=NOW):
        self.t = t

    def __call__(self):
        return self.t


def _token(msg) -> str:
    body = msg.get_body(("plain",)).get_content()
    return re.search(r"#token=([\w-]+)", body).group(1)


@pytest.fixture
def acfg(cfg):
    return cfg.model_copy(update={"auth_enabled": True, "auth_secret": "s3cret"})


@pytest.fixture
def setup(acfg):
    repo, outbox, clock = MemRepo(), [], Clock()
    return Auth(repo, acfg, outbox.append, now=clock), repo, outbox, clock


def _login(a, outbox, email="george@example.gr"):
    a.request_link(email)
    return a.verify_link(_token(outbox[-1]))


# ---- settings ----

def test_auth_auto_only_off_localhost():
    assert Settings(public_url="https://nima.example.gr").auth_on
    assert not Settings(public_url="http://localhost:5173").auth_on
    assert not Settings(public_url="").auth_on
    assert not Settings(public_url="https://nima.example.gr", auth_enabled=False).auth_on
    assert Settings(public_url="http://localhost", auth_enabled=True).auth_on
    assert Settings(public_url="https://x.gr").auth_missing == ["SMTP_HOST/SMTP_FROM", "AUTH_SECRET"]


def test_email_allowlist():
    assert email_allowed("a@b.gr", [])
    assert email_allowed("A@Navy.mil.gr", ["@navy.mil.gr"])
    assert not email_allowed("a@evil.gr", ["@navy.mil.gr", "x@y.gr"])


# ---- magic link ----

def test_magic_link_is_single_use_and_expires(setup):
    a, repo, outbox, clock = setup
    a.request_link(" George@Example.gr ")
    msg = outbox[0]
    assert msg["To"] == "george@example.gr" and "X-Nima-Transactional" in msg
    tok = _token(msg)
    assert "https://nima.test/login/verify#token=" in msg.get_body(("plain",)).get_content()
    assert repo.users == {}  # no account before the address is verified
    session, mfa = a.verify_link(tok)
    assert not mfa and a.user_for_session(session).email == "george@example.gr"
    with pytest.raises(AuthError):
        a.verify_link(tok)

    clock.t += timedelta(minutes=2)
    a.request_link("george@example.gr")
    clock.t += LINK_TTL + timedelta(seconds=1)
    with pytest.raises(AuthError):
        a.verify_link(_token(outbox[-1]))
    assert len(repo.users) == 1  # same account on the next login


def test_magic_link_rate_limit_and_allowlist_are_silent(setup, acfg):
    a, _, outbox, clock = setup
    a.request_link("x@y.gr")
    a.request_link("x@y.gr")  # cooldown
    assert len(outbox) == 1
    for _ in range(10):
        clock.t += timedelta(minutes=2)
        a.request_link("x@y.gr")
    assert len(outbox) == 5  # per hour
    a.cfg = acfg.model_copy(update={"auth_allowed_emails": ["@navy.mil.gr"]})
    a.request_link("intruder@gmail.com")
    assert len(outbox) == 5


def test_tokens_are_stored_hashed(setup):
    a, repo, outbox, _ = setup
    session, _ = _login(a, outbox)
    assert _token(outbox[0]) not in repo.login_tokens and session not in repo.sessions


def test_logout_ends_session(setup):
    a, _, outbox, _ = setup
    session, _ = _login(a, outbox)
    a.logout(session)
    assert a.user_for_session(session) is None


# ---- TOTP 2FA ----

def _enable_2fa(a, repo, outbox, clock):
    session, _ = _login(a, outbox)
    user = a.user_for_session(session)
    setup = a.totp_setup(user)
    assert setup["otpauth_uri"].startswith("otpauth://totp/Nima:") and setup["qr_data_uri"].startswith("data:image/svg+xml")
    stored = repo.get_user(user.id)
    assert setup["secret"] not in stored.totp_pending  # encrypted at rest
    totp = pyotp.TOTP(setup["secret"])
    with pytest.raises(AuthError):
        a.totp_enable(repo.get_user(user.id), "000000")
    codes = a.totp_enable(repo.get_user(user.id), totp.at(clock.t))
    assert len(codes) == 10 and len(set(codes)) == 10
    clock.t += timedelta(seconds=60)
    return user.id, totp, codes


def test_totp_login_flow(setup):
    a, repo, outbox, clock = setup
    uid, totp, _ = _enable_2fa(a, repo, outbox, clock)
    pending, mfa = _login(a, outbox)
    assert mfa and a.user_for_session(pending) is None  # pending session grants nothing
    with pytest.raises(AuthError) as e:
        a.verify_mfa(pending, "123456")
    assert e.value.status == 400
    code = totp.at(clock.t)
    session = a.verify_mfa(pending, code)
    assert a.user_for_session(session).id == uid

    pending, _ = _login(a, outbox)
    with pytest.raises(AuthError):
        a.verify_mfa(pending, code)  # same code can't be replayed


def test_totp_pending_session_locks_after_attempts(setup):
    a, repo, outbox, clock = setup
    _, totp, _ = _enable_2fa(a, repo, outbox, clock)
    pending, _ = _login(a, outbox)
    for _ in range(MFA_MAX_ATTEMPTS - 1):
        with pytest.raises(AuthError):
            a.verify_mfa(pending, "000000")
    with pytest.raises(AuthError) as e:
        a.verify_mfa(pending, "000000")
    assert e.value.status == 401
    with pytest.raises(AuthError):
        a.verify_mfa(pending, totp.at(clock.t))  # gone even with the right code


def test_recovery_code_works_once_and_disable(setup):
    a, repo, outbox, clock = setup
    uid, totp, codes = _enable_2fa(a, repo, outbox, clock)
    pending, _ = _login(a, outbox)
    assert a.user_for_session(a.verify_mfa(pending, codes[0].upper())).id == uid
    assert len(repo.get_user(uid).recovery_codes) == 9
    pending, _ = _login(a, outbox)
    with pytest.raises(AuthError):
        a.verify_mfa(pending, codes[0])
    a.totp_disable(repo.get_user(uid), codes[1])
    assert not repo.get_user(uid).totp_enabled
    _, mfa = _login(a, outbox)
    assert not mfa


def test_2fa_needs_auth_secret(setup, acfg):
    a, repo, outbox, _ = setup
    session, _ = _login(a, outbox)
    a.cfg = acfg.model_copy(update={"auth_secret": ""})
    with pytest.raises(AuthError) as e:
        a.totp_setup(a.user_for_session(session))
    assert e.value.status == 503


# ---- per-user data ----

def test_follow_alerts_go_only_to_the_owner(cfg):
    from .test_features import _briefing

    repo, emb = _repo(), FakeEmbedder()
    b = _briefing(cfg)
    fa = follow_event(repo, emb, b, 0, 0, now=NOW, user_id="alice")
    follow_event(repo, emb, b, 0, 0, now=NOW, user_id="bob")
    assert len(repo.list_follows()) == 2 and [f.id for f in repo.list_follows("alice")] == [fa.id]
    repo.upsert_articles([make_article(10, "kathimerini", "Νέα NAVTEX Άγκυρας", WIRE + " νέα δήλωση", minutes=-60)])
    found = check_follows(repo, emb, cfg, now=NOW + timedelta(hours=2))
    assert len(found) == 2
    repo.save_preferences(Preferences.model_validate({"email": {"recipients": ["alice@x.gr"]}}), "alice")
    sent = []
    assert notify_follows(repo, found, cfg, sent.append) is True
    assert [m["To"] for m in sent] == ["alice@x.gr"]  # bob has no recipients


def test_scheduler_runs_each_users_slot(cfg):
    repo = MemRepo()
    repo.save_preferences(Preferences.model_validate({"email": {"enabled": True, "times": ["08:00"]}}), "a")
    repo.save_preferences(Preferences.model_validate({"email": {"enabled": True, "times": ["09:00"]}}), "b")
    repo.save_preferences(Preferences.model_validate({"email": {"enabled": False, "times": ["08:00"]}}), "c")
    ran = []
    s = Scheduler(lambda: lambda uid: ran.append(uid) or {"sent": True}, repo, cfg)
    from datetime import datetime, timezone

    at_8 = datetime(2026, 12, 10, 6, 0, 10, tzinfo=timezone.utc)
    s.tick(at_8)
    s.tick(at_8)
    assert ran == ["a"]


# ---- API ----

@pytest.fixture
def client(acfg, monkeypatch):
    repo, outbox = MemRepo(), []
    monkeypatch.setattr(api, "repo", lambda: repo)
    monkeypatch.setattr(api, "settings", acfg)
    monkeypatch.setattr(api, "_maybe_sender", lambda: outbox.append)
    monkeypatch.setattr(api, "smtp_sender", lambda _c: outbox.append)
    c = TestClient(api.app, base_url="https://nima.test")
    c.repo, c.outbox = repo, outbox
    return c


def _api_login(c, email="george@example.gr"):
    assert c.post("/api/v1/auth/login", json={"email": email}).status_code == 202
    r = c.post("/api/v1/auth/verify", json={"token": _token(c.outbox[-1])})
    assert r.status_code == 200
    return r.json()


def test_api_requires_login_when_on(client):
    assert client.get("/api/v1/preferences").status_code == 401
    assert client.get("/api/v1/briefings").status_code == 401
    assert client.get("/api/v1/config").json()["auth_enabled"] is True
    assert client.get("/api/v1/auth/me").json() == {"auth_enabled": True, "user": None}
    assert _api_login(client) == {"mfa_required": False}
    cookie = next(c for c in client.cookies.jar if c.name == "nima_session")
    assert cookie.secure and cookie.has_nonstandard_attr("HttpOnly")
    assert client.get("/api/v1/auth/me").json()["user"]["email"] == "george@example.gr"
    assert client.get("/api/v1/preferences").status_code == 200
    assert client.post("/api/v1/auth/logout").status_code == 200
    assert client.get("/api/v1/preferences").status_code == 401


def test_api_refuses_cross_origin_writes(client):
    _api_login(client)
    r = client.put("/api/v1/preferences", json={}, headers={"Origin": "https://evil.example"})
    assert r.status_code == 403
    assert client.put("/api/v1/preferences", json={}, headers={"Origin": "https://nima.test"}).status_code == 200


def test_api_not_configured_fails_closed(client, acfg, monkeypatch):
    monkeypatch.setattr(api, "settings", acfg.model_copy(update={"auth_secret": ""}))
    assert client.get("/api/v1/briefings").status_code == 503
    assert client.post("/api/v1/auth/login", json={"email": "a@b.gr"}).status_code == 503


def test_api_data_is_per_user_and_email_goes_to_own_address(client):
    _api_login(client, "alice@x.gr")
    body = {"topic_ids": ["sports"], "email": {"enabled": True, "recipients": ["victim@spam.gr", "b@c.gr"]}}
    r = client.put("/api/v1/preferences", json=body)
    assert r.json()["email"]["recipients"] == ["alice@x.gr"]
    client.post("/api/v1/push/subscribe", json={"endpoint": "https://push.example/a", "keys": {"p256dh": "k", "auth": "a"}})
    client.post("/api/v1/auth/logout")

    _api_login(client, "bob@x.gr")
    assert client.get("/api/v1/preferences").json()["topic_ids"] == Preferences().topic_ids
    r = client.post("/api/v1/push/unsubscribe", json={"endpoint": "https://push.example/a"})
    assert r.json() == {"removed": False}  # not bob's device
    assert len(client.repo.prefs) == 1


def test_api_2fa_enrolment_login_export_and_delete(client):
    _api_login(client)
    setup = client.post("/api/v1/auth/totp/setup").json()
    totp = pyotp.TOTP(setup["secret"])
    codes = client.post("/api/v1/auth/totp/enable", json={"code": totp.now()}).json()["recovery_codes"]
    assert len(codes) == 10
    assert client.get("/api/v1/auth/me").json()["user"]["totp_enabled"] is True
    client.post("/api/v1/auth/logout")

    assert _api_login(client) == {"mfa_required": True}
    assert client.get("/api/v1/preferences").status_code == 401
    assert client.post("/api/v1/auth/mfa", json={"code": codes[0]}).status_code == 200
    assert client.get("/api/v1/preferences").status_code == 200

    client.put("/api/v1/preferences", json={"topic_ids": ["sports"]})
    export = client.get("/api/v1/auth/export").json()
    assert export["account"]["email"] == "george@example.gr" and export["preferences"]["topic_ids"] == ["sports"]
    assert "totp_secret" not in str(export) and "recovery_codes\"" not in str(export)

    r = client.post("/api/v1/auth/delete", json={"confirm_email": "george@example.gr", "code": "bad"})
    assert r.status_code == 400
    r = client.post("/api/v1/auth/delete", json={"confirm_email": "george@example.gr", "code": codes[1]})
    assert r.status_code == 200
    assert client.repo.users == {} and client.repo.prefs == {} and client.repo.sessions == {}
    assert client.get("/api/v1/preferences").status_code == 401


def test_api_auth_off_keeps_local_profile(cfg, monkeypatch):
    repo = MemRepo()
    monkeypatch.setattr(api, "repo", lambda: repo)
    monkeypatch.setattr(api, "settings", cfg)
    c = TestClient(api.app)
    assert c.get("/api/v1/auth/me").json() == {"auth_enabled": False, "user": None}
    assert c.put("/api/v1/preferences", json={"email": {"recipients": ["a@b.gr", "c@d.gr"]}}).status_code == 200
    assert repo.get_preferences("default").email.recipients == ["a@b.gr", "c@d.gr"]
    assert c.post("/api/v1/auth/login", json={"email": "a@b.gr"}).status_code == 409
    assert c.post("/api/v1/auth/totp/setup").status_code == 409
