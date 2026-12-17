from types import SimpleNamespace

import pytest

from app.ask import AnswerDraft
from app.llm import inline_refs
from app.llm.anthropic_provider import AnthropicProvider
from app.llm.openai_compat import OpenAICompatProvider
from app.models import EventSynthesis


def _block(type_, **kw):
    return SimpleNamespace(type=type_, **kw)


class FakeMessages:
    def __init__(self, content, stop_reason="end_turn"):
        self.content, self.stop_reason, self.calls = content, stop_reason, []

    def create(self, **kw):
        self.calls.append(kw)
        return SimpleNamespace(content=self.content, stop_reason=self.stop_reason)


def _provider(content, stop_reason="end_turn"):
    p = AnthropicProvider("sk-test", "claude-sonnet-5-5")
    p.client = SimpleNamespace(messages=FakeMessages(content, stop_reason))
    return p


def _walk_objects(node):
    if isinstance(node, dict):
        if node.get("type") == "object":
            yield node
        for v in node.values():
            yield from _walk_objects(v)
    elif isinstance(node, list):
        for v in node:
            yield from _walk_objects(v)


def test_anthropic_uses_structured_output_not_forced_tool():
    p = _provider([_block("thinking", thinking=""), _block("text", text='{"answerable": false, "claims": []}')])
    schema = inline_refs(AnswerDraft.model_json_schema())
    out = p.generate_json("sys", "user", schema, "submit_answer")

    assert out == {"answerable": False, "claims": []}
    call = p.client.messages.calls[0]
    assert "tool_choice" not in call and "tools" not in call
    fmt = call["output_config"]["format"]
    assert fmt["type"] == "json_schema"
    objs = list(_walk_objects(fmt["schema"]))
    assert objs and all(o.get("additionalProperties") is False for o in objs)
    assert "additionalProperties" not in schema  # caller's schema is not mutated


def test_anthropic_output_validates_against_pydantic():
    payload = (
        '{"title":"Τ","summary":"Σ","key_developments":[{"text":"Δ","kind":"fact","article_ids":["a1"]}],'
        '"common_points":[],"differences_between_sources":[],"analysis":"Α","assessment":"Ε","importance":"high","source_article_ids":["a1"]}'
    )
    p = _provider([_block("text", text=payload)])
    raw = p.generate_json("s", "u", inline_refs(EventSynthesis.model_json_schema()), "submit_event_analysis")
    assert EventSynthesis.model_validate(raw).key_developments[0].kind == "fact"


@pytest.mark.parametrize("stop", ["refusal", "max_tokens"])
def test_anthropic_bad_stop_reason_raises_value_error(stop):
    p = _provider([_block("text", text='{"answerable": tru')], stop_reason=stop)
    with pytest.raises(ValueError):
        p.generate_json("s", "u", {"type": "object", "properties": {}}, "x")


def test_anthropic_no_text_block_raises_value_error():
    p = _provider([_block("thinking", thinking="")])
    with pytest.raises(ValueError):
        p.generate_json("s", "u", {"type": "object", "properties": {}}, "x")


def test_openai_compat_unchanged():
    p = OpenAICompatProvider("http://localhost:11434/v1", "x", "qwen")
    msg = SimpleNamespace(content='```json\n{"a": 1}\n```')
    calls = []

    def create(**kw):
        calls.append(kw)
        return SimpleNamespace(choices=[SimpleNamespace(message=msg)])

    p.client = SimpleNamespace(chat=SimpleNamespace(completions=SimpleNamespace(create=create)))
    assert p.generate_json("s", "u", {"type": "object"}, "n") == {"a": 1}
    assert calls[0]["response_format"] == {"type": "json_object"}
