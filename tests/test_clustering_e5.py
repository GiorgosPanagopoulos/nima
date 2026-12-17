"""Clustering, topic matching and the coherence guard against e5-like similarity profiles.

Real multilingual-e5 vectors share a large common component: unrelated news pairs score ~0.78-0.86,
same-event reports ~0.90-0.95, wire copies ~0.99. The synthetic vectors below reproduce that profile.
"""
import numpy as np
import pytest

from app.briefing import _build_event, _meta, generate_briefing
from app.cluster import assign_topics, cluster_events, cluster_topics, effective_event_threshold
from app.models import Topic
from app.synthesize import IncoherentEvent

from .conftest import FakeEmbedder, MemRepo, make_article
from .test_pipeline import WIRE

D = 384


class E5Like:
    def __init__(self, seed=0, common=0.80, topic=0.06, event=0.08):
        self.rng = np.random.default_rng(seed)
        self.common, self.topic, self.event = common, topic, event
        self.g = self._u(self.rng.standard_normal(D))
        self.dirs: dict = {}

    @staticmethod
    def _u(v):
        return v / np.linalg.norm(v)

    def dir(self, key):
        if key not in self.dirs:
            self.dirs[key] = self._u(self.rng.standard_normal(D))
        return self.dirs[key]

    def vec(self, topic, event, jitter=0.02):
        c = self.common + self.rng.uniform(-jitter, jitter)
        noise = 1 - c - self.topic - self.event
        v = (
            np.sqrt(c) * self.g
            + np.sqrt(self.topic) * self.dir(("t", topic))
            + np.sqrt(self.event) * self.dir(("e", event))
            + np.sqrt(noise) * self._u(self.rng.standard_normal(D))
        )
        return self._u(v).astype(np.float32)

    def wire(self, v, eps=0.02):
        return self._u(v + eps * self._u(self.rng.standard_normal(D))).astype(np.float32)


def _arts(n):
    return [make_article(i, f"s{i}", f"t{i}", f"b{i}", minutes=200 - i) for i in range(n)]


def _legacy_centroid(vecs, thr):
    """The previous algorithm, kept here to document the failure it had."""
    clusters, sums = [], []
    for i in range(len(vecs)):
        best, bs = -1, thr
        for c, s in enumerate(sums):
            sim = float(vecs[i] @ (s / np.linalg.norm(s)))
            if sim >= bs:
                best, bs = c, sim
        if best < 0:
            clusters.append([i])
            sums.append(vecs[i].copy())
        else:
            clusters[best].append(i)
            sums[best] += vecs[i]
    return clusters


@pytest.mark.parametrize("seed", range(5))
def test_unrelated_stories_do_not_snowball(seed):
    e = E5Like(seed)
    vecs = np.array([e.vec("news", "seed"), e.vec("news", "seed")] + [e.vec("news", f"u{k}") for k in range(8)])
    off = (vecs @ vecs.T)[~np.eye(len(vecs), dtype=bool)]
    assert 0.82 < off.mean() < 0.88  # high e5 baseline
    assert max(map(len, _legacy_centroid(vecs, 0.88))) >= 4  # old centroid clustering merged them

    arts = _arts(len(vecs))
    clusters = cluster_events(arts, vecs, effective_event_threshold(vecs, 0.88))
    assert sorted(clusters[0]) == [0, 1]  # the real pair stays together
    assert max(map(len, clusters)) == 2


def test_same_event_reports_and_wire_copies_cluster_together():
    e = E5Like(7, common=0.78, topic=0.05, event=0.10)
    a = [e.vec("defence", "frigate") for _ in range(4)]
    vecs = np.array(a + [e.wire(a[0])] + [e.vec(t, f"x{k}") for k, t in enumerate(["sport", "eco", "health"] * 4)])
    arts = _arts(len(vecs))
    arts[4] = make_article(4, "s4", "t0", "b0", minutes=196)  # wire copy: same text as article 0
    clusters = cluster_events(arts, vecs, effective_event_threshold(vecs, 0.88))
    event = next(c for c in clusters if 0 in c)
    assert sorted(event) == [0, 1, 2, 3, 4]
    assert all(len(c) == 1 for c in clusters if c is not event)


