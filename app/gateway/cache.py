"""Remember the model's replies to identical calls, in memory only.

The key is a fingerprint of everything sent. The wording step sends the facts,
so a changed record gives a new fingerprint and old wording is not reused.
No question is kept, and a restart empties it.
"""

import hashlib
import json
import threading
from collections import OrderedDict

from app.gateway.client import MAX_TOKENS, Model

SIZE = 500


class CachingModel:
    def __init__(self, model: Model, size: int = SIZE):
        self.model = model
        self.size = size
        self._replies: OrderedDict[str, str] = OrderedDict()
        self._lock = threading.Lock()

    def chat(
        self, system: str, user: str, *, schema: dict | None = None,
        max_tokens: int = MAX_TOKENS,
    ) -> str:
        sent = json.dumps([system, user, schema, max_tokens], sort_keys=True)
        key = hashlib.sha256(sent.encode()).hexdigest()
        with self._lock:
            if key in self._replies:
                self._replies.move_to_end(key)
                return self._replies[key]
        # A failure raises, so only a real reply is remembered.
        reply = self.model.chat(
            system, user, schema=schema, max_tokens=max_tokens)
        with self._lock:
            self._replies[key] = reply
            while len(self._replies) > self.size:
                self._replies.popitem(last=False)
        return reply
