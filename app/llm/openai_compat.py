import json

from openai import OpenAI

from . import parse_json_text


class OpenAICompatProvider:
    """Ollama, vLLM, LM Studio or any OpenAI-compatible server. Used on-prem."""

    def __init__(self, base_url: str, api_key: str, model: str):
        self.client = OpenAI(base_url=base_url, api_key=api_key)
        self.model = model

    def generate_json(self, system: str, user: str, schema: dict, name: str) -> dict:
        sys = f"{system}\n\nReturn only one JSON object that matches this JSON Schema:\n{json.dumps(schema, ensure_ascii=False)}"
        resp = self.client.chat.completions.create(
            model=self.model,
            messages=[{"role": "system", "content": sys}, {"role": "user", "content": user}],
            response_format={"type": "json_object"},
            temperature=0.2,
        )
        return parse_json_text(resp.choices[0].message.content or "")
