"""The question page, with a stand-in model."""

import json
import re
import threading
from datetime import date
from decimal import Decimal

import pytest
from conftest import sign_in, token

from app.api import ask
from app.core import answer, context
from app.data.audit import acting_as
from app.data.models_facts import MoneyFigure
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
    said = "In Germany you could save INR 100,000 to 240,000 a month."
    app.state.model = StandInModel(label(), said)
    page = post(tester, "What could I save in Germany?")
    assert page.status_code == 200
    assert page.headers["cache-control"] == "no-store"
    text = page.text
    assert text.index("Savings: INR 100,000") < text.index(said)
    assert "No seniority level is stated." in text
    assert "from PDF, not yet verified" in text and "book.pdf" in text
    assert answer.NOTICE in text
    assert held(page) == ["What could I save in Germany?"]


def test_the_browser_carries_a_follow_up(app, tester):
    app.state.model = StandInModel(label(), "One.", label(), "Two.")
    first = post(tester, "What could I save in Germany?")
    second = post(tester, "and Ireland?", held(first))
    assert "INR 101,000" in second.text and "INR 100,000" not in second.text
    assert "Earlier: What could I save in Germany?" in second.text
    assert held(second) == ["What could I save in Germany?", "and Ireland?"]
    # The wording step sees only the question asked now.
    assert app.state.model.asked[3][1] == "Question: and Ireland?"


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
    app.state.model = StandInModel(label(), "You could save INR 999,000.")
    page = post(tester, "Savings in Germany?")
    assert "999,000" not in page.text and answer.FACTS_ABOVE in page.text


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


def test_nothing_asked_is_logged_or_stored(app, tester, caplog, tmp_path):
    app.state.model = StandInModel(label(), "Fine.")
    post(tester, "SECRETQUESTION savings in Germany?")
    assert "SECRETQUESTION" not in caplog.text
    for path in tmp_path.glob("test.db*"):
        assert b"SECRETQUESTION" not in path.read_bytes()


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
        assert answer.FACTS_ABOVE in page.text and "SECRETDETAIL" not in page.text
    assert app.state.questions.enter()
