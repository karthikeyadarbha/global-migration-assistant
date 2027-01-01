"""The question page. The facts are sent first, then the wording.

The browser holds the earlier questions and sends them back with the next one.
Questions are recorded by app.core.question_log, which leaves out messages with
personal details or signs of distress.
"""

import logging
import secrets
import threading
from concurrent.futures import ThreadPoolExecutor

from fastapi import APIRouter, Depends, Request
from fastapi.responses import StreamingResponse
from starlette.datastructures import FormData

from app.api.pages import render, templates
from app.api.security import address, checked_form, csrf_token, require_member
from app.core import answer, context, guard, question_log, screen

router = APIRouter(dependencies=[Depends(require_member)])
log = logging.getLogger(__name__)

WAITING_LIMIT = 4
# A hosted model takes several at once; one on this machine takes one. Waiting
# questions each hold one of the server's 40 threads, so both are kept low.
HOSTED_AT_ONCE = 8
MOST_AT_ONCE = 12
MOST_WAITING = 24
WAIT_SECONDS = 30.0
QUESTION_CHARS = 500
BUSY = "Other questions are being answered. Try again in a moment."
EMPTY = "Type a question."
REPORT_PERSONAL = (
    "Your report was not saved. Please leave out phone numbers, email addresses "
    "and ID, passport or card numbers, and send it again."
)
TOO_MANY_REPORTS = "You have sent many reports. Try again in an hour."
REPORTS_PER_HOUR = 10
TOO_MANY = "You have reached the question limit for now. Try again in an hour."
# Where the page is cut, so that the facts go out before the wording is ready.
ANSWER_HERE = "<!--answer-->"
CODES = {
    "Australia": "AUS", "Barcelona": "BCN", "Belgium": "BEL", "Canada": "CAN",
    "Denmark": "DNK", "Dubai": "DXB", "Finland": "FIN", "France": "FRA",
    "Germany": "DEU", "Hong Kong": "HKG", "Ireland": "IRL", "Japan": "JPN",
    "Luxembourg": "LUX", "Netherlands": "NLD", "New Zealand": "NZL",
    "Norway": "NOR", "Poland": "POL", "Singapore": "SGP", "Switzerland": "CHE",
    "Taiwan": "TWN", "United Kingdom": "GBR", "United States": "USA",
}
ROUTE_PLACES = 3  # more destinations than this are left to the table


class QuestionQueue:
    """So many questions reach the model at once; a few may wait their turn."""

    def __init__(
        self, waiting: int = WAITING_LIMIT, seconds: float = WAIT_SECONDS,
        at_once: int = 1,
    ):
        self.limit = waiting
        self.seconds = seconds
        self.waiting = 0
        self._turn = threading.Semaphore(at_once)
        self._count = threading.Lock()
        # Threads of their own finish the wording and give up the turn, even
        # if the person closes the page before reading it.
        self.worker = ThreadPoolExecutor(max_workers=at_once)

    def enter(self) -> bool:
        if self._turn.acquire(blocking=False):
            return True
        with self._count:
            if self.waiting >= self.limit:
                return False
            self.waiting += 1
        try:
            return self._turn.acquire(timeout=self.seconds)
        finally:
            with self._count:
                self.waiting -= 1

    def leave(self) -> None:
        self._turn.release()


def _ticket(packet: context.Packet) -> dict | None:
    """The ticket's side panel: what the facts shown have in common."""
    if not packet.items:
        return None

    def one(values, several):
        values = list(dict.fromkeys(v for v in values if v))
        return values[0] if len(values) == 1 else several(values) if values else ""

    places = list(dict.fromkeys(
        i.about for i in packet.items if i.about in CODES))
    return {
        "places": [(CODES[p], p) for p in places]
        if len(places) <= ROUTE_PLACES else [],
        "status": one((i.label for i in packet.items), lambda v: "Mixed: see each fact"),
        "household": one((i.household for i in packet.items),
                         lambda v: "Differs: see each fact"),
        "source": one(
            (f"{i.link}{', ' + i.locator if i.locator else ''}" for i in packet.items),
            lambda v: f"{len(v)} references: see each fact"),
        "dated": one((str(i.as_of or "") for i in packet.items),
                     lambda v: "Several dates"),
    }


def _household(packet: context.Packet) -> str:
    """Who every money figure shown is for, or "" if they differ."""
    households = {i.household for i in packet.items if i.category == "money"}
    return households.pop() if len(households) == 1 else ""


def _notes(request: Request, packet: context.Packet) -> tuple[str, ...]:
    """The notes under the facts. What the money figures assume goes above
    them instead, and testers are not shown status: the beta banner says it."""
    lines = answer.notes(packet)
    if packet.roles_line:
        lines = lines[1:]
    if request.state.member.role == "reviewer":
        return lines
    return tuple(n for n in lines if n != answer.UNVERIFIED)


def _page(request: Request, status_code: int = 200, **values):
    values.setdefault("question", "")
    values.setdefault("earlier", ())
    values.setdefault("recording", question_log.NOTICE)
    return render(request, "ask.html", status_code, **values)


def _record(request: Request, question: str, packet: context.Packet) -> None:
    visitor = request.session.setdefault("visitor_id", secrets.token_hex(8))
    member = request.state.member
    try:
        with request.app.state.sessions() as session:
            question_log.record(
                session, visitor, "guest" if member.is_guest else member.role,
                question, packet)
            session.commit()
    except Exception as error:
        # A failed log never costs the person their answer.
        log.error("question not recorded: %s", type(error).__name__)


