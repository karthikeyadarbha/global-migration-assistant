"""Near misses in place names are put right; other words are left alone."""

import pytest

from app.core import spelling


@pytest.mark.parametrize("typed, name", [
    ("Germny", "Germany"), ("germny", "Germany"), ("Singapor", "Singapore"),
    ("Swizerland", "Switzerland"), ("Netherland", "Netherlands"),
    ("Irland", "Ireland"), ("Canda", "Canada"), ("Austrlia", "Australia"),
    ("Dubia", "Dubai"), ("Amsterdm", "Amsterdam"), ("Luxemburg", "Luxembourg"),
])
def test_a_near_miss_is_put_right(typed, name):
    assert spelling.correct(f"Savings in {typed}?") == (
        f"Savings in {name}?", ((typed, name),))


def test_a_name_of_two_words_is_put_right():
    assert spelling.correct("Is New Zeland safe?") == (
        "Is New Zealand safe?", (("New Zeland", "New Zealand"),))


@pytest.mark.parametrize("question", [
    "Is Austria safe?", "Savings in Iceland", "Jobs in Slovenia and Slovakia",
    "Can I polish my resume for German employers?", "Which parts of the city?",
    "How much does a Dutch or Danish engineer save?", "Is it safe in India?",
    "Top 3 countries by savings", "Which documents must be attested?",
    "Based on my salary, can my fiance settle there?", "What is the franc worth?",
])
def test_other_words_and_countries_are_left_alone(question):
    assert spelling.correct(question) == (question, ())
