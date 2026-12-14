import pytest

from app.ask import AnswerDraft, AskError, Claim, answer_question, ground, search

from .conftest import NOW, FakeEmbedder, MemRepo, make_article
from .test_pipeline import WIRE


class FakeLLM:
    model = "fake"

    def __init__(self, out):
        self.out = out
        self.calls = []

    def generate_json(self, system, user, schema, name):
        self.calls.append(user)
        return self.out(user) if callable(self.out) else self.out


@pytest.fixture
def qcfg(cfg):
    return cfg.model_copy(update={"search_min_score": 0.2, "ask_top_k": 5})


@pytest.fixture
def repo():
    return MemRepo([
        make_article(1, "in", "NAVTEX στο Αιγαίο", WIRE, minutes=30),
        make_article(2, "protothema", "NAVTEX στο Αιγαίο", WIRE + " .", minutes=20),
        make_article(3, "ertnews", "Διάβημα για τη NAVTEX", "Η Αθήνα απάντησε με διάβημα στη NAVTEX της Άγκυρας για το Αιγαίο", minutes=10),
        make_article(4, "naftemporiki", "Πληθωρισμός", "Ο πληθωρισμός στην ευρωζώνη υποχώρησε τον Νοέμβριο", minutes=5),
        make_article(5, "in", "Παλιά NAVTEX", WIRE, minutes=60 * 24 * 10),
    ])


def test_search_ranks_relevant_and_respects_period(repo, qcfg):
    hits = search(repo, FakeEmbedder(), "NAVTEX Αιγαίο", hours=168, now=NOW, cfg=qcfg)
    ids = [h.article.id for h in hits]
    assert "id4" not in ids and "id5" not in ids  # unrelated / outside period
    assert set(ids) == {"id1", "id2", "id3"}
    g = {h.article.id: h.group for h in hits}
    assert g["id1"] == g["id2"] != g["id3"]  # wire copies share an origin


def test_search_filters_sources_and_empty_query(repo, qcfg):
    hits = search(repo, FakeEmbedder(), "NAVTEX", source_ids=["ertnews"], now=NOW, cfg=qcfg)
    assert [h.article.id for h in hits] == ["id3"]
    assert search(repo, FakeEmbedder(), "   ", now=NOW, cfg=qcfg) == []


def test_ground_numbers_citations_and_drops_invented_ids(repo, qcfg):
    hits = search(repo, FakeEmbedder(), "NAVTEX Αιγαίο", now=NOW, cfg=qcfg)
    draft = AnswerDraft(answerable=True, claims=[
        Claim(text="x", kind="fact", article_ids=["a2", "a9", "a2"]),
        Claim(text="invented", kind="fact", article_ids=["a7"]),
        Claim(text="y", kind="estimate", article_ids=["a1", "a2"]),
    ])
    claims, cites, used = ground(draft, hits)
    assert [c.text for c in claims] == ["x", "y"]
    assert claims[0].citations == [1] and claims[1].citations == [2, 1]
    assert [c.n for c in cites] == [1, 2]
    assert cites[0].article_id == hits[1].article.id
    assert cites[0].url == hits[1].article.url  # link from DB, not from LLM


def test_answer_question_end_to_end(repo, qcfg):
    def out(user):
        assert "<question>" in user and "https://" not in user
        return {
            "answerable": True,
            "claims": [
                {"text": "Η Άγκυρα εξέδωσε NAVTEX.", "kind": "fact", "article_ids": ["a1", "a2"]},
                {"text": "Ανακοίνωση με link", "kind": "fact", "article_ids": ["a99"]},
            ],
            "gaps": "",
        }

    llm = FakeLLM(out)
    ans = answer_question(repo, llm, FakeEmbedder(), "Τι έγινε με τη NAVTEX στο Αιγαίο;", now=NOW, cfg=qcfg)
    assert ans.answerable and len(ans.claims) == 1
    assert {c.n for c in ans.citations} == {1, 2}
    assert all(c.url.startswith("https://") for c in ans.citations)
    assert ans.retrieved == 3


def test_answer_independent_sources_count_reposts_once(repo, qcfg):
    llm = FakeLLM(lambda u: {"answerable": True, "claims": [{"text": "t", "kind": "fact", "article_ids": ["a1", "a2", "a3"]}]})
    ans = answer_question(repo, llm, FakeEmbedder(), "NAVTEX Αιγαίο", now=NOW, cfg=qcfg)
    assert len(ans.citations) == 3 and ans.independent_sources == 2


def test_answer_without_hits_skips_llm(repo, qcfg):
    llm = FakeLLM({})
    ans = answer_question(repo, llm, FakeEmbedder(), "κβαντικοί υπολογιστές", now=NOW, cfg=qcfg.model_copy(update={"search_min_score": 0.9}))
    assert not ans.answerable and ans.citations == [] and llm.calls == []


def test_answer_retries_then_fails(repo, qcfg):
    llm = FakeLLM({"claims": "bad"})
    with pytest.raises(AskError):
        answer_question(repo, llm, FakeEmbedder(), "NAVTEX", now=NOW, cfg=qcfg)
    assert len(llm.calls) == 2


def test_unanswerable_when_all_claims_ungrounded(repo, qcfg):
    llm = FakeLLM({"answerable": True, "claims": [{"text": "t", "kind": "fact", "article_ids": ["zz"]}]})
    ans = answer_question(repo, llm, FakeEmbedder(), "NAVTEX", now=NOW, cfg=qcfg)
    assert not ans.answerable and ans.claims == [] and ans.citations == []


def test_api_ask_and_search(repo, qcfg, monkeypatch):
    from fastapi.testclient import TestClient

    import app.api as api
    import app.ask as ask

    llm = FakeLLM({"answerable": True, "claims": [{"text": "t", "kind": "estimate", "article_ids": ["a1"]}]})
    monkeypatch.setattr(api, "repo", lambda: repo)
    monkeypatch.setattr(api, "embedder", FakeEmbedder)
    monkeypatch.setattr(api, "llm", lambda: llm)
    monkeypatch.setattr(ask, "settings", qcfg)
    monkeypatch.setattr(ask.search, "__kwdefaults__", {**ask.search.__kwdefaults__, "cfg": qcfg, "now": NOW})
    monkeypatch.setattr(ask.answer_question, "__kwdefaults__", {**ask.answer_question.__kwdefaults__, "cfg": qcfg, "now": NOW})
    c = TestClient(api.app)

    r = c.get("/api/v1/search", params={"q": "NAVTEX Αιγαίο"})
    assert r.status_code == 200 and {h["article_id"] for h in r.json()} == {"id1", "id2", "id3"}

    r = c.post("/api/v1/ask", json={"question": "Τι έγινε με τη NAVTEX;"})
    body = r.json()
    assert r.status_code == 200 and body["claims"][0]["citations"] == [1]
    assert body["citations"][0]["url"].startswith("https://")

    assert c.post("/api/v1/ask", json={"question": "x"}).status_code == 422
