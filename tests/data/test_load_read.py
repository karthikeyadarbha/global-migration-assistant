"""Reading the baseline CSV files. No database is involved."""

import shutil
from datetime import date
from decimal import Decimal
from pathlib import Path

import pytest

from app.data.load.read import LoadError, read_all

FIXTURES = Path(__file__).parent / "fixtures" / "baseline"


@pytest.fixture
def folder(tmp_path):
    return shutil.copytree(FIXTURES, tmp_path / "baseline")


def edit(folder, name, old, new):
    """Replace the first occurrence of old in one file; return its line."""
    path = folder / name
    text = path.read_text(encoding="utf-8")
    assert old in text, f"{old!r} is not in {name}"
    path.write_text(text.replace(old, new, 1), encoding="utf-8")
    return text[: text.index(old)].count("\n") + 1


def problems(folder):
    with pytest.raises(LoadError) as error:
        read_all(folder)
    return error.value.problems


# 1
def test_valid_set_reads_with_counts_and_types():
    data = read_all(FIXTURES)
    counts = {name: len(rows) for name, rows in vars(data).items()}
    assert counts == dict(
        sources=1, countries=2, destinations=2, household_profiles=1,
        exchange_rates=1, terms=2, role_tracks=1, it_domains=1,
        money_figures=2, notes=3,
    )
    gross, tax = data.money_figures
    assert (gross.low, gross.high) == (Decimal("1000000"), Decimal("1340000"))
    assert (gross.rate_date, gross.flag) == (date(2026, 12, 20), None)
    assert (tax.currency, tax.rate_date, tax.flag) == (None, None, "Made-up flag")
    safety, insurance, schools = data.notes
    assert safety.safety_score == Decimal("7.5")
    assert [n.states_visa_rule for n in data.notes] == [False, True, None]
    assert (schools.dest_key, schools.named_dest_keys) == (None, ("ta", "hb"))
    assert insurance.safety_score is None
    assert [d.is_baseline for d in data.destinations] == [False, True]
    assert data.terms[1].dest_key is None
    assert data.household_profiles[0].adults == 2
    assert (schools.file, schools.line) == ("notes.csv", 4)


def test_line_number_is_where_a_multi_line_row_starts(folder):
    edit(folder, "notes.csv", "Made-up insurance note.", '"Two\nlines."')
    assert [note.line for note in read_all(folder).notes] == [2, 3, 5]


def test_byte_order_mark_and_blank_rows_are_accepted(folder):
    path = folder / "countries.csv"
    path.write_text(path.read_text() + ",\n\n", encoding="utf-8-sig")
    assert len(read_all(folder).countries) == 2


# 2
def test_missing_file_is_reported(folder):
    (folder / "terms.csv").unlink()
    assert problems(folder) == ["terms.csv: file not found"]


def test_missing_column_is_reported(folder):
    edit(folder, "countries.csv", "country_code,name", "country_code,title")
    assert problems(folder) == [
        "countries.csv:1: missing column 'name'",
        "countries.csv:1: unknown column 'title'",
    ]


# 3
@pytest.mark.parametrize(
    "name, old, new, expected",
    [
        ("money_figures.csv", "1340000", "13,40", "has 14 values"),
        ("money_figures.csv", "1340000", "lots", "bad number 'lots'"),
        ("money_figures.csv", "1340000", "NaN", "bad number 'NaN'"),
        ("money_figures.csv", "1340000", "1340000.005", "more than 2 decimal"),
        ("money_figures.csv", "gross_pay", "bonus", "'bonus' is not one of"),
        ("money_figures.csv", "per_year", "once", "gross_pay needs unit per_year"),
        ("money_figures.csv", ",XAD,", ",,", "gross_pay needs a currency"),
        ("exchange_rates.csv", "2026-12-20", "20/12/2026", "bad date"),
        ("notes.csv", "healthcare_insurance", "food", "'food' is not one of"),
        ("notes.csv", ",yes,", ",maybe,", "'maybe' is not one of yes, no"),
        ("notes.csv", "note-ta-insurance,ta,", "note-ta-insurance,,", "needs a dest_key"),
        ("destinations.csv", ",country,no", ",region,no", "'region' is not one of"),
        ("household_profiles.csv", "family,1", "family,one", "bad whole number"),
        ("countries.csv", "Testland", "", "name is blank"),
    ],
)
def test_bad_value_is_reported_with_file_and_line(folder, name, old, new, expected):
    line = edit(folder, name, old, new)
    (message,) = problems(folder)
    assert message.startswith(f"{name}:{line}: ")
    assert expected in message


# 4
@pytest.mark.parametrize(
    "name, old, new, expected",
    [
        ("it_domains.csv", ",ta,", ",zz,", "unknown dest_key 'zz'"),
        ("money_figures.csv", ",family,", ",nobody,", "unknown profile_key 'nobody'"),
        ("role_tracks.csv", "example.org/report", "example.org/other", "unknown source_link"),
        ("notes.csv", "ta;hb", "ta;zz", "unknown named_dest_keys 'zz'"),
        ("destinations.csv", ",XA,", ",XZ,", "unknown country_code 'XZ'"),
    ],
)
def test_unknown_reference_is_reported(folder, name, old, new, expected):
    edit(folder, name, old, new)
    (message,) = problems(folder)
    assert message.startswith(f"{name}:")
    assert expected in message


# 5
def test_low_above_high_is_reported(folder):
    edit(folder, "money_figures.csv", "1000000,1340000", "1340000,1000000")
    assert problems(folder) == [
        "money_figures.csv:2: low 1340000 is above high 1000000"
    ]


@pytest.mark.parametrize("score", ["-1", "10.5"])
def test_score_outside_range_is_reported(folder, score):
    edit(folder, "notes.csv", ",7.5,", f",{score},")
    assert problems(folder) == [
        f"notes.csv:2: safety_score {score} is outside 0-10"
    ]


# 6
@pytest.mark.parametrize(
    "name, expected",
    [
        ("it_domains.csv", "it_domains.csv:3: repeats record_key of line 2"),
        ("destinations.csv", "destinations.csv:4: repeats dest_key of line 2"),
    ],
)
def test_repeated_key_is_reported(folder, name, expected):
    path = folder / name
    first_row = path.read_text().splitlines()[1]
    path.write_text(path.read_text() + first_row + "\n")
    assert expected in problems(folder)


# 7
def test_every_mistake_is_reported_at_once(folder):
    edit(folder, "destinations.csv", ",country,no", ",region,no")
    edit(folder, "money_figures.csv", "1340000", "lots")
    edit(folder, "notes.csv", ",7.5,", ",11,")
    # The bad destination row must not also make its dest_key look unknown.
    found = problems(folder)
    assert [message.split(" ")[0] for message in found] == [
        "destinations.csv:2:", "money_figures.csv:2:", "notes.csv:2:",
    ]