def test_threshold_rises_with_model_baseline():
    # a model whose unrelated pairs sit ~0.88: a fixed 0.88 would merge everything
    e = E5Like(3, common=0.86, topic=0.04, event=0.06)
    vecs = np.array([e.vec("news", "A") for _ in range(3)] + [e.vec("news", f"u{k}") for k in range(12)])
    thr = effective_event_threshold(vecs, 0.88)
    assert 0.90 < thr <= 0.93
    clusters = cluster_events(_arts(len(vecs)), vecs, thr)
    assert sorted(max(clusters, key=len)) == [0, 1, 2]
    assert sum(1 for c in clusters if len(c) == 1) == 12


TOPICS = [
    Topic(id="general", name="Γενικά", description="Όλα", match_all=True),
    Topic(id="sports", name="Αθλητικά", description="Ποδόσφαιρο, μπάσκετ", keywords=["ποδόσφαιρ", "μπάσκετ", "Euroleague", "Παναθηναϊκ"]),
    Topic(id="international", name="Διεθνή", description="Διεθνής επικαιρότητα", keywords=["Λευκός Οίκος"]),
    Topic(id="health", name="Υγεία", description="Υγεία", keywords=["νοσοκομει", "ΕΣΥ"]),
    Topic(id="economy", name="Οικονομία", description="Οικονομία", keywords=["πληθωρισμ"]),
]


def _topic_space(seed=1):
    """Topic vectors and a helper for articles close to one topic, with e5 query-passage profile."""
    rng = np.random.default_rng(seed)
    u = lambda v: (v / np.linalg.norm(v)).astype(np.float32)  # noqa: E731
    g = u(rng.standard_normal(D))
    dirs = {t.id: u(rng.standard_normal(D)) for t in TOPICS}
    tvecs = np.array([u(np.sqrt(0.78) * g + np.sqrt(0.22) * dirs[t.id]) for t in TOPICS])

    def art(topic=None, w=0.04):
        v = np.sqrt(0.78) * g + np.sqrt(0.22 - (w if topic else 0)) * u(rng.standard_normal(D))
        if topic:
            v = v + np.sqrt(w) * dirs[topic]
        return u(v)

    return tvecs, art


def test_topics_need_real_evidence():
    tvecs, art = _topic_space()
    arts = [
        make_article(0, "ert", "Ο Παναθηναϊκός νίκησε στην Euroleague", "Αγώνας μπάσκετ στο ΟΑΚΑ"),
        # UK politics story with one incidental sports word: not sport
        make_article(1, "guardian", "Δεκαετές σχέδιο Μπέρναμ για τη Βρετανία",
                     "Ο Άντι Μπέρναμ παρουσίασε σχέδιο, μιλώντας και για το ποδόσφαιρο της πόλης"),
        make_article(2, "in", "Εκδήλωση για τους μετανάστες", "Συγκέντρωση στο κέντρο της πόλης"),
        make_article(3, "naft", "Τιμές καταναλωτή", "Στοιχεία για τις τιμές"),
    ]
    vecs = np.array([art("sports"), art("international"), art(None), art("economy")])
    hits = assign_topics(arts, vecs, TOPICS, tvecs, threshold=0.82, margin=0.02)
    assert hits[0] == ["sports"]
    assert "sports" not in hits[1] and "international" in hits[1]
    assert hits[2] == []  # no clear topic: nothing is forced on it
    assert hits[3] == ["economy"]  # embedding alone, when clearly the best topic
    assert not any("general" in h for h in hits)


