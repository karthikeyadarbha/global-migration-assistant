"""Protections on the pages themselves."""

import pytest
from conftest import sign_in, token

from app.api import ask
from app.api.headers import HEADERS
from app.core import context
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
