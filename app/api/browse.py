"""Read-only pages for anyone signed in. Facts come only through app/core."""

from fastapi import APIRouter, Depends, HTTPException, Request

from app.api.pages import render
from app.api.security import require_member
from app.core import facts
from app.web import money
from app.web.queries import to_id

router = APIRouter(dependencies=[Depends(require_member)])


def _session(request: Request):
    with request.app.state.sessions() as session:
        yield session


@router.get("/destinations")
def destinations(request: Request, session=Depends(_session)):
    return render(
        request, "destinations.html", places=facts.destinations(session))


@router.get("/destinations/{number}")
def destination(number: str, request: Request, session=Depends(_session)):
    key = to_id(number)
    place = facts.destination(session, key) if key else None
    if place is None:
        raise HTTPException(404, "There is no such destination.")
    found = facts.destination_facts(session, place.destination_id)
    money_tables = [(place.name, money.rows(found.money))]
    if found.baseline_name:
        money_tables.append(
            (f"{found.baseline_name}, for comparison",
             money.rows(found.baseline_money)))
    return render(
        request, "destination.html", place=place, found=found,
        money_tables=money_tables,
    )
