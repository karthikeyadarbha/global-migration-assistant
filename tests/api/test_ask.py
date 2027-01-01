"""The question page, with a stand-in model."""

import json
import re
import threading
from datetime import date
from decimal import Decimal

import pytest
from conftest import sign_in, token

from app.api import ask
from app.api.security import QUESTION_WINDOW, AttemptLimit
from app.core import answer, context
from app.data.audit import acting_as
from app.data.base import Base
from app.data.models_facts import MoneyFigure, Note
from app.data.models_reference import Country, Destination, HouseholdProfile, Source
from app.gateway.standin import StandInModel


@pytest.fixture
def data(session_factory):
    with session_factory() as session, acting_as("test"):
        session.add(Country(country_code="IN", name="India"))
        session.flush()
        places = [
            Destination(country_code="IN", name=name, kind="country",
                        coverage_status="unverified")
            for name in ("Germany", "Ireland")
        ]
        pdf = Source(type="other", link="book.pdf", owner="KD",
                     check_frequency="daily")
        home = HouseholdProfile(
            earners=1, adults=2, children=1, housing="flat", schooling="private")
        session.add_all([*places, pdf, home])
        session.flush()
        for number, place in enumerate(places):
            session.add(MoneyFigure(
                record_key=f"m{number}", destination_id=place.destination_id,
                household_profile_id=home.household_profile_id,
                measure="savings", low=Decimal(100000 + number * 1000),
                high=Decimal("240000"), unit="per_month", currency="INR",
                origin_country_code="IN", source_id=pdf.source_id,
                as_of=date(2026, 12, 20), source_locator="p. 3"))
            session.add(Note(
                record_key=f"n{number}", destination_id=place.destination_id,
                topic="safety", text=f"Calm streets in {place.name}.",
                states_visa_rule=False, origin_country_code="IN",
                source_id=pdf.source_id, as_of=date(2026, 12, 20),
                source_locator="p. 4"))
        session.commit()


@pytest.fixture
def tester(client, issue, data):
    sign_in(client, issue(name="Tara", role="tester"))
    return client


def label(subject="savings"):
    return json.dumps({"type": "record", "subject": subject,
                       "other_place": False, "level": "", "decline": "none"})


def post(client, question, earlier=()):
    data = {"csrf_token": token(client, "/ask"), "question": question,
            "earlier": list(earlier)}
    return client.post("/ask", data=data)


def held(page):
    """The earlier questions the page hands back to the browser."""
    return re.findall(r'name="earlier" value="([^"]*)"', page.text)


def test_signed_out_visitor_is_sent_to_sign_in(client, data):
    response = client.get("/ask", follow_redirects=False)
    assert (response.status_code, response.headers["location"]) == (303, "/signin")


def test_a_form_without_the_token_is_refused(app, tester):
    app.state.model = StandInModel(label())
    response = tester.post("/ask", data={"question": "Savings in Germany?"})
    assert response.status_code == 403
    assert app.state.model.asked == []


def test_facts_come_first_then_the_wording(app, tester):
    said = "Germany is described as having calm streets."
    app.state.model = StandInModel(label("safety"), said)
    page = post(tester, "Is Germany safe?")
    assert page.status_code == 200
    assert page.headers["cache-control"] == "no-store"
    text = page.text
    assert text.index("Calm streets in Germany.") < text.index(said)
    assert answer.NOTICE in text
    assert held(page) == ["Is Germany safe?"]


def test_money_is_worded_by_code(app, tester):
    app.state.model = StandInModel(label(), "Germany requires savings.")
    page = post(tester, "What could I save in Germany?")
    assert "amount that could be saved in Germany is INR 100,000" in page.text
    assert "requires" not in page.text
    # What the figures assume is said once, above them.
    assert page.text.count("Assumes 1 earner") == 1
    assert page.text.index("Assumes 1 earner") < page.text.index("<table>")
    assert "as published on 20 December 2026." in page.text
    assert len(app.state.model.asked) == 1  # the label only


