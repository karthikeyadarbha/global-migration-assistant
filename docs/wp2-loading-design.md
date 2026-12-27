# Work package 2: loading the starting data

Dec 26, 2026 · @Kartheek Darbha

Work package 2 is **needed**: the database is empty, so later screens and questions have nothing to show. It loads data from reviewable data files, all marked unverified, and the December 2026 PDF’s non-visa content is the first source. Frozen on 26 December 2026.

- **In:** countries, destinations, money figures, IT domains, role tracks, safety, health and family notes, exchange rates and vocabulary
- **Out:** reading the PDF automatically, visa and citizenship records, role-to-domain links, live exchange rates and screens
- **Cost:** one small database change, one loader command and checking the data files. Checking is the larger part

## What gets loaded

There are about 500 main records, small enough to check by eye in a spreadsheet. Counts come from the frozen module designs and the PDF’s layout.

| Data | Records | PDF pages | Table |
| --- | --- | --- | --- |
| Countries | 23, including India | 3–4 | `country` |
| Destinations | 22, plus the India baseline | 3–4 | `destination` |
| Household profile | 1 (one earner, spouse, one child) | 3 | `household_profile` |
| Money figures | 138 (6 measures for 23 places) | 3–4 | `money_figure` |
| IT domains | 115 (5 for each of 23 places) | 12–13 | `it_domain` |
| Role tracks | 4 | 7, 12, 13 | `role_track` |
| Safety notes | 23, with the score out of 10 | 3–4 | `note` |
| Healthcare notes | 138 (6 topics for 23 places) | 9–11 | `note` |
| Family essentials | 8, tagged with the countries named | 17 | `note`, `note_destination` |
| Exchange rates | 15 currencies, dated 20 December 2026 | as in the savings design | `exchange_rate` |
| Vocabulary | 17 alternative words | from the vocabulary design | `term` |

The Australian dollar rate, ₹59.66, is printed on page 19 rather than in the page 1 table.

## How the data gets in

The data lives as CSV files (plain spreadsheets) in git, and one command loads them. This is safer than a program that reads the PDF, whose tables wrap across lines and pages.

1. Draft the CSV files in `data/baseline/`, one per kind of data, with each fact row naming its source, location (page or web address) and date.
2. Check them against the PDF and commit them, so every later change shows in git.
3. Do a dry run: `python -m app.data.load --actor <name> --dry-run` reports what would be added, changed or skipped.
4. Run it without `--dry-run` to write the data.

The same command fills PostgreSQL (hosted) and SQLite (installed app).

One rule follows from the database being the master: the loader also leaves alone any record that a person has edited in the database, and reports it.

## Rules the loader enforces

- **Safe to repeat:** running it twice changes nothing the second time. Each row has a fixed identifier (`record_key`)
- **History kept:** a changed row becomes a new version; nothing is overwritten
- **Reviewed data wins:** a record that is verified or under review is left alone and reported
- **No deletions:** a row removed from a file is reported, not deleted
- **All or nothing:** one bad row stops the whole load, with the file and line number
- **Traceable:** each fact takes its source, location and date from its own row, with origin India and status unverified. A new source needs a new line in the source list, not new code
- **Signed:** a name is required, and all writes go through the audited session

## After loading: review and approval

After the first load the database is the master copy, and the CSV files are history. Reviewers edit, approve and reject records in a web portal that is part of the beta.

The portal is a separate work package with its own design. It replaces the terminal review commands chosen in the app building blocks design. The approval rules live in one place in the code, apart from the screens.

## Budget rule

The project spends nothing on hosting until testers are ready, then at most US$25 a month. This replaces the US$75 ceiling assumed in the model engines design. Building and testing happen on the Mac, and the hosting choice is not needed for this work package.

## Decisions taken at freeze

| Topic | Decision |
| --- | --- |
| Visa and citizenship claims in the PDF | Not loaded. The PDF stays the team’s reference, and verification starts from official pages |
| Flags on money figures | A `flag` field is added |
| Healthcare notes | Six topics: insurance, cost and wait, doctors, medicines, hospital language, hospitality |
| Notes that state a visa rule | You mark yes or no in the CSV file |
| CSV files | Claude drafts them and you check them |

Migration 0003, already committed, stops the app account editing `alembic_version`, which closes the gap left from Task 3. The task brief is in docs/tasks/wp2-loading.md.
