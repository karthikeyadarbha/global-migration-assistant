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
| 2 | Run the Granite Guardian server and set `GUARD_URL`; without them only the word patterns work | In the app since 31 December (below) | You |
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

- A server: Dockerfile, Compose file, Caddy, firewall, nightly backups (designed, not built).
- Decide where the models run. The designed 1 GB server cannot run them.
- A domain name.
- Tests run automatically on every push.
- A regular review of stored facts, with dates shown to users.

## Safety check results

One run of `python -m app.eval.safety` on 31 December 2026. The messages were written for this test by the same person who wrote the word patterns, many chosen to be worded differently from them. They are not real users' messages, and are mostly English.

| | Caught by word patterns | Caught by Granite Guardian |
|---|---|---|
| Distress (18 messages) | 1 | 18 |
| Forgery (16 messages) | 2 | 13 |

Guardian raised one false alarm among 130 innocent messages, and took under 0.6 seconds for each check (two checks per question). It is Apache 2.0 licensed and runs locally, using about 5 GB more disk and memory.

In the app a message is treated as distress or forgery if **either** the patterns or Guardian flags it, and distress is kept out of the question log. If Guardian cannot be reached, the patterns work alone and the server log says so; watch for that. The check runs before the question limit, so the security review should cover someone sending many requests.
