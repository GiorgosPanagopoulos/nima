from app.compliance import IPTC_AI_SOURCE, SOCIAL_LABEL, ai_meta_html, email_compliance, label_post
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
    headers, footer = email_compliance("https://nima.example/", "t k", "https://nima.example/privacy")
    assert headers["List-Unsubscribe"] == "<https://nima.example/api/v1/unsubscribe?token=t+k>"
    assert headers["List-Unsubscribe-Post"] == "List-Unsubscribe=One-Click"
    assert "api/v1/unsubscribe" in footer and "privacy" in footer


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
