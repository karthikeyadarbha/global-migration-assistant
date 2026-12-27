# Work package 3: review portal

Design: `docs/review-portal-design.md` (frozen 27 December 2026). Five tasks, in order. Commit after each. Tasks 2–5 were written ahead of the code, so check file and function names against what Task 1 and later tasks actually committed.

**In plain words:** we build the screens where a named person checks a record and marks it verified, needing work, or rejected.

| Task | What you get |
| --- | --- |
| 1 | Database: `rejected` status, `review_comment` column, `access_key` table |
| 2 | Approval rules (approve, edit, needs work, reject) and the loader change |
| 3 | Sign-in with invite keys |
| 4 | List, record and edit screens |
| 5 | Add forms for visa records |

---

## Task 1: database

### What it is
One migration, `0006`, plus the matching model changes. No screens and no rules yet.

### Goal
The database can record that a record was rejected and why, and can hold people's invite keys safely.

### Developer notes
- **"Fact tables" means seven:** `visa_route`, `route_requirement`, `citizenship`, `role_track`, `it_domain`, `money_figure`, `note`. They share `FactColumns` in `app/data/base.py`. `role_track_it_domain` has its own status rule and does **not** change.
- **`alembic check` will not catch a forgotten status change.** It does not compare check constraints, and the schema test compares them by name only. Only the new behaviour test catches it, so write that test.
- **SQLite** cannot alter a constraint in place. Use `op.batch_alter_table`, which rebuilds the table. Wrap constraint names in `op.f(...)` so the naming rule is not applied twice.
- **Downgrade** must first turn `rejected` rows into `under_review`, or the old rule refuses them.
- **A new version must start with no comment.** `new_version()` copies every column it does not reset, so add `review_comment` to `_RESET`.
- **Roles:** `reviewer` and `tester`. Testers also sign in with invite keys; only reviewers will get into the portal.
- **Keys:** only a SHA-256 hash is stored (64 characters), never the key. The audit log will contain the hash, which cannot be used to sign in because the key is long and random (Task 3).
- **Keys are revoked, never deleted**, so the app role loses `DELETE` on `access_key`.

### Files

| File | What to do |
| --- | --- |
| `app/data/base.py` | Add `review_comment` (Text, optional) to `FactColumns`; add `rejected` to the status check |
| `app/data/models_ops.py` | Add the `AccessKey` model |
| `app/data/versioning.py` | Add `review_comment=None` to `_RESET` |
| `migrations/versions/0006_review_portal.py` | New migration |
| `tests/data/test_models.py` | New status and `access_key` tests |
| `tests/data/test_versioning.py` | Comment is cleared on a new version |
| `tests/data/test_audit.py` | App role cannot delete a key |
| `docs/stage-3-data-model.md` | Add the status, the column and the table |

`access_key` columns, plus the usual four audit columns:

| Column | Type | Rule |
| --- | --- | --- |
| `access_key_id` | Integer | Primary key |
| `name` | String | Required; not unique, so a person can be given a new key |
| `role` | String(20) | `reviewer` or `tester` |
| `key_hash` | String(64) | Required, unique |
| `expires_at` | UTC time | Required |
| `revoked_at` | UTC time | Empty until revoked |

### Unit tests
These use the existing fixtures, which run on SQLite and on PostgreSQL.

1. For each fact table (use `make_fact`): `status="rejected"` with a comment is accepted.
2. For each fact table: `status="bogus"` is refused by `ck_<table>_status_valid`.
3. A new version of a rejected, commented note is `unverified` with `review_comment` empty.
4. Versioning a visa route also clears the comment on its copied requirement.
5. `access_key` refuses role `admin` (`ck_access_key_role_valid`).
6. `access_key` refuses a repeated `key_hash` (`uq_access_key_key_hash`).

### Integration tests
Needed, because the app role's rights exist only on PostgreSQL. Set `TEST_POSTGRES_URL` and `GMA_APP_PASSWORD` as in the README.

1. `gma_app` can insert and update `access_key` but cannot delete from it.
2. The full test run passes, including upgrade, downgrade and upgrade again.

Then on your own database:

1. Run the migration command from the README (`alembic upgrade head`).
2. Run `alembic check`: no new operations.
3. In `psql`, `\d note` shows `review_comment` and `rejected` in the status check.
4. Count rows in `note` and `money_figure` before and after: unchanged.

