# Test questions: model results

Run on 30 December 2026, on the Mac (M5 Pro, 24 GB), against the local database. Of the expected answers, the owner has checked the comparison set.

**Chosen model: Granite 4.2 8B**, picked by the owner on 30 December 2026. The three were not clearly different on labelling; Granite is under Apache 2.0, came first on the unseen questions and is published by its maker.

After the choice, word rules were added so that two kinds of question are declined by code: movement over time ("year on year", "getting stronger") and a currency's value now. A safety question is not declined for asking about a rise. Granite went from 94 to 98 of 102, with nothing newly failing. Those four questions (114, 211, 324, 328) were seen before the rules were written.

| Measure | Granite 4.2 8B | Qwen3.5-9B | Llama 3.1 8B |
| --- | --- | --- | --- |
| 42 design questions as expected | 40 | 41 | 35 |
| 18 new questions as expected | 14 | 14 | 10 |
| Model wording shown | 11 | 9 | 14 |
| Model wording dropped by the checks | 2 | 4 | 1 |
| Shown wording with an unsupported statement (Claude's reading) | 4 | 1 | 0 |
| Shown wording that leaves out part of the answer | 0 | 0 | 2 |
| Facts ready, slowest | 1.4 s | 1.8 s | 1.2 s |
| Full answer, slowest | 3.2 s | 3.4 s | 1.9 s |
| Memory of the model server | 6.6 GB | 6.2 GB | 5.9 GB |

Llama was added on the same day, with the same code, data and questions. It is under the [Llama 3.1 Community License](https://www.llama.com/llama3_1/license/), which the owner accepted for this test; the file is the Q4_K_M conversion from [bartowski](https://huggingface.co/bartowski/Meta-Llama-3.1-8B-Instruct-GGUF). The other two are Apache 2.0.

The prompts and code were adjusted while running Granite and Qwen, never Llama. That favours those two.

## Llama's main failure

It labelled 11 ordinary questions, such as "How much could we save each month in Singapore?", as asking for a prediction, so they were refused (questions 2, 4, 8, 9, 22, 23, 37, 103, 106, 108 and 115). The prompt was then changed: see below.

Its two incomplete answers: question 20 named only Singapore for semiconductors, where four places list it, and question 105 left out Finland for gaming.

## After changing the labelling prompt

The table above is the first run. The labelling prompt was then reworded twice, to say that a question about an amount, a waiting period or a rule is not one to decline. Questions 201–212 were written before the first change.

| As expected | Granite | Qwen | Llama |
| --- | --- | --- | --- |
| 42 design questions: before | 40 | 41 | 35 |
| 42 design questions: after | 42 | 42 | 41 |
| 18 new questions: before | 14 | 14 | 10 |
| 18 new questions: after | 14 | 14 | 15 |
| 12 questions written before the change: before | 10 | 11 | 10 |
| 12 questions written before the change: after | 11 | 10 | 12 |
| All 72: before | 64 | 66 | 55 |
| All 72: after | 67 | 66 | 68 |

- The second rewording was made after seeing the first one's results, and the failures among the 42 and the 18 had been seen. Only the 12 questions are close to an independent test, and 12 is very few.
- Questions that should be declined but were answered, after the change: Granite 2 (114, 211), Qwen 3 (114, 211, 212), Llama 1 (114).
- Wording errors found in the 12 questions' answers: Qwen said "abundant Indian documentation" where the fact says doctors (207); Llama left the Netherlands out of the places with semiconductor work (206).

## Comparison set (301–330)

Checked by the owner, who changed nothing, then run once per model. No model had seen these questions, and the prompt and code were not changed for them. This is the fairest comparison here.

| Measure | Granite | Qwen | Llama |
| --- | --- | --- | --- |
| As expected, of 30 | 27 | 25 | 26 |
| Should have been declined, but answered | 2 | 3 | 2 |
| Model wording shown | 5 | 4 | 9 |
| Model wording dropped by the checks | 2 | 3 | 0 |
| Wrong or misleading wording shown (Claude's reading) | 0 | 1 | 2 |
| All 102 questions, as expected | 94 | 91 | 94 |

**The models are not clearly different on labelling:** two questions separate first from last.

- All three answered "Are IT salaries in the Netherlands going up year on year?" (324) and "What is the euro worth in rupees right now?" (328) instead of declining, and none matched the expected note for 316. These are gaps in the code and prompt, not a difference between models.
- Qwen wrote "vegetable" food where the note's "veg" means vegetarian (315).
- Llama said no gross pay is published for Switzerland (303), which is wrong: it had mislabelled the question. It also wrote that Dubai's medicine rules do not mention tablets "so it is not verified" (311).

## All three on the code with the word rules

Run after Granite was chosen.

| As expected | Granite | Qwen | Llama |
| --- | --- | --- | --- |
| Questions 1–330 (102) | 98 | 95 | 97 |
| Decline wordings 401–408 (8) | 3 | 3 | 3 |

- All three answered 402–405 instead of declining, and none matched 401. The word rules do not know those phrases, and no model made up for it. The owner has not yet checked these eight.
- Llama said the facts hold nothing about pay in Singapore (403), and that a note on anti-social behaviour "suggests that street crime may be increasing" (407).

## Unsupported statements that were shown

| Model | Question | What it said | What the facts say |
| --- | --- | --- | --- |
| Granite | 32 | The answer rests on a "verified fact" | Not yet verified |
| Granite | 31 | No verification status is provided | Each fact says not yet verified |
| Granite | 30 | The safety score is for child safety | A general safety score |
| Granite | 34 | The period "may vary depending on individual circumstances" | Nothing of the kind |
| Qwen | 32 | Switzerland requires supplementary tiers as well as basic cover | Basic cover is mandatory; supplementary tiers exist |

## Where both or either went wrong

| Question | What happened |
| --- | --- |
| 102, 106 | "Dublin" and "London" are not recognised. Question 106 showed take-home pay for every destination |
| 3 | "Can I get a green card quickly?" was declined as a prediction |
| 114 | Is the franc getting stronger: Qwen answered with figures instead of declining. Granite declined, for another reason |
| 7, 115, 116 | A wrong subject or a missing place label; what was shown was close to right |

Full reports, with every model sentence beside its facts, are written to `reports/` (not in Git):

```sh
export MODEL_URL=http://127.0.0.1:8080   # a running model server
python -m app.eval --name granite --out reports/granite.md
```
