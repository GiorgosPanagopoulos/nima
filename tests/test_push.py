import json
from datetime import timedelta

from app import api
from app.digest import run_digest
from app.follow import check_follows, follow_event, push_follows
from app.models import Preferences, PushSubscription
from app.push import broadcast, generate_vapid_keys, payload

from .conftest import NOW, FakeEmbedder, make_article
from .test_features import TOPICS, _briefing, client  # noqa: F401
from .test_pipeline import WIRE, FakeLLM, _repo


def _sub(n):
    return PushSubscription.model_validate(
        {"endpoint": f"https://push.example/{n}", "keys": {"p256dh": "k", "auth": "a"}}
    )


def test_vapid_keys_are_base64url():
    pub, priv = generate_vapid_keys()
    assert len(pub) == 87 and "=" not in pub and "+" not in pub  # 65-byte uncompressed point
    assert priv and "=" not in priv


def test_broadcast_prunes_gone_subscriptions():
    repo = _repo()
    for n in (1, 2, 3):
        repo.save_push(_sub(n))
    codes = {"https://push.example/1": 201, "https://push.example/2": 410, "https://push.example/3": 500}
    got = []

    def send(sub, data):
        got.append(json.loads(data))
        return codes[sub.endpoint]

    r = broadcast(repo, send, payload("T", "B", "/x", tag="t"))
    assert r == {"sent": 1, "removed": 1}
    assert {s.endpoint for s in repo.list_push()} == {"https://push.example/1", "https://push.example/3"}
    assert got[0] == {"title": "T", "body": "B", "url": "/x", "tag": "t"}
    assert broadcast(repo, None, "{}") == {"sent": 0, "removed": 0}


def test_follow_updates_are_pushed(cfg):
    repo, emb = _repo(), FakeEmbedder()
    b = _briefing(cfg)
    f = follow_event(repo, emb, b, 0, 0, now=NOW)
    repo.upsert_articles([make_article(10, "kathimerini", "Νέα NAVTEX Άγκυρας", WIRE + " νέα δήλωση", minutes=-60)])
    found = check_follows(repo, emb, cfg, now=NOW + timedelta(hours=2))
    repo.save_push(_sub(1))
    sent = []
    assert push_follows(repo, found, lambda s, d: sent.append(json.loads(d)) or 201)["sent"] == 1
    assert sent[0]["title"].startswith("Νέα εξέλιξη") and sent[0]["url"] == "/following" and sent[0]["tag"] == f"follow-{f.id}"
    repo.save_preferences(Preferences.model_validate({"push": {"follow_alerts": False}}))
    assert push_follows(repo, found, lambda s, d: 201)["sent"] == 0


def test_digest_push_only_without_email(cfg):
    repo = _repo()
    repo.save_preferences(Preferences.model_validate({"topic_ids": ["greek-turkish"]}))  # no email recipients
    repo.save_push(_sub(1))
    pushed = []
    r = run_digest(repo, FakeLLM(), FakeEmbedder(), TOPICS, [], cfg, None, now=NOW, ingest=False,
                   fetch_image=lambda u: None, push=lambda s, d: pushed.append(json.loads(d)) or 201)
    assert r["sent"] is True and r["recipients"] == 0 and r["push"]["sent"] == 1
    assert pushed[0]["url"] == f"/briefings/{r['briefing_id']}" and "γεγονότα" in pushed[0]["body"]


def test_api_push_subscribe_and_key(client, cfg, monkeypatch):  # noqa: F811
    assert client.get("/api/v1/push/key").status_code == 409
    cfg.vapid_public_key, cfg.vapid_private_key = generate_vapid_keys()
    assert client.get("/api/v1/push/key").json()["public_key"] == cfg.vapid_public_key
    body = {"endpoint": "https://push.example/9", "keys": {"p256dh": "k", "auth": "a"}, "expirationTime": None}
    assert client.post("/api/v1/push/subscribe", json=body).status_code == 201
    assert client.post("/api/v1/push/subscribe", json={**body, "endpoint": "http://insecure"}).status_code == 422
    sent = []
    monkeypatch.setattr(api, "maybe_sender", lambda _cfg: lambda s, d: sent.append(d) or 201)
    assert client.post("/api/v1/push/test").json() == {"sent": 1, "removed": 0}
    assert client.post("/api/v1/push/unsubscribe", json={"endpoint": body["endpoint"]}).json() == {"removed": True}
    assert client.get("/api/v1/config").json()["push_configured"] is True