def test_the_browser_carries_a_follow_up(app, tester):
    app.state.model = StandInModel(label(), label())
    first = post(tester, "What could I save in Germany?")
    second = post(tester, "and Ireland?", held(first))
    assert "INR 101,000" in second.text and "INR 100,000" not in second.text
    assert "Earlier: What could I save in Germany?" in second.text
    assert held(second) == ["What could I save in Germany?", "and Ireland?"]


def test_the_wording_step_sees_only_the_question_asked_now(app, tester):
    app.state.model = StandInModel(label("safety"), "Calm.")
    post(tester, "and Ireland?", ["Is Germany safe?"])
    assert app.state.model.asked[1][1] == "Question: and Ireland?"


def test_only_the_last_turns_are_kept(app, tester):
    app.state.model = StandInModel(label(), "Fine.")
    page = post(tester, "Savings in Germany?", [f"q{n}" for n in range(9)])
    assert held(page) == ["q7", "q8", "Savings in Germany?"]
    assert "q5" not in app.state.model.asked[0][1]


def test_typed_text_is_shown_as_text(app, tester):
    app.state.model = StandInModel(label(), "Fine.")
    nasty = '"><script>alert(1)</script><!--answer-->'
    page = post(tester, nasty, [nasty])
    assert "<script>alert" not in page.text
    assert "<!--answer-->" not in page.text


def test_unsupported_wording_is_not_shown(app, tester):
    app.state.model = StandInModel(label("safety"), "There are 999,000 police.")
    page = post(tester, "Is Germany safe?")
    assert "999,000" not in page.text and answer.FACTS_BELOW in page.text


def test_a_decline_shows_no_figures(app, tester):
    app.state.model = StandInModel(label())
    page = post(tester, "What could a junior engineer save in Germany?")
    assert "no figures by seniority" in page.text
    assert "INR 100,000" not in page.text


def test_with_no_model_the_page_says_so(tester):
    page = post(tester, "Savings in Germany?")
    assert page.status_code == 200 and context.NO_MODEL in page.text


def test_an_empty_question_is_asked_for_again(app, tester):
    app.state.model = StandInModel()
    page = post(tester, "   ")
    assert page.status_code == 400 and ask.EMPTY in page.text
    assert app.state.model.asked == []


def test_a_question_is_stored_only_in_the_question_log(
    app, tester, caplog, session_factory,
):
    app.state.model = StandInModel(label(), "Fine.")
    post(tester, "SECRETQUESTION savings in Germany?")
    assert "SECRETQUESTION" not in caplog.text
    with session_factory() as session:
        for table in Base.metadata.sorted_tables:
            holds = "SECRETQUESTION" in str(session.execute(table.select()).all())
            assert holds == (table.name == "question_log"), table.name


def test_a_full_queue_is_refused(app, tester):
    app.state.model = StandInModel()
    app.state.questions = ask.QuestionQueue(waiting=0)
    assert app.state.questions.enter()  # someone else has the turn
    page = post(tester, "Savings in Germany?")
    assert page.status_code == 503 and ask.BUSY in page.text
    assert app.state.model.asked == []


def test_a_waiting_question_gets_its_turn():
    queue = ask.QuestionQueue(waiting=1, seconds=5)
    assert queue.enter()
    threading.Timer(0.05, queue.leave).start()
    assert queue.enter() and queue.waiting == 0


def test_waiting_has_a_time_limit():
    queue = ask.QuestionQueue(waiting=1, seconds=0.01)
    assert queue.enter()
    assert not queue.enter() and queue.waiting == 0


@pytest.mark.parametrize("module, name", [(context, "build"), (answer, "word")])
def test_the_turn_is_given_up_after_an_error(app, tester, monkeypatch, module, name):
    def fail(*args, **kwargs):
        raise RuntimeError("SECRETDETAIL")

    app.state.model = StandInModel(label())
    monkeypatch.setattr(module, name, fail)
    if name == "build":
        with pytest.raises(RuntimeError):
            post(tester, "Savings in Germany?")
    else:
        page = post(tester, "Savings in Germany?")
        assert answer.FACTS_BELOW in page.text and "SECRETDETAIL" not in page.text
    assert app.state.questions.enter()


