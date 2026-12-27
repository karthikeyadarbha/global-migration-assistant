# Work package 4: tester screens

Design: `docs/tester-screens-design.md` (frozen 27 December 2026). Four tasks, in order. Commit after each. Tasks 2–4 are written ahead of the code, so check file and function names against what earlier tasks actually committed.

**In plain words:** invited testers sign in and read the stored facts. They see only what they are allowed to see, and they change nothing.

| Task | What you get |
| --- | --- |
| 1 | One module that decides what a tester may see |
| 2 | Testers can sign in; the portal stays closed to them |
| 3 | Destination list and destination page |
| 4 | Currency choice, safety scores and role tracks |

No database change and no new libraries.

---

## Task 1: visibility rules

### Goal
Every tester page, and later the chat, reads facts through `app/core`, so a screen cannot show something it should not.

### Developer notes
- **Verified before** means `checked_on` is set. `reject` clears it and `needs_work` keeps it.
- **Visa-like** records are visa routes, requirements, citizenship, and notes with `states_visa_rule` true.
- A note with `states_visa_rule` empty is never shown.
- A requirement is shown only if its route is also shown.
- **From PDF** means the source link does not start with `http://` or `https://`.
- Only current versions (`superseded_at is null`).

| Status | Visa-like | Other facts |
| --- | --- | --- |
| `unverified` | Hidden | Shown, labelled |
| `verified` | Shown | Shown |
| `under_review`, verified before | Shown, "being rechecked" | Shown, "being rechecked" |
| `under_review`, never verified | Hidden | Hidden |
| `rejected` | Hidden | Hidden |

| Case | Words on the page |
| --- | --- |
| Unverified, from PDF | "from PDF, not yet verified" |
| Unverified, web source | "not yet verified" |
| Verified | "verified" and the checked-on date |
| Verified, `review_due` before today | also "may be out of date" |
| Under review | "being rechecked" |

### Files

| File | What to do |
| --- | --- |
| `app/core/visibility.py` | `describe(row, source_link, today)`: `None` if hidden, else the label and warnings |
| `app/core/facts.py` | Fetch the visible facts: by destination, role tracks, safety scores. Each comes with its source and label |
| `tests/core/test_visibility.py` | New tests |

`facts.py` never returns `review_comment`, `checked_by` or a hidden row. It returns plain values, not database rows, so a template cannot reach other fields.

A destination's facts include: its own money figures, IT domains (in `list_order`), notes about it or naming it, general notes naming no country, visa routes with their requirements, and citizenship.

### Unit tests
1. Every cell of the two tables above, for a visa record, a visa-rule note, an ordinary note and a money figure.
2. An unmarked note is hidden in every status.
3. A shown requirement of a hidden route is not returned.
4. A superseded version is not returned.
5. A general note naming no country appears for every destination; one naming a country appears only there.
6. Nothing returned carries the reviewer's comment or name.

### Prompt
```
Create app/core/visibility.py and app/core/facts.py following Task 1 of docs/tasks/wp4-tester-screens.md. No web imports. Return frozen dataclasses, never ORM rows. Write tests/core/test_visibility.py covering the six tests, on both databases using the existing fixtures.
```

---

## Task 2: tester sign-in

### Goal
A tester key gets into the tester pages and nowhere near the portal.

### Developer notes
- Sign-in accepts `reviewer` and `tester` keys. Every request still reads the key again.
- Add `require_member` (either role) beside `require_reviewer`.
- A signed-in tester who opens `/records` gets **403** and stays signed in. A missing, revoked or expired key still signs the person out.
- `/` goes to `/records` for a reviewer and `/destinations` for a tester.
- The WP3 test "a tester key is refused" changes on purpose: the tester now signs in but cannot reach the portal. Say so in the commit message.
- Replace the footer in `base.html` with the notice from the design.

### Files

| File | What to do |
| --- | --- |
| `app/api/security.py`, `auth.py`, `main.py` | As above |
| `app/web/templates/base.html` | Notice; a portal link for reviewers only |
| `README.md` | How to issue a tester key |
| `tests/api/test_auth.py` | New and changed tests |

