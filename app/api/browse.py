"""Read-only pages for anyone signed in. Facts come only through app/core."""

from fastapi import APIRouter, Depends, HTTPException, Request

from app.api.pages import render
from app.api.security import require_member
from app.core import facts, money, vocabulary
from app.web.queries import to_id

router = APIRouter(dependencies=[Depends(require_member)])


def _session(request: Request):
    with request.app.state.sessions() as session:
        yield session


@router.get("/destinations")
def destinations(request: Request, session=Depends(_session)):
    return render(
        request, "destinations.html", places=facts.destinations(session),
        cities={name: known[:2] for name, known in vocabulary.CITIES.items()})


@router.get("/destinations/{number}")
def destination(number: str, request: Request, session=Depends(_session)):
    key = to_id(number)
    place = facts.destination(session, key) if key else None
    if place is None:
        raise HTTPException(404, "There is no such destination.")
    found = facts.destination_facts(session, place.destination_id)
    rates = facts.exchange_rates(session)
    rates.pop(money.BASE, None)
    # The choice is read from the address and kept nowhere else.
    currency = request.query_params.get("currency", money.BASE)
    if currency not in rates:
        currency = money.BASE
    rate, rate_date = rates.get(currency, (None, None))
    money_tables = [(place.name, money.rows(found.money, currency, rate))]
    if found.baseline_name:
        money_tables.append(
            (f"{found.baseline_name}, for comparison",
             money.rows(found.baseline_money, currency, rate)))
    return render(
        request, "destination.html", place=place, found=found,
        money_tables=money_tables, currency=currency,
        currencies=[money.BASE, *rates],
        rate_line=money.rate_line(currency, rate, rate_date) if rate else None,
    )


@router.get("/safety")
def safety(request: Request, session=Depends(_session)):
    return render(request, "safety.html", scores=facts.safety_scores(session))


@router.get("/roles")
def roles(request: Request, session=Depends(_session)):
    return render(request, "roles.html", roles=facts.role_tracks(session))
