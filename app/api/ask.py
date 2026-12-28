"""The question page. The facts are sent first, then the wording.

The browser holds the earlier questions and sends them back with the next one.
Nothing asked is stored or logged here.
"""

import logging
import threading
from concurrent.futures import ThreadPoolExecutor

from fastapi import APIRouter, Depends, Request
from fastapi.responses import StreamingResponse
from starlette.datastructures import FormData

from app.api.pages import render, templates
from app.api.security import checked_form, csrf_token, require_member
from app.core import answer, context

router = APIRouter(dependencies=[Depends(require_member)])
log = logging.getLogger(__name__)

WAITING_LIMIT = 4
WAIT_SECONDS = 30.0
QUESTION_CHARS = 500
BUSY = "Other questions are being answered. Try again in a moment."
EMPTY = "Type a question."
# Where the page is cut, so that the facts go out before the wording is ready.
ANSWER_HERE = "<!--answer-->"


class QuestionQueue:
    """One question at a time reaches the model; a few may wait their turn."""

    def __init__(self, waiting: int = WAITING_LIMIT, seconds: float = WAIT_SECONDS):
        self.limit = waiting
        self.seconds = seconds
        self.waiting = 0
        self._turn = threading.Lock()
        self._count = threading.Lock()
        # A thread of its own finishes the wording and gives up the turn, even
        # if the person closes the page before reading it.
        self.worker = ThreadPoolExecutor(max_workers=1)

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


def _page(request: Request, status_code: int = 200, **values):
    values.setdefault("question", "")
    values.setdefault("earlier", ())
    return render(request, "ask.html", status_code, **values)


@router.get("/ask")
def ask_page(request: Request):
    return _page(request)


@router.post("/ask")
def ask(request: Request, form: FormData = Depends(checked_form)):
    def text(value) -> str:
        return " ".join(str(value).split())[:QUESTION_CHARS]

    question = text(form.get("question", ""))
    earlier = tuple(filter(None, map(text, form.getlist("earlier"))))
    earlier = earlier[-context.HISTORY_TURNS:]
    if not question:
        return _page(request, 400, earlier=earlier, error=EMPTY)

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
                packet, answer.FACTS_ABOVE, notes=answer.notes(packet))
        finally:
            queue.leave()

    later = None
    try:
        with sessions() as session:
            packet = context.build(session, model, question, earlier)
        before, after = templates.get_template("ask.html").render(
            request=request, csrf_token=csrf_token(request),
            member=request.state.member, asked=question, question="",
            earlier=(*earlier, question)[-context.HISTORY_TURNS:],
            previous=earlier, packet=packet, notes=answer.notes(packet),
        ).split(ANSWER_HERE)
        later = queue.worker.submit(wording)
    finally:
        if later is None:  # the worker never took over the turn
            queue.leave()

    def parts():
        yield before
        yield templates.get_template("_answer.html").render(answer=later.result())
        yield after

    return StreamingResponse(
        parts(), media_type="text/html", headers={"Cache-Control": "no-store"})
