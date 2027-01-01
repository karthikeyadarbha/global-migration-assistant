"""Today's exchange rates, from the European Central Bank's reference rates.

Run once with: python -m app.data.rates
The app does the same by itself when RATE_UPDATES=on. Nothing about any user
is sent. If the rates cannot be fetched, the last stored ones stay in use.

The bank publishes against the euro, so the rupee rates are calculated. It has
no dirham (taken from the dollar, to which it is pegged) and no Taiwan dollar,
which keeps its stored rate and date.
"""

import logging
import sys
import ssl
import threading
import urllib.request
import xml.etree.ElementTree as ElementTree
from datetime import date
from decimal import Decimal

import truststore
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.data.audit import acting_as
from app.data.models_reference import ExchangeRate
from app.data.session import make_engine, make_session_factory
from app.review import rules

FEED = "https://www.ecb.europa.eu/stats/eurofxref/eurofxref-daily.xml"
OWNER = "European Central Bank"
PROVIDER = f"{OWNER}, calculated via the euro"
PEGGED = f"{OWNER} US dollar rate and the dirham peg"
AED_PER_USD = Decimal("3.6725")
# A rate that moves this far at once is more likely a fault than a market.
LARGEST_CHANGE = Decimal("0.2")
HISTORY = "https://www.ecb.europa.eu/stats/eurofxref/eurofxref-hist.xml"
# Enough to look back five years.
HISTORY_YEARS = 6
EVERY_SECONDS = 6 * 60 * 60  # the bank publishes once each working day
_ACTOR = "exchange rate update"

log = logging.getLogger(__name__)


def fetch(url: str = FEED, limit: int = 100_000) -> bytes:
    request = urllib.request.Request(url, headers={"User-Agent": "rates"})
    # The operating system's trusted certificates: Python's own list on a Mac
    # can lack a newer root that the bank uses.
    trusted = truststore.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
    with urllib.request.urlopen(request, timeout=60, context=trusted) as reply:
        return reply.read(limit)


def parse(feed: bytes) -> tuple[date, dict[str, Decimal]]:
    """The date, and units of each currency per euro."""
    day, per_euro = None, {"EUR": Decimal(1)}
    for element in ElementTree.fromstring(feed).iter():
        if "time" in element.attrib:
            day = date.fromisoformat(element.attrib["time"])
        elif "currency" in element.attrib:
            per_euro[element.attrib["currency"]] = Decimal(element.attrib["rate"])
    if day is None or any(v <= 0 for v in per_euro.values()) or (
            "INR" not in per_euro or "USD" not in per_euro):
        raise ValueError("The feed is not the list of rates expected.")
    return day, per_euro


def update(session: Session, feed: bytes) -> list[str]:
    """Add a dated rate for each currency already stored. No commit."""
    day, per_euro = parse(feed)
    newest = {}
    for row in session.scalars(select(ExchangeRate).order_by(
            ExchangeRate.rate_date, ExchangeRate.exchange_rate_id)):
        newest[row.currency] = row
    added = []
    with acting_as(_ACTOR):
        source_id = None
        for currency, last in sorted(newest.items()):
            if (found := _rupees(currency, per_euro)) is None:
                continue
            rate, provider = found
            if last.rate_date >= day:
                continue
            if abs(rate - last.inr_per_unit) > last.inr_per_unit * LARGEST_CHANGE:
                log.warning("rate for %s not stored: it moved too far", currency)
                continue
            source_id = source_id or rules.find_or_add_source(
                session, FEED, OWNER, "other web page").source_id
            session.add(ExchangeRate(
                currency=currency, rate_date=day, inr_per_unit=rate,
                provider=provider, source_id=source_id))
            added.append(currency)
        session.flush()
    return added


def parse_history(feed: bytes) -> list[tuple[date, dict[str, Decimal]]]:
    """Each day in the bank's history, oldest first, as parse() gives one."""
    days = []
    for element in ElementTree.fromstring(feed).iter():
        if "time" in element.attrib:
            days.append((date.fromisoformat(element.attrib["time"]),
                         {"EUR": Decimal(1)}))
        elif "currency" in element.attrib and days:
            days[-1][1][element.attrib["currency"]] = Decimal(
                element.attrib["rate"])
    return sorted(days, key=lambda d: d[0])


def history(session: Session, feed: bytes) -> int:
    """Add the first published rates of each month, for currencies already
    stored. Safe to run again. No commit."""
    days = [d for d in parse_history(feed)
            if "INR" in d[1] and "USD" in d[1]
            and all(v > 0 for v in d[1].values())]
    if not days:
        raise ValueError("The feed is not the history of rates expected.")
    first_year = days[-1][0].year - HISTORY_YEARS
    monthly = {}
    for day, per_euro in days:
        if day.year >= first_year:
            monthly.setdefault((day.year, day.month), (day, per_euro))
    stored = session.execute(
        select(ExchangeRate.currency, ExchangeRate.rate_date)).all()
    have = {(currency, day) for currency, day in stored}
    added = 0
    with acting_as(_ACTOR):
        source_id = rules.find_or_add_source(
            session, HISTORY, OWNER, "other web page").source_id
        for day, per_euro in monthly.values():
            for currency in sorted({c for c, _ in stored}):
                found = _rupees(currency, per_euro)
                if found is None or (currency, day) in have:
                    continue
                session.add(ExchangeRate(
                    currency=currency, rate_date=day, inr_per_unit=found[0],
                    provider=found[1], source_id=source_id))
                added += 1
        session.flush()
    return added


def _rupees(currency: str, per_euro) -> tuple[Decimal, str] | None:
    """Rupees for one unit and who says so, if the feed can tell."""
    rupees = per_euro["INR"]
    if currency == "AED":
        rate, provider = rupees / per_euro["USD"] / AED_PER_USD, PEGGED
    elif currency in per_euro:
        rate, provider = rupees / per_euro[currency], PROVIDER
    else:
        return None
    return rate.quantize(Decimal("0.000001")), provider


def refresh(sessions, get=fetch) -> list[str]:
    """Fetch and store, leaving things as they are on any failure."""
    try:
        feed = get()
        with sessions() as session:
            added = update(session, feed)
            session.commit()
        return added
    except Exception as error:
        log.warning("exchange rates not updated: %s", type(error).__name__)
        return []


def keep_updated(sessions, every: float = EVERY_SECONDS) -> threading.Event:
    """Refresh now and then regularly, until the returned event is set."""
    stop = threading.Event()

    def run():
        while not stop.is_set():
            refresh(sessions)
            stop.wait(every)

    threading.Thread(target=run, daemon=True, name="exchange-rates").start()
    return stop


def main() -> None:
    logging.basicConfig()
    sessions = make_session_factory(make_engine())
    if "--history" in sys.argv[1:]:
        with sessions() as session:
            count = history(session, fetch(HISTORY, 30_000_000))
            session.commit()
        print(f"Added {count} past rates.")
        return
    added = refresh(sessions)
    print(f"New rates for: {', '.join(added)}" if added else "No new rates.")


if __name__ == "__main__":
    main()
