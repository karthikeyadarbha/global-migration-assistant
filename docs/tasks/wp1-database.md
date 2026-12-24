# Work package 1: create the database

Design sources, in `docs/`: `stage-3-data-model.md`, `migration-data-models.drawio` and `stage-3-app-building-blocks.md`. Put these in your coding tool's context for every task.

Do the three tasks in order. Run the tests and commit after each one.

| Task | Result | Integration test |
| --- | --- | --- |
| 1. Project skeleton | Tests run, PostgreSQL starts in a container | No |
| 2. Tables | The same tables on PostgreSQL and SQLite | Yes, both databases |
| 3. Audit trail and versions | Every change is stamped, logged and never overwrites a fact | Yes, both databases |

**Not in this work package:** loading data, the public/tester visibility filter, endpoints, screens, sign-in, the model gateway.

## Choices this brief adds

The design did not settle these. Change any you disagree with before you start.

- IDs are whole numbers the database assigns.
- `role_track.group` is named `role_group`, and `exchange_rate.date` is named `rate_date`, to avoid reserved words.
- Fact tables are `visa_route`, `route_requirement`, `citizenship`, `role_track`, `it_domain`, `money_figure` and `note`.
- `role_track_it_domain` carries only `source_id` and `status`. `exchange_rate` carries `source_id` and is not versioned: each date is its own row.
- A fact cannot be `verified` unless `checked_on` and `checked_by` are filled.

---

## Task 1: project skeleton

**What it is.** An empty Python project in the agreed folder layout, with a test runner and a local PostgreSQL.

**Goal.** `pytest` passes and `docker compose up -d` starts PostgreSQL. A *migration owner* role creates tables; a separate *app* role only reads and writes rows. Task 3 depends on that split.

**Files**

| File | What to do |
| --- | --- |
| `pyproject.toml` | Python project. Dependencies: SQLAlchemy, Alembic, psycopg, pytest. Pin exact current stable versions |
| `.gitignore` | `.env`, `*.db`, `*.sqlite`, `__pycache__/`, `.venv/` |
| `.env.example` | `DATABASE_URL` (app role), `MIGRATION_DATABASE_URL` (owner role), placeholder values only |
| `compose.yaml` | One PostgreSQL service with a named volume, reading passwords from `.env` |
| `db/init/01-roles.sh` | Create the `gma_owner` and `gma_app` roles from environment variables |
| `app/{api,web,core,data,gateway,monitor,review}/__init__.py` | Empty packages |
| `tests/test_smoke.py` | Import each package |

**Unit test steps.** Create a virtual environment, `pip install -e .`, run `pytest`.

**Integration test.** Not required.

**Prompts**

`pyproject.toml`, `.gitignore`, `app/`, `tests/test_smoke.py`:

```
Create a Python project skeleton for "global-migration-assistant". Packages under app/: api, web, core, data, gateway, monitor, review, each with an empty __init__.py. pyproject.toml with SQLAlchemy 2.x, Alembic, psycopg, pytest, pinned to current stable versions; tell me the versions you chose and the Python version required. Add .gitignore for .env, *.db, *.sqlite, __pycache__, .venv. Add tests/test_smoke.py that imports every package. Do not add anything else.
```

`compose.yaml`, `db/init/01-roles.sh`, `.env.example`:

```
Add compose.yaml with one PostgreSQL service and a named volume. Add db/init/01-roles.sh, run on first start, that creates roles gma_owner (owns the database and schema, runs migrations) and gma_app (login only, no DDL). Passwords come from environment variables; never hard-code them. Add .env.example with DATABASE_URL (gma_app) and MIGRATION_DATABASE_URL (gma_owner) using placeholders.
```

---

## Task 2: tables

**What it is.** The tables of the frozen logical model, as SQLAlchemy models plus one Alembic migration.

**Goal.** One definition builds both databases.

- SQLite ignores foreign keys unless `PRAGMA foreign_keys=ON` is set on every connection.
- "One current version per fact" is a partial unique index on `record_key` where `superseded_at` is empty. Both databases support it.
- Store fixed lists as text with a CHECK constraint, which behaves the same on both.
- The audit columns are required but are filled automatically only from Task 3. Until then, tests set them through one helper.

**Files**