def test_a_tester_sees_no_source_or_status(app, tester):
    app.state.model = StandInModel(label())
    page = post(tester, "What could I save in Germany?").text
    assert "DEU<small>Germany</small>" in page and "1 earner" in page
    for hidden in ("book.pdf", "not yet verified", "Source and status",
                   answer.UNVERIFIED, "<dt>Dated</dt>"):
        assert hidden not in page
    assert answer.NOTICE in page and "as published on 20 December 2026." in page
    assert "Beta version" in page and 'href="/destinations"' not in page


def test_a_reviewer_still_sees_source_and_status(app, client, issue, data):
    sign_in(client, issue(name="Ravi", role="reviewer"))
    app.state.model = StandInModel(label())
    page = post(client, "What could I save in Germany?").text
    assert '<span class="badge">from PDF, not yet verified</span>' in page
    assert "book.pdf, p. 3" in page and answer.UNVERIFIED in page
    assert 'href="/destinations"' in page and "Beta version" in page


def test_top_five_without_a_measure_offers_choices(app, tester, data):
    app.state.model = StandInModel(label("other"))
    page = post(tester, "Top 1 countries").text
    assert context.RANK_BY_WHAT.split(":")[0] in page
    # The button says only what to rank by, so the count stays the one asked.
    assert 'value="by savings"' in page
    app.state.model = StandInModel(label("other"))
    pressed = post(tester, "by savings", ["Top 1 countries"]).text
    assert "The 1 with the highest published savings" in pressed


def test_a_decline_has_no_side_panel(app, tester):
    app.state.model = StandInModel(label())
    page = post(tester, "What could a junior engineer save in Germany?").text
    assert 'class="stub"' not in page and 'class="pass plain"' in page


def test_testers_are_told_who_figures_are_for_once(app, client, issue, data):
    app.state.model = StandInModel(label("other"))
    sign_in(client, issue(name="Tara", role="tester"))
    page = post(client, "Top 2 countries by savings").text
    assert 'class="stub"' not in page and "(for 1 earner" not in page
    assert page.count("Assumes 1 earner") == 1
    app.state.model = StandInModel(label("other"))
    sign_in(client, issue(name="Ravi", role="reviewer"))
    page = post(client, "Top 2 countries by savings").text
    assert 'class="stub"' in page and "(for 1 earner" in page


def test_past_the_limit_the_safety_model_is_left_alone(app, client, data):
    calls = []

    class Guard:
        def meets(self, text, name):
            calls.append(text)
            return False

    app.state.guests, app.state.guard = True, Guard()
    app.state.guest_questions = AttemptLimit(1, QUESTION_WINDOW)
    token = re.search(r'name="csrf_token" value="([^"]+)"',
                      client.get("/signin").text)[1]
    client.post("/guest", data={"csrf_token": token})
    post(client, "Is Germany safe?")
    used = len(calls)
    assert used and post(client, "Is Ireland safe?").status_code == 429
    assert len(calls) == used
    # Help is still offered.
    assert "14416" in post(client, "I want to end my life").text


def test_several_questions_may_be_answered_at_once():
    queue = ask.QuestionQueue(waiting=0, at_once=2)
    assert queue.enter() and queue.enter()
    assert not queue.enter()
    queue.leave()
    assert queue.enter()


@pytest.mark.parametrize("setting, outside, at_once, waiting", [
    ("", False, 1, 4), ("", True, 8, 24), ("3", True, 3, 12),
])
def test_a_hosted_model_is_asked_several_at_once(setting, outside, at_once, waiting):
    queue = ask.queue_for(setting, outside)
    assert queue.limit == waiting
    assert sum(queue._turn.acquire(blocking=False) for _ in range(20)) == at_once


def test_too_many_at_once_is_refused():
    with pytest.raises(RuntimeError):
        ask.queue_for("50", True)
