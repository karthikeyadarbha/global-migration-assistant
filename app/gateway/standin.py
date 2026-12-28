"""A model that only repeats what it was told to say, for tests."""

from app.gateway.client import MAX_TOKENS, ModelUnavailable


class StandInModel:
    """Gives the replies in order, and records what it was asked."""

    def __init__(self, *replies: str):
        self.replies = list(replies)
        self.asked: list[tuple[str, str, dict | None]] = []

    def chat(
        self, system: str, user: str, *, schema: dict | None = None,
        max_tokens: int = MAX_TOKENS,
    ) -> str:
        self.asked.append((system, user, schema))
        if not self.replies:
            raise ModelUnavailable("the stand-in has no more replies")
        return self.replies.pop(0)