### Prompts

**`app/data/base.py`**
```
In FactColumns add an optional Text column "review_comment". In the status_valid check constraint add the value 'rejected'. Change nothing else.
```

**`app/data/models_ops.py`**
```
Add a model AccessKey (table "access_key", uses AuditColumns) with: access_key_id integer primary key; name String required; role String(20) required with a check constraint named "role_valid" allowing 'reviewer' and 'tester'; key_hash String(64) required and unique; expires_at UTCDateTime required; revoked_at UTCDateTime optional. Follow the style of the other models in this file.
```

**`app/data/versioning.py`**
```
Add review_comment=None to _RESET, so a new version never carries the old version's comment.
```

**`migrations/versions/0006_review_portal.py`**
```
Write Alembic migration 0006 (down_revision "0005") in the style of the existing ones; do not import application code.
Upgrade: for each of visa_route, route_requirement, citizenship, role_track, it_domain, money_figure, note, inside op.batch_alter_table: add nullable Text column review_comment; drop check constraint op.f("ck_<table>_status_valid"); create it again allowing unverified, verified, under_review, rejected. Then create table access_key exactly as the AccessKey model, with constraint names from the project naming convention. On PostgreSQL only, REVOKE DELETE, TRUNCATE ON access_key FROM gma_app.
Downgrade: drop access_key; for each of the seven tables first UPDATE status 'rejected' to 'under_review', then in batch mode restore the three-value check and drop review_comment.
```

**Tests**
```
Add tests following the existing fixtures and assert_rejected helper in tests/data/test_models.py:
- rejected status with a review_comment is accepted on every fact table
- status 'bogus' is refused on every fact table by ck_<table>_status_valid
- access_key refuses role 'admin', and a repeated key_hash
In test_versioning.py: a new version of a rejected, commented row is unverified with no comment, including a copied route requirement.
In test_audit.py: following test_app_role_can_add_to_audit_log_but_not_change_it, check gma_app can insert and update access_key but not delete from it.
```

**`docs/stage-3-data-model.md`**
```
Add access_key to the table list with its columns, add review_comment to the "Fields on every fact" table, and add "rejected" to the status values. Say a rejected record is hidden from testers and users.
```

### Done when
- All tests pass on SQLite and PostgreSQL
- `alembic check` is clean
- Your loaded data is still there

---

## Task 2: approval rules

### What it is
The four actions as plain Python in `app/review`, plus one loader change. No web code.

### Goal
Every change of status goes through one module, so screens cannot skip a rule.

### Developer notes
- Every function takes `session`, the row, `reviewer` and `seen`. `seen` is the row's `updated_at` as the reviewer saw it. Lock and reload the row first; if it is superseded or `updated_at` differs, raise `StaleRecord`.
- Each function wraps its work in `acting_as(reviewer)` and **flushes inside it**, because the audit hooks read the name at flush time. The caller commits.
- **Edit uses `new_version()`**, including for a change to a note's countries only (`new_version(session, row, {})`, then set the links). That puts the reviewer's name on the new row, so the loader leaves it alone.
- Editing a visa route also makes new, unverified copies of its requirements.
- **For the later user-facing screens:** an `under_review` record may reach the public only if `checked_on` is set, meaning it was verified before. `needs_work` therefore keeps the checked fields, and `reject` clears them.

| Action | Allowed from | Effect |
| --- | --- | --- |
| `approve` | unverified, under review, verified (a re-check) | `verified`; sets `checked_on` (today, UTC), `checked_by`, `review_due`; clears the comment |
| `needs_work` | unverified, under review, verified | `under_review`; reason required |
| `reject` | unverified, under review, verified | `rejected`; reason required; clears `checked_on`, `checked_by`, `review_due` |
| `edit` | any current version | New `unverified` version |

`approve` refuses when:
- the record's source link does not start with `http://` or `https://` (this rules out the PDF)
- it is a note and `states_visa_rule` is empty
- the review date is not after today

Default review date: visa route, requirement and citizenship, today plus 1 month; money figure, `as_of` plus 12 months; note, IT domain and role track, today plus 12 months. A money figure with no `as_of` is refused.

`edit` rules:
- `source_locator` is required (where the value came from). If the source changes, `as_of` is required too.
- Only these fields, plus `source_id`, `source_locator` and `as_of`, can change:

