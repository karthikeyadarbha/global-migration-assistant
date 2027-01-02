"""The tester pages and the review portal. Run with: uvicorn app.api.main:create_app --factory"""

import os
from dataclasses import replace
from pathlib import Path

from fastapi import Depends, FastAPI, Request
from fastapi.responses import RedirectResponse
from fastapi.staticfiles import StaticFiles
from starlette.middleware.sessions import SessionMiddleware
from starlette.middleware.trustedhost import TrustedHostMiddleware

from app.api import ask, auth, browse, public, records, reports
from app.api.headers import Guarded
from app.api.security import (
    QUESTION_WINDOW,
    SESSION_LENGTH,
    AttemptLimit,
    NotSignedIn,
    Member,
    require_member,
)
from app.data import rates
from app.data.session import make_engine, make_session_factory
from app.gateway import guardian
from app.gateway.cache import CachingModel
from app.gateway.client import from_env


def create_app() -> FastAPI:
    """Build the app from the environment; refuse to start if it is unsafe."""
    if os.environ.get("AUDIT_LOG") != "on":
        raise RuntimeError("Set AUDIT_LOG=on: every change must be logged.")
    if not os.environ.get("DATABASE_URL"):
        raise RuntimeError("Set DATABASE_URL.")
    secret = os.environ.get("SESSION_SECRET", "")
    if len(secret) < 32:
        raise RuntimeError("Set SESSION_SECRET to at least 32 characters.")
    hosts = os.environ.get("ALLOWED_HOSTS", "localhost,127.0.0.1")

    # No interactive API pages: they would be open without sign-in.
    app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)
    app.state.sessions = make_session_factory(make_engine())
    app.state.attempts = AttemptLimit()
    # Off unless asked for: it calls out to the European Central Bank.
    if os.environ.get("RATE_UPDATES") == "on":
        rates.keep_updated(app.state.sessions)
    # Off unless asked for: it lets anyone with the address ask questions.
    app.state.guests = os.environ.get("GUEST_ACCESS") == "on"
    app.state.reviewers = os.environ.get("REVIEWER_ACCESS") != "off"
    per_hour = int(os.environ.get("GUEST_QUESTIONS_PER_HOUR") or "60")
    if per_hour < 1:
        raise RuntimeError("Set GUEST_QUESTIONS_PER_HOUR to 1 or more.")
    app.state.guest_questions = AttemptLimit(per_hour, QUESTION_WINDOW)
    app.state.reports = AttemptLimit(ask.REPORTS_PER_HOUR, QUESTION_WINDOW)
    model = from_env()  # none: the pages still work
    app.state.model = CachingModel(model) if model else None
    app.state.guard = guardian.from_env()  # none: the word patterns alone
    app.state.outside = bool(model and model.outside)  # for the privacy notice
    app.state.questions = ask.queue_for(
        os.environ.get("QUESTIONS_AT_ONCE", ""), app.state.outside)
    # A second opinion on distress, uncached and with the guard's short wait.
    app.state.judge = guardian.ModelJudge(
        replace(model, timeout=guardian.TIMEOUT_SECONDS)) if model else None
    https_only = os.environ.get("COOKIE_SECURE") != "off"
    app.add_middleware(
        SessionMiddleware,
        secret_key=secret,
        same_site="lax",
        https_only=https_only,
        max_age=int(SESSION_LENGTH.total_seconds()),
    )
    app.add_middleware(
        TrustedHostMiddleware,
        allowed_hosts=[h.strip() for h in hosts.split(",") if h.strip()],
    )
    app.add_middleware(Guarded, https_only=https_only)  # outermost
    app.include_router(public.router)
    app.include_router(auth.router)
    app.include_router(records.router)
    app.include_router(reports.router)
    app.include_router(browse.router)
    app.include_router(ask.router)
    # Pictures only, the same for everyone: no sign-in needed.
    app.mount(
        "/static",
        StaticFiles(directory=Path(__file__).parents[1] / "web" / "static"))

    @app.exception_handler(NotSignedIn)
    def to_sign_in(request: Request, error: NotSignedIn):
        return RedirectResponse("/signin", status_code=303)

    @app.get("/")
    def home(member: Member = Depends(require_member)):
        start = "/records" if member.role == "reviewer" else "/ask"
        return RedirectResponse(start, status_code=303)

    return app
