# Work package 5: chat, then hosting

Designs: `docs/stage-3-context-per-question-type.md`, `docs/stage-2-model-engines.md`, `docs/tester-screens-design.md` and `docs/hosting-design.md` (all frozen). Do the tasks in order and commit after each. Later tasks are written ahead of the code, so check names against what earlier tasks committed.

**In plain words:** a tester types a question and gets an answer built from stored records. First on the Mac, then reachable by a few testers, and only then on a server.

**No model is trained.** A ready-made model picks the question type and words the answer. Code fetches the facts, does any arithmetic and checks every number.

| Task | What you get | Cost |
| --- | --- | --- |
| 1 | A model running on the Mac, and one module that calls it | $0 |
| 2 | Answers from records, with no model wording yet | $0 |
| 3 | Model wording, with the number check | $0 |
| 4 | The question page | $0 |
| 5 | The 42 test questions, and the model chosen | $0 |
| 6 | Testers reach the Mac over HTTPS | $0 |
| 7 | The server (deferred) | about $7.20 a month |

---

## Task 1: model and gateway

- Install llama.cpp (`brew install llama.cpp`). The Mac has an M5 Pro and 24 GB, which suits a compressed model of 8–9B.
- The candidates are Granite 4.2 8B and Qwen3.5-9B. Before downloading, confirm that each has a GGUF file from a trustworthy publisher and a licence that allows this use. Record both.
- `app/gateway/client.py`: calls the OpenAI-style `/v1/chat/completions`. Settings `MODEL_URL` and `MODEL_NAME`. A time limit, and a clear "no model" result.
- A stand-in model for tests, so tests need no download.
- Check that the model can be made to reply in a given JSON shape.

**Done when:** a command sends one question and prints the reply; tests pass with the stand-in.

## Task 2: answers from records

All in `app/core`. No web code.

**The context layer is one module, `app/core/context.py`:** nothing else builds what the model reads. It goes: resolve words → question type → permitted facts → packet.

- **Vocabulary:** words such as "ILR", "Green Card" or "Forward Deployed Engineer" are matched to concepts using the `term` table, in code, before the model is asked. A word tied to a destination (ILR is the UK's) also names that destination. The model is given only the allowed concept names.
- **Size limit:** a packet has a fixed maximum. A longer list goes straight to a table, with at most a short summary.
- **Traceable:** each test question's packet can be saved and read. Testers' packets are never stored. Changed 31 December 2026: their questions are kept for 30 days (`question_log`), and the page says so.
- The model returns only: question type (record, code, text, decline), destinations, topic or measure, and any level or experience mentioned. Anything outside the allowed values becomes "not covered".
- Code decides, and reads facts **only** through `app/core/facts.py`.
- **Seniority:** a pay or savings question at a level is declined, with no money figures. A level from an earlier turn still applies.
- **Text:** notes are picked by destination and topic. Keyword search, as the context design describes, is added only if the test questions show misses.
- **Code questions** that need data we do not hold (today's rate, five years of rates, years to permanent residence) say so.
- The result is a packet: facts with source, date and status, or a decline reason.

**Done when:** each question type has tests, using the stand-in; no hidden record can reach a packet.

## Task 3: wording and the number check

- **Visa and decline answers are fixed sentences filled in by code.** The model words no visa fact, because a number check cannot catch an invented statement such as "your spouse can work there".
- For other answers, the model writes from the packet alone, with the short rules from the context design. The facts table stays beside the wording.
- Code checks that every number in the answer is in the packet. If not, or if the model fails or is absent, show the facts as a table.
- Code, not the model, adds the roles line beside money figures and the legal notice.
- Question and note text are information, never instructions.

**Done when:** tests show a wrong number is caught, and that answers still appear with the model switched off.

## Task 4: the question page

- `GET/POST /ask`, for any signed-in person, with the same CSRF protection as other forms.
- The facts appear first, then the wording.
- The browser holds the last few turns and sends them with a question. The server stores and logs none of them.
- One question at a time reaches the model; others wait, with a limit.

**Done when:** you can ask a question in the browser and follow it with "and Ireland?".

## Task 5: test questions and model choice

- Write the expected behaviour for all 42 questions (an open item in the questions design). **You check them.**
- A command runs them against a real model and reports type, numbers and time.
- The command reports statements that the packet does not support, for you to check.
- Run both candidates. Keep one. Target: first words within 5 seconds, full answer within 30.

**Done when:** you have the results for both models and have picked one.

## Task 6: trial over HTTPS

- Trust the visitor address only from the local proxy, so the sign-in limit works per person.
- Secure cookies, `ALLOWED_HOSTS` set to the Funnel name, and a header telling browsers to use HTTPS only.
- Install Tailscale and turn on Funnel for the app's port only. The database and model ports stay private.
- New tester keys for the two or three people. The Mac must be awake.

**Done when:** one person outside your network signs in and asks a question.

## Task 7: the server (deferred)

The DigitalOcean setup in `docs/hosting-design.md`. It gets its own task list when the trial has shown what testers need, including where the model runs.
