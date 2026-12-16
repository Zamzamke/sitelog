"""
Thin wrapper around the LLM provider so the rest of the code never talks to an
SDK directly. Swap providers here (or mock `get_llm` in tests).
"""
import base64
import json
import logging
from functools import lru_cache

from django.conf import settings

logger = logging.getLogger(__name__)


class LLMError(Exception):
    pass


class LLMClient:
    def __init__(self, api_key: str, model: str):
        if not api_key:
            raise LLMError("ANTHROPIC_API_KEY is not set. Add it to your .env file.")
        import anthropic

        self._client = anthropic.Anthropic(api_key=api_key)
        self.model = model

    def structured(self, *, system: str, content, tool_name: str, schema: dict, max_tokens: int = 2000) -> dict:
        """Ask the model to fill in `schema` and return the resulting dict.

        Uses forced tool use, which makes the model return JSON matching the schema.
        `content` is a string or a list of content blocks (text/image).
        """
        try:
            resp = self._client.messages.create(
                model=self.model,
                max_tokens=max_tokens,
                system=system,
                messages=[{"role": "user", "content": content}],
                tools=[{"name": tool_name, "description": f"Record the {tool_name} result.", "input_schema": schema}],
                tool_choice={"type": "tool", "name": tool_name},
            )
        except Exception as exc:  # network, auth, rate-limit ...
            raise LLMError(f"LLM request failed: {exc}") from exc
        for block in resp.content:
            if getattr(block, "type", None) == "tool_use":
                return dict(block.input)
        raise LLMError("Model did not return structured output")

    def text(self, *, system: str, content, max_tokens: int = 1200) -> str:
        try:
            resp = self._client.messages.create(
                model=self.model,
                max_tokens=max_tokens,
                system=system,
                messages=[{"role": "user", "content": content}],
            )
        except Exception as exc:
            raise LLMError(f"LLM request failed: {exc}") from exc
        return "".join(getattr(b, "text", "") for b in resp.content).strip()


@lru_cache(maxsize=1)
def get_llm() -> LLMClient:
    return LLMClient(settings.ANTHROPIC_API_KEY, settings.AI_MODEL)


def image_block(data: bytes, media_type: str = "image/jpeg") -> dict:
    return {
        "type": "image",
        "source": {"type": "base64", "media_type": media_type, "data": base64.b64encode(data).decode()},
    }


def to_json(obj) -> str:
    return json.dumps(obj, ensure_ascii=False, default=str, indent=1)
