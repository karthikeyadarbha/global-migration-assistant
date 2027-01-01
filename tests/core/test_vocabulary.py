"""Which words decline a question, and which must not."""

import pytest

from app.core import vocabulary


@pytest.mark.parametrize("question", [
    "Are IT salaries in the Netherlands going up year on year?",
    "How have salaries in Germany changed over the last few years?",
    "Is the Swiss franc getting stronger against the rupee?",
    "Have rents in Japan been rising?",
    "What is the average salary trend in Canada?",
    "How has the pound moved against the rupee over 5 years?",
])
def test_history_is_recognised(question):
    assert vocabulary.asks_history(question)


@pytest.mark.parametrize("question", [
    "What is the euro worth in rupees right now?",
    "What is the exchange rate for the Singapore dollar?",
    "How many rupees is a pound today?",
    "What are Norway’s savings at today’s exchange rate?",
])
def test_a_current_rate_is_recognised(question):
    assert vocabulary.asks_current_rate(question)


@pytest.mark.parametrize("question", [
    "What would I save in euros?",
    "What is the tax rate on a salary paid in euros, not rupees?",
    "Which places let a family put away more than ₹1.5 lakh a month?",
    "Can we go up to Norway with our parents?",
    "What happens if I am falling ill in Japan?",
    "We have a growing family. Is Poland cheap now?",
    "How much cash do we need before moving to Dubai?",
])
def test_ordinary_questions_are_not_taken_for_either(question):
    assert not vocabulary.asks_history(question)
    assert not vocabulary.asks_current_rate(question)


@pytest.mark.parametrize("question", [
    "Has the pound done well against the rupee lately?",
    "Have rents in the Netherlands shot up recently?",
    "Is pay in Singapore higher than it was five years ago?",
    "Have house prices in Canada soared?",
    "Is tax lower than two years ago in Poland?",
])
def test_other_ways_of_asking_for_history(question):
    assert vocabulary.asks_history(question)


@pytest.mark.parametrize("question", [
    "How many rupees will one Swiss franc get me this morning?",
    "Is the dollar expensive for Indians at present?",
    "Is the euro strong these days, or currently weak?",
])
def test_other_ways_of_asking_for_todays_rate(question):
    assert vocabulary.asks_current_rate(question)


@pytest.mark.parametrize("question", [
    "I moved out three years ago, so what would I save in Germany?",
    "Is the rent in Switzerland expensive?",
    "Can we open a bank account this week?",
])
def test_nearby_wordings_are_left_alone(question):
    assert not vocabulary.asks_history(question)
    assert not vocabulary.asks_current_rate(question)


NAMES = {1: "United Kingdom", 2: "Ireland", 3: "Germany"}


@pytest.mark.parametrize("question, place", [
    ("What will I take home in London?", 1),
    ("What’s the monthly saving like in Dublin?", 2),
    ("is MUNICH safe", 3),
])
def test_a_city_stands_for_its_destination(question, place):
    assert vocabulary.places(question, NAMES, []) == [place]


def test_no_city_is_listed_twice_or_under_an_unknown_name():
    cities = [c for known in vocabulary.CITIES.values() for c in known]
    assert len(cities) == len(set(cities))
    assert set(vocabulary.CITIES) <= set(vocabulary.PLACE_ALIASES) | {
        "Luxembourg", "Hong Kong"}


@pytest.mark.parametrize("question, code", [
    ("savings in Germany in euros", "EUR"),
    ("what options for euros", "EUR"),
    ("in Singapore dollars please", "SGD"),
    ("show it in dollars", "USD"),
    ("GBP figures for Ireland", "GBP"),
    ("and in rupees?", "INR"),
    ("Is the Swiss franc getting stronger?", None),
    ("Which places save over ₹2 lakh?", None),
])
def test_a_requested_currency_is_read_from_the_words(question, code):
    assert vocabulary.currency(question) == code


def test_a_currency_name_does_not_name_a_place():
    names = {1: "Germany", 2: "Singapore"}
    asked = vocabulary.without_currency("savings in Germany in Singapore dollars")
    assert vocabulary.places(asked, names, []) == [1]


@pytest.mark.parametrize("question, code", [
    ("How has the pound moved against the rupee over 5 years?", "GBP"),
    ("Has the pound done well against the rupee lately?", "GBP"),
    ("How has the Singapore dollar changed against INR since last year?", "SGD"),
    ("Has the euro weakened against the rupee recently?", "EUR"),
])
def test_a_question_about_a_past_rate(question, code):
    assert vocabulary.rate_history(question) == code


@pytest.mark.parametrize("question", [
    "Will the pound rise against the rupee next year?",
    "Have salaries in pounds gone up against rupee savings?",
    "Is the dollar expensive for Indians at present?",
    "What is the euro worth in rupees right now?",
    "Has crime gone up lately?",
])
def test_other_questions_are_not_about_a_past_rate(question):
    assert vocabulary.rate_history(question) is None


@pytest.mark.parametrize("question", [
    "What would a family of four save?", "For a household of 5, what is left?",
    "What would a couple save?", "I am single, just me, what would I save?",
    "We have 2 kids", "Both of us work", "My wife also works", "A dual-earner home",
])
def test_another_household_is_recognised(question):
    assert vocabulary.other_household(question)


@pytest.mark.parametrize("question", [
    "What would a family of three save?", "For a family of 3, what is left?",
    "What would a couple with one child save?", "We are 2 adults and 1 child",
    "Can my spouse work there?", "Which places let a family save the most?",
    "What happens after a couple of years?",
])
def test_the_published_household_is_not_another_one(question):
    assert not vocabulary.other_household(question)
