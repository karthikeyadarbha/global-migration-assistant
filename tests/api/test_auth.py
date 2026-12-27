"""Invite keys, signing in and the protections around it."""

from datetime import datetime, timedelta, timezone

import pytest
from conftest import sign_in, token
from sqlalchemy import select

from app.api import records, security
from app.api.main import create_app
from app.data.audit import acting_as
from app.data.models_ops import AccessKey
from app.review.keys import hash_key, main as keys


def signed_in(client):
    return client.get("/records", follow_redirects=False).status_code == 200


def change_key(session_factory, **values):
    with session_factory() as session, acting_as("test"):
        row = session.scalars(select(AccessKey)).one()
        for name, value in values.items():
            setattr(row, name, value)
        session.commit()


def later(monkeypatch, **delta):
    now = datetime.now(timezone.utc) + timedelta(**delta)
    monkeypatch.setattr(security, "_now", lambda: now)


# 1
def test_issue_stores_a_hash_and_list_shows_neither(issue, session_factory, capsys):
    key = issue()
    with session_factory() as session:
        row = session.scalars(select(AccessKey)).one()
    assert row.key_hash == hash_key(key) != key
    assert row.created_by.startswith("cli:")

    assert keys(["list"]) == 0
    listed = capsys.readouterr().out
    assert "Asha" in listed
    assert key not in listed and row.key_hash not in listed


@pytest.mark.parametrize("name", ["  ", "loader:asha"])
def test_issue_refuses_a_bad_name(app, name):
    with pytest.raises(SystemExit):
        keys(["issue", "--name", name, "--role", "reviewer"])


# 2
def test_good_reviewer_key_signs_in(client, issue):
    assert sign_in(client, issue()).status_code == 303
    assert signed_in(client)


def assert_refused(client, key):
    response = sign_in(client, key)
    assert response.status_code == 401
    assert "That key is not valid" in response.text
    assert not signed_in(client)


def test_wrong_key_is_refused(client, issue):
    issue()
    assert_refused(client, "wrong")


# A tester signs in since WP4, but never reaches the portal.
def test_tester_signs_in_and_lands_on_destinations(client, issue):
    assert sign_in(client, issue(role="tester")).status_code == 303
    page = client.get("/")
    assert page.url.path == "/destinations"
    assert "Review portal" not in page.text


@pytest.mark.parametrize("method, path", [
    ("get", "/records"), ("get", "/records/note/1"),
    ("get", "/records/note/1/edit"), ("get", "/records/visa_route/new"),
    ("post", "/records/visa_route/new"), ("post", "/records/note/1/approve"),
    ("post", "/records/note/1/needs-work"), ("post", "/records/note/1/reject"),
    ("post", "/records/note/1/edit"),
])
def test_tester_is_refused_by_every_portal_route(client, issue, method, path):
    sign_in(client, issue(role="tester"))
    data = {"data": {"csrf_token": token(client, "/signin")}} if method == "post" else {}
    response = getattr(client, method)(path, follow_redirects=False, **data)
    assert response.status_code == 403
    assert client.get("/destinations", follow_redirects=False).status_code == 200


def test_every_portal_route_is_covered_above(app):
    routes = {
        (method, route.path)
        for route in records.router.routes for method in route.methods
    }
    assert len(routes) == 9


@pytest.mark.parametrize("field", ["expires_at", "revoked_at"])
def test_tester_key_stops_on_the_next_request(
    client, issue, session_factory, field
):
    sign_in(client, issue(role="tester"))
    change_key(session_factory, **{field: datetime.now(timezone.utc)})
    response = client.get("/destinations", follow_redirects=False)
    assert (response.status_code, response.headers["location"]) == (303, "/signin")


def test_reviewer_can_open_both(client, issue):
    sign_in(client, issue())
    assert client.get("/").url.path == "/records"
    assert client.get("/destinations").status_code == 200


@pytest.mark.parametrize("field", ["expires_at", "revoked_at"])
def test_expired_or_revoked_key_is_refused(client, issue, session_factory, field):
    key = issue()
    change_key(session_factory, **{field: datetime.now(timezone.utc)})
    assert_refused(client, key)


# 3
def test_revoking_blocks_the_next_request(client, issue):
    sign_in(client, issue())
    assert signed_in(client)
    assert keys(["revoke", "--id", "1"]) == 0
    assert not signed_in(client)


# 4
def test_session_older_than_12_hours_is_refused(client, issue, monkeypatch):
    sign_in(client, issue())
    later(monkeypatch, hours=11, minutes=59)
    assert signed_in(client)  # activity must not extend it
    later(monkeypatch, hours=12, minutes=1)
    assert not signed_in(client)


# 5
@pytest.mark.parametrize("sent", [{}, {"csrf_token": "forged"}])
def test_post_without_the_token_is_refused(client, issue, sent):
    key = issue()
    client.get("/signin")
    assert client.post("/signin", data={**sent, "key": key}).status_code == 403

    sign_in(client, key)
    assert client.post("/signout", data=sent).status_code == 403
    assert signed_in(client)


def test_sign_out(client, issue):
    sign_in(client, issue())
    client.post("/signout", data={"csrf_token": token(client, "/signin")})
    assert not signed_in(client)


# 6
def test_sixth_attempt_is_refused_even_if_correct(client, issue, monkeypatch):
    key = issue()
    for _ in range(5):
        assert_refused(client, "wrong")
    response = sign_in(client, key)
    assert response.status_code == 429
    assert "That key is not valid" in response.text
    assert not signed_in(client)

    later(monkeypatch, minutes=16)
    assert sign_in(client, key).status_code == 303


def test_successful_sign_ins_are_not_counted(client, issue):
    key = issue()
    for _ in range(7):
        assert sign_in(client, key).status_code == 303


# 7
@pytest.mark.parametrize(
    "name, value",
    [("AUDIT_LOG", None), ("AUDIT_LOG", "off"), ("DATABASE_URL", None),
     ("SESSION_SECRET", None), ("SESSION_SECRET", "s" * 31)],
)
def test_refuses_to_start(settings, monkeypatch, name, value):
    if value is None:
        monkeypatch.delenv(name)
    else:
        monkeypatch.setenv(name, value)
    with pytest.raises(RuntimeError, match=name):
        create_app()


# 8
def test_protected_page_redirects_when_signed_out(client):
    response = client.get("/", follow_redirects=False)
    assert (response.status_code, response.headers["location"]) == (303, "/signin")


def test_other_host_names_are_refused(client):
    assert client.get("/signin", headers={"host": "evil.example"}).status_code == 400


def test_cookie_is_http_only_and_same_site(client):
    cookie = client.get("/signin").headers["set-cookie"].lower()
    assert "httponly" in cookie and "samesite=lax" in cookie
    assert "secure" not in cookie  # COOKIE_SECURE=off for localhost
