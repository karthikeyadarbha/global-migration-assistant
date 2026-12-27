# Review portal: design

Dec 27, 2026 · @Kartheek Darbha

The portal is **needed**: nothing can be marked verified today, so no visa fact can reach a user. Named reviewers list, check, edit, approve and reject records. Frozen on 27 December 2026.

It changes the Stage 3 data model in three places: a `rejected` status, a `review_comment` column and an `access_key` table.

## Scope

| Idea | Verdict | Reason |
| --- | --- | --- |
| Review portal with sign-in | Needed | A future hired reviewer cannot work from a terminal |
| Adding visa records in the portal | Needed, built last | Visa facts have no other way into the database |
| Bulk approve | Not needed | It invites approval without reading the source |
| Source-change queue with deadlines | Premature | It needs the change monitor, which is not built |
| Separate adviser role | Premature | No adviser is hired yet |

## What a reviewer can do

Every action is written to the audit log with the reviewer's name.

| Action | What it does | What it requires |
| --- | --- | --- |
| Approve | Marks the current version verified, with checker, date and next review date | A web source other than the December 2026 PDF; for notes, the visa-rule mark set to yes or no |
| Edit | Creates a new unverified version; the old one stays in history | The changed values and where they came from |
| Needs work | Marks the record under review | A written reason |
| Reject | Marks the record rejected and hides it from testers and users | A written reason |

A record under review or rejected can be edited, which starts a new unverified version.

Next review date, set on approval and changeable by the reviewer:

| Record | Default |
| --- | --- |
| Visa and citizenship | 1 month after approval |
| Money figure | 12 months after the source date |
| Note, IT domain, role track | 12 months after approval |

These approval rules live in one module in `app/review`. The screens call it and hold no rules of their own.

## Screens

Server-built pages (FastAPI, Jinja, HTMX) inside the app.

| Screen | What it shows |
| --- | --- |
| Sign in | One field for a personal invite key |
| Record list | Counts by status; filters for type, destination, status and review overdue |
| Record | Values, source link and page, visa-rule mark, history with what changed, the four actions, and "next record" |
| Edit or add | A form for one record; a changed value must say where it came from |

## Sign-in and protection

- A new `access_key` table holds name, role, hashed key, expiry and revoked date. Keys are issued and revoked by command; a key is shown once.
- The browser gets a signed, HTTP-only, same-site cookie that lasts 12 hours. A revoked key stops working on the next click.
- Every form carries a protection token against forged requests, and repeated wrong keys are slowed down.
- If a record changed after the reviewer opened it, the action is refused and the page reloads.
- The portal refuses to start with the audit log off.

Until testers are ready it runs on the Mac, reachable from that machine only. HTTPS is required before it goes on a server.

## Build order

1. **Database:** migration adding the `rejected` status, a `review_comment` column and the `access_key` table.
2. **Approval rules:** the four actions with tests; the loader learns to leave rejected records alone.
3. **Sign-in:** the first web server code, key commands and protections.
4. **Screens:** list, record and edit.
5. **Visa records:** add forms for routes, requirements and citizenship.

Every portal edit, including a change to a note's country links, goes through the versioning function. The new version carries the reviewer's name, so a reload of the CSV files cannot undo it.

## Decisions at freeze

| Question | Decision |
| --- | --- |
| Add a `rejected` status? | Yes |
| Require a source other than the PDF to approve? | Yes, for every record |
| May a reviewer approve their own edit? | Yes, during the pilot |
| Add visa records through portal forms, not CSV files? | Yes |
| Only one role, reviewer, in the beta? | Yes |