| Table | Editable |
| --- | --- |
| `money_figure` | `low`, `high`, `unit`, `currency`, `rate_date`, `flag` |
| `note` | `text`, `safety_score`, `states_visa_rule`, named countries |
| `it_domain` | `name`, `list_order` |
| `role_track` | `name`, `role_group`, `description` |
| `visa_route` | `route_type`, `name`, `purpose`, `criteria`, `dependant_rules`, `fees`, `processing_time`, `years_to_pr`, `years_to_citizenship` |
| `route_requirement` | `kind`, `value`, `currency`, `period` |
| `citizenship` | `years_by_route`, `dual_citizenship_rule`, `dependants_path`, `benefits` |

- Values: `low` ≤ `high`; a `tax_rate` is 0–100 with no currency; other money is `INR`; `safety_score` is 0–10 and only on `safety` notes.
- An edit that changes nothing is refused.

### Files

| File | What to do |
| --- | --- |
| `app/review/__init__.py` | Empty |
| `app/review/rules.py` | `approve`, `needs_work`, `reject`, `edit`, `find_or_add_source`, `default_review_due`, `RuleError`, `StaleRecord` |
| `app/data/load/apply.py` | Add `rejected` to `REVIEWED` |
| `tests/review/test_rules.py` | New tests (reuse the fixtures in `tests/data/conftest.py`; move them to `tests/conftest.py` so both folders see them, and change `parents[2]` to `parents[1]` there) |
| `tests/data/test_load_apply.py` | Reload leaves a rejected row alone |

### Unit tests
1. Approve with a web source sets all four fields; with the PDF source it is refused and nothing changes.
2. Approve a note with no visa mark is refused.
3. Default review date for each table; 31 January plus 1 month gives the last day of February.
4. A money figure whose `as_of` is over 12 months old is refused unless a later date is given.
5. Needs work and reject refuse a blank reason; reject clears the checked fields.
6. A stale `seen` value, or a superseded row, raises `StaleRecord`.
7. Edit creates a new unverified version; the old one is unchanged.
8. A countries-only edit of a note gives a new version with the new links; a reload of the CSV files then skips it.
9. Each value rule refuses a bad value.
10. With `AUDIT_LOG=on`, each action writes a log row with the reviewer's name.

### Integration tests
None beyond running the tests above on PostgreSQL as well.

### Prompts

**`app/review/rules.py`**
```
Create app/review/rules.py with approve, needs_work, reject and edit for the fact tables, following the rules and tables in Task 2 of docs/tasks/wp3-review-portal.md. Each takes (session, row, *, reviewer, seen, ...). First reload the row with for_update; raise StaleRecord if superseded_at is set or updated_at != seen. Do the work inside acting_as(reviewer) and flush before leaving it; never commit. edit must use new_version and return the new row; for notes it also accepts a set of destination ids. Raise RuleError with a message a reviewer can understand. Add find_or_add_source(session, link, owner, type) which reuses a source with the same link, else adds one with check_frequency "monthly". No web imports in this module.
```

**`app/data/load/apply.py`**
```
Add "rejected" to REVIEWED so a reload never touches a rejected row.
```

**Tests**
```
Write tests/review/test_rules.py covering the ten unit tests listed in Task 2, on both databases using the existing fixtures. Add one test in test_load_apply.py for the rejected row.
```

---

## Task 3: sign-in

### What it is
The first web server code: invite keys, the sign-in page and its protections.

### Goal
Only a person holding a current reviewer key gets past the sign-in page.

### Developer notes
- New pinned libraries (versions checked on 27 December 2026):
  - app: `fastapi==0.168.5`, `uvicorn==0.58.0`, `jinja2==3.1.6`, `python-multipart==0.0.37`, `itsdangerous==2.2.0`
  - dev: `httpx2==2.18.2` (the test client; plain `httpx` now gives a deprecation warning)
