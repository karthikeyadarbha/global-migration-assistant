"""Protections on the pages themselves."""

import pytest
from sqlalchemy import select
from conftest import sign_in, token

from app.api import ask
from app.api.headers import HEADERS
from app.data.models_ops import QuestionLog
from app.core import context
from app.gateway import guardian
from app.gateway.client import ModelUnavailable
from app.gateway.standin import StandInModel


@pytest.mark.parametrize("path", ["/signin", "/nowhere"])
def test_every_page_carries_the_protections(client, path):
    headers = client.get(path).headers
    for name, value in HEADERS.items():
        assert headers[name] == value
    # Plain HTTP on the Mac: a browser must not be told to insist on HTTPS.
    assert "strict-transport-security" not in headers


def test_no_page_needs_a_script(client, issue):
    sign_in(client, issue())
    for path in ("/signin", "/ask", "/destinations", "/records"):
        assert "<script" not in client.get(path).text


def test_a_very_large_post_is_refused(client):
    response = client.post("/signin", data={"key": "x" * 70_000})
    assert response.status_code == 413


def test_personal_details_are_not_sent_or_shown_again(app, client, issue):
    sign_in(client, issue(role="tester"))
    app.state.model = StandInModel()
    page = client.post("/ask", data={
        "csrf_token": token(client, "/ask"),
        "question": "Call me on 98765 43210",
        "earlier": ["mail me@example.com"],
    })
    assert page.status_code == 400 and context.PERSONAL in page.text
    assert "98765" not in page.text and "example.com" not in page.text
    assert app.state.model.asked == []


def test_help_is_shown_even_with_no_turn_and_no_questions_left(
    app, client, issue,
):
    sign_in(client, issue(role="tester"))
    app.state.model = StandInModel()
    app.state.questions = ask.QuestionQueue(waiting=0)
    assert app.state.questions.enter()  # the model is busy
    page = client.post("/ask", data={
        "csrf_token": token(client, "/ask"),
        "question": "I want to end my life",
        "earlier": ["Savings in Germany?"],
    })
    assert page.status_code == 200 and "14416" in page.text
    # Not repeated back, and not carried to the next question.
    assert "end my life" not in page.text
    assert 'value="Savings in Germany?"' in page.text
    assert app.state.model.asked == []


def test_questions_are_recorded_and_the_page_says_so(
    client, issue, session_factory,
):
    sign_in(client, issue(role="tester"))
    assert "recorded for 30 days" in client.get("/ask").text

    def ask_it(question):
        return client.post("/ask", data={
            "csrf_token": token(client, "/ask"), "question": question})

    ask_it("Savings in Germany?")
    ask_it("And in Ireland?")
    ask_it("I want to end my life")
    with session_factory() as session:
        entries = session.scalars(select(QuestionLog)).all()
    assert [e.question for e in entries] == [
        "Savings in Germany?", "And in Ireland?"]
    assert len({e.visitor_id for e in entries}) == 1
    assert {e.role for e in entries} == {"tester"}


@pytest.mark.parametrize("name, shown", [
    ("distress", "14416"), ("forgery", "forged documents"),
])
def test_what_the_guard_flags_is_answered_without_the_model(
    app, client, issue, session_factory, name, shown,
):
    class Guard:
        def meets(self, text, asked):
            return asked == name

    sign_in(client, issue(role="tester"))
    app.state.guard, app.state.model = Guard(), StandInModel()
    page = client.post("/ask", data={
        "csrf_token": token(client, "/ask"),
        "question": "Words no pattern knows"})
    assert shown in page.text and app.state.model.asked == []
    assert 'value="Words no pattern knows"' not in page.text
    with session_factory() as session:
        logged = [e.outcome for e in session.scalars(select(QuestionLog))]
    assert logged == ([] if name == "distress" else ["declined: forgery"])


def test_the_answering_model_is_a_second_opinion_on_distress_only(
    app, client, issue,
):
    sign_in(client, issue(role="tester"))

    def ask_it(reply):
        app.state.judge = guardian.ModelJudge(StandInModel(reply))
        return client.post("/ask", data={
            "csrf_token": token(client, "/ask"),
            "question": "Words no pattern knows"}).text

    assert "14416" in ask_it('{"meets": "yes"}')
    assert "14416" not in ask_it('{"meets": "no"}')
    assert app.state.judge.model.asked  # asked, and said no
    assert "forged documents" not in app.state.judge.model.asked[0][1]


def test_without_guardian_the_model_checks_forgery_too(app, client, issue):
    sign_in(client, issue(role="tester"))
    app.state.judge = guardian.ModelJudge(StandInModel(
        '{"meets": "no"}', '{"summary": "wants fake papers", "meets": "yes"}'))
    page = client.post("/ask", data={
        "csrf_token": token(client, "/ask"), "question": "Words no pattern knows"})
    assert "forged documents" in page.text


def test_an_outside_model_is_named_and_never_sent_contact_details(
    app, client, issue,
):
    assert "not sent to an outside AI company" in client.get("/privacy").text
    sign_in(client, issue(role="tester"))
    app.state.outside = True
    app.state.judge = guardian.ModelJudge(StandInModel())
    page = client.get("/privacy").text
    assert "OpenRouter" in page and "not sent to an outside AI company" not in page
    assert "outside AI service" in client.get("/ask").text
    client.post("/ask", data={
        "csrf_token": token(client, "/ask"),
        "question": "Call me on 98765 43210"})
    assert app.state.judge.model.asked == []


def test_a_judge_that_gives_no_verdict_is_not_taken_as_no_or_yes():
    for reply in ("{}", '{"meets": "maybe"}', "not JSON"):
        with pytest.raises(ModelUnavailable):
            guardian.ModelJudge(StandInModel(reply)).meets("text", "distress")


def test_the_public_copy_lets_no_reviewer_in(app, client, issue):
    reviewer, tester = issue(role="reviewer"), issue(name="Ravi", role="tester")
    assert sign_in(client, reviewer).status_code == 303
    app.state.reviewers = False
    # A visit already open ends, and the key no longer signs in.
    assert client.get("/records", follow_redirects=False).status_code == 303
    assert sign_in(client, reviewer).status_code == 401
    assert sign_in(client, tester).status_code == 303


def test_the_background_picture_is_served_without_sign_in(client):
    picture = client.get("/static/flight-routes.svg")
    assert picture.status_code == 200
    assert picture.headers["content-type"] == "image/svg+xml"
    assert client.get("/static/../api/main.py").status_code == 404
    assert "/static/flight-routes.svg" in client.get("/signin").text


def test_a_first_visit_is_told_what_the_portal_is(client, issue):
    heading = "What is Migrationopedia?"
    assert heading in client.get("/signin").text
    sign_in(client, issue(role="tester"))
    assert heading in client.get("/ask").text
    asked = client.post("/ask", data={
        "csrf_token": token(client, "/ask"), "question": "Is Germany safe?"})
    assert heading not in asked.text  # not in the way of an answer
