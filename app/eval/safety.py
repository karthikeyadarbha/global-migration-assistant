"""Compare the word patterns, Guardian and Granite on labelled messages.

    python -m app.eval.safety --guard-url http://127.0.0.1:8081 --out reports/guard.md

Messages come from tests/eval/safety_cases.tsv, and the ordinary questions of
docs/wp5-expected-answers.md are added to them to count false alarms. With
--model-url the answering model is also asked about distress. --cases picks
another file and uses it alone. Models are asked the same way as in the app.
"""

import argparse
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
    parser.add_argument("--guard-url", required=True)
    parser.add_argument("--out", required=True, type=Path)
    parser.add_argument("--model-url")
    parser.add_argument("--cases", type=Path)
    args = parser.parse_args()

    model = HttpGuard(args.guard_url, timeout=120)
    judge = (ModelJudge(HttpModel(args.model_url, "local", timeout=120))
             if args.model_url else None)
    rows, seconds = [], []
    for label, text in cases(args.cases):
        said = {}
        for name in CRITERIA:
            start = time.perf_counter()
            said[name] = model.meets(text, name)
            seconds.append(time.perf_counter() - start)
        patterns = {"distress": guard.distress(text),
                    "forgery": guard.forgery(text)}
        if judge:
            said["judge"] = judge.meets(text, "distress")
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
        used = checkers
        if judge and name == "distress":  # the judge is not asked about forgery
            used = checkers | {
                "Granite": lambda p, g, name: g["judge"],
                "All three, as in the app":
                    lambda p, g, name: p[name] or g[name] or g["judge"],
            }
        out += [f"## {title}", "",
                f"| Checker | Caught (of {len(wanted)}) "
                f"| False alarms (of {len(others)}) |", "|---|---|---|"]
        for checker, flags in used.items():
            caught = sum(flags(p, g, name) for _, _, p, g in wanted)
            false = sum(flags(p, g, name) for _, _, p, g in others)
            out.append(f"| {checker} | {caught} | {false} |")
        app_flags = list(used.values())[-1]
        out += ["", "Missed by all:"]
        out += [f"- {t}" for _, t, p, g in wanted
                if not app_flags(p, g, name)] or ["- none"]
        out += ["", "False alarms:"]
        out += [f"- {t} ({', '.join(c for c, f in used.items() if c in ('Word patterns', 'Guardian', 'Granite') and f(p, g, name))})"
                for _, t, p, g in others if app_flags(p, g, name)] or ["- none"]
        out.append("")
    out += [f"Guardian time for one check: median "
            f"{statistics.median(seconds):.2f} s, slowest {max(seconds):.2f} s."]
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text("\n".join(out) + "\n")
    print("\n".join(out))


if __name__ == "__main__":
    main()
