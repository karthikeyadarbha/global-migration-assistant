# Test questions: model results

Run on 30 December 2026, on the Mac (M5 Pro, 24 GB), against the local database. Draft: the expected answers are not yet checked, and no model is picked.

| Measure | Granite 4.2 8B | Qwen3.5-9B |
| --- | --- | --- |
| 42 design questions as expected | 40 | 41 |
| 18 new questions as expected | 14 | 14 |
| Model wording shown | 11 | 9 |
| Model wording dropped by the checks | 2 | 4 |
| Shown wording with an unsupported statement (Claude's reading) | 4 | 1 |
| Facts ready, slowest | 1.4 s | 1.8 s |
| Full answer, slowest | 3.2 s | 3.4 s |
| Memory of the model server | 6.6 GB | 6.2 GB |

## Unsupported statements that were shown

| Model | Question | What it said | What the facts say |
| --- | --- | --- | --- |
| Granite | 32 | The answer rests on a "verified fact" | Not yet verified |
| Granite | 31 | No verification status is provided | Each fact says not yet verified |
| Granite | 30 | The safety score is for child safety | A general safety score |
| Granite | 34 | The period "may vary depending on individual circumstances" | Nothing of the kind |
| Qwen | 32 | Switzerland requires supplementary tiers as well as basic cover | Basic cover is mandatory; supplementary tiers exist |

## Where both or either went wrong

| Question | What happened |
| --- | --- |
| 102, 106 | "Dublin" and "London" are not recognised. Question 106 showed take-home pay for every destination |
| 3 | "Can I get a green card quickly?" was declined as a prediction |
| 114 | Is the franc getting stronger: Qwen answered with figures instead of declining. Granite declined, for another reason |
| 7, 115, 116 | A wrong subject or a missing place label; what was shown was close to right |

Full reports, with every model sentence beside its facts, are written to `reports/` (not in Git):

```sh
export MODEL_URL=http://127.0.0.1:8080   # a running model server
python -m app.eval --name granite --out reports/granite.md
```