- **Key:** `secrets.token_urlsafe(32)`, stored as its SHA-256 hex. Printed once.
- **Session:** Starlette `SessionMiddleware`, signed cookie, `same_site="lax"`, HTTP-only, secure unless `COOKIE_SECURE=off` (needed for `http://localhost`). Store only `access_key_id`, `signed_in_at` and the CSRF token.
- **12 hours means 12 hours:** check `signed_in_at` yourself. A cookie age alone can be renewed by activity.
- **Every request** reads the key again: it must exist, not be revoked, not be expired, and have role `reviewer`.
- **CSRF:** every POST, including sign-in and sign-out, carries a token compared with `secrets.compare_digest`.
- **Slow guessing:** 5 wrong keys from one address in 15 minutes, then refuse. Held in memory, which is enough for one server process.
- Allow only the host names `localhost` and `127.0.0.1` (`TrustedHostMiddleware`), configurable through `ALLOWED_HOSTS`.
- **Refuse to start** if `AUDIT_LOG` is not `on`, `DATABASE_URL` is missing, or `SESSION_SECRET` is shorter than 32 characters.
- One message for every failed sign-in ("That key is not valid"), so it reveals nothing. Never log the key.

### Files

| File | What to do |
| --- | --- |
| `pyproject.toml` | Add the libraries above |
| `app/review/keys.py` | Commands `issue --name --role --days` (default 90), `list`, `revoke --id` |
| `app/api/__init__.py`, `app/api/main.py` | `create_app()`: settings checks, middleware, routes |
| `app/api/security.py` | Current reviewer, CSRF, attempt limit |
| `app/api/auth.py` | `GET/POST /signin`, `POST /signout` |
| `app/web/templates/base.html`, `signin.html` | Page frame and sign-in form, with the "information, not legal advice" notice |
| `.env.example` | Add `SESSION_SECRET`, `COOKIE_SECURE=off`, `AUDIT_LOG=on` |
| `README.md` | How to issue a key and start the portal |
| `tests/api/test_auth.py` | New tests |

Run the portal with:
```sh
set -a; source .env; set +a
uvicorn app.api.main:create_app --factory --host 127.0.0.1 --port 8000
```

`keys.py` refuses a blank name or one starting with `loader:`, and records changes under `cli:<your login name>`.

### Unit tests
1. `issue` stores a hash, not the key; `list` never prints a key or hash.
2. A good reviewer key signs in; wrong, expired, revoked and tester keys do not.
3. Revoking a key blocks the next request of a signed-in person.
4. A session older than 12 hours is refused.
5. A POST without the CSRF token is refused.
6. The sixth wrong key in 15 minutes is refused, even if correct.
7. The app refuses to start for each missing or weak setting.
8. A protected page redirects to `/signin` when signed out.

### Integration tests
Manual, once: issue a key, start the portal, sign in in your browser, revoke the key, reload the page.

### Prompts

**`app/review/keys.py`**
```
Create a command line module (python -m app.review.keys) with issue, list and revoke for the AccessKey table, using make_session_factory and acting_as("cli:<getpass.getuser()>"). issue creates secrets.token_urlsafe(32), stores its SHA-256 hex with an expiry, prints the key once. Refuse blank names and names starting "loader:".
```

**`app/api/*.py`**
```
Create a FastAPI app factory create_app() with SessionMiddleware and TrustedHostMiddleware, a sign-in and sign-out flow, and a require_reviewer dependency, following the developer notes in Task 3 of docs/tasks/wp3-review-portal.md. Use Jinja2Templates (autoescape on). Use 303 redirects after POST.
```

**Templates**
```
Create base.html and signin.html: plain HTML with a little CSS in base.html, no external scripts or fonts. Every form includes the hidden CSRF field. The footer says the content is information, not legal advice.
```

**Tests**
```
Write tests/api/test_auth.py with fastapi.testclient.TestClient against a migrated SQLite file, base_url "http://localhost", COOKIE_SECURE=off, covering the eight tests in Task 3.
```

---

## Task 4: list, record and edit screens

### What it is
The screens a reviewer works in.

### Goal
A reviewer can find a record, compare it with its source, act on it and move to the next.

### Developer notes
- Screens hold **no rules**: they call `app/review/rules.py` and show its messages.
- Plain links and forms are enough. The design allows HTMX; do not add it until a screen needs it.
- Current versions only in the list (`superseded_at is null`); 50 per page.
- Each form carries `seen`. On `StaleRecord`, answer 409 with a link to reload.
- A source link is clickable only if it starts with `http://` or `https://`.
- **Next record:** the next higher id that matches the same filters. Keep the filters in the query string, and accept only known filter names.
- **History:** all versions with the same `record_key`, showing what differs, plus `audit_log` entries for their ids.

