"""Raw article ids never reach the reader, and counts come from the DB, not from the model."""
import numpy as np

from app.ask import AnswerDraft, Claim, _query_terms, ground, search
from app.briefing import _build_event, _meta
from app.cite import renumber

from .conftest import NOW, MemRepo, make_article
from .test_clustering_e5 import E5Like
from .test_pipeline import WIRE


def test_renumber_maps_ids_and_drops_unmappable_sentences():
    n = {1: 1, 2: 3}.get
    assert renumber("NAVTEX (a1, a2). Αντίδραση [a9]. Δήλωση a2.", n) == "NAVTEX [1][3]. Δήλωση [3]."
    assert renumber("Χωρίς αναφορές, A1 και F-35.", n) == "Χωρίς αναφορές, A1 και F-35."
    assert renumber("μόνο a7.", n) == ""


class ProseLLM:
    """Writes ids and a count into the prose, as the real model did."""

    model = "fake"

    def generate_json(self, system, user, schema, name):
        return {
            "single_event": True, "unrelated_article_ids": [],
            "title": "NAVTEX στο Αιγαίο", "summary": "Τέσσερα προέρχονται από την ΕΡΤ (a1, a3). Η Αθήνα αντέδρασε a8.",
            "analysis": "Βλ. a3.", "assessment": "Εκτίμηση", "importance": "high",
            "common_points": ["κοινό a1"], "differences_between_sources": [],
            "key_developments": [{"text": "Εκδόθηκε NAVTEX (a1)", "kind": "fact", "article_ids": ["a1"]}],
            "source_article_ids": ["a1"],
        }


def test_briefing_text_uses_source_numbers_and_db_counts(cfg):
    arts = [
        make_article(1, "in", "NAVTEX", WIRE, minutes=30),
        make_article(2, "kathimerini", "NAVTEX", WIRE + " .", minutes=25),  # wire copy, not cited
        make_article(3, "ertnews", "Αντίδραση", "Διάβημα του ΥΠΕΞ για τη NAVTEX στο Αιγαίο", minutes=20),
    ]
    ev, _ = _build_event(ProseLLM(), _meta([0, 1, 2], arts, cfg), cfg, share=False)
    s = ev.synthesis
    assert [r.article_id for r in ev.sources] == ["id1", "id3"]  # a3 mentioned in prose -> listed and numbered
    assert s.summary == "Τέσσερα προέρχονται από την ΕΡΤ [1][2]."  # sentence with invented a8 dropped
    assert s.analysis == "Βλ. [2]." and s.common_points == ["κοινό [1]"]
    assert s.key_developments[0].text == "Εκδόθηκε NAVTEX [1]"
    assert ev.independent_sources == 2  # from the sources shown, not the whole cluster
    assert "Do not count articles" in __import__("app.synthesize", fromlist=["SYSTEM"]).SYSTEM


def test_ask_prose_ids_become_citations():
    arts = [make_article(i, "s", f"t{i}", "b") for i in (1, 2)]
    from app.ask import Hit

    hits = [Hit(a, 0.9) for a in arts]
    draft = AnswerDraft(answerable=False, claims=[Claim(text="Βλ. a2.", kind="fact", article_ids=["a1"])],
                        gaps="Μόνο το a2 αφορά την Τουρκία. Το a8 όχι.")
    claims, cites, _ = ground(draft, hits)
    assert claims[0].text == "Βλ. [2]." and claims[0].citations == [1]
    assert draft.gaps == "Μόνο το [2] αφορά την Τουρκία."
    assert [c.article_id for c in cites] == ["id1", "id2"]


def test_query_terms_ignore_question_words():
    assert _query_terms("Τι έγινε με τα ελληνοτουρκικά αυτή την εβδομάδα;") == ["ελληνοτουρκι"]


class VecEmbedder:
    name = "e5-like"

    def __init__(self, q):
        self.q = q

    def embed(self, texts, kind):
        return np.array([self.q] * len(texts))


def test_search_drops_unrelated_hits_with_e5_scores(cfg):
    e = E5Like(11, common=0.80, topic=0.05, event=0.08)
    q = e.vec("gr-tr", "navtex")
    arts = [make_article(i, "s", f"Ουκρανία {i}", "Πλήγματα στη Ζαπορίζια") for i in range(12)]
    for a in arts:
        a.embedding = e.vec("war", f"u{a.id}").tolist()  # ~0.80 to the query: the e5 noise floor
    hit = make_article(99, "in", "NAVTEX στο Αιγαίο", WIRE)
    hit.embedding = e.vec("gr-tr", "navtex").tolist()
    repo = MemRepo(arts + [hit])
    sims = np.array([a.embedding for a in arts]) @ q
    assert sims.max() >= 0.78  # the old 0.78 floor let these through
    hits = search(repo, VecEmbedder(q), "Τι έγινε με τα ελληνοτουρκικά αυτή την εβδομάδα;", now=NOW, cfg=cfg)
    assert [h.article.id for h in hits] == ["id99"]
