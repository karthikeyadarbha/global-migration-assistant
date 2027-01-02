# Beta go-live: what is left

Updated 2 January 2027. The public site is up at `migrationopedia.duckdns.org`, on a small server with the model at OpenRouter. `deploy/README.md` has the steps.

**Where it stands:** ready for a small group of invited people. Not yet for a public announcement.

## Done

- HTTPS, new secrets and keys on the server, and reviewer sign-in refused on the public site.
- Privacy notice naming the operator, a contact and OpenRouter, with a credits page.
- Safety checks measured against the hosted model (below).
- Up to eight questions answered at once. In a test on the Mac with a stand-in model, 30 people asking at the same moment were all answered. The server itself has not been load tested.
- **This answer is wrong** under each answer, with room for the right one. Reviewers read reports at `/reports`.
- Past exchange rates loaded, so a currency's change over one and five years is answered.
- Other household sizes are recognised: gross pay is shown, and what depends on the family is declined.
- Visa questions answered on the live site for 17 of the 22 destinations, checked on 2 January: the United Kingdom, United States, Ireland, Germany, France, Netherlands, Switzerland, Luxembourg, Poland, Canada, Australia, New Zealand, Singapore, Dubai, Hong Kong, Taiwan and Japan. 13 records were approved by an AI check (`visa-review.md`), the others by the operator.
- Japan's two routes come from JETRO, a government-affiliated trade agency, not the immigration authority, and say so in their text. The operator approved them.
- A nightly backup, containers that restart after a reboot, no web access log, and capped container logs.

## Not working

| What | Why | What to do |
|---|---|---|
| Tests on every push, and the site-down check | GitHub does not start them: the account is locked over a billing issue. **There is no alert if the site goes down** | Resolve it at https://github.com/settings/billing, then run **site check** from the Actions tab. Or use an outside uptime monitor |

## Before sharing widely

| # | Item | Who |
|---|---|---|
| 1 | Fix the GitHub billing lock, or set up another site monitor | You |
| 2 | Set a credit limit on the OpenRouter key: nothing in the app caps total cost | You |
| 3 | Run `sh deploy/test-restore.sh` on the server, and copy one backup off it | You |
| 4 | Have the privacy notice checked: questions leave India. Read OpenRouter's and the provider's terms | You |
| 5 | Spot-check the 13 AI-checked visa records against their official pages, starting with the destinations testers ask about. Compare Japan's two with the immigration agency's pages | You |
| 6 | Run `sh scripts/test-hosted-eval.sh`. The last run, on 1 January, gave 100 of 110, before several changes | You |
| 7 | Read the model-written answers in that report; those from the 1 January run included unsupported claims | You |
| 8 | Try it from a phone on mobile data | You |

## Gaps to tell testers about

- The money figures come from one source, are for one family type, and are nearly all unverified.
- Norway and Finland answer "not covered": official pages could not be read, so there is no record. Barcelona has none either; it was not tested on the live site.
- Denmark, Belgium and the UAE Green visa are held back (`visa-review.md`). Denmark and Belgium were not tested on the live site.
- The parent and visitor routes for the United Kingdom, Canada and Australia are shown only when a question mentions parents or visiting, by design: "Can my parents visit me in Canada?" Checked on the Mac, not yet on the live site.
- A guest may ask 60 questions an hour per internet address, so testers on one network share them. `GUEST_QUESTIONS_PER_HOUR` changes it.
- Salary and fee records under the 12 routes the operator approved are mostly still unapproved, so those lines are not shown.
- The UK's usual wait for settlement changes on 27 January 2027: check the record then.
- The app does not weigh one priority against another, such as permanent residence against savings, and holds little on free schooling.

## In the first weeks

- Read the question log and the reported answers, and fix what was answered badly.
- Watch memory on the server (`free -m`, `dc logs app`): it has 1 GB.
- A domain name of your own.
- A regular review of stored facts. Visa records fall due for review monthly.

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
