# Top IT domains module: Stage 1 design

Dec 24, 2026 · @Kartheek Darbha

Version 1 shows each destination’s IT domains as a dated table, with no ranking.

## Verdict and scope

Needed but thin: it helps a person see where their background fits, but the PDF gives names only and no evidence behind them.

- **In v1:** five domains per destination, as printed, with page reference and as-of date
- **In v1:** India shown as a baseline for comparison, not as a destination
- **Not in v1:** rankings, scores or “best country for your domain”
- **Not in v1:** the PDF’s competition labels, pay and demand
- **Not in v1:** commute, visa and residence columns; visa facts come only from the visa module

Cost: one dated table to load and label. Keeping it current waits for a named source.

## Domains by destination

The PDF, dated 20 December 2026, covers 22 destinations plus India as the baseline. Domains keep the PDF’s order, which it does not explain and which the product does not treat as a ranking. None of this is verified yet.

| Destination | Domains as printed in the PDF | Page |
| --- | --- | --- |
| Australia | Big 4 Banking/Super; Mining/Energy Tech; Cloud/SaaS (Atlassian); HealthTech/EdTech; Retail/Telco | 12 |
| Barcelona (Spain) | B2B SaaS (22@); Gaming/Media; TravelTech/E-Com; BioTech/HealthTech; Smart City/Bank Hubs | 13 |
| Belgium | EU Institutions/GovTech; Pharma (UCB/Janssen); Payments (SWIFT); Ports (Antwerp); Telco/Cyber | 13 |
| Canada | Big 5 Banking; AI Research & SaaS; Resources/Energy; HealthTech/GovTech; Insurance/Telco | 12 |
| Denmark | Pharma (Novo Nordisk); WindTech (Vestas/Ørsted); Shipping (Maersk); Nordic FinTech; Robotics/CleanTech | 12 |
| Dubai (UAE) | Digital Banking/DIFC; Sovereign AI/GovTech; PropTech/Tourism; Aviation/Logistics; Oil & Gas Digital | 12 |
| Finland | Mobile Gaming (Supercell); 5G/6G (Nokia); CleanTech/Grid; Ind. IoT/Maritime; HealthTech/Cyber | 13 |
| France | Aerospace (Airbus); Luxury Tech (LVMH); Energy/Telco; Banking/Ins.; AI Labs & Mobility | 13 |
| Germany | Auto, EV & IoT; Enterprise ERP (SAP); Banking/InsurTech; MedTech/Pharma; Energy Transition | 13 |
| Hong Kong | Wealth & Inv. Banking; Insurance/InsurTech; Logistics/Maritime; FinTech/Digital Assets; Retail/Telco HQs | 12 |
| Ireland | Big Tech EU HQs; Pharma/MedTech Data; Fund Admin/FinTech; Aircraft Leasing; Cyber & SaaS | 12 |
| Japan | Robotics & AutoTech; Gaming/Media; E-Com (Rakuten); Global Inv. Banking; Semis & Telco | 13 |
| Luxembourg | Private Banking/Funds; RegTech/Risk; SpaceTech/Satellites; EU Institutions/Cyber; Cloud/E-Com (Amazon) | 12 |
| Netherlands | FinTech (Adyen/ING); Semis (ASML); E-Com & Ports; AgriTech; Enterprise Cloud & Telco | 12 |
| New Zealand | AgriTech/Dairy; Cloud SaaS (Xero); Retail Banking/Ins.; GovTech/HealthTech; Renewables/VFX | 13 |
| Norway | Energy & Renewables; Maritime/Offshore; Nordic FinTech/Ins.; Telco/GovTech; Aquaculture AI | 12 |
| Poland | Banking GCCs; Nearshore Cloud/IT; E-Com Platforms; Gaming/Media; Auto, Telco & Cyber | 13 |
| Singapore | Regional Banking & Wealth; FinTech/Payments; Cloud & AI HQs; Maritime/Ports; Semis & Cyber | 12 |
| Switzerland | Private Banking/Wealth; Pharma (Roche/Novartis); Reinsurance/RiskTech; AI/Robotics (ETH); Trading/WatchTech | 12 |
| Taiwan | Semis (TSMC); AI Servers & R\&D; Cloud & IoT; Cyber & Telco; FinTech/Smart Mfg | 13 |
| United Kingdom | Inv. Banking/FinTech; Insurance (Lloyd’s); AI, SaaS & Consulting; Pharma/HealthTech; Energy/Retail | 13 |
| United States | AI, Cloud & Hyperscalers; FinTech/Cap. Mkts; Healthcare/BioTech; SaaS & Cyber; Defense/Retail | 13 |
| India (baseline) | Global Cap. Centers (GCCs); Digital Banking/UPI; Cloud, AI & SaaS; IT Services; E-Com/Q-Com | 13 |

## Record fields and product rules

One record holds one domain for one destination.

| Field | What it holds |
| --- | --- |
| Destination | Country or city, as the source names it |
| Country code | The country, so city rows such as Dubai link to visa records |
| Domain name | As printed by the source |
| Source and page | For v1, the PDF and its page |
| As-of date | The source’s date |
| Status | Unverified or verified |

- Every table shows “from PDF, not yet verified” until a named source confirms it
- Domains are listed, never ranked or scored
- The agent may find destinations that list a domain, and returns them alphabetically
- The agent never says where a person has the best chance of a job
- A missing domain means the source didn’t list it, not that there are no jobs

## Freeze record

Frozen on 24 December 2026. Nothing blocks the v1 design.

- **Names:** shown as printed, including company names such as TSMC and Nokia
- **City rows:** Barcelona and Dubai stay as cities, each linked to its country code
- **Coverage count:** 22 destinations plus India as the baseline
- **After v1:** name a source to verify domains; until then the table stays marked unverified
