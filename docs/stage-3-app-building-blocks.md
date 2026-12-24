# Stage 3: app building blocks

Dec 24, 2026 · @Kartheek Darbha

These are the tools and layout the code will use. The guiding rule is one language and as few moving parts as possible. Frozen on 24 December 2026.

## Choices

| Block | Choice | Why | Cost |
| --- | --- | --- | --- |
| Language | Python | One language for server, data and checks | No licence fee |
| Server (how the screen talks to the app) | FastAPI, with Pydantic to check data shapes | Widely used, and it documents its own endpoints | Low |
| Database access | SQLAlchemy, with Alembic to apply schema changes | One data-access layer for PostgreSQL and SQLite | Both must be tested |
| Screen | Web pages built by the server (Jinja, HTMX), plus a little JavaScript | No second language or separate build. The browser keeps the last few turns | Less suited to a very interactive screen later |
| Model gateway | Our own small module calling the OpenAI-style API that both engines offer | Keeps engine differences in one place | A few engine settings to handle ourselves |
| Sign-in | A personal invite key for each tester and reviewer, stored scrambled (hashed) | No passwords, and the audit log can name who did what | You issue and revoke keys by hand |
| Reviewer tool | Commands typed in a terminal for the beta | Verification can start without building screens | A hired reviewer will need screens later |
| Change monitor | A separate scheduled job in the same code base | A failed source check does not stop the chat | One more thing to run |
| Tests | pytest, with a stand-in model for automated checks | Matches the frozen environment design | Low |

## Folder layout

| Folder | Holds |
| --- | --- |
| `app/api` | Endpoints and sign-in |
| `app/web` | Pages and the little JavaScript |
| `app/core` | Question types, filtering, sums and the number check |
| `app/data` | Tables and the data-access layer |
| `app/gateway` | Calls to the model engines |
| `app/monitor` | Source checks |
| `app/review` | Reviewer commands |
| `migrations`, `tests`, `docs` | Schema changes, tests, frozen designs |

## Left out for now

| Option | Verdict |
| --- | --- |
| React or another JavaScript framework | Premature until the screen outgrows server-built pages |
| An agent framework such as LangChain | Not needed: the steps for each question are fixed |
| Streamlit | Not needed: quick for demos, but gives less control over the installed app and sign-in |
| A desktop installer or window for the installed app | Premature: for now it runs on the laptop and opens in the browser |
| Liquibase or Flyway for schema changes | Not needed: Alembic works from the same Python models, so the schema is defined only once |
| Atlas for schema changes | Premature: reconsider if Alembic and the schema comparison test miss real differences |

## One thing this changes for the user

The answer cannot appear word by word, because code checks every number before showing it. To stay near the beta target of first words within 5 seconds, the screen shows the facts as a table first, then adds the model’s checked wording.

## To check in the first task

- Schema-limited replies (used to pick the question type) behave the same on llama.cpp and vLLM
- The exact Python and library versions, then pinned in the repo
