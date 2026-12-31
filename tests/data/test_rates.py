"""Daily exchange rates."""

from datetime import date
from decimal import Decimal

import pytest
from sqlalchemy import select

from app.core import facts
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
