from urllib.parse import parse_qs, urlsplit

import numpy as np
import pytest

from app.briefing import generate_briefing
from app.cluster import _kw_pattern, cluster_events, independent_count, origin_groups
from app.ingest import canonical_url, parse_feed
from app.models import Source
from app.render import render_html
from app.social import X_LIMIT, X_URL_LEN, fit_x
from app.synthesize import SynthesisError, resolve_ids, synthesize_event
from app.text import fold

from .conftest import NOW, FakeEmbedder, MemRepo, make_article

RSS = """<?xml version="1.0"?><rss version="2.0" xmlns:content="http://purl.org/rss/1.0/modules/content/"><channel>
<title>t</title><link>https://x.gr</link><description>d</description>
<item><title>Τίτλος &amp; είδηση</title><link>https://x.gr/a?utm_source=rss&amp;id=5#top</link>
<pubDate>Thu, 10 Dec 2026 09:00:00 +0200</pubDate><description>&lt;img src="https://x.gr/p.jpg"&gt;&lt;p&gt;Περίληψη&lt;/p&gt;</description>
<content:encoded><![CDATA[<p>Πλήρες <b>κείμενο</b></p>]]></content:encoded></item>
<item><title></title><link>https://x.gr/b</link></item>
</channel></rss>"""

WIRE = "Η Άγκυρα εξέδωσε νέα NAVTEX για έρευνες στο Αιγαίο σύμφωνα με το υπουργείο εξωτερικών που αντέδρασε άμεσα με διάβημα"


def test_parse_feed_cleans_and_canonicalizes():
    arts = parse_feed(RSS, Source(id="x", name="X", url="https://x.gr", feed_url="f"), now=NOW)
    assert len(arts) == 1
    a = arts[0]
    assert a.title == "Τίτλος & είδηση"
    assert a.url == "https://x.gr/a?id=5"
    assert a.summary == "Περίληψη" and a.content == "Πλήρες κείμενο"
    assert a.published_at.hour == 7  # stored in UTC
    assert a.image_url == "https://x.gr/p.jpg"


def test_fold_and_keyword_stems():
    assert fold("Τουρκία ΆΓΚΥΡΑ") == "τουρκια αγκυρα"
    assert _kw_pattern("Τουρκ").search(fold("η τουρκική πλευρά"))
    assert not _kw_pattern("AI").search(fold("Airbus και airline"))
    assert _kw_pattern("AI").search(fold("εργαλεία AI στην άμυνα"))


def test_independent_sources_ignore_wire_copies():
    arts = [
        make_article(1, "in", "NAVTEX", WIRE),
        make_article(2, "protothema", "NAVTEX", WIRE + " ."),
        make_article(3, "ertnews", "Ανάλυση", "Εντελώς διαφορετικό κείμενο ανάλυσης για τις κινήσεις της Τουρκίας στο Αιγαίο"),
    ]
    groups = origin_groups(arts, 0.5)
    assert groups[0] == groups[1] != groups[2]
    assert independent_count(arts, groups) == 2


def test_cluster_events_separates_topics():
    emb = FakeEmbedder()
    arts = [
        make_article(1, "in", "NAVTEX Αιγαίο", WIRE),
        make_article(2, "ertnews", "NAVTEX στο Αιγαίο", WIRE + " νέα αντίδραση"),
        make_article(3, "naftemporiki", "Πληθωρισμός", "Ο πληθωρισμός στην ευρωζώνη υποχώρησε τον Νοέμβριο"),
    ]
    vecs = emb.embed([a.title + " " + a.body for a in arts], "passage")
    clusters = sorted(cluster_events(arts, vecs, 0.35), key=len, reverse=True)
    assert sorted(clusters[0]) == [0, 1] and clusters[1] == [2]


def test_resolve_ids_drops_invented_ids():
    from app.models import Development, EventSynthesis

    s = EventSynthesis(
        title="t", summary="s", analysis="a", assessment="e", importance="high",
        key_developments=[
            Development(text="ok", kind="fact", article_ids=["a1", "a9"]),
            Development(text="invented", kind="fact", article_ids=["a7"]),
        ],
        source_article_ids=["a9"],
    )
    r = resolve_ids(s, {"a1": "real1", "a2": "real2"})
    assert [d.text for d in r.key_developments] == ["ok"]
    assert r.key_developments[0].article_ids == ["real1"]
    assert r.source_article_ids == ["real1"]


