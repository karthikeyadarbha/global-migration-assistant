"""A portal on a migrated SQLite file, and helpers to sign in to it."""

import re

import pytest
from fastapi.testclient import TestClient

from app.api.main import create_app
from app.review.keys import main as keys

SETTINGS = dict(
    AUDIT_LOG="on", SESSION_SECRET="s" * 32, COOKIE_SECURE="off",
)


@pytest.fixture
def database_url(tmp_path):
    return f"sqlite:///{tmp_path / 'test.db'}"


@pytest.fixture
def settings(monkeypatch, database_url):
    monkeypatch.delenv("ALLOWED_HOSTS", raising=False)
    monkeypatch.delenv("MODEL_URL", raising=False)
    monkeypatch.delenv("GUARD_URL", raising=False)
    monkeypatch.delenv("REVIEWER_ACCESS", raising=False)
    monkeypatch.delenv("GUEST_ACCESS", raising=False)
    monkeypatch.delenv("GUEST_QUESTIONS_PER_HOUR", raising=False)
    for name, value in {**SETTINGS, "DATABASE_URL": database_url}.items():
        monkeypatch.setenv(name, value)


@pytest.fixture
def app(settings, session_factory):
    app = create_app()
    yield app
    app.state.sessions.kw["bind"].dispose()


@pytest.fixture
def client(app):
    return TestClient(app, base_url="http://localhost")


@pytest.fixture
def issue(app, capsys):
    """Issue a key and return it."""

    def run(name="Asha", role="reviewer"):
        capsys.readouterr()
        assert keys(["issue", "--name", name, "--role", role]) == 0
        return capsys.readouterr().out.strip().splitlines()[-1]

    return run


def token(client, path="/signin"):
    page = client.get(path)
    return re.search(r'name="csrf_token" value="([^"]+)"', page.text).group(1)


def sign_in(client, key):
    return client.post(
        "/signin", data={"csrf_token": token(client), "key": key},
        follow_redirects=False,
    )
