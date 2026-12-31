"""Who is signed in, forged-request protection and the sign-in attempt limit."""

import secrets
import threading
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone

from fastapi import HTTPException, Request
from sqlalchemy import select
from starlette.datastructures import FormData

from app.data.models_ops import AccessKey
from app.review.keys import ROLES, hash_key

SESSION_LENGTH = timedelta(hours=12)
ATTEMPT_WINDOW = timedelta(minutes=15)
ATTEMPT_LIMIT = 5
# A visitor without a key, let in by the "Try the beta" button.
GUEST_ID = 0
QUESTION_WINDOW = timedelta(hours=1)


class NotSignedIn(Exception):
    pass


@dataclass(frozen=True)
class Member:
    """Somebody signed in with a current key."""

    access_key_id: int
    name: str
    role: str

    @property
    def is_guest(self) -> bool:
        return self.access_key_id == GUEST_ID


# A guest sees what a tester sees, and no more.
GUEST = Member(GUEST_ID, "Guest", "tester")


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _usable(key: AccessKey | None) -> Member | None:
    """A current key of a known role, or nothing."""
    if (
        key is None
        or key.role not in ROLES
        or key.revoked_at is not None
        or key.expires_at <= _now()
    ):
        return None
    return Member(key.access_key_id, key.name, key.role)


def address(request: Request) -> str:
    """The visitor's address. Behind a proxy on this machine, the web server
    takes it from the proxy's header; it ignores the header from anyone else."""
    return request.client.host if request.client else "unknown"


def _allowed(request: Request, member: Member | None) -> Member | None:
    """The public copy of the app lets no reviewer in, whatever the key."""
    if member and member.role == "reviewer" and not request.app.state.reviewers:
        return None
    return member


def member_for_key(request: Request, key: str) -> Member | None:
    query = select(AccessKey).where(AccessKey.key_hash == hash_key(key))
    with request.app.state.sessions() as session:
        return _allowed(request, _usable(session.scalars(query).first()))


def sign_in(request: Request, member: Member) -> None:
    request.session.clear()
    request.session["access_key_id"] = member.access_key_id
    request.session["signed_in_at"] = _now().timestamp()


def sign_in_guest(request: Request) -> None:
    request.session.clear()
    request.session["guest"] = True
    request.session["signed_in_at"] = _now().timestamp()


def require_member(request: Request) -> Member:
    """Whoever is signed in, checked against the database on every request."""
    key_id = request.session.get("access_key_id")
    signed_in_at = request.session.get("signed_in_at")
    member = None
    # Checked here: a cookie's own age is renewed by activity.
    if signed_in_at:
        if _now().timestamp() - signed_in_at < SESSION_LENGTH.total_seconds():
            if key_id:
                with request.app.state.sessions() as session:
                    member = _allowed(
                        request, _usable(session.get(AccessKey, key_id)))
            # Asked every time, so switching guests off ends their visits.
            elif request.session.get("guest") and request.app.state.guests:
                member = GUEST
    if member is None:
        request.session.clear()
        raise NotSignedIn()
    request.state.member = member
    return member


def require_reviewer(request: Request) -> Member:
    """A signed-in reviewer. A tester is refused, and stays signed in."""
    member = require_member(request)
    if member.role != "reviewer":
        raise HTTPException(403, "This page is for reviewers only.")
    return member


def csrf_token(request: Request) -> str:
    return request.session.setdefault("csrf_token", secrets.token_urlsafe(32))


async def checked_form(request: Request) -> FormData:
    """The posted form, refused unless it carries this session's token."""
    form = await request.form()
    expected = request.session.get("csrf_token")
    given = form.get("csrf_token")
    if not (
        expected
        and isinstance(given, str)
        and secrets.compare_digest(given.encode(), expected.encode())
    ):
        raise HTTPException(403, "This form has expired. Reload the page and try again.")
    return form


class AttemptLimit:
    """Tries per address, in memory: enough for one server process.

    Used for wrong keys and for guests' questions.
    """

    def __init__(self, limit: int | None = None, window: timedelta | None = None):
        self._limit = limit
        self._window = window
        self._tries: dict[str, list[datetime]] = {}
        self._lock = threading.Lock()

    def start(self, address: str) -> datetime | None:
        """Count an attempt before the key is checked, or refuse it."""
        now = _now()
        with self._lock:
            recent = [t for t in self._tries.get(address, [])
                      if now - t < (self._window or ATTEMPT_WINDOW)]
            self._tries[address] = recent
            if len(recent) >= (self._limit or ATTEMPT_LIMIT):
                return None
            recent.append(now)
            return now

    def spent(self, address: str) -> bool:
        """Whether the address has none left. Counts nothing."""
        now = _now()
        with self._lock:
            return sum(now - t < (self._window or ATTEMPT_WINDOW)
                       for t in self._tries.get(address, [])) >= (
                self._limit or ATTEMPT_LIMIT)

    def succeeded(self, address: str, attempt: datetime) -> None:
        with self._lock:
            if attempt in self._tries.get(address, []):
                self._tries[address].remove(attempt)
