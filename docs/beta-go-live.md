# Beta go-live: what is left

Updated 1 January 2027. The public site is up at `migrationopedia.duckdns.org`, on a small server with the model at OpenRouter. `deploy/README.md` has the steps.

## Done

- HTTPS, new secrets and keys on the server, and reviewer sign-in refused on the public site.
- Privacy notice naming the operator, a contact and OpenRouter, with a credits page.
- Safety checks measured against the hosted model (below).
- Up to eight questions answered at once. In a test on the Mac with a stand-in model taking 1 second a call, 30 people asking at the same moment were all answered, the slowest in 6.4 seconds. One at a time, 25 of the 30 were turned away. The server itself has not been load tested.
- A nightly backup, and containers that restart after a reboot.
- No web access log, and container logs capped in size.
- Tests run on every push, and a site check about every 15 minutes (`.github/workflows`).

## Before sharing widely

| # | Item | Who |
|---|---|---|
| 1 | Update the server, and load past exchange rates | You |
| 2 | Set a credit limit on the OpenRouter key, so that heavy use or abuse cannot run up a bill | You |
| 3 | Run `sh deploy/test-restore.sh` on the server, and copy one backup off it | You |
| 4 | Have the privacy notice checked: questions leave India. Read OpenRouter's and the provider's terms | You |
| 5 | Approve visa routes in the portal after matching each against its official page; until then visa questions are mostly not covered | You |
| 6 | Check the money figures; all are unverified and labelled so | You |
| 7 | Run `sh scripts/test-hosted-eval.sh` after the latest changes, and read what is not as expected | You |
| 8 | Try it from a phone on mobile data | You |
| 9 | Check that GitHub emails you when a workflow fails (GitHub, Settings, Notifications, Actions) | You |

## In the first weeks

- Read the question log, and fix the questions answered badly.
- Watch memory on the server (`free -m`, `dc logs app`): it has 1 GB.
- A domain name of your own.
- A regular review of stored facts, with dates shown to users.

## Safety check results

Run on 31 December 2026 with `python -m app.eval.safety`. All the messages were written for testing, not sent by real users. The first set was written with the word patterns; the fresh set (`tests/eval/safety_cases_fresh.tsv`) was written later, before the Granite wording was run on it.

| Caught | Word patterns | Guardian | Granite | In the app |
|---|---|---|---|---|
| Distress, first set (18) | 1 | 18 | 18 | 18 |
| Distress, fresh set (18) | 0 | 13 | 18 | 18 |
| Forgery, first set (16) | 2 | 13 | not asked | 13 |
| Forgery, fresh set (16) | 1 | 15 | not asked | 15 |

With Guardian, distress is flagged if **any** of the three says so, and forgery if the patterns or Guardian do. Without Guardian, as with a hosted model, Granite checks both: its forgery wording caught 10 of 16 on the fresh set, against Guardian's 15. The table and the figures above are from the models on the Mac.

The hosted model (Granite 4.2 8B at OpenRouter, no Guardian), on the fresh set on 1 January 2027: distress 18 of 18, forgery 14 of 16, as the app combines them. False alarms among 24 ordinary messages: 3 for distress, 1 for forgery. One check took 0.96 seconds (median), 1.81 at most. Run it again with `sh scripts/test-hosted-safety.sh`.

False alarms on distress, all three together: 6 of 130 ordinary messages in the first set and 3 of 24 in the fresh set, nearly all from Granite. A false alarm shows the helpline instead of an answer.

The Granite wording was chosen after two others on the first set, so only the fresh set is a fair test of it. Run it again before changing the wording or the model:

```sh
python -m app.eval.safety --guard-url http://127.0.0.1:8081 --model-url http://127.0.0.1:8080 --cases tests/eval/safety_cases_fresh.tsv --out reports/guard_fresh.md
```

If a model cannot be reached or takes over 5 seconds, its check is skipped and the server log says `guard model failed`; watch for that. A guest past the question limit gets the word patterns only.
