import json
from typing import Protocol


class LLMProvider(Protocol):
    model: str

    def generate_json(self, system: str, user: str, schema: dict, name: str) -> dict: ...


def inline_refs(schema: dict) -> dict:
    """Pydantic emits $defs/$ref; inline them so every provider accepts the schema."""
    defs = schema.get("$defs", {})

    def walk(n):
        if isinstance(n, dict):
            if "$ref" in n:
                return walk(defs[n["$ref"].split("/")[-1]])
            return {k: walk(v) for k, v in n.items() if k != "$defs"}
        if isinstance(n, list):
            return [walk(x) for x in n]
        return n

    return walk(schema)


def parse_json_text(text: str) -> dict:
    t = text.strip()
    if t.startswith("```"):
        t = t.split("\n", 1)[1].rsplit("```", 1)[0]
    return json.loads(t)


def make_provider(cfg) -> LLMProvider:
    if cfg.llm_provider == "anthropic":
        from .anthropic_provider import AnthropicProvider

        return AnthropicProvider(cfg.anthropic_api_key, cfg.llm_model)
    from .openai_compat import OpenAICompatProvider

    return OpenAICompatProvider(cfg.openai_base_url, cfg.openai_api_key, cfg.llm_model)
