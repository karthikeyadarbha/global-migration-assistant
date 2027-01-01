"""The reports of wrong answers, for reviewers to read."""

from fastapi import APIRouter, Depends, Request

from app.api.pages import render
from app.api.security import require_reviewer
from app.core import question_log

router = APIRouter(dependencies=[Depends(require_reviewer)])


@router.get("/reports")
def reports(request: Request):
    with request.app.state.sessions() as session:
        return render(
            request, "reports.html", reports=question_log.reports(session),
            days=question_log.KEEP.days)
