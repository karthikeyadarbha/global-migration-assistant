"""Daily exchange rates."""

from datetime import date
from decimal import Decimal

import pytest
from sqlalchemy import select

from app.core import context, facts
from app.data import rates
from app.data.models_reference import ExchangeRate

FEED = b"""<?xml version="1.0"?><Envelope><Cube><Cube time='2026-12-31'>
<Cube currency='USD' rate='1.25'/><Cube currency='INR' rate='100'/>
<Cube currency='GBP' rate='0.8'/><Cube currency='CHF' rate='0.1'/>
</Cube></Cube></Envelope>"""


@pytest.fixture(autouse=True)
def audit_log_on(monkeypatch):
    monkeypatch.setenv("AUDIT_LOG", "on")


@pytest.fixture
def stored(session, reference):
    source_id = rates.rules.find_or_add_source(
        session, "https://example.org/r", "Someone", "other web page").source_id
    for currency, value in (("EUR", "98"), ("GBP", "118"), ("AED", "21"),
                            ("TWD", "2.79"), ("CHF", "106")):
        session.add(ExchangeRate(
            currency=currency, rate_date=date(2026, 12, 20),
            inr_per_unit=Decimal(value), provider="file", source_id=source_id))
    session.commit()


def test_newer_rates_are_added_once_and_used(session_factory, stored):
    assert rates.refresh(session_factory, lambda: FEED) == ["AED", "EUR", "GBP"]
    assert rates.refresh(session_factory, lambda: FEED) == []
    with session_factory() as session:
        now = facts.exchange_rates(session)
        assert now["EUR"] == (Decimal("100"), date(2026, 12, 31))
        assert now["GBP"][0] == Decimal("125")
        assert now["AED"][0] == Decimal("21.783526")  # 80 a dollar
        # Not published, and a jump too large to believe: both stay.
        assert now["TWD"][0] == Decimal("2.79")
        assert now["CHF"][0] == Decimal("106")
        # The old rates are kept beside the new.
        assert len(session.scalars(select(ExchangeRate)).all()) == 8


@pytest.mark.parametrize("feed", [b"<html>busy</html>", b"not xml"])
def test_a_bad_reply_changes_nothing(session_factory, stored, feed):
    assert rates.refresh(session_factory, lambda: feed) == []


def test_no_connection_changes_nothing(session_factory, stored):
    def fail():
        raise OSError("offline")

    assert rates.refresh(session_factory, fail) == []


HISTORY = b"""<?xml version="1.0"?><Envelope><Cube>
<Cube time='2026-12-31'><Cube currency='USD' rate='1.25'/><Cube currency='INR' rate='100'/><Cube currency='GBP' rate='0.8'/></Cube>
<Cube time='2026-01-05'><Cube currency='USD' rate='1.25'/><Cube currency='INR' rate='99'/><Cube currency='GBP' rate='0.9'/></Cube>
<Cube time='2026-01-02'><Cube currency='USD' rate='1.25'/><Cube currency='INR' rate='96'/><Cube currency='GBP' rate='0.8'/></Cube>
<Cube time='2022-01-03'><Cube currency='USD' rate='1.25'/><Cube currency='INR' rate='80'/><Cube currency='GBP' rate='0.8'/></Cube>
<Cube time='2019-01-02'><Cube currency='USD' rate='1.25'/><Cube currency='INR' rate='70'/><Cube currency='GBP' rate='0.8'/></Cube>
</Cube></Envelope>"""


def test_the_first_rates_of_each_month_are_added_once(session, stored):
    # Three months within six years, for EUR, GBP and the pegged dirham.
    assert rates.history(session, HISTORY) == 9
    assert rates.history(session, HISTORY) == 0
    days = {r.rate_date for r in facts.rate_rows(session, "GBP")}
    assert days == {date(2022, 1, 3), date(2026, 1, 2), date(2026, 12, 20),
                    date(2026, 12, 31)}
    # The newest rate is still the one used for converting.
    assert facts.exchange_rates(session)["GBP"][1] == date(2026, 12, 31)


def test_a_rate_trend_is_worked_out_by_code(session, stored):
    rates.history(session, HISTORY)
    packet = context.build(
        session, None, "Has the pound done well against the rupee lately?")
    assert packet.status == "facts"
    assert packet.message == (
        "1 GBP cost ₹125.0 on 31 December 2026. A year earlier, on 2 January "
        "2026, it cost ₹120.0: up 4.2% since then. Five years earlier, on 3 "
        "January 2022, it cost ₹100.0: up 25.0% since then. This is what "
        "happened, not a forecast.")
    assert len(packet.items) == 3
    assert "not yet verified" not in " ".join(i.label for i in packet.items)


def test_without_past_rates_the_trend_is_declined_as_before(session, stored):
    packet = context.build(
        session, None, "Has the pound done well against the rupee lately?")
    assert packet.status == "no_model"
