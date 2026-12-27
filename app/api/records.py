"""The record list, one record, the three review actions and editing.

No rules here: every change goes through app/review/rules.py.
"""

from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import RedirectResponse
from starlette.datastructures import FormData

from app.api.pages import render
from app.api.security import Reviewer, checked_form, require_reviewer
from app.data.audit import acting_as
from app.data.models_facts import Note, RouteRequirement, VisaRoute
from app.data.models_reference import Source
from app.review import rules
from app.web import forms, queries

router = APIRouter(prefix="/records", dependencies=[Depends(require_reviewer)])


def _session(request: Request):
    with request.app.state.sessions() as session:
        yield session


def _row(session, kind: str, number: str):
    row = queries.get(session, kind, number)
    if row is None:
        raise HTTPException(404, "There is no such record.")
    return row


def _seen(form) -> datetime:
    try:
        return datetime.fromisoformat(str(form.get("seen", "")))
    except ValueError:
        raise HTTPException(400, "The form is incomplete.") from None


def _url(row, filters: queries.Filters, suffix: str = "", **extra) -> str:
    path = f"/records/{row.__tablename__}/{queries.record_id(row)}{suffix}"
    return path + filters.query_string(**extra)


def _stale(request, session, kind, number, filters, message):
    row = _row(session, kind, number)
    current = queries.current_version(session, row) or row
    return render(
        request, "stale.html", 409, message=message,
        link=_url(current, filters),
    )


@router.get("")
def records(request: Request, session=Depends(_session)):
    filters = queries.Filters.read(request.query_params)
    text = request.query_params.get("page", "1")
    number = max(1, int(text)) if text.isdecimal() and len(text) < 10 else 1
    names = queries.destinations(session)
    rows, total = queries.page(session, filters, number)
    return render(
        request, "records.html",
        rows=[(row, queries.title(session, row, names), _url(row, filters))
              for row in rows],
        counts=queries.status_counts(session, filters),
        filters=filters, types=list(forms.TABLES), destinations=names,
        statuses=queries.STATUSES, total=total, page=number,
        previous=filters.query_string(page=number - 1) if number > 1 else None,
        following=(filters.query_string(page=number + 1)
                   if number * queries.PAGE_SIZE < total else None),
    )


def _addable(kind: str):
    model = forms.TABLES.get(kind)
    if model not in rules.ADDABLE:
        raise HTTPException(404, "Records of this kind cannot be added.")
    return model


def _route(request, session):
    """The route a new requirement belongs to, from the address."""
    return _row(session, "visa_route", request.query_params.get("route", ""))


def _add_page(request, session, model, route, form=None, status=200, **context):
    filters = queries.Filters.read(request.query_params)
    values = {} if form is None else {
        k: v for k, v in form.items() if isinstance(v, str)
    }
    names = queries.destinations(session)
    kind = forms.label(model.__tablename__).lower()
    if model is RouteRequirement:
        heading = f"Add a requirement to {queries.title(session, route, names)}"
        action = f"/records/{model.__tablename__}/new?route={route.visa_route_id}"
        cancel, choose = _url(route, filters), None
    else:
        heading = f"Add a {kind}"
        action = f"/records/{model.__tablename__}/new"
        cancel = "/records"
        choose = queries.destinations(session, moving_to=True)
    return render(
        request, "edit.html", status, heading=heading, adding=True,
        fields=forms.fields(model), values=values, choose=choose,
        source_types=rules.SOURCE_TYPES, destinations=None, named=set(),
        action=action, cancel=cancel, **context,
    )


@router.get("/{kind}/new")
def add_page(kind: str, request: Request, session=Depends(_session)):
    model = _addable(kind)
    route = None
    if model is RouteRequirement:
        route = _route(request, session)
        if route.superseded_at is not None:
            return _stale(
                request, session, "visa_route", str(route.visa_route_id),
                queries.Filters(), "This is an old version of the route.",
            )
    return _add_page(request, session, model, route)


