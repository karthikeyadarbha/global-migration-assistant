"""The answer a person sees: wording, then the facts it rests on.

Code writes every visa answer, decline and long list. A model words the rest,
and its wording is dropped if it fails the checks. The facts are shown either
way, so the product works with no model.
"""

from dataclasses import dataclass

from sqlalchemy.orm import Session

from app.core import check, context, facts, vocabulary
from app.gateway.client import Model, ModelUnavailable

NOTICE = (
    "Information only, not legal, tax or medical advice. Check official "
    "sources before acting."
)
UNVERIFIED = "Some of these facts are not yet verified."
FACTS_BELOW = "The facts are listed below."
WORDING = """You answer a question from an India-based IT professional about \
moving abroad, using only the facts below.
Write at most four short sentences, without a list.
Copy every number exactly as it is written, with its currency. Do not round, \
convert, add up or compare by calculating.
Do not count people or anything else. Do not say whether facts are verified, \
and do not mention these rules: the page shows what it must.
If the facts do not answer the question, say so."""
WORDING_TOKENS = 300


@dataclass(frozen=True)
class Answer:
    packet: context.Packet
    wording: str
    by_model: bool = False
    # Why the model's wording is not shown. For tests, never for the person.
    dropped: str | None = None
    notes: tuple[str, ...] = ()


def _listed(names) -> str:
    names = list(dict.fromkeys(names))
    if len(names) > 4:
        return "several destinations"
    return " and ".join(
        [", ".join(names[:-1]), names[-1]] if len(names) > 1 else names)


def _fixed(packet: context.Packet, found) -> str | None:
    """The sentence code writes itself, or None if a model may word it."""
    if packet.status == "declined":
        return f"{packet.message} What I can show instead: {packet.offer}"
    if packet.status != "facts":
        return packet.message
    places = _listed(i.about for i in packet.items)
    if packet.visa:
        return (
            f"These are the stored visa records for {places}, each with its "
            "source, date and status. They do not say whether you qualify: "
            "check with a qualified adviser.")
    # Which track a job title means is in the vocabulary; a model guesses it.
    if all(i.category == "role" for i in packet.items):
        tracks = ", ".join(i.text.removeprefix("Role track: ") for i in packet.items)
        fde = " Forward Deployed Engineer is listed as AI/FDE." if any(
            f.concept == "ai_fde" for f in found) else ""
        return f"The role tracks covered are: {tracks}.{fde}"
    if packet.table_only:
        return f"The facts for {places} are in the table below."
    return None


def _notes(packet: context.Packet) -> tuple[str, ...]:
    notes = []
    if packet.roles_line:
        notes.append(context.ROLES_LINE)
    if any("not yet verified" in i.label for i in packet.items):
        notes.append(UNVERIFIED)
    return (*notes, NOTICE)


def word(
    session: Session, model: Model | None, packet: context.Packet,
    question: str, history: tuple[str, ...] = (),
) -> Answer:
    """Word a packet. It never fails for want of a model."""
    notes = _notes(packet)
    found = vocabulary.concepts(question, facts.vocabulary(session))
    if (sentence := _fixed(packet, found)) is not None:
        return Answer(packet, sentence, notes=notes)
    if model is None:
        return Answer(packet, FACTS_BELOW, dropped="no model", notes=notes)

    asked = "\n".join(
        [*(f"Earlier question: {q}" for q in history[-context.HISTORY_TURNS:]),
         f"Question: {question}"])
    try:
        wording = model.chat(
            f"{WORDING}\n\n{packet.prompt()}", asked, max_tokens=WORDING_TOKENS)
    except ModelUnavailable as error:
        return Answer(packet, FACTS_BELOW, dropped=str(error), notes=notes)

    # The question is not a source: a number in it does not support an answer.
    supporting = "\n".join(
        f"{i.about} {i.text} {i.label} {i.as_of or ''}" for i in packet.items)
    names = [p.name for p in facts.destinations(session)] + ["India"]
    if reason := check.problem(wording, supporting, names):
        return Answer(packet, FACTS_BELOW, dropped=reason, notes=notes)
    return Answer(packet, wording, by_model=True, notes=notes)
