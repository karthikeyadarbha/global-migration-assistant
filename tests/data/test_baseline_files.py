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