@router.post("/{kind}/new")
def add(
    kind: str, request: Request,
    form: FormData = Depends(checked_form),
    reviewer: Reviewer = Depends(require_reviewer),
    session=Depends(_session),
):
    model = _addable(kind)
    route = _route(request, session) if model is RouteRequirement else None
    try:
        with acting_as(reviewer.name):  # a new source is written first
            values = forms.parse(model, form)
            values["source_locator"] = str(form.get("source_locator", "")).strip()
            values["as_of"] = forms.parse_date(
                str(form.get("as_of", "")), "source date")
            values["source_id"] = rules.find_or_add_source(
                session, str(form.get("source_link", "")),
                str(form.get("source_owner", "")),
                str(form.get("source_type", "")),
            ).source_id
            if route is not None:
                values["visa_route_id"] = route.visa_route_id
            else:
                values["destination_id"] = queries.to_id(
                    form.get("destination_id"))
            row = rules.add(session, model, values, reviewer=reviewer.name)
        url = _url(row, queries.Filters())
        session.commit()
    except rules.StaleRecord as error:
        session.rollback()
        return _stale(
            request, session, "visa_route", request.query_params["route"],
            queries.Filters(), str(error),
        )
    except rules.RuleError as error:
        session.rollback()
        route = _route(request, session) if model is RouteRequirement else None
        return _add_page(
            request, session, model, route, form, 422, error=str(error))
    return RedirectResponse(url, status_code=303)


def _record_page(request, session, row, filters, status=200, **context):
    names = queries.destinations(session)
    source = session.get(Source, row.source_id)
    versions, log = queries.history(session, row, names)
    following = queries.next_record(session, row, filters)
    try:
        default_due = rules.default_review_due(row)
    except rules.RuleError:
        default_due = None
    current = queries.current_version(session, row)
    children = []
    if isinstance(row, VisaRoute):
        children = [
            (child, _url(child, filters, type=None, after=None))
            for child in queries.requirements(session, row)
        ]
    return render(
        request, "record.html", status,
        row=row, kind=row.__tablename__, title=queries.title(session, row, names),
        values=queries.shown_values(session, row, names),
        source=source, clickable=rules.is_web_link(source.link),
        versions=[(v, _url(v, filters), differs) for v, _, differs in versions],
        log=log, requirements=children, default_due=default_due,
        is_current=row.superseded_at is None,
        current_link=_url(current, filters) if current else None,
        next_link=_url(following, filters, after=None) if following else None,
        list_link="/records" + filters.query_string(after=None),
        add_requirement=(
            f"/records/route_requirement/new?route={row.visa_route_id}"
            if isinstance(row, VisaRoute) else None),
        here=_url(row, filters), edit_link=_url(row, filters, "/edit"),
        action=lambda name: _url(row, filters, f"/{name}"),
        **context,
    )


@router.get("/{kind}/{number}")
def record(kind: str, number: str, request: Request, session=Depends(_session)):
    filters = queries.Filters.read(request.query_params)
    return _record_page(request, session, _row(session, kind, number), filters)


def _act(request, session, kind, number, form, reviewer, action):
    filters = queries.Filters.read(request.query_params)
    row = _row(session, kind, number)
    seen = _seen(form)
    try:
        action(session, row, reviewer=reviewer.name, seen=seen)
        session.commit()
    except rules.StaleRecord as error:
        session.rollback()
        return _stale(request, session, kind, number, filters, str(error))
    except rules.RuleError as error:
        session.rollback()
        return _record_page(
            request, session, _row(session, kind, number), filters, 422,
            error=str(error),
        )
    return RedirectResponse(_url(row, filters), status_code=303)


@router.post("/{kind}/{number}/approve")
def approve(
    kind: str, number: str, request: Request,
    form: FormData = Depends(checked_form),
    reviewer: Reviewer = Depends(require_reviewer),
    session=Depends(_session),
):
    def action(session, row, **who):
        due = forms.parse_date(str(form.get("review_due", "")), "review_due")
        rules.approve(session, row, review_due=due, **who)

    return _act(request, session, kind, number, form, reviewer, action)