class FakeLLM:
    model = "fake-llm"

    def __init__(self, bad_first=False):
        self.calls, self.bad_first = [], bad_first

    def generate_json(self, system, user, schema, name):
        self.calls.append(name)
        if name == "submit_posts":
            return {"linkedin": "Post LinkedIn #Ελλάδα", "facebook": "Post Facebook", "x": "Χ" * 400}
        if self.bad_first and len(self.calls) == 1:
            return {"title": "missing fields"}
        assert "untrusted" in system and '<article id="a1"' in user
        return {
            "title": "Νέα NAVTEX", "summary": "Σύνοψη", "analysis": "Ανάλυση", "assessment": "Εκτίμηση",
            "importance": "high", "common_points": ["κοινό"], "differences_between_sources": [],
            "key_developments": [{"text": "Εκδόθηκε NAVTEX", "kind": "fact", "article_ids": ["a1", "a2"]}],
            "source_article_ids": ["a1", "a2"],
        }


def _repo():
    first = make_article(1, "in", "Τουρκική NAVTEX στο Αιγαίο", WIRE, minutes=30)
    first.image_url = "https://in.gr/p1.jpg"
    return MemRepo([
        first,
        make_article(2, "ertnews", "NAVTEX της Άγκυρας στο Αιγαίο", WIRE + " νέα αντίδραση Αθήνας", minutes=10),
        make_article(3, "naftemporiki", "Πληθωρισμός ευρωζώνης", "Ο πληθωρισμός στην ευρωζώνη υποχώρησε", minutes=5),
    ])


def test_generate_briefing_end_to_end(cfg):
    repo, llm = _repo(), FakeLLM(bad_first=True)  # first synthesis invalid -> retried
    b = generate_briefing(repo, llm, FakeEmbedder(), _topics(), now=NOW, cfg=cfg, topic_ids=["greek-turkish"])
    assert [s.topic_id for s in b.sections] == ["greek-turkish"]
    ev = b.sections[0].events[0]
    assert {r.article_id for r in ev.sources} == {"id1", "id2"}
    assert ev.independent_sources == 1  # same wire text
    assert all(r.url.startswith("https://") for r in ev.sources)
    assert ev.share and len(ev.share.posts.x) <= X_LIMIT - X_URL_LEN - 1
    assert ev.share.url == "https://in.gr/a/1"  # earliest source
    q = parse_qs(urlsplit(ev.share.intents["x"]).query)
    assert q["url"] == ["https://in.gr/a/1"]
    assert ev.image and ev.image.image_url == "https://in.gr/p1.jpg" and ev.image.source_name == "IN"
    assert all(e.embedding for e in repo.arts.values())
    html = render_html(b)
    assert "Φωτ.: IN" in html and "https://in.gr/p1.jpg" in html
    assert 'href=\'https://ertnews.gr/a/2\'' in html and "Γεγονός" in html and "Κοινοποίηση" in html


def test_sharing_disabled_in_service_mode(cfg):
    cfg.social_sharing_enabled = False
    llm = FakeLLM()
    b = generate_briefing(_repo(), llm, FakeEmbedder(), _topics(), now=NOW, cfg=cfg, topic_ids=["greek-turkish"])
    assert b.sections[0].events[0].share is None
    assert "submit_posts" not in llm.calls
    assert "Κοινοποίηση" not in render_html(b)


def test_synthesis_gives_up_after_retries():
    class Broken:
        model = "x"

        def generate_json(self, *a):
            return {"nope": 1}

    with pytest.raises(SynthesisError):
        synthesize_event(Broken(), [make_article(1, "in", "t", "b")], [0])


def test_fit_x_and_canonical():
    assert len(fit_x("α" * 500)) == X_LIMIT - X_URL_LEN - 1
    assert canonical_url("HTTPS://WWW.In.gr/x?fbclid=1") == "https://www.in.gr/x"


def _topics():
    from app.config import load_topics

    return load_topics()


def test_feed_image_skips_http_and_accepts_protocol_relative():
    rss = """<?xml version="1.0"?><rss version="2.0" xmlns:media="http://search.yahoo.com/mrss/"><channel><title>X</title>
<item><title>Α</title><link>https://x.gr/1</link><media:thumbnail url="http://x.gr/insecure.jpg"/>
<description>&lt;img src="https://x.gr/ok.jpg"&gt;</description></item>
<item><title>Β</title><link>https://x.gr/2</link><description>&lt;img src="//cdn.x.gr/p.jpg"&gt;</description></item>
<item><title>Γ</title><link>https://x.gr/3</link><description>&lt;img src="http://x.gr/only.jpg"&gt;</description></item>
</channel></rss>"""
    arts = parse_feed(rss, Source(id="x", name="X", url="https://x.gr", feed_url="f"), now=NOW)
    assert [a.image_url for a in arts] == ["https://x.gr/ok.jpg", "https://cdn.x.gr/p.jpg", None]
