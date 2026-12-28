"""python -m app.gateway "a question"  — send one question, print the reply."""

import sys
import time

from app.gateway.client import ModelUnavailable, from_env


def main(argv: list[str] | None = None) -> int:
    words = sys.argv[1:] if argv is None else argv
    if not words:
        print('usage: python -m app.gateway "a question"', file=sys.stderr)
        return 2
    model = from_env()
    if model is None:
        print("Set MODEL_URL, for example http://127.0.0.1:8080", file=sys.stderr)
        return 1
    started = time.monotonic()
    try:
        print(model.chat("Answer briefly.", " ".join(words)))
    except ModelUnavailable as error:
        print(error, file=sys.stderr)
        return 1
    print(f"({time.monotonic() - started:.1f} s)", file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main())