def test_one_stray_article_does_not_pull_an_event_into_a_topic():
    hits = [["sports"], [], ["health"], ["health"]]
    assert cluster_topics([0, 1, 2, 3], hits, 0.5) == {"health"}
    assert cluster_topics([0, 1], hits, 0.5) == {"sports"}


# ---- coherence guard ----


def _synth(ids, single=True, unrelated=()):
    return {
        "single_event": single, "unrelated_article_ids": list(unrelated),
        "title": "Νέα NAVTEX", "summary": "Σύνοψη", "analysis": "Ανάλυση", "assessment": "Εκτίμηση",
        "importance": "high", "common_points": [], "differences_between_sources": [],
        "key_developments": [{"text": "Εκδόθηκε NAVTEX", "kind": "fact", "article_ids": list(ids)}],
        "source_article_ids": list(ids),
    }


class GuardLLM:
    model = "fake"

    def __init__(self, stray_title=None, single=True):
        self.stray_title, self.single, self.users = stray_title, single, []

    def generate_json(self, system, user, schema, name):
        assert "single_event" in schema["required"]
        self.users.append(user)
        ids = [f"a{i}" for i in range(1, user.count("<article ") + 1)]
        if not self.single:
            return _synth(ids, single=False)
        stray = [
            f"a{k}" for k, chunk in enumerate(user.split("<article ")[1:], start=1)
            if self.stray_title and self.stray_title in chunk
        ]
        return _synth([i for i in ids if i not in stray], unrelated=stray)


def _navtex_cluster(cfg):
    arts = [
        make_article(1, "in", "NAVTEX στο Αιγαίο", WIRE, minutes=30),
        make_article(2, "kathimerini", "NAVTEX στο Αιγαίο", WIRE + " .", minutes=25),  # wire copy
        make_article(3, "ertnews", "Αντίδραση Αθήνας για NAVTEX", "Διάβημα του ΥΠΕΞ για τη NAVTEX", minutes=20),
        make_article(4, "naftemporiki", "Πληθωρισμός ευρωζώνης", "Ο πληθωρισμός υποχώρησε", minutes=10),
    ]
    return _meta(list(range(4)), arts, cfg)


def test_unrelated_articles_are_split_off_and_event_resynthesized(cfg):
    llm = GuardLLM(stray_title="Πληθωρισμός")
    ev, kept = _build_event(llm, _navtex_cluster(cfg), cfg, share=False)
    assert len(llm.users) == 2 and "Πληθωρισμός" not in llm.users[1]
    assert kept == [0, 1, 2]
    assert {r.article_id for r in ev.sources} == {"id1", "id2", "id3"}
    assert ev.independent_sources == 2  # wire copies of the same text count once


def test_wire_copies_of_an_unrelated_article_go_with_it(cfg):
    _, kept = _build_event(GuardLLM(stray_title="NAVTEX στο Αιγαίο"), _navtex_cluster(cfg), cfg, share=False)
    assert kept == [2, 3]  # both wire copies removed together


def test_mixed_cluster_is_never_published(cfg):
    with pytest.raises(IncoherentEvent):
        _build_event(GuardLLM(single=False), _navtex_cluster(cfg), cfg, share=False)

    repo = MemRepo(_navtex_cluster(cfg).articles)
    b = generate_briefing(repo, GuardLLM(single=False), FakeEmbedder(), TOPICS, now=_navtex_cluster(cfg).latest,
                          cfg=cfg, topic_ids=["general"])
    assert b.sections == [] and b.stats.events_count == 0
    assert b.errors and "not one event" in b.errors[0]


