"""Read-only pages for anyone signed in. Facts come only through app/core."""

from fastapi import APIRouter, Depends, Request

from app.api.pages import render
from app.api.security import require_member
from app.core import facts

router = APIRouter(dependencies=[Depends(require_member)])


def _session(request: Request):
    with request.app.state.sessions() as session:
        yield session


@router.get("/destinations")
def destinations(request: Request, session=Depends(_session)):
    return render(
        request, "destinations.html", places=facts.destinations(session))
