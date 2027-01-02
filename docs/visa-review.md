# AI check of visa records

2 January 2027. Each record added on 1 and 2 January was compared with its official page by a second, separate AI reading. This is not a check by a person or a lawyer. `python -m app.data.ai_review` applies the result: approved records carry the name "Claude (AI check)".

## Approved after correction

| Destination | Record | What was corrected |
| --- | --- | --- |
| United States | L-1 intracompany transfer | Added the first-stay limit; children must be unmarried |
| Ireland | Critical Skills Employment Permit | Higher salary tier excludes ineligible occupations; added conditions |
| Ireland | General Employment Permit | Salary is a general rate, with lower ones for some roles |
| New Zealand | Accredited Employer Work Visa | 3-year limit for some skill levels; family wording |
| New Zealand | Straight to Residence (Green List Tier 1) | Added the job length and partner conditions |
| France | Talent card: EU Blue Card | Duration follows the contract; removed a 120-day figure not on the page |
| France | Talent card: qualified employee | Duration follows the contract; civic exam |
| Switzerland | Work permit L or B (non-EU nationals) | A job offer is not enough; added the other source pages |
| Luxembourg | EU Blue Card (highly qualified worker) | Visa must be applied for before entry |
| Luxembourg | Salaried worker | Monthly minimum wage; 6-month employer limit |
| Poland | EU Blue Card | The rule for counting time in other EU states |
| Poland | Temporary residence and work permit | "No degree required" reworded; comparable pay |
| Dubai | UAE work residence visa | Renewal terms; skilled workers are directed to the Green visa |

## Held back, hidden from users

| Destination | Record | Review comment |
| --- | --- | --- |
| Dubai | UAE Green visa | the salary and qualification conditions for skilled workers are not on the page. Read https://icp.gov.ae/green-residency/ and add them. |
| Denmark | Positive List (higher education) | the duration and family rules were read only from a summary, and the list may predate the 1 January 2027 update. Check the live page. |
| Japan | Highly Skilled Professional (points) | the source is JETRO's summary, which does not state 70 points as the qualifying mark. Check the immigration agency's own page. |
| Belgium | Single permit and EU Blue Card (Brussels) | the 2027 pay figures await government approval, the permit wording is from https://economy-employment.brussels/authorisation-work and only Brussels was read. |

Japan's record was later rewritten from JETRO's English pages, with an engineer work route added, and approved by the operator in the server's portal.

## Not covered by this check

Records a person had already approved, and their requirement records, were left as they were.
