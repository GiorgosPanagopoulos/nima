from datetime import datetime, timezone

import pytest
from fastapi.testclient import TestClient

from app import api
from app.briefing import generate_briefing
from app.config import load_topics
from app.digest import Scheduler, due_slot, run_digest
from app.images import extract_og_image
from app.mailer import build_message
from app.models import Preferences, Topic

from .conftest import NOW, FakeEmbedder, MemRepo, make_article
from .test_pipeline import WIRE, FakeLLM, _repo

TOPICS = [
    Topic(id="general", name="Γενικά", description="Όλα", match_all=True),
    Topic(id="greek-turkish", name="Ελληνοτουρκικά", description="Αιγαίο", keywords=["NAVTEX", "Τουρκ"]),
    Topic(id="sports", name="Αθλητικά", description="Αθλητισμός", keywords=["ποδόσφαιρ"]),
]


# ---- images ----

def test_extract_og_image_prefers_og_and_resolves_relative():
    html = """<head><meta name="twitter:image" content="https://x.gr/tw.jpg">
    <meta content='/img/og.jpg?a=1&amp;b=2' property='og:image'></head>"""
    assert extract_og_image(html, "https://x.gr/a/1") == "https://x.gr/img/og.jpg?a=1&b=2"
    assert extract_og_image('<meta property="og:image" content="http://x.gr/p.jpg">', "https://x.gr") is None
    assert extract_og_image("<p>nothing</p>", "https://x.gr") is None


def test_event_without_feed_image_uses_og_fallback(cfg):
    repo = MemRepo([
        make_article(1, "in", "Τουρκική NAVTEX", WIRE, minutes=30),
        make_article(2, "ertnews", "NAVTEX Άγκυρας", WIRE + " νέα", minutes=10),
    ])
    asked = []

    def fetch(url):
        asked.append(url)
        return "https://in.gr/og.jpg"

    b = generate_briefing(repo, FakeLLM(), FakeEmbedder(), TOPICS, now=NOW, cfg=cfg,
                          topic_ids=["greek-turkish"], fetch_image=fetch)
    ev = b.sections[0].events[0]
    assert asked == ["https://in.gr/a/1"]  # earliest source first
    assert ev.image and ev.image.image_url == "https://in.gr/og.jpg" and ev.image.source_name == "IN"


# ---- topics ----

def test_general_topic_includes_every_event(cfg):
    repo = _repo()
    b = generate_briefing(repo, FakeLLM(), FakeEmbedder(), TOPICS, now=NOW, cfg=cfg,
                          topic_ids=["general", "sports"], fetch_image=lambda u: None)
    assert [s.topic_id for s in b.sections] == ["general"]  # no sports articles -> no empty section
    assert len(b.sections[0].events) == 2  # NAVTEX + inflation, regardless of keywords


def test_topics_yaml_has_core_choices():
    ids = {t.id for t in load_topics()}
    assert {"general", "greece", "international", "greek-politics", "economy", "defence", "sports"} <= ids
    assert Preferences().topic_ids and set(Preferences().topic_ids) <= ids


def test_preferences_validate_emails_and_times():
    p = Preferences.model_validate({"email": {"recipients": [" a@b.gr", "A@b.gr"], "times": ["07:30", "18:00"]}})
    assert p.email.recipients == ["a@b.gr"]
    with pytest.raises(ValueError):
        Preferences.model_validate({"email": {"recipients": ["not-an-email"]}})
    with pytest.raises(ValueError):
        Preferences.model_validate({"email": {"times": ["25:00"]}})


# ---- email ----

def _briefing(cfg):
    return generate_briefing(_repo(), FakeLLM(), FakeEmbedder(), TOPICS, now=NOW, cfg=cfg,
                             topic_ids=["greek-turkish"], fetch_image=lambda u: None)


def test_email_message_has_text_and_html_without_script(cfg):
    b = _briefing(cfg)
    msg = build_message(b, ["a@b.gr"], cfg)
    assert msg["To"] == "a@b.gr" and b.title in msg["Subject"] and msg["From"] == "nima@test.gr"
    text = msg.get_body(("plain",)).get_content()
    html = msg.get_body(("html",)).get_content()
    assert "Γεγονός: Εκδόθηκε NAVTEX [1][2]" in text and "https://in.gr/a/1" in text
    assert "<script" not in html and "Κοινοποίηση" not in html
    assert f"https://nima.test/briefings/{b.id}" in html and "https://ertnews.gr/a/2" in html


def test_digest_sends_once_per_slot(cfg):
    repo = _repo()
    repo.save_preferences(Preferences.model_validate(
        {"topic_ids": ["greek-turkish"], "email": {"enabled": True, "recipients": ["a@b.gr"], "times": ["08:00"]}}
    ))
    sent = []
    job = lambda uid: run_digest(repo, FakeLLM(), FakeEmbedder(), TOPICS, [], cfg, sent.append,  # noqa: E731
                                 now=NOW, ingest=False, fetch_image=lambda u: None, user_id=uid)
    s = Scheduler(lambda: job, repo, cfg)
    at_8 = datetime(2026, 12, 10, 6, 0, 30, tzinfo=timezone.utc)  # 08:00 Athens
    assert s.tick(datetime(2026, 12, 10, 6, 5, tzinfo=timezone.utc)) is None
    assert s.tick(at_8)["sent"] is True
    assert s.tick(at_8) is None  # same slot, no double send
    assert len(sent) == 1 and sent[0]["To"] == "a@b.gr"
    assert next(iter(repo.briefings.values())).type == "scheduled"


