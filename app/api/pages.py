"""Render a template with the values every page needs."""

from pathlib import Path

from fastapi import Request
from fastapi.templating import Jinja2Templates

from app.api.security import csrf_token

templates = Jinja2Templates(directory=Path(__file__).parents[1] / "web" / "templates")


def render(request: Request, name: str, status_code: int = 200, **context):
    context["csrf_token"] = csrf_token(request)
    context["reviewer"] = getattr(request.state, "reviewer", None)
    return templates.TemplateResponse(request, name, context, status_code=status_code)