| File | What to do |
| --- | --- |
| `app/data/base.py` | Declarative base, constraint naming, `AuditColumns` mixin (`created_at`, `created_by`, `updated_at`, `updated_by`), `FactColumns` mixin |
| `app/data/models_reference.py` | `country`, `destination`, `source`, `household_profile`, `exchange_rate`, `term` |
| `app/data/models_facts.py` | The seven fact tables, `role_track_it_domain`, `note_destination` |
| `app/data/models_ops.py` | `change_item`, `audit_log` |
| `app/data/session.py` | Engine from `DATABASE_URL`, the SQLite pragma, session factory |
| `alembic.ini`, `migrations/env.py`, `migrations/versions/0001_initial.py` | Migration using `MIGRATION_DATABASE_URL`; grant `gma_app` read and write on PostgreSQL |
| `tests/data/conftest.py`, `tests/data/test_models.py`, `tests/data/test_migration.py`, `tests/data/test_schema_consistency.py` | Tests below |

**Unit test steps** (in-memory SQLite)

1. A destination with an unknown `country_code` is rejected.
2. Two current rows with the same `record_key` are rejected.
3. Same `record_key` and `version` twice is rejected.
4. `status = 'verified'` without `checked_on` and `checked_by` is rejected.
5. A `note` accepts `states_visa_rule` as true, false or empty.
6. A duplicate pair in `note_destination` is rejected.

**Integration test steps** (required: the two databases differ)

1. Run `alembic upgrade head` on an empty SQLite file and on the container's PostgreSQL.
2. Run unit tests 1–6 against both.
3. Run `alembic check`: it must report no difference between models and migration.
4. Run `alembic downgrade base`, then upgrade again.
5. Compare each migrated database with the models, and SQLite with PostgreSQL: tables, columns, nullability, primary and foreign keys, unique constraints, index names and CHECK constraint names.

**Schema consistency.** The SQLAlchemy models are the only definition of the schema, and every change goes through an Alembic migration. Never edit a database by hand. `alembic check` alone is not enough, because it does not reliably detect CHECK constraints; step 5 and unit tests 4–5 cover that gap.

**Prompts**

`app/data/base.py`:

```
In app/data/base.py create a SQLAlchemy 2.x declarative base with a naming convention for constraints and indexes. Add mixin AuditColumns: created_at, created_by, updated_at, updated_by, all not null, timestamps timezone-aware UTC. Add mixin FactColumns: record_key (string, not null), version (int, not null, default 1), origin_country_code (FK country.country_code, not null), source_id (FK source.source_id, not null), source_locator, as_of (date), checked_on (date), checked_by, review_due (date), status (not null, default 'unverified', one of unverified/verified/under_review), superseded_at (timestamp). For every table using it: unique (record_key, version); partial unique index on record_key where superseded_at is null, for both sqlite and postgresql; CHECK that status 'verified' requires checked_on and checked_by. Must run unchanged on SQLite and PostgreSQL.
```

`app/data/models_reference.py`:

```
Using docs/stage-3-data-model.md, define in app/data/models_reference.py: country (PK country_code), destination, source, household_profile, exchange_rate, term. Each uses AuditColumns. Primary keys are <table>_id integers except country. In exchange_rate name the date column rate_date, add source_id FK, and make (currency, rate_date, provider) unique. coverage_status is one of verified/unverified/not_covered. term.destination_id is optional. Use only fields listed in the design; ask me if one is unclear.
```

`app/data/models_facts.py`:

```
Using docs/stage-3-data-model.md, define in app/data/models_facts.py: visa_route, route_requirement, citizenship, role_track, it_domain, money_figure, note, each using AuditColumns and FactColumns with PK <table>_id. In role_track name the group column role_group. note.destination_id is optional; note.states_visa_rule is a nullable boolean. Money low and high are Numeric, not float. route_type is one of work/job_seeker/investor_talent/family. measure is one of gross_pay/tax_rate/take_home/savings/upfront_cash/total_cash. Also role_track_it_domain (composite PK role_track_id, it_domain_id; source_id; status; AuditColumns) and note_destination (composite PK note_id, destination_id; AuditColumns).
```

`app/data/models_ops.py`:

```
In app/data/models_ops.py define change_item as in the design (AuditColumns, source_id FK) and audit_log: audit_log_id PK, table_name, record_id (string), action, old_value (JSON), new_value (JSON), changed_by, changed_at (UTC). audit_log has no foreign keys and no AuditColumns.
```

`app/data/session.py`, migration files:

```
Create app/data/session.py: engine from DATABASE_URL, turn on PRAGMA foreign_keys=ON for every SQLite connection, and a session factory. Set up Alembic reading MIGRATION_DATABASE_URL, with render_as_batch for SQLite. Generate migrations/versions/0001_initial.py for all models. On PostgreSQL only, grant gma_app SELECT, INSERT, UPDATE, DELETE on all tables and usage on their sequences. Show me the generated migration and check that partial indexes and CHECK constraints are in it.
```

`tests/data/test_schema_consistency.py`:

```
Write a test that runs alembic upgrade head on an empty database, then uses SQLAlchemy's inspector to compare it with Base.metadata: tables, columns, nullability, primary keys, foreign keys, unique constraints, index names and CHECK constraint names. Run it on SQLite, and on PostgreSQL when TEST_POSTGRES_URL is set; when both run, also compare the two with each other. Compare CHECK constraints by name only, since PostgreSQL rewrites their text. Ignore the alembic_version table. A failure must say which object differs.
```

Tests:

```
Write tests/data/ with a fixture that runs each test against SQLite, and also PostgreSQL when TEST_POSTGRES_URL is set. Cover: <paste the unit and integration test steps above>. Do not weaken a constraint to make a test pass; report it to me.
```

---

## Task 3: audit trail and versions

**What it is.** Code that stamps every change, logs it, and updates a fact by adding a new version.

**Goal.**

- No write happens without a named actor.
- Logging runs on the hosted service (`AUDIT_LOG=on`) and is off for the installed app. The four audit columns are filled in both.
- The app role cannot edit or delete `audit_log`. The database enforces this, not the code.
- Bulk and raw SQL writes skip the ORM's hooks, so all writes go through ORM objects.
- Save the old row's `superseded_at` (flush) before inserting the new row. SQLAlchemy inserts before it updates within one flush, which would break the one-current-version rule.
- A new version of a route also needs new copies of its requirements. A new note needs its countries copied, and a new role or domain needs its links copied.

**Files**

| File | What to do |
| --- | --- |
| `app/data/audit.py` | Actor context, session hooks that fill the audit columns and write `audit_log` |
| `app/data/versioning.py` | `new_version(session, row, changes)` |
| `app/data/session.py` | Register the hooks |
| `migrations/versions/0002_audit_append_only.py` | PostgreSQL only: revoke UPDATE, DELETE and TRUNCATE on `audit_log` from `gma_app` |
| `tests/data/test_audit.py`, `tests/data/test_versioning.py` | Tests below |

**Unit test steps**

1. Writing with no actor raises an error and saves nothing.
2. Insert fills all four columns; update changes only `updated_at` and `updated_by`.
3. Changing `status` writes one log row with the old value, new value and actor.
4. A rolled-back change leaves no log row.
5. With `AUDIT_LOG` off, no log row is written.
6. `new_version` on a route: old rows get `superseded_at`, new rows have `version + 1`, requirements are copied, the old ones are unchanged.
7. The same for a note and its countries, and for a domain and its role links.
8. A new version starts as `unverified`, with `checked_on` and `checked_by` empty.

**Integration test steps** (required: permissions exist only in PostgreSQL)

1. Connect as `gma_app`, insert through the app, and confirm a log row appears.
2. Try UPDATE, DELETE and TRUNCATE on `audit_log`: each must be refused.
3. Run unit tests 1–8 on both databases.

**Prompts**

`app/data/audit.py`:

```
In app/data/audit.py add an actor context (contextvar, set with "with acting_as('name')"). Add SQLAlchemy session hooks: refuse any flush with changes and no actor; fill created_at/created_by on insert and updated_at/updated_by on insert and update; when env AUDIT_LOG is "on", write one audit_log row per inserted, updated or deleted object in the same transaction, after IDs are assigned, with table_name, record_id (join composite keys with ":"), action, old_value and new_value as JSON of changed columns only. Never log audit_log itself. Register the hooks in session.py.
```

`app/data/versioning.py`:

```
In app/data/versioning.py write new_version(session, row, changes) for fact rows. In one transaction: set superseded_at on the current row, insert a copy with the same record_key, version+1, the changes applied, status 'unverified', checked_on/checked_by/review_due empty. Refuse if the row is already superseded. Flush the superseded_at update before adding the new row, for parents and copied children, because the partial unique index allows only one current row per record_key. Copy dependants: visa_route -> its current route_requirement rows (as new versions, old ones superseded, same status reset); note -> note_destination; it_domain and role_track -> role_track_it_domain (status reset to unverified). Use ORM objects only, no bulk or raw SQL.
```

`0002_audit_append_only.py`:

```
Add Alembic migration 0002: on PostgreSQL only, REVOKE UPDATE, DELETE, TRUNCATE ON audit_log FROM gma_app. No-op on SQLite. Downgrade restores UPDATE and DELETE.
```

Tests:

```
Write tests/data/test_audit.py and test_versioning.py covering: <paste the unit and integration test steps above>. The permission test connects as gma_app.
```

---

## Done when

- [ ] `pytest` passes on SQLite, and on PostgreSQL with `TEST_POSTGRES_URL` set
- [ ] `alembic check` reports no difference
- [ ] No password or `.env` file is committed
- [ ] You have sent the diff for review