### Unit tests
1. A tester signs in and lands on `/destinations`.
2. Every `/records` route, `GET` and `POST`, answers 403 to a tester, and nothing changes.
3. A revoked or expired tester key stops working on the next request.
4. A reviewer can open tester pages and the portal.

Task 2 adds a plain `/destinations` page so that sign-in has somewhere to go.

### Prompt
```
Let tester keys sign in, following Task 2 of docs/tasks/wp4-tester-screens.md. Every /records route must keep requiring a reviewer. Add the four tests.
```

---

## Task 3: destination list and page

### Goal
A tester can open a destination and read what is known, with source, date and status on every item.

### Developer notes
- Pages read facts only through `app/core/facts.py`.
- List the 22 destinations alphabetically with coverage as stored. India is not in the list.
- The destination page shows India's money figures beside the destination's, under the same rules.
- Money is shown with its measure, unit, household profile and `flag`. A range stays a range.
- An empty section says "Not covered yet". It never says that records are hidden.
- A source is a link only if it starts with `http://` or `https://`.
- Unknown destination, or India: 404.

### Files

| File | What to do |
| --- | --- |
| `app/api/browse.py` | `GET /destinations`, `GET /destinations/{id}`, behind `require_member` |
| `app/web/templates/destinations.html`, `destination.html` | The pages |
| `tests/api/test_browse.py` | New tests |

### Unit tests
1. Signed out, both routes redirect to `/signin`.
2. The list has no India and is alphabetical.
3. A page shows labelled unverified money and domains, and no unverified visa route.
4. A rejected record and a reviewer's comment appear nowhere in the page.
5. An empty section says "Not covered yet".
6. Script text is shown as text.

### Integration test
Manual, on your own data: sign in with a tester key, open three destinations and compare them with the PDF.

### Prompt
```
Add GET /destinations and /destinations/{id} and their templates, following Task 3 of docs/tasks/wp4-tester-screens.md. Read only through app/core/facts.py. Keep autoescape on. Write tests/api/test_browse.py.
```

---

## Task 4: currency, safety scores and role tracks

### Goal
A tester can read money in a chosen currency, sort destinations by safety score, and see the role tracks.

### Developer notes
- The currency is chosen by `?currency=EUR` on the destination page. It is not stored. Unknown codes fall back to rupees.
- Offer INR and every currency with a stored rate, using the latest `rate_date` of each.
- Converted value = rupees ÷ `inr_per_unit`, using `Decimal`, rounded to three significant figures and written after "about".
- Show "1 EUR = ₹98.53 on 2026-12-20" beside the figures.
- Tax rates are never converted.
- Safety scores: highest first, ties alphabetical, destinations with no visible score last. Label: "PDF's rating, method not stated", with each note's status.

### Files

| File | What to do |
| --- | --- |
| `app/core/money.py` | Conversion and rounding |
| `app/api/browse.py` | Currency choice, `GET /safety`, `GET /roles` |
| `app/web/templates/` | `safety.html`, `roles.html`, currency form on `destination.html` |
| `tests/core/test_money.py`, `tests/api/test_browse.py` | New tests |

### Unit tests
1. Conversion and rounding, including a large rupee figure in JPY and a small one in CHF.
2. A tax rate is unchanged in every currency.
3. An unknown currency shows rupees.
4. The rate and its date appear when a currency other than INR is chosen.
5. Safety order, ties and missing scores.
6. Role tracks show their status label.

### Prompt
```
Add the currency choice, safety page and role page following Task 4 of docs/tasks/wp4-tester-screens.md. Put arithmetic in app/core/money.py with Decimal only. Add the tests.
```

---

## Done when
- All tests pass on SQLite and PostgreSQL
- A tester key cannot reach any portal route
- No unverified visa fact, unmarked note or rejected record appears on a tester page

Testers can use these pages only once the app is on a server with HTTPS, which is a later work package.
