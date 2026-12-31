"""Pages anyone may read before deciding to use the app: no sign-in."""

import os

from fastapi import APIRouter, Request

from app.api.pages import render
from app.core import credits, question_log

router = APIRouter()


@router.get("/privacy")
def privacy(request: Request):
    return render(
        request, "privacy.html",
        operator=os.environ.get("OPERATOR_NAME", "").strip(),
        contact=os.environ.get("CONTACT_EMAIL", "").strip(),
        days=question_log.KEEP.days,
        visitor=request.session.get("visitor_id"))


@router.get("/sources")
def sources(request: Request):
    with request.app.state.sessions() as session:
        found = credits.credits(session)
    return render(request, "sources.html", credits=found)
