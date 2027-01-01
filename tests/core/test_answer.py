"""Wording, the checks on it, and answers without a model."""

from datetime import date

import pytest

from app.core import answer, check, context
from app.data.audit import acting_as
from app.data.models_reference import Country, Destination, Term
from app.gateway.standin import StandInModel

PLACES = ["Germany", "Japan", "United States", "India"]
FACTS = ("Japan Savings: INR 100,000 to 240,000 a month (for 1 earner). "
         "from PDF, not yet verified 2026-12-20")


def item(category="note", about="Japan", text="Savings: INR 100,000 to 240,000 a month",
         label="from PDF, not yet verified", **money):
    return context.Item(
        about, category, text, label, (), "book.pdf", "p. 3", None, **money)


def figure(measure="savings", about="Japan", amount="INR 100,000 to 240,000 a month",
           household="1 earner", text="", **values):
    return item("money", about, text or f"{measure}: {amount}", measure=measure,
                amount=amount, household=household, **values)


def packet(*items, **values):
    items = items or (item(),)
    return context.Packet(**{"status": "facts", "items": items,
                             "roles_line": True, **values})


@pytest.fixture
def session(session_factory):
    with session_factory() as session, acting_as("test"):
        session.add(Country(country_code="IN", name="India"))
        session.flush()
        session.add(Destination(
            country_code="IN", name="Germany", kind="country",
            coverage_status="unverified"))
        session.add(Term(concept="ai_fde", word="Forward Deployed Engineer"))
        session.commit()
        yield session


def worded(session, reply, facts_packet=None):
    model = StandInModel(reply)
    return answer.word(session, model, facts_packet or packet(), "How much?"), model


def test_good_wording_is_shown_with_the_lines_code_adds(session):
    said = "In Japan you could save INR 100,000 to 240,000 a month."
    result, model = worded(session, said)
    assert (result.wording, result.by_model, result.dropped) == (said, True, None)
    assert result.notes == (context.assumption(result.packet.items), answer.UNVERIFIED, answer.NOTICE)
    system, user, _ = model.asked[0]
    assert "INR 100,000 to 240,000" in system and "How much?" in user


@pytest.mark.parametrize("wording, reason", [
    ("You could save INR 300,000 a month.", "number"),
    ("You could save about INR 1 lakh a month.", "quantity"),
    ("You could save 100k a month.", "quantity"),
    ("You could save twice as much.", "quantity"),
    ("You could save USD 100,000 a month.", "currency"),
    ("You could save in Germany too.", "place"),
    ("Your spouse can work there on your visa.", "visa"),
    ("Japan is the best choice.", "verdict"),
])
def test_unsupported_wording_is_dropped(session, wording, reason):
    result, _ = worded(session, wording)
    assert result.wording == answer.FACTS_BELOW and not result.by_model
    assert reason in result.dropped
    assert result.packet.items  # the facts are still shown


@pytest.mark.parametrize("wording", [
    "Savings are INR 100,000 to 240,000 a month.",
    "1. INR 100,000\n2. INR 240,000",
    "As of 20 December 2026, Japan shows INR 100,000.00 a month.",
])
def test_supported_wording_passes(wording):
    assert check.problem(wording, FACTS, PLACES) is None


def test_a_number_from_the_question_does_not_count(session):
    model = StandInModel("Yes, you would save INR 500,000.")
    result = answer.word(session, model, packet(), "Would I save INR 500,000?")
    assert "number" in result.dropped


def test_visa_answers_are_written_by_code(session):
    visa = item("visa", "Japan", "Route X", "verified, checked on 2027-01-01")
    result, model = worded(session, "Your spouse can work.", packet(visa, roles_line=False))
    assert model.asked == [] and not result.by_model
    assert "do not say whether you qualify" in result.wording
    assert result.notes == (answer.NOTICE,)


@pytest.mark.parametrize("status", ["declined", "not_covered", "no_model"])
def test_other_outcomes_are_written_by_code(session, status):
    empty = context.Packet(status, message="Message.", offer="Offer.")
    result, model = worded(session, "Invented.", empty)
    assert model.asked == [] and result.wording.startswith("Message.")


def test_long_lists_are_written_by_code(session):
    many = packet(*[item(about=f"Place{n}") for n in range(20)])
    result, model = worded(session, "Invented.", many)
    assert model.asked == []
    assert result.wording == "The facts for several destinations are in the table below."


@pytest.mark.parametrize("model", [None, StandInModel()])
def test_facts_still_appear_with_the_model_off(session, model):
    result = answer.word(session, model, packet(), "How much?")
    assert result.wording == answer.FACTS_BELOW
    assert result.packet.items and result.notes[-1] == answer.NOTICE


def test_a_small_number_in_words_needs_its_digit_in_the_facts():
    facts = "for 1 earner, 2 adults, 1 child"
    assert check.problem("This is for two adults.", facts, PLACES) is None
    assert "quantity" in check.problem("A family of four.", facts, PLACES)


def test_role_answers_are_written_by_code(session):
    tracks = [item("role", "All destinations", f"Role track: {name}")
              for name in ("AI/FDE", "Data Analysts")]
    model = StandInModel("You are closest to Data Analysts.")
    result = answer.word(
        session, model, packet(*tracks, roles_line=False),
        "I'm a forward deployed engineer. Which track is that?")
    assert model.asked == []
    assert result.wording == (
        "The role tracks covered are: AI/FDE, Data Analysts. "
        "Forward Deployed Engineer is listed as AI/FDE.")


def test_money_answers_are_written_by_code(session):
    result, model = worded(session, "Japan requires savings.", packet(figure()))
    assert model.asked == [] and not result.by_model
    assert result.wording == (
        "The published amount that could be saved in Japan is INR 100,000 to "
        "240,000 a month.")
    assert result.notes[0] == context.assumption(result.packet.items)


def test_money_sentences_keep_the_limit_remark_and_point_to_a_note(session):
    one = figure(remark=context.UPPER_PART, text="Savings: x. Note: check")
    two = figure("tax_rate", "Germany", "30 to 40%", "2 earners")
    result, _ = worded(session, "", packet(one, two))
    assert context.UPPER_PART in result.wording
    assert "The published tax rate in Germany is 30 to 40%." in result.wording
    assert "households that differ" in result.notes[0]
    assert result.wording.endswith("See the note in the table below.")


def test_many_figures_are_left_to_the_table(session):
    many = packet(*[figure(about=f"Place{n}") for n in range(8)])
    result, _ = worded(session, "", many)
    assert result.wording == "The facts for several destinations are in the table below."


def test_every_measure_has_a_phrase():
    # Spending is not a published measure: it has its own sentence.
    assert set(answer.MEASURE_PHRASES) == set(context.MEASURES)


@pytest.mark.parametrize("dates, when", [
    ((date(2026, 12, 20), date(2026, 12, 20)), "on 20 December 2026"),
    ((date(2026, 12, 20), date(2027, 1, 5)), "on the dates shown"),
    ((None,), "on the dates shown"),
])
def test_money_answers_say_how_old_the_figures_are(dates, when):
    items = [context.Item("Japan", "money", "x", "label", (), "book.pdf", None, day)
             for day in dates]
    lines = answer.notes(packet(*items))
    assert answer.AS_PUBLISHED.format(when=when) in lines


def test_other_answers_do_not_carry_the_money_line():
    assert not any("as published" in line for line in answer.notes(packet(item())))
