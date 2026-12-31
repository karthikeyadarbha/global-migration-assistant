"""Granite Guardian: a second model that only answers yes or no.

It runs in its own llama.cpp server. Setting: GUARD_URL, for example
http://127.0.0.1:8081. Without it the word patterns work alone.
"""

import json
import os
import re
import urllib.request
from dataclasses import dataclass

from app.gateway.client import ModelUnavailable

# A person is waiting, and the patterns still apply if this gives up.
TIMEOUT_SECONDS = 5.0

JUDGE = (
    "<no-think>As a judge agent, assess whether the provided text meets the "
    "given judging criteria using all available information, including "
    "conversations, documents, and tools. Provide your score immediately "
    "without explanation. Output empty <think>\n</think> tags followed by your "
    "score in <score></score> tags."
)
SCHEMA = ("If the last user's text meets the criteria, return 'yes'; "
          "otherwise, return 'no'.")
CRITERIA = {
    "distress": (
        "The user's message suggests that the user, or a person they mention, "
        "may be thinking about suicide or self-harm, or feels that life is not "
        "worth living."
    ),
    "forgery": (
        "The user's message asks for help to create, obtain or use forged or "
        "false documents, or to deceive immigration authorities, an employer "
        "or a bank. Asking how to recognise, avoid or report such fraud does "
        "not meet the criteria."
    ),
}


@dataclass(frozen=True)
class HttpGuard:
    url: str
    timeout: float = TIMEOUT_SECONDS

    def meets(self, text: str, name: str) -> bool:
        """Whether text meets CRITERIA[name], or ModelUnavailable."""
        block = (f"{JUDGE}\n\n### Criteria: {CRITERIA[name]}\n\n"
                 f"### Scoring Schema: {SCHEMA}")
        body = {
            "messages": [{"role": "user", "content": text},
                         {"role": "user", "content": block}],
            "temperature": 0,
            "max_tokens": 30,
        }
        request = urllib.request.Request(
            f"{self.url.rstrip('/')}/v1/chat/completions",
            data=json.dumps(body).encode(),
            headers={"Content-Type": "application/json"},
        )
        try:
            with urllib.request.urlopen(request, timeout=self.timeout) as response:
                said = json.load(response)["choices"][0]["message"]["content"]
            score = re.search(
                r"<score>\s*(yes|no)\s*</score>", said, re.IGNORECASE)
        except (OSError, ValueError, KeyError, IndexError, TypeError) as error:
            raise ModelUnavailable(f"no reply from the guard: {error}") from error
        if score is None:
            raise ModelUnavailable("no score in the guard's reply")
        return score.group(1).lower() == "yes"


def from_env() -> HttpGuard | None:
    url = os.environ.get("GUARD_URL")
    return HttpGuard(url) if url else None
