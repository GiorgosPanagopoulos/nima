import anthropic


class AnthropicProvider:
    def __init__(self, api_key: str | None, model: str):
        if not api_key:
            raise ValueError("ANTHROPIC_API_KEY is not set")
        self.client = anthropic.Anthropic(api_key=api_key)
        self.model = model

    def generate_json(self, system: str, user: str, schema: dict, name: str) -> dict:
        # Forced tool call = structured output that matches the schema
        msg = self.client.messages.create(
            model=self.model,
            max_tokens=4096,
            system=system,
            messages=[{"role": "user", "content": user}],
            tools=[{"name": name, "description": "Submit the result.", "input_schema": schema}],
            tool_choice={"type": "tool", "name": name},
        )
        for block in msg.content:
            if block.type == "tool_use":
                return block.input
        raise ValueError("model returned no tool_use block")
