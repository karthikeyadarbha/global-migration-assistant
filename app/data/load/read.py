"""Read and check the baseline CSV files. Nothing here touches the database."""

import csv
from dataclasses import dataclass, fields
from datetime import date
from decimal import Decimal, InvalidOperation
from pathlib import Path

KINDS = ("country", "city")
COVERAGE = ("verified", "unverified", "not_covered")
# Each measure has one unit.
MEASURE_UNITS = {
    "gross_pay": "per_year",
    "tax_rate": "percent",
    "take_home": "per_month",
    "savings": "per_month",
    "upfront_cash": "once",
    "total_cash": "once",
}
# Family essentials are the only notes that need no destination.
ESSENTIAL_TOPICS = (
    "schools", "spouse_work", "housing", "driving",
    "tax_compliance", "parents", "documents", "weather_diet",
)
TOPICS = (
    "safety", "healthcare_insurance", "healthcare_cost_wait",
    "healthcare_doctors", "healthcare_medicines", "healthcare_language",
    "healthcare_hospitality", *ESSENTIAL_TOPICS,
)


@dataclass(frozen=True)
class Row:
    file: str
    line: int


@dataclass(frozen=True)
class SourceRow(Row):
    link: str
    type: str
    owner: str
    check_frequency: str


@dataclass(frozen=True)
class CountryRow(Row):
    country_code: str
    name: str


@dataclass(frozen=True)
class DestinationRow(Row):
    dest_key: str
    country_code: str
    name: str
    kind: str
    is_baseline: bool
    coverage_status: str
    currency: str


@dataclass(frozen=True)
class HouseholdProfileRow(Row):
    profile_key: str
    earners: int
    adults: int
    children: int
    housing: str
    schooling: str


@dataclass(frozen=True)
class ExchangeRateRow(Row):
    currency: str
    rate_date: date
    inr_per_unit: Decimal
    provider: str
    source_link: str


@dataclass(frozen=True)
class TermRow(Row):
    concept: str
    word: str
    dest_key: str | None


@dataclass(frozen=True)
class RoleTrackRow(Row):
    record_key: str
    name: str
    role_group: str
    source_link: str
    source_locator: str
    as_of: date


@dataclass(frozen=True)
class ItDomainRow(Row):
    record_key: str
    dest_key: str
    name: str
    list_order: int
    source_link: str
    source_locator: str
    as_of: date


@dataclass(frozen=True)
class MoneyFigureRow(Row):
    record_key: str
    dest_key: str
    profile_key: str
    measure: str
    low: Decimal
    high: Decimal
    unit: str
    currency: str | None
    rate_date: date | None
    flag: str | None
    source_link: str
    source_locator: str
    as_of: date


@dataclass(frozen=True)
class NoteRow(Row):
    record_key: str
    dest_key: str | None
    topic: str
    text: str
    safety_score: Decimal | None
    states_visa_rule: bool | None
    named_dest_keys: tuple[str, ...]
    source_link: str
    source_locator: str
    as_of: date


@dataclass(frozen=True)
class Baseline:
    sources: tuple[SourceRow, ...]
    countries: tuple[CountryRow, ...]
    destinations: tuple[DestinationRow, ...]
    household_profiles: tuple[HouseholdProfileRow, ...]
    exchange_rates: tuple[ExchangeRateRow, ...]
    terms: tuple[TermRow, ...]
    role_tracks: tuple[RoleTrackRow, ...]
    it_domains: tuple[ItDomainRow, ...]
    money_figures: tuple[MoneyFigureRow, ...]
    notes: tuple[NoteRow, ...]


class LoadError(Exception):
    """Every problem found in the files, one "file:line: message" each."""

    def __init__(self, problems: list[str]):
        self.problems = problems
        super().__init__("\n".join(problems))


# Converters take a non-blank string and raise ValueError with the message.


def _text(value):
    return value


def _date(value):
    try:
        return date.fromisoformat(value)
    except ValueError:
        raise ValueError(f"bad date '{value}', use YYYY-MM-DD") from None


def _whole(value):
    if not (value.isascii() and value.isdigit()):
        raise ValueError(f"bad whole number '{value}'")
    return int(value)


def _decimal(places):
    """A number with no more decimal places than the database column keeps."""

    def convert(value):
        try:
            number = Decimal(value)
        except InvalidOperation:
            number = None
        if number is None or not number.is_finite():
            raise ValueError(f"bad number '{value}'")
        if number != round(number, places):
            raise ValueError(f"'{value}' has more than {places} decimal places")
        return number

    return convert


