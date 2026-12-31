# Stage 3: data model

Dec 24, 2026 · @Kartheek Darbha

One set of tables serves both PostgreSQL and SQLite, and every fact keeps its source, date and history. Frozen on 24 December 2026, with audit fields added the same day.

## Tables

Every key column carries its table’s name, such as `destination_id`, so it reads the same wherever it appears. That column is the table’s primary key; `country` uses `country_code`, and `note_destination` uses `note_id` with `destination_id`. In fact tables each version is its own row with its own key, and `record_key` with `version` is unique. A new route or note version gets its own copy of the linked requirement or destination rows.

| Table | One row holds | Key fields |
| --- | --- | --- |
| `country` | A country | `country_code`, name |
| `destination` | A place a person can move to, or the India baseline | `destination_id`, `country_code`, name, country or city, baseline flag, coverage status, local currency |
| `source` | A document or web page | `source_id`, type, link, owner, terms reviewed, check frequency, content fingerprint, last fetched |
| `visa_route` | A route for one destination and origin | `visa_route_id`, `destination_id`, route type, name, purpose, criteria, dependant rules, fees, processing time, years to permanent residence, years to citizenship |
| `route_requirement` | One condition of a route | `route_requirement_id`, `visa_route_id`, kind (such as salary threshold), value, currency, period |
| `citizenship` | Citizenship facts for a destination and origin | `citizenship_id`, `destination_id`, years by route, dual-citizenship rule, dependants’ path, benefits |
| `role_track` | One of the role tracks | `role_track_id`, name, group, description (empty in v1) |
| `role_track_it_domain` | A sourced link between a role track and one destination’s IT domain (empty for now) | role\_track\_id with it\_domain\_id (together the primary key), source\_id, status |
| `it_domain` | One domain for a destination | `it_domain_id`, `destination_id`, name as printed, list order |
| `household_profile` | Who the money figures assume | `household_profile_id`, earners, adults, children, housing, schooling |
| `money_figure` | One measure for a destination and profile | `money_figure_id`, `destination_id`, `household_profile_id`, measure, low, high, unit, currency, exchange-rate date |
| `exchange_rate` | One currency on one date | `exchange_rate_id`, currency, date, rupees per unit, provider |
| `note` | A safety, health or family note | `note_id`, `destination_id` (optional), topic, text, safety score, states\_visa\_rule |
| `note_destination` | A country a general note names | `note_id`, `destination_id` |
| `term` | A word or synonym from the vocabulary | `term_id`, `destination_id` (if local), concept, word |
| `access_key` | A personal invite key for a reviewer or tester | `access_key_id`, name, role, key hash, expiry, revoked date |
| `change_item` | A detected source change | `change_item_id`, `source_id`, tier, detected, due, state, reviewer, decision |

`states_visa_rule` on a note is yes, no or empty, and a reviewer sets it. A yes note follows the visa rule: nothing unverified reaches testers or the public. An empty note, not yet classified, stays hidden.

The vocabulary stays as files in git and is loaded into `term` for keyword search.

No source yet pairs roles with domains, so `role_track_it_domain` starts empty and a question such as “Where are Data Analysts wanted?” is answered “we don’t know yet”. A new domain version gets its own copy of these links.

**Fields on every fact**

| Field | Purpose |
| --- | --- |
| `record_key` and `version` | Identifies the fact across its history |
| `origin_country_code` | Who it applies to; India in v1 |
| `source_id` and `source_locator` | Where it came from, with page or section |
| `as_of` | When the source stated it |
| `checked_on`, `checked_by`, `review_due` | Review trail |
| `status` | Unverified, verified, under review or rejected. A rejected record is hidden from testers and users |
| `review_comment` | Why the record needs work or was rejected |
| `superseded_at` | Empty for the current version |

An update adds a new version and marks the old one superseded, so nothing is overwritten. Public users see verified facts only; invited testers also see unverified money, domain, role and note facts, labelled. Unverified visa facts stay with the team, as the visa module requires.

**Audit trail**

Every table except `audit_log` carries `created_at`, `created_by`, `updated_at` and `updated_by`, filled in by the software. On the hosted service, `audit_log` also records each change and is only ever added to, never edited. It does not log what users view. From 31 December 2026, for the beta, questions are kept for 30 days in `question_log`, without messages that hold personal details or signs of distress; this table is outside `audit_log` so that entries can be removed. The installed app only reads facts, so it keeps no log.

| Table | One row holds | Key fields |
| --- | --- | --- |
| `audit_log` | One change to one record (hosted service only) | `audit_log_id`, table\_name, record\_id, action, old\_value, new\_value, changed\_by, changed\_at |

## Coverage of the test questions

| Questions | Tables used |
| --- | --- |
| 1–8 | `visa_route`, `route_requirement` |
| 9–10 | `citizenship` |
| 11 | `change_item`, `source` |
| 12 | Fields on every fact |
| 15–16 | `role_track`, `term` |
| 18–20 | `it_domain` |
| 22–27, 38 | `money_figure`, `household_profile`, `exchange_rate` |
| 28 | `exchange_rate` |
| 30–34, 39 | `note`, `note_destination` |
| 37 | `money_figure` with `visa_route` |

The other questions are ones the product declines.

Questions 1–11, and the residence half of 37, answer “not covered” until visa records are verified.

## Decisions taken at freeze

- Range filters: for “saves over ₹2 lakh”, answer *yes* when the low figure passes, *possibly* when only the high figure does, and *no* otherwise
- Citizenship benefits: a `benefits` field is added, as the frozen visa module promises them
- Saved inputs: the hosted service stores no user inputs during the beta
