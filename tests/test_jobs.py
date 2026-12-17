import json
from concurrent.futures import Future

import pytest
from fastapi.testclient import TestClient

from app import api
from app.briefing import generate_briefing
from app.jobs import JobRunner, percent

from .conftest import NOW, FakeEmbedder
from .test_features import TOPICS
from .test_pipeline import FakeLLM, _repo
from .test_push import _sub


class Inline:
    """Executor that runs the job immediately, so tests see the final state."""

    def submit(self, fn, *a):
        f = Future()
        f.set_result(fn(*a))
        return f


def test_percent_moves_forward_through_stages():
    seq = [percent("queued"), percent("collect"), percent("embed"), percent("group"),
           percent("write", 0, 4), percent("write", 2, 4), percent("write", 4, 4), percent("save"), percent("done")]
    assert seq == sorted(seq) and seq[0] == 0 and seq[-1] == 100
    assert percent("write", 0, 0) == percent("write")  # nothing to write: no division by zero


def test_generate_briefing_reports_progress(cfg):
    seen = []
    generate_briefing(_repo(), FakeLLM(), FakeEmbedder(), TOPICS, now=NOW, cfg=cfg, topic_ids=["general", "greek-turkish"],
                      fetch_image=lambda u: None, progress=lambda s, i: seen.append((s, dict(i))))
    stages = [s for s, _ in seen]
    assert stages[:3] == ["collect", "embed", "group"] and stages[-1] == "save"
    writes = [i for s, i in seen if s == "write"]
    total = writes[0]["total"]
    # an event shared by two topics is written once
    assert total == 2 and [w["done"] for w in writes] == [0, 1, 2]
    assert all(i.get("articles") == 3 for s, i in seen if s != "collect")


def test_job_runner_success_and_notification():
    runner, notified = JobRunner(Inline()), []

    class B:
        id = "b1"

    ids = []

    def tracked(progress):
        ids.append(next(iter(runner._jobs)))  # submit runs inline: the job is already registered
        progress("write", {"articles": 10, "done": 1, "total": 2})
        assert runner.get(ids[0]).status == "running" and runner.get(ids[0]).events_total == 2
        return B()

    j = runner.submit(tracked, on_done=lambda b: notified.append(b.id))
    got = runner.get(j.id)
    assert got.status == "done" and got.percent == 100 and got.briefing_id == "b1" and got.articles == 10
    assert notified == ["b1"] and got.finished_at >= got.started_at


def test_job_runner_error_and_failing_notification():
    runner = JobRunner(Inline())

    def boom(_):
        raise ValueError("no articles in the period, run ingest first")

    j = runner.get(runner.submit(boom).id)
    assert j.status == "error" and "no articles" in j.error and j.briefing_id is None

    class B:
        id = "b2"

    def bad_notify(_):
        raise RuntimeError("push down")

    assert runner.get(runner.submit(lambda p: B(), on_done=bad_notify).id).status == "done"


def test_job_runner_keeps_recent_jobs_only():
    runner = JobRunner(Inline(), keep=2)

    class B:
        id = "b"

    ids = [runner.submit(lambda p: B()).id for _ in range(3)]
    assert runner.get(ids[0]) is None and runner.get(ids[2]) is not None


@pytest.fixture
def client(cfg, monkeypatch):
    repo = _repo()
    runner = JobRunner(Inline())
    monkeypatch.setattr(api, "repo", lambda: repo)
    monkeypatch.setattr(api, "settings", cfg)
    monkeypatch.setattr(api, "jobs", lambda: runner)
    monkeypatch.setattr(api, "llm", FakeLLM)
    monkeypatch.setattr(api, "embedder", FakeEmbedder)
    monkeypatch.setattr(api, "load_topics", lambda: TOPICS)
    monkeypatch.setattr(api, "generate_briefing", lambda *a, **kw: generate_briefing(*a, **kw, now=NOW))
    with TestClient(api.app) as c:
        c.repo = repo
        yield c


def test_api_generate_runs_in_background_and_pushes(client, monkeypatch):
    sent = []
    monkeypatch.setattr(api, "maybe_sender", lambda _cfg: lambda s, d: sent.append(json.loads(d)) or 201)
    client.repo.save_push(_sub(1))
    r = client.post("/api/v1/briefings/generate", json={"hours": 24, "topic_ids": ["greek-turkish"]})
    assert r.status_code == 202 and r.json()["id"]
    job = client.get(f"/api/v1/jobs/{r.json()['id']}").json()
    assert job["status"] == "done" and job["stage"] == "done" and job["percent"] == 100
    assert job["briefing_id"] in client.repo.briefings and job["articles"] == 3 and job["events_total"] == 1
    assert sent and sent[0]["url"] == f"/briefings/{job['briefing_id']}" and sent[0]["tag"] == "briefing-ready"


def test_api_generate_errors(client):
    assert client.post("/api/v1/briefings/generate", json={"topic_ids": ["nope"]}).status_code == 422
    assert client.get("/api/v1/jobs/missing").status_code == 404
    client.repo.arts.clear()
    job_id = client.post("/api/v1/briefings/generate", json={"topic_ids": ["general"]}).json()["id"]
    job = client.get(f"/api/v1/jobs/{job_id}").json()
    assert job["status"] == "error" and "no articles" in job["error"]