def _one_of(*allowed):
    def convert(value):
        if value not in allowed:
            raise ValueError(f"'{value}' is not one of {', '.join(allowed)}")
        return value

    return convert


def _yes_no(value):
    return _one_of("yes", "no")(value) == "yes"


def _code(length):
    def convert(value):
        if not (len(value) == length and value.isascii() and value.isalpha()
                and value.isupper()):
            raise ValueError(f"'{value}' is not {length} capital letters")
        return value

    return convert


def _keys(value):
    return tuple(part.strip() for part in value.split(";") if part.strip())


_SOURCE = {"source_link": _text, "source_locator": _text, "as_of": _date}

# file name -> (record class, columns in order, {optional column: blank value})
_FILES = {
    "sources": (SourceRow, dict(
        link=_text, type=_text, owner=_text, check_frequency=_text,
    ), {}),
    "countries": (CountryRow, dict(country_code=_code(2), name=_text), {}),
    "destinations": (DestinationRow, dict(
        dest_key=_text, country_code=_text, name=_text, kind=_one_of(*KINDS),
        is_baseline=_yes_no, coverage_status=_one_of(*COVERAGE), currency=_code(3),
    ), {}),
    "household_profiles": (HouseholdProfileRow, dict(
        profile_key=_text, earners=_whole, adults=_whole, children=_whole,
        housing=_text, schooling=_text,
    ), {}),
    "exchange_rates": (ExchangeRateRow, dict(
        currency=_code(3), rate_date=_date, inr_per_unit=_decimal(6),
        provider=_text, source_link=_text,
    ), {}),
    "terms": (TermRow, dict(concept=_text, word=_text, dest_key=_text),
              {"dest_key": None}),
    "role_tracks": (RoleTrackRow, dict(
        record_key=_text, name=_text, role_group=_text, **_SOURCE,
    ), {}),
    "it_domains": (ItDomainRow, dict(
        record_key=_text, dest_key=_text, name=_text, list_order=_whole,
        **_SOURCE,
    ), {}),
    "money_figures": (MoneyFigureRow, dict(
        record_key=_text, dest_key=_text, profile_key=_text,
        measure=_one_of(*MEASURE_UNITS), low=_decimal(2), high=_decimal(2),
        unit=_one_of(*dict.fromkeys(MEASURE_UNITS.values())),
        currency=_code(3), rate_date=_date, flag=_text, **_SOURCE,
    ), {"currency": None, "rate_date": None, "flag": None}),
    "notes": (NoteRow, dict(
        record_key=_text, dest_key=_text, topic=_one_of(*TOPICS), text=_text,
        safety_score=_decimal(1), states_visa_rule=_yes_no,
        named_dest_keys=_keys, **_SOURCE,
    ), {"dest_key": None, "safety_score": None, "states_visa_rule": None,
        "named_dest_keys": ()}),
}

# Columns that refer to another file: column -> (file, its key column)
_REFERENCES = {
    "country_code": ("countries", "country_code"),
    "dest_key": ("destinations", "dest_key"),
    "named_dest_keys": ("destinations", "dest_key"),
    "profile_key": ("household_profiles", "profile_key"),
    "source_link": ("sources", "link"),
}
# The column that names a row in its own file is not a reference.
_OWN_KEY = {
    "countries": "country_code",
    "destinations": "dest_key",
    "household_profiles": "profile_key",
}

# What must not repeat within a file.
_UNIQUE = {
    "sources": [("link",)],
    "countries": [("country_code",)],
    "destinations": [("dest_key",), ("country_code", "name")],
    "household_profiles": [
        ("profile_key",),
        ("earners", "adults", "children", "housing", "schooling"),
    ],
    "exchange_rates": [("currency", "rate_date", "provider")],
    "terms": [("concept", "word", "dest_key")],
    "role_tracks": [("record_key",)],
    "it_domains": [("record_key",)],
    "money_figures": [("record_key",)],
    "notes": [("record_key",)],
}


