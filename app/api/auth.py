"""Sign in with an invite key, and sign out."""

from fastapi import APIRouter, Depends, Request
from fastapi.responses import RedirectResponse
from starlette.datastructures import FormData

from app.api.pages import render
from app.api.security import checked_form, reviewer_for_key, sign_in

router = APIRouter()
# One message for every failure, so it reveals nothing.
FAILED = "That key is not valid"


@router.get("/signin")
def signin_page(request: Request):
    return render(request, "signin.html")


@router.post("/signin")
def signin(request: Request, form: FormData = Depends(checked_form)):
    address = request.client.host if request.client else "unknown"
    limit = request.app.state.attempts
    attempt = limit.start(address)
    if attempt is None:
        return render(request, "signin.html", 429, error=FAILED)
    key = str(form.get("key", "")).strip()
    reviewer = reviewer_for_key(request, key)
    if reviewer is None:
        return render(request, "signin.html", 401, error=FAILED)
    limit.succeeded(address, attempt)
    sign_in(request, reviewer)
    return RedirectResponse("/", status_code=303)


@router.post("/signout", dependencies=[Depends(checked_form)])
def signout(request: Request):
    request.session.clear()
    return RedirectResponse("/signin", status_code=303)
