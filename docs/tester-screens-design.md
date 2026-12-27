# Tester screens: design

Dec 27, 2026 · @Kartheek Darbha

Invited testers can see nothing today: the only screens are the reviewers' portal. This work package adds read-only pages that show testers the stored facts, with no AI model. The frozen engine design already requires that facts work without one. Frozen on 27 December 2026.

## Scope

| Idea | Verdict | Reason |
| --- | --- | --- |
| Destination pages with stored facts | Needed | It is the smallest thing a tester can use |
| One place in code that decides what a tester may see | Needed, built first | Chat will later read through the same place |
| Show money in a chosen currency | Needed | Asked for: the figures are in rupees, the choice is the tester's |
| Asking questions in words | Later | Needs the model gateway; builds on these pages |
| Putting it on a server | Later, but testers cannot use it before then | Needs HTTPS and a hosting choice |
| Restating figures at new exchange rates | Later | No rate provider has been chosen, so only the 20 December 2026 rates exist |
| Comparing and filtering across destinations | Later, except sorting by safety score | Belongs with the questions |

## What a tester may see

Only current versions. Rejected records are never shown.

| Record | Unverified | Verified | Under review |
| --- | --- | --- | --- |
| Visa route, requirement, citizenship | Hidden | Shown | Shown with a warning, if it was verified before |
| Note that states a visa rule | Hidden | Shown | Shown with a warning, if it was verified before |
| Note not yet marked | Hidden | Hidden | Hidden |
| Money figure, IT domain, role track, other note | Shown, labelled | Shown | Shown with a warning, if it was verified before |

- Unverified label: "from PDF, not yet verified" when the source is the PDF, otherwise "not yet verified".
- Under-review warning: "being rechecked".
- A verified record past its review date says "may be out of date".
- The reviewer's comment is never shown to testers.

## Screens

| Screen | What it shows |
| --- | --- |
| Destinations | The 22 destinations, alphabetically, each with its coverage. India appears only as the baseline for comparison |
| Destination | Visa routes, money figures with who they assume, IT domains in the source's order, and notes by topic. Every item shows source, date and status |
| Safety scores | Destinations sorted by score, labelled "PDF's rating, method not stated" |
| Role tracks | The track names |

- Every page says the content is information, not legal, tax or medical advice.
- Ranges stay ranges. No ranking, no "best country", no eligibility verdict.
- Where nothing may be shown, the page says "not covered yet". It does not say that records are hidden.

## Money in another currency

- Rupees are the default. A tester may choose any currency that has a stored rate.
- Code converts the low and high values: rupees ÷ rupees per unit of that currency.
- The page shows the rate and its date beside the figures.
- Tax rates are percentages and are not converted.
- Converted values are rounded and marked "about".

## Sign-in

The same invite keys, with the `tester` role that already exists. A tester sees these pages only. A reviewer sees these pages and the portal. Nothing a tester types or chooses is stored.

## Build order

1. **Visibility rules** in `app/core`, with tests for every cell of the table above.
2. **Tester sign-in**, keeping the portal closed to testers.
3. **Destination list and page.**
4. **Currency choice, safety scores and role tracks.**

No database change is needed.

## Decisions at freeze

| Question | Decision |
| --- | --- |
| A record marked "needs work" before it was ever verified | Hidden. A reviewer has found a problem with it |
| What a page says where records are hidden | "Not covered yet" |
| Currency choice in this work package | Yes. This adds to the savings design, which shows rupees only; code converts, never a model |
| Notice on every page | "Information only, not legal, tax or medical advice. Check official sources before acting." |
