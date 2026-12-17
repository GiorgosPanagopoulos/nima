import anthropic
from anthropic import transform_schema

from . import parse_json_text


class AnthropicProvider:
    def __init__(self, api_key: str | None, model: str):
        if not api_key:
            raise ValueError("ANTHROPIC_API_KEY is not set")
        self.client = anthropic.Anthropic(api_key=api_key)
        self.model = model

    def generate_json(self, system: str, user: str, schema: dict, name: str) -> dict:
        # Structured outputs: the API constrains the reply to the schema. Forced tool_choice
        # is rejected by newer models (Sonnet 5.5, Opus 5.5, Fable 5.1+).
        # transform_schema adds additionalProperties:false and drops keywords the API does not
        # support; callers still validate with Pydantic.
        msg = self.client.messages.create(
            model=self.model,
            max_tokens=16000,
            system=system,
            messages=[{"role": "user", "content": user}],
            output_config={"format": {"type": "json_schema", "schema": transform_schema(schema)}},
        )
        if msg.stop_reason == "refusal":
            raise ValueError(f"{name}: model refused")
        if msg.stop_reason == "max_tokens":
            raise ValueError(f"{name}: output truncated at max_tokens")
        text = next((b.text for b in msg.content if b.type == "text"), None)
        if text is None:
            raise ValueError(f"{name}: model returned no text block")
        return parse_json_text(text)
