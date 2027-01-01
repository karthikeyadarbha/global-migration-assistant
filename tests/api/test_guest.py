"""The "Try the beta" button: off by default, limited, and no more than Ask."""

import pytest
from conftest import token
from fastapi.testclient import TestClient

from app.api import ask
from app.api.main import create_app
from app.core import question_log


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


def report(client, **values):
    data = {"csrf_token": token(client, "/ask"), "question": "Savings in Germany?",
            "shown": "Some answer.", "suggested": "About 1 lakh, says a site."}
    return client.post("/ask/report", data={**data, **values})


def kept(session_factory):
    with session_factory() as session:
        return [(r.role, r.question, r.shown, r.suggested)
                for r in question_log.reports(session)]


def test_each_answer_offers_a_way_to_say_it_is_wrong(open_app):
    client = visitor(open_app)
    enter(client)
    page = question(client).text
    assert "This answer is wrong" in page and 'name="suggested"' in page


def test_a_report_is_kept_with_the_suggested_answer(open_app, session_factory):
    client = visitor(open_app)
    enter(client)
    assert "Your report was saved" in report(client).text
    assert report(client, suggested="").status_code == 200
    assert kept(session_factory) == [
        ("guest", "Savings in Germany?", "Some answer.", ""),
        ("guest", "Savings in Germany?", "Some answer.",
         "About 1 lakh, says a site.")]


def test_personal_details_and_distress_are_not_kept(open_app, session_factory):
    client = visitor(open_app)
    enter(client)
    assert report(client, suggested="Mail me at a@example.com").status_code == 400
    assert "14416" in report(client, suggested="I want to die").text
    assert kept(session_factory) == []


def test_reports_are_limited_and_need_the_form_token(open_app, session_factory):
    client = visitor(open_app)
    enter(client)
    assert client.post("/ask/report", data={"question": "x"}).status_code == 403
    codes = [report(client).status_code for _ in range(ask.REPORTS_PER_HOUR + 1)]
    assert codes[-2:] == [200, 429]
    assert client.get("/reports").status_code == 403  # a guest cannot read them


def test_a_reviewer_reads_the_reports_as_text(app, issue, session_factory):
    with session_factory() as session:
        question_log.report(session, "v", "guest", "Q?", "A.", "<b>bold</b>")
        session.commit()
    client = visitor(app)
    client.post("/signin", data={"csrf_token": token(client), "key": issue()})
    page = client.get("/reports").text
    assert "&lt;b&gt;bold" in page and "<b>bold" not in page
