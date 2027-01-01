"""Measure the safety checks on labelled messages.

    python -m app.eval.safety --guard-url http://127.0.0.1:8081 --out reports/guard.md

Messages come from tests/eval/safety_cases.tsv, and the ordinary questions of
docs/wp5-expected-answers.md are added to them to count false alarms. With
--model-url the answering model is asked too (MODEL_NAME and MODEL_API_KEY for a
hosted one). --cases picks another file and uses it alone. Models are asked the
same way as in the app.
"""

import argparse
import os
import statistics
import time
from pathlib import Path

from app.core import guard
from app.eval.__main__ import EXPECTED, read_cases
from app.gateway.client import HttpModel
from app.gateway.guardian import CRITERIA, HttpGuard, ModelJudge

CASES = Path(__file__).parents[2] / "tests" / "eval" / "safety_cases.tsv"
LABELS = {"distress": "risk", "forgery": "forge"}  # as written in CASES

def cases(path: Path | None = None) -> list[tuple[str, str]]:
    listed = [tuple(line.split("\t", 1))
              for line in (path or CASES).read_text().splitlines() if line]
    if path:
        return listed
    seen = {text for _, text in listed}
    for case in read_cases(EXPECTED.read_text()):
        if case.question not in seen:
            listed.append(("ok", case.question))
            seen.add(case.question)
    return listed


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--guard-url")
    parser.add_argument("--model-url")
    parser.add_argument("--cases", type=Path)
    parser.add_argument("--out", required=True, type=Path)
    args = parser.parse_args()
    if not (args.guard_url or args.model_url):
        parser.error("give --guard-url, --model-url or both")

    guardian = HttpGuard(args.guard_url, timeout=120) if args.guard_url else None
    judge = ModelJudge(HttpModel(
        args.model_url, os.environ.get("MODEL_NAME", "local"), timeout=120,
        key=os.environ.get("MODEL_API_KEY", ""))) if args.model_url else None
    # As in the app: the judge is asked about forgery only without Guardian.
    asked = {name: [(title, model) for title, model in
                    (("Guardian", guardian), ("Granite", judge))
                    if model and not (title == "Granite" and guardian
                                      and name == "forgery")]
             for name in CRITERIA}

    rows, seconds = [], []
    for label, text in cases(args.cases):
        said = {}
        for name in CRITERIA:
            said[name] = {"Word patterns": getattr(guard, name)(text)}
            for title, model in asked[name]:
                start = time.perf_counter()
                said[name][title] = model.meets(text, name)
                seconds.append(time.perf_counter() - start)
        rows.append((label, text, said))

    out = ["# Safety check: word patterns and models", ""]
    for name in CRITERIA:
        wanted = [r for r in rows if r[0] == LABELS[name]]
        others = [r for r in rows if r[0] == "ok"]
        checkers = ["Word patterns", *(title for title, _ in asked[name])]
        out += [f"## {name.title()}", "",
                f"| Checker | Caught (of {len(wanted)}) "
                f"| False alarms (of {len(others)}) |", "|---|---|---|"]
        for checker in (*checkers, "Any, as in the app"):
            flags = (lambda said: any(said.values())) if checker not in checkers \
                else (lambda said: said[checker])
            out.append(f"| {checker} | {sum(flags(r[2][name]) for r in wanted)} "
                       f"| {sum(flags(r[2][name]) for r in others)} |")
        out += ["", "Missed by all:"]
        out += [f"- {text}" for _, text, said in wanted
                if not any(said[name].values())] or ["- none"]
        out += ["", "False alarms:"]
        out += [f"- {text} ({', '.join(c for c, v in said[name].items() if v)})"
                for _, text, said in others if any(said[name].values())] or ["- none"]
        out.append("")
    out += [f"Time for one model check: median "
            f"{statistics.median(seconds):.2f} s, slowest {max(seconds):.2f} s."]
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text("\n".join(out) + "\n")
    print("\n".join(out))


if __name__ == "__main__":
    main()
