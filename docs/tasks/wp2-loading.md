# Work package 2: loading the starting data

Design: `docs/wp2-loading-design.md` (frozen 26 December 2026; amended the same day so that every fact row names its own source). Three tasks, in order. Commit after each.

**In plain words:** we put the PDF's non-visa content into the database from spreadsheet files, safely enough that the command can be run again without damaging anything.

| Task | What you get |
| --- | --- |
| 1 | A `flag` column |
| 2 | Code that reads and checks the CSV files |
| 3 | The loader that writes them to the database |

The data files are not your task. Claude drafts them in `data/baseline/`, and you check them. Tasks 1–3 use small made-up test files, so you don't have to wait.

---

## Task 1: one migration

**What it is.** Migration `0004`. Your `0003` has already locked `alembic_version`.

**Goal.** `money_figure` can hold a warning such as "PDF applies an expat tax break".

**Developer notes.** SQLite needs `op.batch_alter_table` to drop a column on downgrade.

| File | What to do |
| --- | --- |
| `app/data/models_facts.py` | Add `flag` (Text, optional) to `MoneyFigure` |
| `migrations/versions/0004_money_flag.py` | Add the column; drop it on downgrade |

**Unit tests**
1. `alembic upgrade head`, `check`, `downgrade base`, `upgrade head` pass on both databases (existing migration tests cover this).

**Integration tests:** none.

**Prompt**

```
Add an optional Text column "flag" to MoneyFigure. Write Alembic migration 0004 (down_revision "0003") that adds it. Downgrade drops it using batch_alter_table so it works on SQLite.
```

---

## Task 2: read and check the files

**What it is.** Code that turns the CSV files into checked Python records. It does not touch the database.

**Goal.** Every mistake is reported with file and line, all at once, before anything is written.

**The files** (UTF-8, header row, in `data/baseline/`). A `dest_key` is a short name such as `sg`, used only to link rows between files.

| File | Columns |
| --- | --- |
| `sources.csv` | `link, type, owner, check_frequency` (one row per source; the PDF is the first) |
| `countries.csv` | `country_code, name` |
| `destinations.csv` | `dest_key, country_code, name, kind, is_baseline, coverage_status, currency` |
| `household_profiles.csv` | `profile_key, earners, adults, children, housing, schooling` |
| `exchange_rates.csv` | `currency, rate_date, inr_per_unit, provider, source_link` |
| `terms.csv` | `concept, word, dest_key` |
| `role_tracks.csv` | `record_key, name, role_group, source_link, source_locator, as_of` |
| `it_domains.csv` | `record_key, dest_key, name, list_order, source_link, source_locator, as_of` |
| `money_figures.csv` | `record_key, dest_key, profile_key, measure, low, high, unit, currency, rate_date, flag, source_link, source_locator, as_of` |
| `notes.csv` | `record_key, dest_key, topic, text, safety_score, states_visa_rule, named_dest_keys, source_link, source_locator, as_of` |

**Value rules**
- Every `source_link` must appear in `sources.csv`. `source_locator` is free text, such as `p. 3` or a web address. `as_of` is the date the source stated the fact (`2026-12-20` for the PDF).
- `record_key` names the fact, not the source. To replace a figure with a better source, edit the same row; the loader adds a new version.
- Amounts are full rupees: ₹1.34 Cr is `13400000`. A single figure has `low` equal to `high`.
- `unit` is `per_year` (gross pay), `percent` (tax rate, no currency), `per_month` (take-home, savings) or `once` (upfront and total cash).
- `topic` is one of: `safety`, `healthcare_insurance`, `healthcare_cost_wait`, `healthcare_doctors`, `healthcare_medicines`, `healthcare_language`, `healthcare_hospitality`, `schools`, `spouse_work`, `housing`, `driving`, `tax_compliance`, `parents`, `documents`, `weather_diet`.
- `states_visa_rule` is `yes`, `no` or blank. Blank stays hidden from users.
- `dest_key` is blank in `notes.csv` only for family essentials; `named_dest_keys` is separated by `;`.
- `safety_score` is 0–10 and only for topic `safety`.

| File to change | What to do |
| --- | --- |
| `app/data/load/__init__.py` | Empty |
| `app/data/load/read.py` | One dataclass per file, `read_all(folder)`, `LoadError` holding every problem |
| `tests/data/test_load_read.py`, `tests/data/fixtures/baseline/*.csv` | Tests and a tiny valid data set |

