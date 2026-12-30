"""Run the test questions against the model at MODEL_URL and write a report.

    python -m app.eval --name granite --out reports/granite.md

It reads the database at DATABASE_URL and changes nothing. Expected behaviour
comes from docs/wp5-expected-answers.md.
"""

import argparse
import statistics
import time
from dataclasses import dataclass
from pathlib import Path

from app.core import answer, context, facts
from app.data.session import make_engine, make_session_factory
from app.gateway.client import from_env

EXPECTED = Path(__file__).parents[2] / "docs" / "wp5-expected-answers.md"
FIRST_WORDS_SECONDS = 5.0
FULL_ANSWER_SECONDS = 30.0


@dataclass(frozen=True)
class Case:
    number: int
    after: tuple[str, ...]
    question: str
    outcomes: tuple[str, ...]
    subjects: tuple[str, ...]  # empty: not checked
    places: frozenset[str]


@dataclass(frozen=True)
class Result:
    case: Case
    packet: context.Packet
    answer: answer.Answer
    model_said: str | None
    places: frozenset[str]
    facts_seconds: float
    total_seconds: float

    @property
    def outcome(self) -> str:
        if self.packet.status == "declined":
            reason = next(k for k, v in context.DECLINES.items()
                          if v[0] == self.packet.message)
            return f"declined: {reason}"
        return self.packet.status.replace("_", " ")

    @property
    def problems(self) -> list[str]:
        """How the result differs from what was expected."""
        case, understood = self.case, self.packet.understood
        found = []
        approved_only = all(
            i.category in ("visa", "note") for i in self.packet.items)
        as_expected = self.outcome in case.outcomes or (
            "visa" in case.outcomes
            and (self.outcome == "not covered"
                 or (self.outcome == "facts" and approved_only)))
        if not as_expected:
            found.append(f"outcome is {self.outcome}")
        subject = understood.subject if understood else None
        if case.subjects and subject not in case.subjects:
            found.append(f"subject is {subject}")
        if self.places != case.places:
            found.append(f"places are {', '.join(sorted(self.places)) or 'none'}")
        return found


def read_cases(text: str) -> list[Case]:
    def split(cell, separator):
        return tuple(p.strip() for p in cell.split(separator)
                     if p.strip() not in ("", "-"))

    cases = []
    for line in text.splitlines():
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if len(cells) != 6 or not cells[0].isdigit():
            continue
        number, after, question, outcome, subject, places = cells
        cases.append(Case(
            int(number), split(after, " / "), question, split(outcome, " or "),
            split(subject, " or "), frozenset(split(places, ","))))
    return cases


class _Recorder:
    """Passes calls on, keeping what the model wrote for the wording step."""

    def __init__(self, model):
        self.model = model
        self.said = None

    def chat(self, system, user, **options):
        reply = self.model.chat(system, user, **options)
        if options.get("schema") is None:
            self.said = reply
        return reply


def run(session, model, case: Case) -> Result:
    recorder = _Recorder(model)
    start = time.monotonic()
    packet = context.build(session, recorder, case.question, case.after)
    built = time.monotonic()
    result = answer.word(session, recorder, packet, case.question)
    done = time.monotonic()
    names = {p.destination_id: p.name for p in facts.destinations(session)}
    ids = packet.understood.destinations if packet.understood else ()
    return Result(
        case, packet, result, recorder.said,
        frozenset(names[i] for i in ids), built - start, done - start)


def report(name: str, results: list[Result]) -> str:
    lines = [f"# Test questions: {name}", ""]
    groups = (("42 design questions", [r for r in results if r.case.number < 100]),
              ("New questions", [r for r in results if 100 <= r.case.number < 200]),
              ("Before the prompt change",
               [r for r in results if 200 <= r.case.number < 300]),
              ("Comparison set",
               [r for r in results if 300 <= r.case.number < 400]),
              ("Decline wordings", [r for r in results if r.case.number >= 400]))
    lines += ["| Set | As expected | Model wording shown | Dropped by the checks |",
              "| --- | --- | --- | --- |"]
    for title, group in groups:
        if group:
            lines.append(
                f"| {title} | {sum(not r.problems for r in group)} of {len(group)} "
                f"| {sum(r.answer.by_model for r in group)} "
                f"| {sum(r.model_said is not None and not r.answer.by_model for r in group)} |")
    if results:
        first = [r.facts_seconds for r in results]
        full = [r.total_seconds for r in results]
        lines += [
            "",
            f"- Facts ready: median {statistics.median(first):.1f} s, slowest "
            f"{max(first):.1f} s (target {FIRST_WORDS_SECONDS:.0f} s)",
            f"- Full answer: median {statistics.median(full):.1f} s, slowest "
            f"{max(full):.1f} s (target {FULL_ANSWER_SECONDS:.0f} s)",
        ]
    lines += ["", "## Not as expected", ""]
    lines += [f"- {r.case.number}. {r.case.question} — {'; '.join(r.problems)}"
              for r in results if r.problems] or ["None."]
    lines += ["", "## Model wording to check", "",
              "Tick each one that says only what its facts say.", ""]
    for r in results:
        if r.model_said is None:
            continue
        shown = ("shown" if r.answer.by_model
                 else f"not shown: {r.answer.dropped}")
        lines += [f"### {r.case.number}. {r.case.question}", "",
                  f"- [ ] ({shown}) {' '.join(r.model_said.split())}", "",
                  "Facts:", ""]
        lines += [f"- {i.about}: {i.text} [{i.label}]" for i in r.packet.items]
        lines.append("")
    lines += ["## Every question", "",
              "| No. | Outcome | Worded by | Seconds |", "| --- | --- | --- | --- |"]
    for r in results:
        by = "model" if r.answer.by_model else "code"
        lines.append(f"| {r.case.number} | {r.outcome} | {by} | {r.total_seconds:.1f} |")
    return "\n".join(lines) + "\n"


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(prog="python -m app.eval")
    parser.add_argument("--name", required=True, help="the model, for the report")
    parser.add_argument("--out", required=True, type=Path)
    args = parser.parse_args(argv)
    model = from_env()
    if model is None:
        print("Set MODEL_URL to a running model server.")
        return 1
    cases = read_cases(EXPECTED.read_text())
    with make_session_factory(make_engine())() as session:
        model.chat("Reply with OK.", "OK?")  # load the model before timing
        results = [run(session, model, case) for case in cases]
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(report(args.name, results))
    print(f"{sum(not r.problems for r in results)} of {len(results)} as expected. "
          f"Report: {args.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
