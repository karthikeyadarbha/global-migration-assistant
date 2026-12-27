"""python -m app.data.load --actor <name> [--dry-run] [--folder data/baseline]"""

import argparse
import os
import sys

from sqlalchemy.exc import SQLAlchemyError

from app.data.audit import acting_as
from app.data.load.apply import LOADER_PREFIX, apply
from app.data.load.read import LoadError, read_all
from app.data.session import make_session_factory


def _name(value: str) -> str:
    if not value.strip():
        raise argparse.ArgumentTypeError("the actor needs a name")
    return value.strip()


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m app.data.load")
    parser.add_argument("--actor", required=True, type=_name, help="your name")
    parser.add_argument("--folder", default="data/baseline")
    parser.add_argument(
        "--dry-run", action="store_true", help="report only, write nothing"
    )
    args = parser.parse_args(argv)

    try:
        data = read_all(args.folder)  # everything is checked before connecting
    except LoadError as error:
        print(error, file=sys.stderr)
        return 1
    if not os.environ.get("DATABASE_URL"):
        print("DATABASE_URL is not set", file=sys.stderr)
        return 1

    try:
        # Closing the session without a commit rolls everything back.
        with make_session_factory()() as session:
            with acting_as(LOADER_PREFIX + args.actor):
                report = apply(session, data)
                if args.dry_run:
                    session.rollback()
                else:
                    session.commit()
    except (SQLAlchemyError, ValueError) as error:
        print(f"Nothing was written.\n{error}", file=sys.stderr)
        return 1

    print(report)
    if args.dry_run:
        print("Dry run: nothing was written.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
