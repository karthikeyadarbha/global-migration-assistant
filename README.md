# global-migration-assistant

Stored, sourced facts for an India-origin IT professional weighing a move abroad: visa routes, money figures, IT domains, and safety, health and family notes. The same tables run on PostgreSQL (hosted service) and SQLite (installed app).

All loaded data is **unverified**. It is information, not legal, tax or medical advice.

## Requirements

- Python 3.11 or later
- Docker Desktop, for PostgreSQL (not needed for SQLite)

Run every command from the project folder. The commands are written for macOS with zsh. zsh does not accept `#` comments typed at the prompt until you run this once per terminal:

```sh
setopt interactivecomments
```

## 1. Set up Python (once)

```sh
python3.12 -m venv .venv          # any Python 3.11+ will do
source .venv/bin/activate         # repeat in each new terminal
pip install -e '.[dev]'           # the app, plus pytest
```

## 2. Create `.env` (once)

```sh
# Copy .env.example to .env with three random passwords.
# Never overwrites an existing .env, and only your account can read it.
( set -C; umask 077
  su=$(openssl rand -hex 16); own=$(openssl rand -hex 16); app=$(openssl rand -hex 16)
  sed -e "s/<superuser-password>/$su/" -e "s/<owner-password>/$own/g" \
      -e "s/<app-password>/$app/g" \
      -e "s/<session-secret>/$(openssl rand -hex 32)/" .env.example > .env )
```

`.env` is ignored by git. Never commit it.

## 3. Start PostgreSQL

```sh
docker desktop start              # if Docker is not already running
docker compose up -d              # PostgreSQL on localhost:5435
docker compose ps                 # the status should read "Up"
```

The first start creates two roles. The passwords are fixed at that moment, so editing `.env` later does not change them.

| Role | Used for | Can change the schema |
| --- | --- | --- |
| `gma_owner` | migrations | yes |
| `gma_app` | the application and the loader | no |

## 4. Create or update the tables

```sh
set -a; source .env; set +a       # load .env into this terminal
alembic upgrade head              # apply any new migrations
alembic current                   # shows the revision you are on
```

## 5. Load the data

The data is in `data/baseline/`, one CSV file per kind of data.

```sh
set -a; source .env; set +a

# Rehearsal: checks the files and reports what would change. Writes nothing.
python -m app.data.load --actor <your-name> --dry-run

# Real load. AUDIT_LOG=on records each change in the audit_log table.
AUDIT_LOG=on python -m app.data.load --actor <your-name>
```

Running it again is safe:

- an unchanged row is left alone
- a changed fact gets a new version, and the old one is kept
- a row that a person has edited or reviewed is skipped and reported
- nothing is deleted; a row missing from the files is reported

Superseded versions stay in the tables. To see only current facts, filter on `superseded_at is null`.

## 6. Run the tests

```sh
pytest                            # SQLite only; PostgreSQL tests are skipped
```

To include PostgreSQL, the tests need their own **empty** database:

```sh
# Once: create the test database.
docker compose exec postgres psql -U postgres -c "CREATE DATABASE gma_test OWNER gma_owner"

set -a; source .env; set +a
export TEST_POSTGRES_URL="${MIGRATION_DATABASE_URL%/gma}/gma_test"
pytest
```

## 7. Tester pages and review portal

One web app. Invited testers read the stored facts: destinations, safety scores and role tracks, with money in rupees or another currency. Named reviewers also check records and mark them verified, needing work or rejected. It runs on this machine only.

If your `.env` was made before the portal existed, add its three settings once:

```sh
printf '\nSESSION_SECRET=%s\nCOOKIE_SECURE=off\nAUDIT_LOG=on\n' "$(openssl rand -hex 32)" >> .env
```

Keys are personal, shown once, and only their hash is stored:

```sh
set -a; source .env; set +a
python -m app.review.keys issue --name "<person>" --role reviewer   # lasts 90 days; --days changes it
python -m app.review.keys list
python -m app.review.keys revoke --id <number>                      # stops working on the next click
```

Start the portal, then open <http://localhost:8000>:

