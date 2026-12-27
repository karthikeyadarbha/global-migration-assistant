"""The real data files read cleanly and hold what the design expects."""

from pathlib import Path

import pytest

from app.data.load.read import read_all

BASELINE = Path(__file__).resolve().parents[2] / "data" / "baseline"


@pytest.fixture(scope="module")
def data():
    return read_all(BASELINE)  # raises LoadError, listing every problem


@pytest.mark.parametrize(
    "name, count",
    [
        ("destinations", 23),
        ("money_figures", 138),
        ("it_domains", 115),
        ("role_tracks", 4),
        ("notes", 169),
        ("terms", 17),
        ("exchange_rates", 15),
    ],
)
def test_row_count(data, name, count):
    assert len(getattr(data, name)) == count


def test_money_currency_is_inr_or_blank(data):
    assert {row.currency for row in data.money_figures} <= {"INR", None}


def test_every_destination_currency_has_a_rate(data):
    rates = {row.currency for row in data.exchange_rates}
    # The rupee is the base, so it has no rate row.
    assert {row.currency for row in data.destinations} - {"INR"} <= rates
