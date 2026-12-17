from app.compliance import (
    IPTC_AI_SOURCE,
    SOCIAL_LABEL,
    ai_meta_html,
    email_compliance,
    label_post,
    make_unsub_token,
    read_unsub_token,
)
from app.social import X_LIMIT, X_URL_LEN, SocialPosts


def test_label_post_idempotent():
    assert label_post("Κείμενο") == f"Κείμενο {SOCIAL_LABEL}"
    assert label_post(label_post("Κείμενο")) == f"Κείμενο {SOCIAL_LABEL}"


def test_ai_meta_is_machine_readable_and_safe():
    html = ai_meta_html("m</script>", "Τίτλος</script><x>", "2026-12-14T08:00:00+00:00")
    assert '<meta name="ai-generated" content="true">' in html
    assert IPTC_AI_SOURCE in html
    assert html.count("</script>") == 1


def test_email_compliance_headers_and_footer():
    headers, text, html = email_compliance("https://nima.example/", "t k", "https://nima.example/ai")
    assert headers["List-Unsubscribe"] == "<https://nima.example/api/v1/unsubscribe?token=t+k>"
    assert headers["List-Unsubscribe-Post"] == "List-Unsubscribe=One-Click"
    assert "api/v1/unsubscribe" in text and "/ai" in html


def test_unsub_token_roundtrip_and_tamper():
    t = make_unsub_token("A@b.gr", "s")
    assert read_unsub_token(t, "s") == "a@b.gr"
    assert read_unsub_token(t, "other") is None
    assert read_unsub_token(make_unsub_token("x@b.gr", "s").split(".")[0] + "." + t.split(".")[1], "s") is None
    assert read_unsub_token("garbage", "s") is None


def test_per_recipient_split_footer_and_headers(cfg):
    from email.message import EmailMessage

    from app.mailer import per_recipient

    msg = EmailMessage()
    msg["To"] = "a@b.gr, c@d.gr"
    msg["Message-ID"] = "<x@nima.local>"
    msg.set_content("Κείμενο")
    msg.add_alternative("<html><body><p>Κείμενο</p></body></html>", subtype="html")
    out = per_recipient(msg, cfg)
    assert [m["To"] for m in out] == ["a@b.gr", "c@d.gr"]
    assert out[0]["Message-ID"] != out[1]["Message-ID"]
    for m in out:
        tok = make_unsub_token(m["To"], cfg.unsub_secret)
        assert tok in m["List-Unsubscribe"] and m["X-AI-Generated"] == "true"
        assert "Διαγραφή" in m.get_body(("plain",)).get_content()
        assert m.get_body(("html",)).get_content().rstrip().endswith("</body></html>")


def test_unsubscribe_endpoint_removes_only_that_recipient(cfg, monkeypatch):
    from fastapi.testclient import TestClient

    from app import api
    from app.models import Preferences

    from .conftest import MemRepo

    repo = MemRepo()
    repo.save_preferences(Preferences.model_validate({"email": {"recipients": ["a@b.gr", "c@d.gr"]}}))
    monkeypatch.setattr(api, "repo", lambda: repo)
    monkeypatch.setattr(api, "settings", cfg)
    c = TestClient(api.app)
    tok = make_unsub_token("a@b.gr", cfg.unsub_secret)
    assert c.get("/api/v1/unsubscribe", params={"token": tok}).status_code == 200
    assert repo.get_preferences().email.recipients == ["a@b.gr", "c@d.gr"]  # GET does not unsubscribe
    assert c.post("/api/v1/unsubscribe", params={"token": tok}).status_code == 200
    assert repo.get_preferences().email.recipients == ["c@d.gr"]
    assert c.post("/api/v1/unsubscribe", params={"token": tok + "x"}).status_code == 400
    assert c.get("/api/v1/briefings").headers.get("X-AI-Generated") == "true"


def test_share_pack_posts_are_labelled(monkeypatch):
    from app import social

    class LLM:
        def generate_json(self, *a):
            return SocialPosts(linkedin="L", facebook="F", x="α" * 400).model_dump()

    monkeypatch.setattr(social, "primary_source_url", lambda ev: "https://in.gr/a/1")
    pack = social.build_share_pack(LLM(), ev=_event())
    for p in ("linkedin", "facebook", "x"):
        assert getattr(pack.posts, p).endswith(SOCIAL_LABEL)
    assert len(pack.posts.x) <= X_LIMIT - X_URL_LEN - 1


def _event():
    from app.models import BriefingEvent, EventSynthesis

    s = EventSynthesis(title="t", summary="s", key_developments=[], analysis="a", assessment="e",
                       importance="low", source_article_ids=[])
    return BriefingEvent(synthesis=s, sources=[], independent_sources=0)
