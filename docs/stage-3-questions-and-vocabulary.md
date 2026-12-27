# Stage 3: questions and vocabulary

Dec 24, 2026 · @Kartheek Darbha

Frozen on 24 December 2026; questions 40–42, on seniority, added on 28 December 2026. User questions define the vocabulary, and the vocabulary defines the data model.

## Test questions

Forty-two questions, from an India-origin IT professional with a family. “Record” means a stored fact, “Code” a calculation, “Text” a search of notes, and “Decline” that the product must say it can’t answer.

| No. | Question | Area | Answered by |
| --- | --- | --- | --- |
| 1 | What work visa routes does Germany offer me? | Visa | Record |
| 2 | How many years until I can settle permanently in the UK? | Visa | Record |
| 3 | Can I get a green card quickly in the US? | Visa | Record |
| 4 | Which destinations offer a direct route to permanent residence? | Visa | Record |
| 5 | What salary do I need for the Netherlands skilled migrant route? | Visa | Record |
| 6 | Can my spouse work on my visa in Ireland? | Visa | Record |
| 7 | Can I bring my parents to Canada? | Visa | Text |
| 8 | When could we apply for citizenship in Australia? | Visa | Record |
| 9 | Would I have to give up my Indian passport? | Visa | Record |
| 10 | What do we gain by becoming French citizens? | Visa | Record |
| 11 | Has anything changed in UK settlement rules recently? | Visa | Record |
| 12 | How sure are you about this figure? | All | Record |
| 13 | Will my visa be approved? | Visa | Decline |
| 14 | Which visa is easiest to get? | Visa | Decline |
| 15 | Which role tracks do you cover? | Roles | Record |
| 16 | I’m a forward deployed engineer. Which track is that? | Roles | Record |
| 17 | What will a solution architect earn in Japan? | Roles | Decline |
| 18 | What are the main IT domains in Switzerland? | Domains | Record |
| 19 | Which destinations list banking or FinTech? | Domains | Record |
| 20 | I work in semiconductors. Where is that listed? | Domains | Record |
| 21 | Where will I find a job fastest? | Domains | Decline |
| 22 | How much could we save each month in Singapore? | Savings | Record |
| 23 | How much cash do we need before moving to Dubai? | Savings | Record |
| 24 | Compare take-home pay in Germany and the Netherlands. | Savings | Code |
| 25 | Where does savings exceed ₹2 lakh a month? | Savings | Code |
| 26 | What are Norway’s savings at today’s exchange rate? | Savings | Code |
| 27 | What would a single person save in Poland? | Savings | Decline |
| 28 | How has the pound moved against the rupee over 5 years? | Savings | Code, or Decline if not enough history |
| 29 | What is the average salary trend in Canada? | Savings | Decline |
| 30 | How safe is Finland for children? | Safety | Text |
| 31 | Can we get Indian vegetarian food in hospital in Norway? | Health | Text |
| 32 | Do we need private health insurance in Switzerland? | Health | Text |
| 33 | Are international schools hard to get into in Hong Kong? | Family | Text |
| 34 | How long can I drive on my Indian licence in the UK? | Family | Text |
| 35 | Which country is best for my family? | All | Decline |
| 36 | What about Portugal? | All | Decline |
| 37 | Which destinations save over ₹2 lakh a month and offer permanent residence within 5 years? | All | Code |
| 38 | Would we save more there than by staying in India? | Savings | Code |
| 39 | Show me destinations in order of safety score. | Safety | Code |
| 40 | What does a junior engineer earn in Germany? | Savings | Decline |
| 41 | I have 4 years’ experience. What would I save in Singapore? | Savings | Decline |
| 42 | (After “I’m a junior developer. How much could we save in Singapore?”) And Ireland? | Savings | Decline |

Questions 30–34 are covered by the [safety, health and family module](https://claude.ai/artifact/PbSQ7uDzNynHBNdAY7rwvy), also frozen.

## Vocabulary

**Categories**

| Category | Values |
| --- | --- |
| Route type | Work, job-seeker, investor or talent, family |
| Residence stage | Temporary permission, permanent residence, citizenship |
| Role track | Solution/BI Architect, Data Analyst, Sr. Solution Engineer, AI/FDE |
| Money measure | Gross pay, tax rate, take-home, savings, upfront cash, total cash |
| Trust status | Unverified, verified, under review |
| Coverage | Verified, unverified, not covered |
| Note topic | Safety, healthcare, schools, spouse work, housing, driving, tax compliance, parents, documents, weather and diet |

**Words people use for one concept**

The local names for permanent residence are confirmed on official pages: [UK](https://www.gov.uk/settle-in-the-uk), [US](https://www.dhs.gov/get-green-card), [Taiwan](https://www.immigration.gov.tw/media/83013/instructions-on-document-submission-by-foreigners-applying-for-permanent-residency111815.pdf) and [Switzerland](https://www.sem.admin.ch/en/c-eu-efta-permit-settled-foreign-nationals). The Swiss page is for EU/EFTA nationals; the permit is called C for others too.

| Concept | Also called |
| --- | --- |
| Permanent residence | PR, settlement, ILR (UK), Green Card (US), APRC (Taiwan), C Permit (Switzerland) |
| Dependant | Spouse, partner, child, family member; parents are treated separately |
| Upfront cash | Relocation cost, initial funds |
| Total cash | Survival buffer, upfront plus 6 months |
| Take-home | Net pay, in-hand salary |
| AI/FDE | Forward Deployed Engineer |

Local work routes, such as Skilled Worker (UK), EU Blue Card, Kennismigrant (Netherlands) and Express Entry (Canada), are each a named route of the Work type, not synonyms.

## Relationships

Each row becomes a link between tables in PostgreSQL and SQLite. No graph database is needed.

| Concept | Relates to | How | Questions |
| --- | --- | --- | --- |
| Destination | Route | offers | 1, 4 |
| Route | Origin country | applies to | 1–9 |
| Route | Residence stage | leads to, after some years | 2, 3, 8 |
| Route | Requirement | requires, such as a salary threshold | 5 |
| Route | Dependant | allows, with rights | 6, 7 |
| Citizenship | Benefit and dual-citizenship rule | carries | 9, 10 |
| Destination | IT domain | lists | 18–20 |
| Destination and household profile | Money measure | has | 22–27 |
| Destination | Note | has, by topic | 30–34 |
| Currency and date | Exchange rate | has | 26, 28 |
| Every fact | Source and date | comes from | 11, 12 |
| Source | Change and review item | can raise | 11 |

A role track can link to a destination’s IT domain. The PDF gives no such pairing, so there are no links until a named source provides them.

## Open items before freeze

- [x] Add, change or remove test questions in your own words
- [x] Decide whether safety, health and family notes are in v1; they have no module design
- [x] Verify the local names for permanent residence
- [ ] Write the expected answer for each question, once records are loaded