```sh
set -a; source .env; set +a
uvicorn app.api.main:create_app --factory --host 127.0.0.1 --port 8000
```

Visa routes, their requirements and citizenship facts are entered in the portal ("Add a visa route" on the record list, "Add requirement" on a route). Each needs a web source, and starts unverified.

A session lasts 12 hours. A `tester` key (`--role tester`) signs in to the read-only destination pages only; a `reviewer` key reaches those and the portal. `ALLOWED_HOSTS` (comma separated) changes the accepted host names, which are `localhost` and `127.0.0.1`.

## 8. Run a model on the Mac

Optional: facts and pages work without it. Models are kept outside the project.

```sh
brew install llama.cpp            # once
llama-server -m ~/models/granite-4.2-8b-Q4_K_M.gguf --host 127.0.0.1 --port 8080 -c 8192
```

In another terminal:

```sh
export MODEL_URL=http://127.0.0.1:8080
python -m app.gateway "Say hello in one sentence."
```

For the question page at `/ask`, set `MODEL_URL` in `.env` or in the terminal that
starts the portal. Without it the page says answering is not available.

A second model, Granite Guardian 4.1 8B, checks each question for signs of
distress and requests to forge papers. It is optional: the word patterns work
without it. Put `GUARD_URL=http://127.0.0.1:8081` in `.env` and run:

```sh
llama-server -m ~/models/granite-guardian-4.1-8b-Q4_K_M.gguf --host 127.0.0.1 --port 8081 -c 8192 --jinja
```

The app uses Granite 4.2 8B; [the model results](docs/wp5-model-results.md) say why.
Qwen is kept for comparison. Both are under the Apache 2.0 licence:

| File | From |
| --- | --- |
| `granite-4.2-8b-Q4_K_M.gguf` (5.4 GB) | [ibm-granite/granite-4.2-8b-GGUF](https://huggingface.co/ibm-granite/granite-4.2-8b-GGUF) |
| `Qwen3.5-9B-Q4_K_M.gguf` (5.7 GB) | [unsloth/Qwen3.5-9B-GGUF](https://huggingface.co/unsloth/Qwen3.5-9B-GGUF), a conversion of `Qwen/Qwen3.5-9B` |

## Let visitors try it without a key

Off by default. In `.env`, set `GUEST_ACCESS=on` and restart the portal: the
sign-in page then has a "Try the beta" button. A visitor gets the Ask page only,
and `GUEST_QUESTIONS_PER_HOUR` questions an hour from one address (20 if unset).
Remove the line and restart to switch it off.

Before the address is public: serve it over HTTPS, remove `COOKIE_SECURE=off`,
and set `ALLOWED_HOSTS` to the public name. The visitor's address is read from
the proxy's header only when the proxy runs on the same machine, which is the
web server's default.

## Using SQLite instead

No Docker or `.env` is needed.

```sh
MIGRATION_DATABASE_URL=sqlite:///gma.db alembic upgrade head
DATABASE_URL=sqlite:///gma.db python -m app.data.load --actor <your-name>
```

`*.db` files are ignored by git.

## Connect with a database client

| Field | Value |
| --- | --- |
| Host | `localhost` |
| Port | `5435` |
| Database | `gma` |
| User | `gma_app` for everyday browsing, `gma_owner` for schema work |
| Password | `GMA_APP_PASSWORD` or `GMA_OWNER_PASSWORD` in `.env` |
| SSL mode | `disable` |

Changes made by hand skip the audit log.

## Stop the database

```sh
docker compose stop               # keeps the data
```

`docker compose down -v` also removes the volume, which **deletes all the data**.

## Project layout

| Folder | Holds |
| --- | --- |
| `app/data` | tables, sessions, audit trail, versioning and the loader |
| `app/review` | approval rules and key commands |
| `app/core` | what a tester may see, and currency conversion |
| `app/api`, `app/web` | tester pages and review portal: routes, then templates and queries |
| `app/gateway` | calls to the model |
| `app/monitor` | empty for now |
| `migrations` | schema changes |
| `data/baseline` | the starting data |
| `db/init` | role creation on first start |
| `docs` | designs and task notes |
| `tests` | tests |
