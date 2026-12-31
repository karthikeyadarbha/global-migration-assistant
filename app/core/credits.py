"""Whose pages the facts now on show came from."""

from dataclasses import dataclass

from sqlalchemy.orm import Session

from app.core import facts
from app.data import rates
from app.data.models_reference import Source

_OGL = "https://www.nationalarchives.gov.uk/doc/open-government-licence/version/3/"
# Wording asked for by the sites that allow reuse, keyed by a part of the address.
_TERMS = (
    ("gov.uk/", "Contains public sector information licensed under the Open "
                "Government Licence v3.0. Summarised here.", _OGL),
    ("homeaffairs.gov.au/", "© Commonwealth of Australia. Licensed under CC BY "
                            "3.0 Australia. Summarised here.",
     "https://creativecommons.org/licenses/by/3.0/au/"),
    ("ind.nl/", "Source: Immigration and Naturalisation Service (IND). "
                "Summarised here.", "https://ind.nl/en/proclaimer"),
    ("ecb.europa.eu/", "Exchange rates: European Central Bank euro reference "
                       "rates, free of charge on its website. Rupee rates are "
                       "calculated from them.", rates.FEED),
    ("goldcard.nat.gov.tw/", "Source: Taiwan Employment Gold Card Office. "
                             "Summarised here.",
     "https://goldcard.nat.gov.tw/en/legal/open-government-declaration/"),
)


@dataclass(frozen=True)
class Credit:
    owner: str
    links: tuple[str, ...]  # web pages only
    terms: tuple[tuple[str, str], ...]  # (wording, address of the licence)


def _evidence(session: Session):
    """The evidence behind every fact a tester can be shown."""
    for role in facts.role_tracks(session):
        yield role.evidence
    for note in facts.general_notes(session):
        yield note.evidence
    for place in facts.destinations(session):
        found = facts.destination_facts(session, place.destination_id)
        for items in (found.money, found.baseline_money, found.notes,
                      found.domains, found.citizenship):
            yield from (item.evidence for item in items)
        for route in found.routes:
            yield route.evidence
            yield from (need.evidence for need in route.requirements)


# A source with no web page has only the name of whoever holds the file, which
# may be a person's. It is not published.
UNPUBLISHED = "A document that is not published online"


def credits(session: Session) -> list[Credit]:
    owners: dict[str, set[str]] = {}
    for rate in facts.latest_rates(session).values():
        source = session.get(Source, rate.source_id)
        if source.link == rates.FEED:
            owners.setdefault(source.owner, set()).add(source.link)
    for evidence in _evidence(session):
        owner = evidence.owner if evidence.clickable else UNPUBLISHED
        links = owners.setdefault(owner, set())
        if evidence.clickable:
            links.add(evidence.link)
    return [
        Credit(owner, tuple(sorted(links)), tuple(
            (says, licence) for part, says, licence in _TERMS
            if any(part in link for link in links)))
        for owner, links in sorted(owners.items())
    ]
