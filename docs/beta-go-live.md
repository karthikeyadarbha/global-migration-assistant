# Beta go-live: what is left

31 December 2026. The app works on one Mac. This lists what has to be done before a link to it is shared, and what can wait.

## Where it runs

It has to stay reachable with the Mac off, so it goes on the designed server: `deploy/README.md` has the steps, rehearsed on the Mac on 31 December. **Where the models run is still open**, and without them the Ask page cannot answer. `beta-on-the-mac.md` remains the free way to try it while the Mac is on.

## Still to decide: who gets the link

The hosting design (`hosting-design.md`) plans a trial on the Mac for **two or three people**, then a server for 10–20 invited testers. A link on LinkedIn or a WhatsApp status is a wider audience than either. On the Mac, one question is answered at a time, four wait, and the rest are told to try again. The Mac must also stay awake.

Recommended: start with a few people you know, and widen after a load test.

## Must do before anyone outside uses it

| # | Item | Today | Who |
|---|---|---|---|
| 1 | Upgrade the `gma` database for the question log (`alembic upgrade head`) and restart the app | Database is at 0006; the log needs 0007 | You |
| 2 | Connect the model. Public server: OpenRouter (`deploy/README.md`), then measure the safety checks against it. Mac: both model servers. Without a model only the word patterns check for distress and forgery | Connected and safety-checked on 1 January | You |
| 3 | Read the privacy notice at `/privacy` and set `OPERATOR_NAME` and `CONTACT_EMAIL`. Check what privacy law requires | Built, with a credits page at `/sources`. Neither setting is set, and no lawyer has read it | You |
| 4 | Check the figures testers will see | All 248 money figures are unverified | You |
| 5 | Approve the visa routes in the portal, after matching each against its official page | 11 routes are added (work, points, open permit, parent visit), all unverified, so testers see none of them yet. UK, Singapore, Netherlands and Germany figures change around January 2027 | You |
| 6 | Tailscale account, and confirm the free plan's non-commercial condition fits; then follow `beta-on-the-mac.md` | Not started. No cost | You |
| 7 | HTTPS settings: remove `COOKIE_SECURE=off`, set `ALLOWED_HOSTS` to the public name, check the question limit sees each visitor's address through the tunnel | Checked only on this Mac | Build |
| 8 | New session secret and access keys for the public app | Development values | Build; you run |
| 9 | Reviewer sign-in is refused on the public copy (`scripts/beta-public.sh`); check it there | Built, not yet tried through Tailscale | Both |
| 10 | Security review of the whole app | Checked on 31 December: review pages need a reviewer key, no raw text is rendered, request size capped, safety model no longer open past the question limit, no known flaws in the libraries. A check by the same author as the code, not an independent test | Done for a small beta |
| 11 | Database backup, and one test restore | Nightly backup scheduled by `deploy/setup.sh`. A dump of today's data restored into a fresh server database on the Mac. Repeat on the real server | You |
| 12 | Test from a phone on mobile data, with several people at once | Not done | Both |
| 13 | For daily exchange rates on the Mac, set `RATE_UPDATES=on` (the server has it on) | Rates of 31 December are stored; the Taiwan dollar stays at 20 December | You |

## Should do in the first week

- Start the database, both models and the app again automatically after a reboot. Only the database does so now.
- Get told when the site is down.
- Read the question log, and fix the questions answered badly.
- Keep web server logs for 7 days only: they hold visitors' addresses.

## Before calling it production

- The server is up at `migrationopedia.duckdns.org` since 1 January. Restore one backup there, and copy one off it.
- Read OpenRouter's and the model provider's terms, and have the privacy notice checked: questions leave India.
- A domain name of your own.
- Tests run automatically on every push.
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
