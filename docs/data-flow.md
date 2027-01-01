# Migrationopedia: how data and questions flow

As built on 31 December 2026.

## Data flow

How facts get in, who may change them, and how they reach a person.

```mermaid
flowchart LR
    pdf["Source PDF"] --> files["Baseline files<br/>data/baseline"]
    files --> loader["Loader"]
    loader --> db[("Database<br/>PostgreSQL or SQLite")]
    reviewer(["Reviewer"]) <--> portal["Review portal"]
    portal <-->|"approve, edit, reject<br/>every change logged"| db
    db --> facts["Visibility rules<br/>app/core/facts.py"]
    facts --> pages["Destination, safety<br/>and role pages"]
    facts --> context["Context layer<br/>app/core/context.py"]
    pages --> reviewer
    context <-->|"labels and wording only"| model["Granite on llama-server<br/>with a reply cache"]
    context --> ask["Ask page"]
    user(["Visitor, beta user<br/>or reviewer"]) -->|"question"| ask
    ask -->|"facts and answer"| user
```

- The model never reads the database. It gets the question and, for wording, the facts code chose.
- Questions are kept for 30 days to improve the beta, unless they show distress or personal details. Answers are not kept. The browser holds the last three questions.
- On the public server, Granite runs at OpenRouter, not on llama-server: the question and up to three earlier ones leave the server. Contact or ID details are not sent, there is no Guardian, and Granite also checks for forgery requests.
- Testers and visitors see only the Ask page, without sources or status.

## Sequence: one question

```mermaid
sequenceDiagram
    autonumber
    actor U as Person
    participant B as Browser
    participant W as Web app
    participant C as Context layer
    participant M as Model and cache
    participant D as Database

    U->>B: Types a question
    B->>W: POST /ask with the last three questions
    W->>W: Check sign-in or guest, form token, size
    alt Personal details in the question
        W-->>B: Refused, not sent to the model
    else Guest over the hourly limit
        W-->>B: Try again in an hour
    end
    W->>W: Wait for a turn, one question at a time
    W->>C: Question and earlier questions
    alt Attempt to change the rules
        C-->>W: Refused, model not called
    else
        C->>D: Destination names, known words, exchange rates
        C->>M: What is being asked
        M-->>C: Type, subject, level
        C->>C: Correct the label by rules, decide declines
        opt Not declined
            C->>D: Permitted facts only
            D-->>C: Facts
            C->>C: Convert currency, sort a top list
        end
        C-->>W: Packet of facts, or a reason
    end
    W-->>B: First part of the page, with the facts
    alt Money, visa, role, top list, long list or refusal
        W->>W: Code writes the answer
    else Short list of notes or IT domains
        W->>M: Rules, facts and the question
        M-->>W: Wording
        W->>W: Check numbers, places, currency, verdicts, links
        opt A check fails or no model
            W->>W: Drop the wording, keep the facts
        end
    end
    W-->>B: Rest of the page, with the answer
    B-->>U: Answer above the facts
```
