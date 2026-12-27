"""What each fact table shows and lets a reviewer change, and form text to values.

Which fields may change, and what values are allowed, is decided in
app/review/rules.py. This module only reads and writes text.
"""

from dataclasses import dataclass
from datetime import date
from decimal import Decimal, InvalidOperation

from sqlalchemy import Boolean, Date, Integer, Numeric, Text, inspect

from app.review.rules import EDITABLE, ROUTE_TYPES, RuleError

TABLES = {model.__tablename__: model for model in EDITABLE}
# Shown on the record page but never edited there.
CONTEXT = {
    "money_figure": ("measure",),
    "note": ("topic",),
}
CHOICES = {"route_type": ROUTE_TYPES, "states_visa_rule": ("yes", "no")}


def label(name: str) -> str:
    return name.replace("_", " ").capitalize()


def as_text(value) -> str:
    """A value as it appears on a page and in a form."""
    if value is None:
        return ""
    if isinstance(value, bool):
        return "yes" if value else "no"
    return str(value)


@dataclass(frozen=True)
class Field:
    name: str
    label: str
    widget: str  # "input", "textarea" or "select"
    choices: tuple[str, ...] = ()
    hint: str = ""


def fields(model) -> list[Field]:
    """The editable fields of a table, in the order to show them."""
    columns = inspect(model).columns
    result = []
    for name in EDITABLE[model]:
        kind = columns[name].type
        if name in CHOICES:
            result.append(Field(name, label(name), "select", CHOICES[name]))
        elif isinstance(kind, Text):
            result.append(Field(name, label(name), "textarea"))
        else:
            hint = "year-month-day" if isinstance(kind, Date) else ""
            result.append(Field(name, label(name), "input", hint=hint))
    return result


def parse_date(text: str, name: str) -> date | None:
    text = text.strip()
    if not text:
        return None
    try:
        return date.fromisoformat(text)
    except ValueError:
        raise RuleError(f"{label(name)} must be a date like 2027-01-31.") from None


def _value(column, text: str):
    text = text.replace("\r\n", "\n").strip()
    if not text:
        return None
    kind = column.type
    name = label(column.name)
    if isinstance(kind, Date):
        return parse_date(text, column.name)
    if isinstance(kind, Boolean):
        if text not in ("yes", "no"):
            raise RuleError(f"{name} must be yes or no.")
        return text == "yes"
    if isinstance(kind, Numeric):
        try:
            return Decimal(text.replace(",", ""))
        except InvalidOperation:
            raise RuleError(f"{name} must be a number.") from None
    if isinstance(kind, Integer):
        try:
            return int(text)
        except ValueError:
            raise RuleError(f"{name} must be a whole number.") from None
    return text


def parse(model, form) -> dict:
    """The editable values that the form sent."""
    columns = inspect(model).columns
    return {
        name: _value(columns[name], str(form[name]))
        for name in EDITABLE[model]
        if name in form
    }