def test_digest_only_if_high_skips_quiet_days(cfg):
    repo = _repo()
    repo.save_preferences(Preferences.model_validate(
        {"topic_ids": ["sports"], "email": {"recipients": ["a@b.gr"], "only_if_high": True}}
    ))
    sent = []
    r = run_digest(repo, FakeLLM(), FakeEmbedder(), TOPICS, [], cfg, sent.append, now=NOW, ingest=False)
    assert r == {"sent": False, "reason": "nothing to report", "briefing_id": r["briefing_id"]} and not sent


def test_due_slot_uses_local_time():
    assert due_slot(datetime(2026, 7, 1, 5, 0, tzinfo=timezone.utc), ["08:00"], "Europe/Athens") == "2026-07-01 08:00"
    assert due_slot(datetime(2026, 7, 1, 5, 1, tzinfo=timezone.utc), ["08:00"], "Europe/Athens") is None


# ---- API ----

@pytest.fixture
def client(cfg, monkeypatch):
    repo = _repo()
    monkeypatch.setattr(api, "repo", lambda: repo)
    monkeypatch.setattr(api, "settings", cfg)
    with TestClient(api.app) as c:
        c.repo = repo
        yield c


def test_api_preferences_roundtrip_and_unknown_topic(client):
    assert client.get("/api/v1/preferences").json()["topic_ids"] == Preferences().topic_ids
    body = {"topic_ids": ["sports", "general"], "email": {"enabled": True, "recipients": ["a@b.gr"], "times": ["07:00"]}}
    assert client.put("/api/v1/preferences", json=body).status_code == 200
    assert client.get("/api/v1/preferences").json()["email"]["times"] == ["07:00"]
    assert client.put("/api/v1/preferences", json={"topic_ids": ["nope"]}).status_code == 422
    assert client.get("/api/v1/config").json()["email_configured"] is True


def test_api_email_briefing(client, cfg, monkeypatch):
    b = _briefing(cfg)
    client.repo.save_briefing(b)
    sent = []
    monkeypatch.setattr(api, "smtp_sender", lambda _cfg: sent.append)
    r = client.post(f"/api/v1/briefings/{b.id}/email", json={"to": ["x@y.gr"]})
    assert r.status_code == 200 and sent[0]["To"] == "x@y.gr"
    assert client.post(f"/api/v1/briefings/{b.id}/email", json={}).status_code == 422  # no saved recipients
    assert client.post(f"/api/v1/briefings/{b.id}/email", json={"to": ["bad"]}).status_code == 422


# ---- followed stories ----

def test_follow_story_finds_new_developments_and_emails_once(cfg):
    from datetime import timedelta

    from app.follow import check_follows, follow_event, notify_follows

    repo = _repo()
    emb = FakeEmbedder()
    b = _briefing(cfg)
    repo.briefings[b.id] = b
    f = follow_event(repo, emb, b, 0, 0, now=NOW)
    assert follow_event(repo, emb, b, 0, 0, now=NOW).id == f.id  # idempotent
    later = NOW + timedelta(hours=2)
    repo.upsert_articles([
        make_article(10, "kathimerini", "Νέα NAVTEX Άγκυρας στο Αιγαίο", WIRE + " νέα δήλωση", minutes=-60),
        make_article(11, "in", "Ποδόσφαιρο: νίκη της ομάδας", "Αγώνας ποδοσφαίρου χθες βράδυ με γκολ", minutes=-60),
    ])
    found = check_follows(repo, emb, cfg, now=later)
    assert [u.article_id for u in found[f.id]] == ["id10"]
    assert check_follows(repo, emb, cfg, now=later) == {}  # nothing new the second time

    repo.save_preferences(Preferences.model_validate({"email": {"recipients": ["a@b.gr"]}}))
    sent = []
    assert notify_follows(repo, found, cfg, sent.append) is True
    body = sent[0].get_body(("plain",)).get_content()
    assert "https://kathimerini.gr/a/10" in body and "https://nima.test/following" in body
    assert repo.get_follow(f.id).updates[0].notified is True
    assert notify_follows(repo, found, cfg, None) is False  # SMTP not configured -> in-app only


def test_api_follow_unfollow(client, cfg, monkeypatch):
    b = _briefing(cfg)
    client.repo.save_briefing(b)
    monkeypatch.setattr(api, "embedder", lambda: FakeEmbedder())
    r = client.post("/api/v1/follows", json={"briefing_id": b.id, "section": 0, "event": 0})
    assert r.status_code == 201 and "centroid" not in r.json() and r.json()["unseen"] == 0
    assert [x["id"] for x in client.get("/api/v1/follows").json()] == [r.json()["id"]]
    assert client.post("/api/v1/follows", json={"briefing_id": b.id, "section": 5, "event": 0}).status_code == 404
    assert client.delete(f"/api/v1/follows/{r.json()['id']}").status_code == 204
    assert client.get("/api/v1/follows").json() == []


# ---- briefings list cover ----

def _ev(title, importance, n, img=None, src_imgs=()):
    return {"synthesis": {"title": title, "importance": importance}, "independent_sources": n,
            "image": {"image_url": img} if img else None, "sources": [{"image_url": u} for u in src_imgs]}


def test_briefing_cover_picks_top_event_and_first_photo():
    from app.models import briefing_cover
    secs = [
        {"topic_name": "Γενικά", "events": [_ev("Α", "medium", 5, "https://x/a.jpg")]},
        {"topic_name": "Άμυνα", "events": [_ev("Β", "high", 2, None, [None, "https://x/b2.jpg"]), _ev("Γ", "high", 1)]},
    ]
    assert briefing_cover(secs) == {"title": "Β", "topic_name": "Άμυνα", "importance": "high", "image_url": "https://x/b2.jpg"}
    # no photo on the top event: falls back to another event's photo
    secs[1]["events"][0]["sources"] = []
    assert briefing_cover(secs)["image_url"] == "https://x/a.jpg"
    assert briefing_cover([]) is None

