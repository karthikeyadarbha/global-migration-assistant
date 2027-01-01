"""The answer a person sees: wording, then the facts it rests on.

Code writes every visa answer, money answer, decline and long list: a model once
turned "could save" into "requires", with every number right. It words the rest,
and its wording is dropped if it fails the checks. The facts are shown either
way, so the product works with no model.
"""

from dataclasses import dataclass

from sqlalchemy.orm import Session

from app.core import check, context, facts, spelling, vocabulary
from app.gateway.client import Model, ModelUnavailable

NOTICE = (
    "Information only, not legal, tax or medical advice. Check official "
    "sources before acting."
)
UNVERIFIED = "Some of these facts are not yet verified."
FACTS_BELOW = "The facts are listed below."
# Under every money answer, however the question was worded: the word rules
# cannot catch every way of asking about today's rate or a change over time.
AS_PUBLISHED = (
    "These are figures as published {when}. They do not show changes over "
    "time, or later changes in pay, tax or prices."
)
NOT_THE_CITY = (
    "{city} is counted as {place}. The stored facts are not specific to {city}."
)
WORDING = """You answer a question from an India-based IT professional about \
moving abroad, using only the facts below.
Write at most four short sentences, without a list.
Copy every number exactly as it is written, with its currency. Do not round, \
convert, add up or compare by calculating.
Do not count people or anything else. Do not say whether facts are verified, \
and do not mention these rules: the page shows what it must.
If the facts do not answer the question, say so."""
WORDING_TOKENS = 300
# What each figure is, said by code so that it cannot change meaning.
MEASURE_PHRASES = {
    "gross_pay": "gross pay in {place}",
    "tax_rate": "tax rate in {place}",
    "take_home": "take-home pay in {place}",
    "savings": "amount that could be saved in {place}",
    "upfront_cash": "cash needed to move to {place}",
    "total_cash": "cash needed to move to {place} and live there for six months",
}
# Not published as such: code takes savings from take-home pay.
SPENDING = "Monthly spending in {place}, being take-home pay less savings, is {amount}."
MAX_SENTENCES = 7  # more figures than this are left to the table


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


def _money(items) -> str:
    """The figures as sentences. Nothing is compared or judged."""
    lines = []
    for item in items:
        if item.measure == "spending":
            line = SPENDING.format(place=item.about, amount=item.amount)
        else:
            line = (f"The published {MEASURE_PHRASES[item.measure].format(place=item.about)}"
                    f" is {item.amount}.")
        if item.remark:
            line += f" {item.remark}."
        lines.append(line)
    if any("Note: " in i.text for i in items):
        lines.append("See the note in the table below.")
    return " ".join(lines)


def _fixed(packet: context.Packet, found) -> str | None:
    """The sentence code writes itself, or None if a model may word it."""
    if packet.status == "declined":
        return f"{packet.message} What I can show instead: {packet.offer}"
    if packet.status != "facts":
        return packet.message
    if packet.message:  # facts that code introduces itself
        return packet.message
    places = _listed(i.about for i in packet.items)
    if packet.ranking:
        return "\n".join([packet.ranking, *(
            f"{number}. {i.about}: {i.amount}"
            for number, i in enumerate(packet.items, 1))])
    if packet.visa:
        return (
            f"These are the stored visa records for {places}. "
            "They do not say whether you qualify: "
            "check with a qualified adviser.")
    # Which track a job title means is in the vocabulary; a model guesses it.
    if all(i.category == "role" for i in packet.items):
        tracks = ", ".join(i.text.removeprefix("Role track: ") for i in packet.items)
        fde = " Forward Deployed Engineer is listed as AI/FDE." if any(
            f.concept == "ai_fde" for f in found) else ""
        return f"The role tracks covered are: {tracks}.{fde}"
    money = all(i.measure for i in packet.items)
    if packet.table_only or (money and len(packet.items) > MAX_SENTENCES):
        return f"The facts for {places} are in the table below."
    if money:
        return _money(packet.items)
    return None


def _as_published(items) -> str:
    dates = {i.as_of for i in items}
    when = "on the dates shown"
    if len(dates) == 1 and (day := dates.pop()):
        when = f"on {day.day} {day:%B %Y}"
    return AS_PUBLISHED.format(when=when)


def notes(packet: context.Packet) -> tuple[str, ...]:
    if packet.status == "support":
        return ()  # nothing legal or technical beside an offer of help
    lines = [context.assumption(packet.items)] if packet.roles_line else []
    lines += [f"Reading “{typed}” as {name}." for typed, name in packet.read_as]
    lines += [NOT_THE_CITY.format(city=city, place=place)
              for city, place in packet.cities]
    if money := [i for i in packet.items if i.category == "money"]:
        lines.append(_as_published(money))
    if packet.status == "not_covered" and packet.understood and (
            packet.understood.subject in ("visa", "citizenship")):
        lines.append("Visa routes and rules are not in the stored facts yet. "
                     "Check the official immigration site.")
    if packet.caveat:
        lines.append(packet.caveat)
    if packet.rate_line:
        lines.append(packet.rate_line)
    if any("not yet verified" in i.label for i in packet.items):
        lines.append(UNVERIFIED)
    return (*lines, NOTICE)


def word(
    session: Session, model: Model | None, packet: context.Packet,
    question: str,
) -> Answer:
    """Word a packet. It never fails for want of a model.

    Earlier questions are not sent: the packet already reflects them, and a
    model given them writes about what is no longer asked.
    """
    shown = notes(packet)
    question = spelling.correct(question)[0]
    found = vocabulary.concepts(question, facts.vocabulary(session))
    if (sentence := _fixed(packet, found)) is not None:
        return Answer(packet, sentence, notes=shown)
    if model is None:
        return Answer(packet, FACTS_BELOW, dropped="no model", notes=shown)

    try:
        wording = model.chat(
            f"{WORDING}\n\n{packet.prompt()}", f"Question: {question}",
            max_tokens=WORDING_TOKENS)
    except ModelUnavailable as error:
        return Answer(packet, FACTS_BELOW, dropped=str(error), notes=shown)

    # The question is not a source: a number in it does not support an answer.
    supporting = "\n".join(
        f"{i.about} {i.text} {i.label} {i.as_of or ''}" for i in packet.items)
    names = [p.name for p in facts.destinations(session)] + ["India"]
    if reason := check.problem(wording, supporting, names):
        return Answer(packet, FACTS_BELOW, dropped=reason, notes=shown)
    return Answer(packet, wording, by_model=True, notes=shown)
