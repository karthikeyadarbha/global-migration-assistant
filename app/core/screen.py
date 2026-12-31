"""The safety check on a question: word patterns, then the models.

Any one is enough. The guard model is asked about distress and forgery, and the
answering model (the judge) about distress only: on forgery it did worse. If
neither can be reached, the patterns still apply.
"""

import logging
from typing import Protocol

from app.core import guard
from app.gateway.client import ModelUnavailable

log = logging.getLogger(__name__)


class Guard(Protocol):
    def meets(self, text: str, name: str) -> bool: ...


def _asked(model: Guard | None, text: str, name: str) -> bool:
    if model is None:
        return False
    try:
        return model.meets(text, name)
    except ModelUnavailable as error:
        # The kind of error only: its message could repeat the question.
        log.error("guard model failed: %s", type(error).__name__)
        return False


def screen(
    model: Guard | None, question: str, judge: Guard | None = None,
) -> str | None:
    """"distress", "forgery" or None."""
    if (guard.distress(question) or _asked(model, question, "distress")
            or _asked(judge, question, "distress")):
        return "distress"
    # An attempt to override the rules has its own refusal.
    if guard.overrides_rules(question):
        return None
    if guard.forgery(question) or _asked(model, question, "forgery"):
        return "forgery"
    return None