@router.post("/{kind}/{number}/needs-work")
def needs_work(
    kind: str, number: str, request: Request,
    form: FormData = Depends(checked_form),
    reviewer: Reviewer = Depends(require_reviewer),
    session=Depends(_session),
):
    def action(session, row, **who):
        rules.needs_work(session, row, reason=str(form.get("reason", "")), **who)

    return _act(request, session, kind, number, form, reviewer, action)


@router.post("/{kind}/{number}/reject")
def reject(
    kind: str, number: str, request: Request,
    form: FormData = Depends(checked_form),
    reviewer: Reviewer = Depends(require_reviewer),
    session=Depends(_session),
):
    def action(session, row, **who):
        rules.reject(session, row, reason=str(form.get("reason", "")), **who)

    return _act(request, session, kind, number, form, reviewer, action)


def _edit_page(request, session, row, filters, form=None, status=200, **context):
    model = type(row)
    source = session.get(Source, row.source_id)
    if form is None:
        values = {
            f.name: forms.as_text(getattr(row, f.name)) for f in forms.fields(model)
        }
        values["source_link"] = (
            source.link if rules.is_web_link(source.link) else "")
        named = (queries.named_destinations(session, row)
                 if isinstance(row, Note) else set())
        seen = row.updated_at.isoformat()
    else:  # show again what the reviewer typed
        values = {k: v for k, v in form.items() if isinstance(v, str)}
        named = {int(v) for v in form.getlist("destinations") if v.isdecimal()}
        seen = values.get("seen", "")
    names = queries.destinations(session)
    return render(
        request, "edit.html", status,
        heading=f"Edit: {queries.title(session, row, names)}",
        fields=forms.fields(model), values=values, seen=seen,
        source=source, row=row, source_types=rules.SOURCE_TYPES,
        destinations=names if model is Note else None, named=named,
        action=_url(row, filters, "/edit"), cancel=_url(row, filters),
        **context,
    )


@router.get("/{kind}/{number}/edit")
def edit_page(kind: str, number: str, request: Request, session=Depends(_session)):
    filters = queries.Filters.read(request.query_params)
    row = _row(session, kind, number)
    if row.superseded_at is not None:
        return _stale(
            request, session, kind, number, filters,
            "This is an old version and cannot be edited.",
        )
    return _edit_page(request, session, row, filters)


def _changes(session, row, form) -> dict:
    """The edit form as the changes that rules.edit expects."""
    changes = forms.parse(type(row), form)
    changes["source_locator"] = str(form.get("source_locator", "")).strip()
    # An empty date keeps the current one, unless the source changes.
    if as_of := forms.parse_date(str(form.get("as_of", "")), "source date"):
        changes["as_of"] = as_of
    link = str(form.get("source_link", "")).strip()
    if link and link != session.get(Source, row.source_id).link:
        changes["source_id"] = rules.find_or_add_source(
            session, link, str(form.get("source_owner", "")),
            str(form.get("source_type", "")),
        ).source_id
    return changes


@router.post("/{kind}/{number}/edit")
def edit(
    kind: str, number: str, request: Request,
    form: FormData = Depends(checked_form),
    reviewer: Reviewer = Depends(require_reviewer),
    session=Depends(_session),
):
    filters = queries.Filters.read(request.query_params)
    row = _row(session, kind, number)
    seen = _seen(form)
    try:
        with acting_as(reviewer.name):  # a new source is written first
            destination_ids = None
            if isinstance(row, Note):
                destination_ids = {
                    int(v) for v in form.getlist("destinations") if v.isdecimal()
                }
            new = rules.edit(
                session, row, reviewer=reviewer.name, seen=seen,
                changes=_changes(session, row, form),
                destination_ids=destination_ids,
            )
        old_id = queries.record_id(row)
        url = _url(new, filters, after=filters.after or old_id)
        session.commit()
    except rules.StaleRecord as error:
        session.rollback()
        return _stale(request, session, kind, number, filters, str(error))
    except rules.RuleError as error:
        session.rollback()
        return _edit_page(
            request, session, _row(session, kind, number), filters, form, 422,
            error=str(error),
        )
    return RedirectResponse(url, status_code=303)
