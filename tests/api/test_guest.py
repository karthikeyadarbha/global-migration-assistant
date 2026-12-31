"""The "Try the beta" button: off by default, limited, and no more than Ask."""

import pytest
from conftest import token
from fastapi.testclient import TestClient

from app.api import ask
from app.api.main import create_app


@pytest.fixture
def open_app(settings, session_factory, monkeypatch):
    monkeypatch.setenv("GUEST_ACCESS", "on")
    monkeypatch.setenv("GUEST_QUESTIONS_PER_HOUR", "2")
    app = create_app()
    yield app
    app.state.sessions.kw["bind"].dispose()


def visitor(app, address="203.0.113.1"):
    return TestClient(app, base_url="http://localhost", client=(address, 1))


def enter(client):
    return client.post(
        "/guest", data={"csrf_token": token(client)}, follow_redirects=False)


def question(client):
    return client.post("/ask", data={
        "csrf_token": token(client, "/ask"), "question": "Savings in Germany?"})


def test_there_is_no_button_unless_it_is_switched_on(client):
    assert "Try the beta" not in client.get("/signin").text
    assert enter(client).status_code == 404
    assert client.get("/ask", follow_redirects=False).status_code == 303


def test_the_button_lets_a_visitor_ask_without_a_key(open_app):
    client = visitor(open_app)
    assert "Try the beta" in client.get("/signin").text
    response = enter(client)
    assert (response.status_code, response.headers["location"]) == (303, "/ask")
    assert question(client).status_code == 200


def test_the_button_needs_the_form_token(open_app):
    assert visitor(open_app).post("/guest").status_code == 403


@pytest.mark.parametrize(
    "path", ["/records", "/destinations", "/safety", "/roles"])
def test_a_guest_sees_only_the_question_page(open_app, path):
    client = visitor(open_app)
    enter(client)
    assert client.get(path).status_code == 403
    assert 'href="/destinations"' not in client.get("/ask").text


def test_each_visitor_has_a_limit_that_a_new_visit_does_not_reset(open_app):
    client = visitor(open_app)
    enter(client)
    assert [question(client).status_code for _ in range(2)] == [200, 200]
    client.cookies.clear()
    enter(client)
    refused = question(client)
    assert refused.status_code == 429 and ask.TOO_MANY in refused.text
    other = visitor(open_app, "203.0.113.2")
    enter(other)
    assert question(other).status_code == 200


def test_switching_it_off_ends_a_guest_visit(open_app):
    client = visitor(open_app)
    enter(client)
    open_app.state.guests = False
    assert client.get("/ask", follow_redirects=False).status_code == 303
