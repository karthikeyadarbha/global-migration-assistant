# Visa module: Stage 1 design

Dec 23, 2026 · @Kartheek Darbha

The visa module stores official route facts with checked-on dates, refreshes them round the clock through tiered review, and gives no eligibility verdicts.

## Freeze record

Ten decisions are frozen as of 23 December 2026. Two parts stay open after the freeze: the hourly page list and the round-the-clock rota.

| Item | Frozen decision |
| --- | --- |
| Scope | Routes to permanent residence and citizenship, plus what citizenship gives |
| Citizenship in v1 | Dual-citizenship rule and dependants’ path included |
| Difficulty labels | Withheld until a documented method exists |
| Coverage | The PDF’s 22 destinations first (its 23 hubs include India, the origin), each verified before launch; then the wider set |
| Origin | India only in v1; origin is a key on every route |
| Review turnaround | Round the clock; target 4 hours, hard limit 8 hours |
| Refresh | Changes detected daily; listed high-change pages checked hourly |
| Monthly re-check | Every record fully re-checked each month, as a backstop |
| Beta audience | Invited testers only until an adviser signs off |
| Reviewers | Pilot team now; a hired legal advisor or immigration consultant later |

## Product rules

The product shows only verified facts, with dates, and never judges a person’s chances.

- Every answer shows the record’s status and its checked-on date.
- A record under review shows a warning. It never presents the old figure as settled.
- Only verified records reach users. The PDF’s figures stay a team baseline until each one is verified.
- No eligibility verdicts, approval odds, or Low, Mod or High labels.
- The agent explains a stored record and links its official source. Asked “can I qualify?”, it shows the published criteria and says a qualified adviser should confirm.
- A record older than its monthly re-check shows a stale warning.
- The beta shows a visible notice: the content is information, not legal advice.

## Route and citizenship records

Each route gets one record per origin nationality, and each destination gets one citizenship record. Every figure carries its source and date.

**Route record**

| Field | What it holds |
| --- | --- |
| Destination | Country the route leads to |
| Origin | Nationality the route applies to; India in v1 |
| Route name | Name as the official source publishes it |
| Purpose | Work, permanent residence, citizenship, or dependant |
| Criteria | Published criteria, as a summary, with the official link |
| Dependants | Rules for spouse and children |
| Fees and processing | Official figures, each with its date |
| Years to residence or citizenship | Each figure, with the date it last changed |
| Official source | Link, and whether it is a government page |
| Status | Verified, under review, or superseded |
| Checked | Date checked, and by whom |
| Change tier | Tier of the latest change, from 1 to 3 |
| History | Every earlier version, kept |

**Citizenship record**

| Field | What it holds |
| --- | --- |
| Years to citizenship | By route, with source and date |
| Dual-citizenship rule | Whether the destination allows it, and whether the original citizenship must be given up |
| Dependants’ path | Whether and how a spouse or child can reach citizenship |

For Indian passport holders, the Indian side of the dual-citizenship question comes first. We verify it against official Indian sources before any dual-citizenship line is published.

## Source register and change detection

Each official page gets one register entry. A check compares only the section that holds criteria or figures, so banner, date and layout changes do not raise alerts.

| Field | What it holds |
| --- | --- |
| URL | The page or feed address |
| Owner | The government body that publishes it |
| Type | Government page, feed, API, or other |
| Check frequency | Hourly for listed high-change pages; daily for the rest |
| Terms of use | Date the terms were last reviewed |
| Last fetched | Time of the last check |
| Content fingerprint | A short code that changes when the relevant section changes |

Where a government offers a feed or API, we use it. The GOV.UK Content API, for example, covers www.gov.uk pages only, and it is still in beta.

## Review tiers and turnaround

Turnaround runs round the clock, and each change’s review target starts when it is detected.

| Tier | What changed | Review target |
| --- | --- | --- |
| 1 | Money, thresholds, deadlines, eligibility criteria, years to residence or citizenship | 4 hours, hard limit 8 |
| 2 | Fees, processing times, document lists | 8 hours |
| 3 | Wording, layout, contact details | Next working day, batched |

*Diagram: No change reaches users until a reviewer has matched it to the source (review flow · 2 decisions, 1 adviser step, 1 escalation)*

While a change is open, its record says it is under review.\
Change detected · Check finds change\
Tier assigned · Tier 1, 2 or 3\
Source match · Record vs source\
Matches?\
Fix the record · Edit, re-check\
no\
re-check\
yes\
Meaning?\
no\
yes\
Publish · Dated, sourced\
Adviser decides · Meaning checked\
signed off\
No decision in time · Backup alerted at 4 hours · Lead alerted at 8 hours

A reviewer checks each record against its official page. Anything that changes meaning goes to the adviser, and the product shows the official text until the adviser signs off. If no decision comes in 4 hours, the backup is alerted; at 8 hours, the lead is.

## Review roles

Two kinds of review happen, and the pilot team can do only one of them. Source match asks whether our record says what the official page says. Meaning asks what a change means for a person’s route, timeline or eligibility.

| Task | Pilot, now | Later, with a hired adviser |
| --- | --- | --- |
| Source match | Team, using a written checklist | Team, using the same checklist |
| Meaning | Marked “adviser needed”; product shows official text only | Adviser reviews and signs off |
| Publishing | Team, after source match, and only when no meaning question is open | Team after source match; adviser sign-off where a meaning question is open |
| Adviser role | Not yet hired | Legal advisor or immigration consultant, chosen by what each country licenses |

## Open items before Stage 2

Items 1 to 3 shape the architecture, so they should be assigned before Stage 2 starts. Items 4 to 6 are content checks and can run in parallel.

- [ ] Name the primary and backup reviewers for round-the-clock cover
- [ ] Set the escalation contacts for the 4-hour and 8-hour alerts
- [ ] Propose the list of sources that get hourly checks
- [ ] Verify the UK settlement change against the official government text
- [ ] Check the Indian rules on dual citizenship against official sources
- [ ] Agree the beta notice wording before any tester sees the product