def test_topic_keywords_avoid_stem_collisions():
    from app.cluster import _kw_pattern
    from app.config import load_topics
    from app.text import fold

    kws = {t.id: [_kw_pattern(k) for k in t.keywords] for t in load_topics()}
    hit = lambda tid, text: any(p.search(fold(text)) for p in kws[tid])  # noqa: E731
    assert not hit("migration", "Ο Μαδούρο επιστρέφει στο δικαστήριο για να διεκδικήσει ασυλία")
    assert hit("migration", "Αυξήθηκαν οι αιτήσεις ασύλου") and hit("migration", "Νέο σύστημα για το άσυλο")
    assert hit("migration", "Ασυλοζητούντες στη Λέσβο")
    assert not hit("greek-politics", "Η βούληση των πολιτών") and hit("greek-politics", "Ψηφοφορία στη Βουλή")
    assert not hit("balkans", "Σερβίρεται καφές") and hit("balkans", "Εκλογές στη Σερβία")
    assert not hit("energy", "Αγωγή κατά του δήμου") and hit("energy", "Ο αγωγός φυσικού αερίου")


def test_title_keyword_needs_embedding_support():
    tvecs, art = _topic_space()
    topics = TOPICS + [Topic(id="migration", name="Μεταναστευτικό", description="Μετανάστες", keywords=["ασυλ"])]
    tv = np.vstack([tvecs, tvecs[3]])  # migration scores like any unrelated topic
    v = art("international")
    sims = (tv @ v)[1:]
    assert sims[-1] < sims.mean()  # precondition: embedding does not support migration
    a = make_article(0, "ert", "Ο Μαδούρο διεκδικεί ασυλία", "Δικαστήριο στη Νέα Υόρκη")
    hits = assign_topics([a], np.array([v]), topics, tv, threshold=0.82, margin=0.02)[0]
    assert hits == ["international"]


def test_real_run_keyword_cases():
    """Cases from the first real run (17/12/2026)."""
    from app.cluster import _kw_pattern
    from app.config import load_topics
    from app.text import fold

    kws = {t.id: [_kw_pattern(k) for k in t.keywords] for t in load_topics()}
    hit = lambda tid, text: any(p.search(fold(text)) for p in kws[tid])  # noqa: E731
    assert not hit("environment", "Νέος Κόσμος: Πυρκαγιά τα ξημερώματα σε καφετέρια")
    assert hit("environment", "Μεγάλη δασική πυρκαγιά στην Εύβοια")
    assert not hit("environment", "Ασφαλές ψηφιακό περιβάλλον για τους ανήλικους στο TikTok")
    assert not hit("science", "Έρευνα που διήρκεσε μεγάλο χρονικό διάστημα")
    assert hit("greece", "«Χωριάτικο»: Πόρισμα από την Αρχή για το Ξέπλυμα")
    assert hit("economy", "Συντάξεις Ιανουαρίου 2027: οι ημερομηνίες πληρωμής")


def test_feed_level_topics():
    tvecs, art = _topic_space()
    a = make_article(0, "bbc-world", "Trump vetoes Epstein files bill", "Minutes before the deadline")
    hits = assign_topics([a], np.array([art(None)]), TOPICS, tvecs, 0.84, 0.03, 0.015,
                         source_topics={"bbc-world": ["international"]})
    assert hits == [["international"]]


def test_embedding_alone_needs_a_clear_lead():
    tvecs, art = _topic_space()
    v = art("health", w=0.04) + art("economy", w=0.04)  # two topics equally close
    v = v / np.linalg.norm(v)
    a = make_article(0, "in", "Χωρίς λέξεις-κλειδιά", "Κείμενο")
    assert assign_topics([a], np.array([v]), TOPICS, tvecs, 0.80, 0.0, 0.015) == [[]]