def _rows(path: Path, columns, problem):
    """Yield (line, {column: stripped text}); None if the file is unusable."""
    try:
        with path.open(encoding="utf-8-sig", newline="") as handle:
            reader = csv.reader(handle, strict=True)
            header = [name.strip() for name in next(reader, [])]
            rows, end = [], reader.line_num
            for cells in reader:
                # A quoted value may span lines; report where the row starts.
                line, end = end + 1, reader.line_num
                cells = [cell.strip() for cell in cells]
                if any(cells):
                    rows.append((line, cells))
    except FileNotFoundError:
        problem(None, "file not found")
        return None
    except (UnicodeDecodeError, csv.Error) as error:
        problem(None, f"cannot be read: {error}")
        return None

    wrong = [f"missing column '{c}'" for c in columns if c not in header]
    wrong += [f"unknown column '{c}'" for c in header if c not in columns]
    wrong += [f"repeated column '{c}'" for c in columns if header.count(c) > 1]
    for message in wrong:
        problem(1, message)
    if wrong:
        return None

    good = []
    for line, cells in rows:
        if len(cells) != len(header):
            problem(line, f"has {len(cells)} values, expected {len(header)}")
        else:
            good.append((line, dict(zip(header, cells))))
    return good


def _check_row(name, row, problem):
    """Rules that involve more than one column of a row."""
    line = row["_line"]
    if name == "money_figures":
        low, high = row.get("low"), row.get("high")
        if low is not None and high is not None and low > high:
            problem(line, f"low {low} is above high {high}")
        measure, unit = row.get("measure"), row.get("unit")
        if measure and unit and unit != MEASURE_UNITS[measure]:
            problem(line, f"{measure} needs unit {MEASURE_UNITS[measure]}")
        if measure and "currency" in row:
            if measure == "tax_rate" and row["currency"]:
                problem(line, "tax_rate takes no currency")
            elif measure != "tax_rate" and not row["currency"]:
                problem(line, f"{measure} needs a currency")
    if name == "notes":
        topic, score = row.get("topic"), row.get("safety_score")
        if score is not None and not 0 <= score <= 10:
            problem(line, f"safety_score {score} is outside 0-10")
        if score is not None and topic and topic != "safety":
            problem(line, "safety_score is only for topic safety")
        if (topic and topic not in ESSENTIAL_TOPICS
                and "dest_key" in row and row["dest_key"] is None):
            problem(line, f"topic {topic} needs a dest_key")
        named = row.get("named_dest_keys", ())
        if len(set(named)) != len(named):
            problem(line, "named_dest_keys repeats a key")


def read_all(folder: str | Path) -> Baseline:
    """Read every file, or raise one LoadError listing all the problems."""
    folder = Path(folder)
    problems: list[str] = []

    def reporter(name):
        def problem(line, message):
            where = f"{name}.csv" if line is None else f"{name}.csv:{line}"
            problems.append(f"{where}: {message}")

        return problem

    raw = {
        name: _rows(folder / f"{name}.csv", columns, reporter(name))
        for name, (_, columns, _) in _FILES.items()
    }
    # Keys come from the text, so a row with another mistake still counts.
    # A file that could not be read has no entry, to avoid follow-on messages.
    known = {
        (name, column): {row[column] for _, row in raw[name]}
        for name, column in set(_REFERENCES.values())
        if raw[name] is not None
    }

    result = {}
    for name, (record, columns, optional) in _FILES.items():
        problem = reporter(name)
        records, seen = [], {key: {} for key in _UNIQUE[name]}
        for line, text in raw[name] or []:
            row = {"_line": line}  # holds only the values that converted
            for column, convert in columns.items():
                value = text[column]
                if value:
                    try:
                        row[column] = convert(value)
                    except ValueError as error:
                        problem(line, f"{column}: {error}")
                elif column in optional:
                    row[column] = optional[column]
                else:
                    problem(line, f"{column} is blank")

            for column, target in _REFERENCES.items():
                if column not in row or column == _OWN_KEY.get(name):
                    continue
                value = row[column]
                for key in value if isinstance(value, tuple) else [value]:
                    if key is not None and target in known and key not in known[target]:
                        problem(line, f"unknown {column} '{key}'")

            _check_row(name, row, problem)

            for key, first in seen.items():
                if all(column in row for column in key):
                    value = tuple(row[column] for column in key)
                    if value in first:
                        label = " + ".join(key)
                        problem(line, f"repeats {label} of line {first[value]}")
                    else:
                        first[value] = line

            wanted = [f.name for f in fields(record) if f.name not in ("file", "line")]
            if all(column in row for column in wanted):
                records.append(record(
                    file=f"{name}.csv", line=line,
                    **{column: row[column] for column in wanted},
                ))
        result[name] = tuple(records)

    if problems:
        raise LoadError(problems)
    return Baseline(**result)