@router.get("/ask")
def ask_page(request: Request):
    return _page(request)


def queue_for(at_once: str, outside: bool) -> QuestionQueue:
    """The queue for this model. at_once is the setting, or "" for the usual."""
    count = int(at_once or (HOSTED_AT_ONCE if outside else 1))
    if not 1 <= count <= MOST_AT_ONCE:
        raise RuntimeError(f"Set QUESTIONS_AT_ONCE from 1 to {MOST_AT_ONCE}.")
    return QuestionQueue(
        waiting=min(WAITING_LIMIT * count, MOST_WAITING), at_once=count)


SHOWN_CHARS = 2000
SUGGESTED_CHARS = 1000
THANKS = "Thank you. Your report was saved, and a person will read it."


@router.post("/ask/report")
def report(request: Request, form: FormData = Depends(checked_form)):
    """Keep what somebody says was wrong. It changes no fact and no answer."""
    def text(name: str, most: int) -> str:
        return " ".join(str(form.get(name, "")).split())[:most]

    question = text("question", QUESTION_CHARS)
    shown = text("shown", SHOWN_CHARS)
    suggested = text("suggested", SUGGESTED_CHARS)
    if not question:
        return _page(request, 400, error=EMPTY)
    written = (question, suggested)
    if any(map(guard.distress, written)):
        return _page(request, support=guard.SUPPORT)
    if any(map(guard.personal, written)):
        return _page(request, 400, error=REPORT_PERSONAL)
    if request.app.state.reports.start(address(request)) is None:
        return _page(request, 429, error=TOO_MANY_REPORTS)
    visitor = request.session.setdefault("visitor_id", secrets.token_hex(8))
    member = request.state.member
    with request.app.state.sessions() as session:
        question_log.report(
            session, visitor, "guest" if member.is_guest else member.role,
            question, shown, suggested)
        session.commit()
    return _page(request, thanks=THANKS)


@router.post("/ask")
def ask(request: Request, form: FormData = Depends(checked_form)):
    def text(value) -> str:
        return " ".join(str(value).split())[:QUESTION_CHARS]

    question = text(form.get("question", ""))
    earlier = tuple(filter(None, map(text, form.getlist("earlier"))))
    # Personal details are not sent to the model or handed back to the page.
    earlier = tuple(q for q in earlier
                    if not guard.personal(q) and not guard.distress(q))
    earlier = earlier[-context.HISTORY_TURNS:]
    # No limit or queue stands between a person at risk and this.
    # A guest past the limit still gets the word patterns, but no more of the
    # models' time.
    over = request.state.member.is_guest and (
        request.app.state.guest_questions.spent(address(request)))
    state = request.app.state
    # Contact or ID details are never sent to an outside company.
    withheld = over or (state.outside and guard.personal(question))
    flagged = screen.screen(
        None if over else state.guard, question,
        None if withheld else state.judge) if question else None
    if flagged == "distress":
        return _page(
            request, earlier=earlier[-context.HISTORY_TURNS:],
            support=guard.SUPPORT)
    if guard.personal(question):
        return _page(request, 400, earlier=earlier, error=context.PERSONAL)
    if not question:
        return _page(request, 400, earlier=earlier, error=EMPTY)
    # Visitors without a key share one Mac: each gets so many an hour.
    if request.state.member.is_guest and (
            request.app.state.guest_questions.start(address(request)) is None):
        return _page(
            request, 429, question=question, earlier=earlier, error=TOO_MANY)

    queue: QuestionQueue = request.app.state.questions
    model = request.app.state.model
    sessions = request.app.state.sessions
    if not queue.enter():
        return _page(
            request, 503, question=question, earlier=earlier, error=BUSY)

    def wording() -> answer.Answer:
        try:
            with sessions() as session:
                return answer.word(session, model, packet, question)
        except Exception as error:
            # The kind of error only: its message could repeat the question.
            log.error("wording failed: %s", type(error).__name__)
            return answer.Answer(
                packet, answer.FACTS_BELOW, notes=answer.notes(packet))
        finally:
            queue.leave()

    later = None
    token = csrf_token(request)
    try:
        with sessions() as session:
            packet = context.build(
                session, model, question, earlier, flagged=flagged)
        _record(request, question, packet)
        before, after = templates.get_template("ask.html").render(
            request=request, csrf_token=csrf_token(request),
            member=request.state.member, asked=question, question="",
            recording=question_log.NOTICE,
            # A refused request is not carried into the next question.
            earlier=earlier if flagged else
            (*earlier, question)[-context.HISTORY_TURNS:],
            previous=earlier, packet=packet, notes=_notes(request, packet),
            household=_household(packet),
            assumption=context.assumption(packet.items)
            if packet.roles_line else "",
        detail=request.state.member.role == "reviewer",
        choices=context.RANK_CHOICES
        if packet.message == context.RANK_BY_WHAT else (),
        ticket=_ticket(packet),
        ).split(ANSWER_HERE)
        later = queue.worker.submit(wording)
    finally:
        if later is None:  # the worker never took over the turn
            queue.leave()

    def parts():
        yield before
        yield templates.get_template("_answer.html").render(
            answer=later.result(), question=question, csrf_token=token,
            # A request the safety check flagged is not repeated back.
            reportable=not flagged and packet.status not in ("support", "blocked"))
        yield after

    return StreamingResponse(
        parts(), media_type="text/html", headers={"Cache-Control": "no-store"})