def test_same_outlet_template_titles_do_not_merge():
    # one outlet's service pieces share a style (~0.89), a real story across outlets ~0.91
    e = E5Like(21, common=0.80, topic=0.095, event=0.0)
    template = [e.vec("service", f"s{k}", jitter=0.0) for k in range(3)]
    e.topic, e.event = 0.0, 0.14
    story = [e.vec("x", "pensions", jitter=0.0) for _ in range(3)]
    vecs = np.array(template + story)
    arts = [make_article(i, "cnngr" if i < 3 else f"s{i}", f"t{i}", f"b{i}", minutes=100 - i) for i in range(6)]
    raw = vecs @ vecs.T
    assert raw[:3, :3][np.triu_indices(3, 1)].mean() >= 0.88  # without the penalty these would merge
    clusters = cluster_events(arts, vecs, 0.88)
    assert sorted(max(clusters, key=len)) == [3, 4, 5]
    assert sum(1 for c in clusters if len(c) == 1) == 3


def test_second_real_run_keyword_cases():
    from app.cluster import _kw_pattern
    from app.config import load_topics
    from app.text import fold

    kws = {t.id: [_kw_pattern(k) for k in t.keywords] for t in load_topics()}
    hit = lambda tid, text: any(p.search(fold(text)) for p in kws[tid])  # noqa: E731
    assert not hit("health", "Δίκη Μουρτζούκου: Δεν μπήκε στο ασθενοφόρο μαζί με το βρέφος της")
    assert hit("health", "Ελλείψεις γιατρών και ασθενείς σε ράντζα στο νοσοκομείο")
    assert not hit("tech-ai", "Τέλη κυκλοφορίας: πληρωμή ψηφιακά μέσω gov.gr")
    assert hit("economy", "Τέλη κυκλοφορίας 2027: Αντίστροφη μέτρηση για την πληρωμή")
    assert hit("economy", "«Γιορτές για Όλους»: Πρεμιέρα με μέση μείωση τιμών")
    assert hit("culture", "ΥΠΠΟ: Το πρώην στρατόπεδο Ανδρικάκη γίνεται Κέντρο Οπτικοακουστικής Βιομηχανίας")
    assert hit("international", "Ο Μαδούρο επιστρέφει στο δικαστήριο της Νέας Υόρκης")


def test_event_voting_weights():
    weak = [{"health": 0.4}] * 4
    assert cluster_topics([0, 1, 2, 3], weak, 0.5) == set()  # weak hints alone are not enough
    mixed = [{"culture": 1.0, "defence": 0.75}, {"culture": 1.0, "defence": 0.75}, {}, {}]
    assert cluster_topics([0, 1, 2, 3], mixed, 0.5) == {"culture"}
    assert cluster_topics([0, 1], [["sports"], []], 0.5) == {"sports"}  # plain lists still work


def test_fallback_home_or_world_by_rule():
    from app.cluster import home_or_world

    ev = [
        {}, {"health": 0.4}, {},                 # 0-2: café explosion in Athens, Greek outlets
        {"international": 0.4}, {}, {},         # 3-5: trial in New York, one foreign keyword
        {}, {},                                  # 6-7: English feed, no topic
        {},                                      # 8: single article
    ]
    greek = [True] * 6 + [False, False, True]
    fb = home_or_world(ev, greek)
    assert cluster_topics([0, 1, 2], ev, 0.5, fallback=fb) == {"greece"}
    assert cluster_topics([3, 4, 5], ev, 0.5, fallback=fb) == {"international"}
    assert cluster_topics([6, 7], ev, 0.5, fallback=fb) == {"international"}
    assert cluster_topics([8], ev, 0.5, fallback=fb) == set()  # single articles stay only in Γενικά


def test_greek_localities_are_greece():
    from app.cluster import _kw_pattern
    from app.config import load_topics
    from app.text import fold

    pats = [_kw_pattern(k) for t in load_topics() if t.id == "greece" for k in t.keywords]
    assert any(p.search(fold("Νέος Κόσμος: Φωτιά τα ξημερώματα σε καφετέρια")) for p in pats)
    assert any(p.search(fold("Σύλληψη στην Πάτρα")) for p in pats)
    assert not any(p.search(fold("Ροδόσταμο και ροδάκινα")) for p in pats)
