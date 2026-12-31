"""Sign in with an invite key, and sign out."""

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import RedirectResponse
from starlette.datastructures import FormData

from app.api.pages import render
from app.api.security import (
    address,
    checked_form,
    member_for_key,
    sign_in,
    sign_in_guest,
)

router = APIRouter()
# One message for every failure, so it reveals nothing.
FAILED = "That key is not valid"


@router.get("/signin")
def signin_page(request: Request):
    return render(request, "signin.html")


@router.post("/signin")
def signin(request: Request, form: FormData = Depends(checked_form)):
    visitor = address(request)
    limit = request.app.state.attempts
    attempt = limit.start(visitor)
    if attempt is None:
        return render(request, "signin.html", 429, error=FAILED)
    key = str(form.get("key", "")).strip()
    member = member_for_key(request, key)
    if member is None:
        return render(request, "signin.html", 401, error=FAILED)
    limit.succeeded(visitor, attempt)
    sign_in(request, member)
    return RedirectResponse("/", status_code=303)


@router.post("/guest", dependencies=[Depends(checked_form)])
def guest(request: Request):
    if not request.app.state.guests:
        raise HTTPException(404)
    sign_in_guest(request)
    return RedirectResponse("/ask", status_code=303)


@router.post("/signout", dependencies=[Depends(checked_form)])
def signout(request: Request):
    request.session.clear()
    return RedirectResponse("/signin", status_code=303)