**Unit tests**
1. The tiny valid set reads with the right counts and types.
2. A missing file or column is reported by name.
3. A bad number, date, topic, measure or yes/no value is reported with file and line.
4. An unknown `dest_key`, `profile_key` or `source_link` is reported.
5. `low` above `high`, or a score outside 0–10, is reported.
6. A repeated `record_key` or `dest_key` is reported.
7. Three mistakes in different files produce three messages.

**Integration tests:** none.

**Prompt**

```
Create app/data/load/read.py using only the standard library (csv, decimal, datetime, dataclasses). One frozen dataclass per CSV file with the columns in this table: <paste the file table and value rules>. read_all(folder) reads every file, converts types (blank -> None where allowed), checks cross-file keys (including source_link against sources.csv), duplicates, allowed values and low <= high, and keeps file name and line number on each record. Collect all problems and raise one LoadError listing "file:line: message". Create a tiny valid fixture set (2 destinations, 1 note of each kind) under tests/data/fixtures/baseline and write tests for: <paste unit tests 1-7>.
```

---

## Task 3: write to the database

**What it is.** The command `python -m app.data.load --actor <name> [--dry-run] [--folder data/baseline]`.

**Goal.**
- Running twice changes nothing the second time.
- A changed fact becomes a new version through `new_version`.
- Reviewed or hand-edited records are never overwritten.
- Either everything loads or nothing does.

**Developer notes**
- Use `make_session_factory` (from `DATABASE_URL`), one transaction, commit at the end; `--dry-run` rolls back.
- Actor is `loader:<name>`. A current row whose `updated_by` does not start with `loader:` was edited by a person: skip it.
- Order: sources, countries, destinations, profiles, rates, terms, role tracks, domains, money, notes.
- Fact rows match on the current `record_key`. `source_id` (found by `source_link`), `source_locator` and `as_of` come from the row. The loader sets `origin_country_code` IN; status stays unverified. A change of source or date alone also makes a new version. No source name or date is written into the code.
- Other tables match on: source `link`; country code; destination country + name; all profile fields; currency + date + provider; concept + word + destination. A changed value is updated in place (the audit log records it).
- Note links: after `new_version` (which copies them), add or delete links through ORM objects until they match the file.
- Report counts per table: added, changed, unchanged, skipped (with reason), and "in database but not in files". Never delete a fact.

| File | What to do |
| --- | --- |
| `app/data/load/apply.py` | `apply(session, data) -> Report` |
| `app/data/load/__main__.py` | Arguments, actor, transaction, print report, exit code 1 on error |
| `tests/data/test_load_apply.py` | Tests below, using the fixtures |

**Unit tests** (both databases, via the existing fixtures)
1. First load adds every row; all facts are unverified.
2. Second load adds and changes nothing.
3. A changed figure, or a changed source, creates version 2 and keeps version 1 with its old source.
4. A changed note keeps its country links; a changed country list updates them.
5. A verified record and an `under_review` record are skipped.
6. A record edited by a non-loader actor is skipped.
7. A row removed from a file is reported and still in the database.
8. `--dry-run` writes nothing, including no audit rows.
9. A failure part-way leaves the database unchanged.

**Integration test** (required once the real CSV files exist)
1. As `gma_app` with `AUDIT_LOG=on`, load `data/baseline` twice on PostgreSQL. The first run matches the design's counts; the second changes nothing.

**Prompts**

`app/data/load/apply.py`:

```
Write app/data/load/apply.py: apply(session, data) -> Report, where data comes from read_all. It runs inside the caller's session, which already has an actor, and never commits. Follow these rules exactly: <paste Developer notes>. Compare only the values that come from the files (Decimals by value). For changed facts call app.data.versioning.new_version(session, row, changes). ORM objects only, no bulk or raw SQL.
```

`app/data/load/__main__.py`:

```
Write app/data/load/__main__.py with argparse: --actor (required), --folder (default data/baseline), --dry-run. Read and check all files first. Then open a session from make_session_factory(), inside acting_as("loader:" + actor) call apply, commit or (dry run) rollback, and print the report. On LoadError or any database error, roll back, print the message and exit 1.
```

Tests:

```
Write tests/data/test_load_apply.py using the session_factory fixture in tests/data/conftest.py and the fixture CSVs, copying them to tmp_path when a test edits a value. Cover: <paste unit tests 1-9>.
```

---

## Done when

- `pytest` passes on SQLite and PostgreSQL, with `GMA_APP_PASSWORD` set.
- `alembic check` is clean.
- No password or `.env` file is committed.
- You've sent the diff for review.
