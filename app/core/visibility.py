"""What an invited tester may see, and the words that go with it.

The rules are in docs/tester-screens-design.md. Anything a tester reads goes
through describe(), by way of app/core/facts.py.
"""

from dataclasses import dataclass
from datetime import date

from app.data.base import FactColumns
from app.data.models_facts import Citizenship, Note, RouteRequirement, VisaRoute

_VISA_TABLES = (VisaRoute, RouteRequirement, Citizenship)


@dataclass(frozen=True)
class Shown:
    label: str
    warnings: tuple[str, ...] = ()


def is_web_link(link: str) -> bool:
    return link.lower().startswith(("http://", "https://"))


def _is_visa_like(row: FactColumns) -> bool:
    if isinstance(row, Note):
        return row.states_visa_rule is True
    return isinstance(row, _VISA_TABLES)


def describe(row: FactColumns, source_link: str, today: date) -> Shown | None:
    """None if the record is hidden, else its label and warnings."""
    if row.superseded_at is not None:
        return None
    # An unmarked note might state a visa rule, so nobody has cleared it.
    if isinstance(row, Note) and row.states_visa_rule is None:
        return None
    if row.status == "verified":
        stale = row.review_due is not None and row.review_due < today
        return Shown(
            f"verified, checked on {row.checked_on}",
            ("may be out of date",) if stale else (),
        )
    if row.status == "under_review":
        # checked_on is set only if it was verified before.
        return Shown("being rechecked") if row.checked_on else None
    if row.status == "unverified" and not _is_visa_like(row):
        return Shown(
            "not yet verified" if is_web_link(source_link)
            else "from PDF, not yet verified"
        )
    return None  # rejected, an unverified visa fact, or a status not known here
