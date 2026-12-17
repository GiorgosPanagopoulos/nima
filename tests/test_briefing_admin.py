import json

from fastapi.testclient import TestClient

from app import api

from .conftest import MemRepo
from .test_auth import _api_login, acfg, client  # noqa: F401 (fixtures)
from .test_features import _briefing


def _owned(cfg, uid):
    b = _briefing(cfg)
    b.user_id = uid
    return b


def _uid(c, email):
    return next(u.id for u in c.repo.users.values() if u.email == email)


def test_briefings_are_per_user_when_accounts_on(client, cfg):
    _api_login(client, "alice@x.gr")
    client.cookies.clear()
    _api_login(client, "bob@x.gr")
    alice, bob = _uid(client, "alice@x.gr"), _uid(client, "bob@x.gr")
    a1, a2, b1 = _owned(cfg, alice), _owned(cfg, alice), _owned(cfg, bob)
    for b in (a1, a2, b1):
        client.repo.save_briefing(b)

    # logged in as bob
    assert [x["id"] for x in client.get("/api/v1/briefings").json()] == [b1.id]
    assert client.get(f"/api/v1/briefings/{a1.id}").status_code == 404
    assert client.get(f"/api/v1/briefings/{a1.id}/export?format=json").status_code == 404
    assert client.delete(f"/api/v1/briefings/{a1.id}").status_code == 404
    r = client.post("/api/v1/briefings/delete", json={"ids": [a1.id, a2.id, b1.id]})
    assert r.json() == {"deleted": 1}
    assert set(client.repo.briefings) == {a1.id, a2.id}
    assert "user_id" not in client.get("/api/v1/briefings").text


def test_delete_and_export_with_accounts_off(cfg, monkeypatch):
    repo = MemRepo()
    monkeypatch.setattr(api, "repo", lambda: repo)
    monkeypatch.setattr(api, "settings", cfg)
    c = TestClient(api.app)
    old = _briefing(cfg)  # written before ownership: user_id None
    repo.save_briefing(old)
    b = _owned(cfg, "default")
    repo.save_briefing(b)
    assert {x["id"] for x in c.get("/api/v1/briefings").json()} == {old.id, b.id}

    md = c.get(f"/api/v1/briefings/{b.id}/export?format=md")
    assert md.status_code == 200 and md.headers["content-type"].startswith("text/markdown")
    assert md.headers["content-disposition"].startswith('attachment; filename="nima-')
    ev = b.sections[0].events[0]
    assert f"# {b.title}" in md.text and ev.synthesis.title in md.text
    for r in ev.sources:  # links come from the stored sources
        assert f"(<{r.url}>)" in md.text
    assert "Περιεχόμενο τεχνητής νοημοσύνης" in md.text

    js = c.get(f"/api/v1/briefings/{b.id}/export?format=json")
    data = json.loads(js.text)
    assert data["id"] == b.id and "user_id" not in data and data["sections"][0]["events"][0]["sources"]
    assert c.get(f"/api/v1/briefings/{b.id}/export?format=pdf").status_code == 422

    assert "setTimeout(print" in c.get(f"/api/v1/briefings/{b.id}/html?print=1").text
    assert "setTimeout(print" not in c.get(f"/api/v1/briefings/{b.id}/html").text

    assert c.delete(f"/api/v1/briefings/{old.id}").status_code == 204
    assert c.delete(f"/api/v1/briefings/{old.id}").status_code == 404
    assert c.post("/api/v1/briefings/delete", json={"ids": []}).status_code == 422
    assert list(repo.briefings) == [b.id]


def test_generated_briefing_records_owner(cfg):
    from app.briefing import generate_briefing

    from .conftest import NOW, FakeEmbedder
    from .test_features import TOPICS
    from .test_pipeline import FakeLLM, _repo

    repo = _repo()
    b = generate_briefing(repo, FakeLLM(), FakeEmbedder(), TOPICS, now=NOW, cfg=cfg, topic_ids=["greek-turkish"],
                          fetch_image=lambda u: None, user_id="u1")
    assert repo.get_briefing(b.id, "u1") and repo.get_briefing(b.id, "u2") is None
    assert "user_id" not in b.model_dump()
