"""The only way the app reaches a model: an OpenAI-style chat endpoint.

llama.cpp, vLLM and OpenRouter all offer it. Settings: MODEL_URL (for example
http://127.0.0.1:8080, or https://openrouter.ai/api), MODEL_NAME and, for a
hosted model, MODEL_API_KEY.
"""

import json
import os
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass, field
from typing import Protocol

TIMEOUT_SECONDS = 30.0  # the target for a full answer
MAX_TOKENS = 600
OPENROUTER = "openrouter.ai"
# Only providers that neither keep nor train on what is sent, and that accept
# every setting asked for. The privacy notice says this: change them together.
ROUTING = {"zdr": True, "data_collection": "deny", "require_parameters": True}


class ModelUnavailable(Exception):
    """No usable reply. The caller shows the facts without the model."""


class Model(Protocol):
    def chat(
        self, system: str, user: str, *, schema: dict | None = None,
        max_tokens: int = MAX_TOKENS,
    ) -> str: ...


@dataclass(frozen=True)
class HttpModel:
    url: str
    name: str
    timeout: float = TIMEOUT_SECONDS
    key: str = field(default="", repr=False)  # never in a log or error

    @property
    def outside(self) -> bool:
        """Whether questions leave this service for another company."""
        return bool(self.key) or self._openrouter

    @property
    def _openrouter(self) -> bool:
        return urllib.parse.urlsplit(self.url).hostname == OPENROUTER

    def chat(
        self, system: str, user: str, *, schema: dict | None = None,
        max_tokens: int = MAX_TOKENS,
    ) -> str:
        body = {
            "model": self.name,
            "messages": [
                {"role": "system", "content": system},
                {"role": "user", "content": user},
            ],
            "temperature": 0,
            "max_tokens": max_tokens,
        }
        # No long "thinking" before the answer: it would miss the target.
        if self._openrouter:
            body["reasoning"] = {"effort": "none"}
            body["provider"] = ROUTING
        else:
            body["chat_template_kwargs"] = {"enable_thinking": False}
        if schema is not None:
            body["response_format"] = {
                "type": "json_schema",
                "json_schema": {"name": "reply", "schema": schema, "strict": True},
            }
        headers = {"Content-Type": "application/json"}
        # A key is only ever sent encrypted.
        if self.key and self.url.startswith("https://"):
            headers["Authorization"] = f"Bearer {self.key}"
        request = urllib.request.Request(
            f"{self.url.rstrip('/')}/v1/chat/completions",
            data=json.dumps(body).encode(), headers=headers,
        )
        try:
            with urllib.request.urlopen(request, timeout=self.timeout) as response:
                choice = json.load(response)["choices"][0]
            text = choice["message"]["content"]
            finished = choice.get("finish_reason")
        except (OSError, ValueError, KeyError, IndexError, TypeError) as error:
            raise ModelUnavailable(f"no reply from the model: {error}") from error
        if finished == "length":
            raise ModelUnavailable("the reply was cut off")
        if not isinstance(text, str) or not text.strip():
            raise ModelUnavailable("the reply was empty")
        return text.strip()


def ask_json(model: Model, system: str, user: str, schema: dict) -> dict:
    """A reply in the shape of schema, or ModelUnavailable."""
    text = model.chat(system, user, schema=schema)
    try:
        reply = json.loads(text)
    except ValueError as error:
        raise ModelUnavailable("the reply was not JSON") from error
    if not isinstance(reply, dict):
        raise ModelUnavailable("the reply was not a JSON object")
    return reply


def from_env() -> HttpModel | None:
    """The configured model, or None: facts must work without one."""
    url = os.environ.get("MODEL_URL")
    if not url:
        return None
    return HttpModel(
        url, os.environ.get("MODEL_NAME", "local"),
        key=os.environ.get("MODEL_API_KEY", "").strip())