| Route | Purpose |
| --- | --- |
| `GET /records` | Counts by status; filters `type`, `destination`, `status`, `overdue` |
| `GET /records/{type}/{id}` | Values, source and locator, visa mark, history, actions |
| `POST /records/{type}/{id}/approve`, `/needs-work`, `/reject` | The actions |
| `GET/POST /records/{type}/{id}/edit` | Edit form; redirects to the new version |

The edit form asks for the source web address, the page or section, and the date the source states. A new address also needs an owner and a type (`government` or `other web page`).

### Files

| File | What to do |
| --- | --- |
| `app/api/records.py` | The routes above, all behind `require_reviewer` |
| `app/web/forms.py` | For each table: the fields to show and edit, and how to convert form text to values |
| `app/web/queries.py` | List, counts, history and next record |
| `app/web/templates/records.html`, `record.html`, `edit.html`, `stale.html` | The pages |
| `tests/api/test_records.py` | New tests |

### Unit tests
1. Every route refuses a signed-out visitor.
2. Each filter returns only matching rows; `overdue` means `review_due` before today.
3. Approve, needs work and reject change the status; a refused approve shows the reason.
4. A stale form gets 409 and changes nothing.
5. An edit redirects to the new version, and history shows old and new values.
6. Script text in a note is shown as text, and a `javascript:` link is not clickable.
7. An unknown type or id gives 404.

### Integration tests
Manual, on your own database: approve one note (add a web source first), reject one domain, edit one money figure, then run the loader again and check all three are reported as skipped.

### Prompts

**`app/web/forms.py`, `queries.py`**
```
Create forms.py describing, for each of the seven fact tables, the displayed and editable fields (the editable list is in Task 2) and parsing of form strings into Decimal, date, bool or None with clear errors. Create queries.py for the filtered list, counts by status, history of a record_key and the next record.
```

**`app/api/records.py` and templates**
```
Add the routes and templates in Task 4 of docs/tasks/wp3-review-portal.md. All writes go through app/review/rules.py; commit in the route. CSRF on every POST, 303 after success, 409 on StaleRecord, and keep autoescape on.
```

**Tests**
```
Write tests/api/test_records.py covering the seven tests in Task 4, signing in through the real sign-in form.
```

---

## Task 5: add visa records

### What it is
Forms to enter visa routes, their requirements and citizenship facts.

### Goal
Visa facts enter the database once, unverified, and follow the same approval path as everything else.

### Developer notes
- A new record is `unverified`, version 1, origin `IN`.
- A **web source is required** when adding, with its page or section and date.
- `record_key` is built by code, never typed (`slug` = lower case, hyphens):

| Table | `record_key` |
| --- | --- |
| `visa_route` | `visa-<country code>-<slug of destination>-<slug of route name>` |
| `route_requirement` | `<route record_key>-req-<slug of kind>-<next number>` |
| `citizenship` | `citizenship-<country code>-<slug of destination>` |

- For routes and citizenship, refuse if any version of that `record_key` exists; edit the existing record instead. A route can have several requirements of one kind, so refuse only an exact copy (same kind, value, currency and period).
- A requirement is added from its route's page and belongs to the current route version.
- India is the baseline, not a destination: leave it out of the list.

### Files

| File | What to do |
| --- | --- |
| `app/review/rules.py` | `add(session, model, values, *, reviewer)` |
| `app/api/records.py` | `GET/POST /records/{type}/new` |
| `app/web/forms.py`, `templates/edit.html` | Reuse for adding |
| `tests/review/test_rules.py`, `tests/api/test_records.py` | New tests |

### Unit tests
1. Adding each of the three gives an unverified version 1 with the expected `record_key`.
2. A duplicate is refused, including when the existing one is rejected.
3. Adding without a web source is refused.
4. Only these three types have an "add" page.

### Integration tests
Manual, once: add one real route from a government page, add one requirement, approve both.

### Prompts

**`app/review/rules.py`**
```
Add add(session, model, values, *, reviewer) for VisaRoute, RouteRequirement and Citizenship, building record_key as in Task 5, refusing duplicates as described in Task 5, requiring an http(s) source, inside acting_as(reviewer).
```

**Screens and tests**
```
Add GET/POST /records/{type}/new for those three types, reusing the edit form, with an "add requirement" link on the route page. Write the Task 5 tests.
```
