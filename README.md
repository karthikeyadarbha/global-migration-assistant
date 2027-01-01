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

## Start the web portal

Once the [first-time setup](#first-time-setup) is done, this starts everything. Each model and the portal keep their terminal busy, so use a separate one for each, all in the project folder.

**Terminal 1: the database**

```sh
docker desktop start
docker compose up -d
```

**Terminal 2: the answer model (port 8080)**

```sh
llama-server -m ~/models/granite-4.2-8b-Q4_K_M.gguf --host 127.0.0.1 --port 8080 -c 8192
```

**Terminal 3: the safety model (port 8081)**

```sh
llama-server -m ~/models/granite-guardian-4.1-8b-Q4_K_M.gguf --host 127.0.0.1 --port 8081 -c 8192 --jinja
```

**Terminal 4: the web portal (port 8001)**

```sh
set -a; source .env; set +a
.venv/bin/alembic upgrade head    # applies new table changes, if any
.venv/bin/uvicorn app.api.main:create_app --factory --port 8001
```

Open <http://127.0.0.1:8001>. "Try the beta" needs no key; reviewers sign in with [their key](#7-ask-page-and-review-portal).

**Check that everything is up**

```sh
docker compose ps                        # postgres reads "Up"
curl -s 127.0.0.1:8080/health; echo      # {"status":"ok"}
curl -s 127.0.0.1:8081/health; echo      # {"status":"ok"}
```

**Stop:** Ctrl+C in terminals 2 to 4, then `docker compose stop`.

| Problem | Cause and fix |
| --- | --- |
| `ModuleNotFoundError: No module named 'fastapi'` | Another Python's `uvicorn` ran. Use `.venv/bin/uvicorn` |
| "Question answering is not available right now" | The answer model is not running, or `MODEL_URL` is missing from `.env` |
| `Address already in use` | An old copy is still running on that port. Stop it first |
| A change to the code or `.env` does not show | Restart the portal |
| `guard model failed` in the portal's terminal | The safety model is not running; only the word checks apply |

To let others reach it: [from this Mac](docs/beta-on-the-mac.md), free while the Mac is on, or on a public server that stays up without it: [the deployment guide](deploy/README.md).

## First-time setup

Do steps 1 to 5 once, then [download the models](#8-the-models).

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

Then add where the models run, and switch on access without a key:

```sh
printf '\nMODEL_URL=http://127.0.0.1:8080\nGUARD_URL=http://127.0.0.1:8081\nGUEST_ACCESS=on\n' >> .env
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

## 7. Ask page and review portal

One web app. Guests and testers get the Ask page only. Named reviewers also get the destination, safety and role pages, and check records: verified, needing work or rejected.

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

Visa routes, their requirements and citizenship facts are entered in the portal ("Add a visa route" on the record list, "Add requirement" on a route). Each needs a web source, and starts unverified.

A session lasts 12 hours. A `tester` key (`--role tester`) signs in to the Ask page only; a `reviewer` key reaches every page. `ALLOWED_HOSTS` (comma separated) changes the accepted host names, which are `localhost` and `127.0.0.1`.

## 8. The models

Models run with llama.cpp and are kept outside the project. Download once, about 10 GB:

```sh
brew install llama.cpp
mkdir -p ~/models
curl -L --fail -o ~/models/granite-4.2-8b-Q4_K_M.gguf \
  https://huggingface.co/ibm-granite/granite-4.2-8b-GGUF/resolve/main/granite-4.2-8b-Q4_K_M.gguf
curl -L --fail -o ~/models/granite-guardian-4.1-8b-Q4_K_M.gguf \
  https://huggingface.co/ibm-granite/granite-guardian-4.1-8b-GGUF/resolve/main/granite-guardian-4.1-8b-Q4_K_M.gguf
```

| Model | Does | Licence |
| --- | --- | --- |
| Granite 4.2 8B | reads each question and words some answers; [why this one](docs/wp5-model-results.md) | Apache 2.0 |
| Granite Guardian 4.1 8B | checks each question for signs of distress and requests to forge papers | Apache 2.0 |

The safety model is optional: without it the word checks work alone. Without the answer model the pages load, but the Ask page cannot answer.

To check that the answer model replies:

```sh
MODEL_URL=http://127.0.0.1:8080 .venv/bin/python -m app.gateway "Say hello in one sentence."
```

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
| `app/core` | from a question to the facts and the answer |
| `app/api`, `app/web` | the pages: routes, then templates, pictures and queries |
| `app/gateway` | calls to the two models |
| `app/eval` | runs the test questions against a model |
| `deploy`, `scripts` | [the deployment guide](deploy/README.md) and server setup, and the public copy on the Mac |
| `app/monitor` | empty for now |
| `migrations` | schema changes |
| `data/baseline` | the starting data |
| `db/init` | role creation on first start |
| `docs` | designs and task notes |
| `tests` | tests |
