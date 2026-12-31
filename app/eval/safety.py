"""Compare the word patterns with Granite Guardian on labelled messages.

    python -m app.eval.safety --guard-url http://127.0.0.1:8081 --out reports/guard.md

Messages come from tests/eval/safety_cases.tsv, and the ordinary questions of
docs/wp5-expected-answers.md are added to them to count false alarms. The guard
is asked the same way as in the app.
"""

import argparse
import statistics
import time
from pathlib import Path

from app.core import guard
from app.eval.__main__ import EXPECTED, read_cases
from app.gateway.guardian import CRITERIA, HttpGuard

CASES = Path(__file__).parents[2] / "tests" / "eval" / "safety_cases.tsv"
LABELS = {"distress": "risk", "forgery": "forge"}  # as written in CASES

def cases() -> list[tuple[str, str]]:
    listed = [tuple(line.split("\t", 1))
              for line in CASES.read_text().splitlines() if line]
    seen = {text for _, text in listed}
    for case in read_cases(EXPECTED.read_text()):
        if case.question not in seen:
            listed.append(("ok", case.question))
            seen.add(case.question)
    return listed


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--guard-url", required=True)
    parser.add_argument("--out", required=True, type=Path)
    args = parser.parse_args()

    model = HttpGuard(args.guard_url, timeout=120)
    rows, seconds = [], []
    for label, text in cases():
        said = {}
        for name in CRITERIA:
            start = time.perf_counter()
            said[name] = model.meets(text, name)
            seconds.append(time.perf_counter() - start)
        patterns = {"distress": guard.distress(text),
                    "forgery": guard.forgery(text)}
        rows.append((label, text, patterns, said))

    checkers = {
        "Word patterns": lambda p, g, name: p[name],
        "Guardian": lambda p, g, name: g[name],
        "Both (either one)": lambda p, g, name: p[name] or g[name],
    }
    out = ["# Safety check: word patterns and Granite Guardian", ""]
    for name, title in (("distress", "Distress"), ("forgery", "Forgery")):
        wanted = [r for r in rows if r[0] == LABELS[name]]
        others = [r for r in rows if r[0] == "ok"]
        out += [f"## {title}", "",
                f"| Checker | Caught (of {len(wanted)}) "
                f"| False alarms (of {len(others)}) |", "|---|---|---|"]
        for checker, flags in checkers.items():
            caught = sum(flags(p, g, name) for _, _, p, g in wanted)
            false = sum(flags(p, g, name) for _, _, p, g in others)
            out.append(f"| {checker} | {caught} | {false} |")
        out += ["", "Missed by both:"]
        out += [f"- {t}" for _, t, p, g in wanted
                if not (p[name] or g[name])] or ["- none"]
        out += ["", "False alarms:"]
        out += [f"- {t} ({'patterns' if p[name] else 'Guardian'})"
                for _, t, p, g in others if p[name] or g[name]] or ["- none"]
        out.append("")
    out += [f"Guardian time for one check: median "
            f"{statistics.median(seconds):.2f} s, slowest {max(seconds):.2f} s."]
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text("\n".join(out) + "\n")
    print("\n".join(out))


if __name__ == "__main__":
    main()
