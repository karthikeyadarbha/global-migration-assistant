"""python -m app.review.keys issue|list|revoke

Invite keys for the portal. A key is printed once; only its hash is stored.
"""

import argparse
import getpass
import hashlib
import os
import secrets
import sys
from datetime import datetime, timedelta, timezone

from sqlalchemy import select
from sqlalchemy.exc import SQLAlchemyError

from app.data.audit import acting_as
from app.data.load.apply import LOADER_PREFIX
from app.data.models_ops import AccessKey
from app.data.session import make_session_factory

ROLES = ("reviewer", "tester")


def hash_key(key: str) -> str:
    return hashlib.sha256(key.encode()).hexdigest()


def _name(value: str) -> str:
    value = value.strip()
    if not value or value.lower().startswith(LOADER_PREFIX):
        raise argparse.ArgumentTypeError(
            f'a name cannot be blank or start with "{LOADER_PREFIX}"'
        )
    return value


def _days(value: str) -> int:
    days = int(value)
    if not 0 < days <= 366:
        raise argparse.ArgumentTypeError("choose 1 to 366 days")
    return days


def _issue(session, args) -> int:
    key = secrets.token_urlsafe(32)
    row = AccessKey(
        name=args.name,
        role=args.role,
        key_hash=hash_key(key),
        expires_at=datetime.now(timezone.utc) + timedelta(days=args.days),
    )
    session.add(row)
    session.commit()
    print(f"Key {row.access_key_id} for {row.name} ({row.role}), "
          f"valid until {row.expires_at:%Y-%m-%d}. It is shown only now:")
    print(key)
    return 0


def _list(session, args) -> int:
    now = datetime.now(timezone.utc)
    print(f"{'id':>4}  {'role':<9}{'expires':<12}{'state':<9}name")
    for row in session.scalars(select(AccessKey).order_by(AccessKey.access_key_id)):
        state = ("revoked" if row.revoked_at
                 else "expired" if row.expires_at <= now else "current")
        print(f"{row.access_key_id:>4}  {row.role:<9}"
              f"{row.expires_at:%Y-%m-%d}  {state:<9}{row.name}")
    return 0


def _revoke(session, args) -> int:
    row = session.get(AccessKey, args.id)
    if row is None:
        print(f"There is no key {args.id}.", file=sys.stderr)
        return 1
    if row.revoked_at is None:
        row.revoked_at = datetime.now(timezone.utc)
        session.commit()
    print(f"Key {row.access_key_id} for {row.name} is revoked.")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m app.review.keys")
    commands = parser.add_subparsers(required=True)
    issue = commands.add_parser("issue", help="make a key and print it once")
    issue.add_argument("--name", required=True, type=_name)
    issue.add_argument("--role", required=True, choices=ROLES)
    issue.add_argument("--days", type=_days, default=90)
    issue.set_defaults(run=_issue)
    commands.add_parser("list", help="show keys, never their value").set_defaults(
        run=_list
    )
    revoke = commands.add_parser("revoke", help="stop a key working")
    revoke.add_argument("--id", required=True, type=int)
    revoke.set_defaults(run=_revoke)
    args = parser.parse_args(argv)

    if not os.environ.get("DATABASE_URL"):
        print("DATABASE_URL is not set", file=sys.stderr)
        return 1
    try:
        with make_session_factory()() as session:
            with acting_as(f"cli:{getpass.getuser()}"):
                return args.run(session, args)
    except SQLAlchemyError as error:
        print(f"Nothing was written.\n{error}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
