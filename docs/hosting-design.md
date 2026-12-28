# Hosting the beta: design

Dec 28, 2026 · @Kartheek Darbha

Testers cannot use anything while the app runs only on the Mac. This work package puts it on the internet, with HTTPS, for 10–20 invited testers, at the lowest sensible cost. The budget rule is nothing until testers are ready, then at most US$25 a month. Frozen on 28 December 2026. Server work comes after chat.

## Recommendation

1. **Trial week, US$0:** keep the app on the Mac and publish it with Tailscale Funnel to two or three people.
2. **Beta, about US$7.20 a month:** one DigitalOcean server in Bangalore (US$6, 1 GB) with weekly backups (20%, US$1.20), running the app and PostgreSQL together.

Prices exclude tax and card exchange fees, and a domain name if one is bought (price not checked).

## Options compared

Checked on 28 December 2026. "Official" means read on the provider's own page; "secondhand" means only third-party articles were found.

| Option | Per month | Checked | For | Against |
| --- | --- | --- | --- | --- |
| Mac with [Tailscale Funnel](https://tailscale.com/kb/1223/funnel) | $0 | Official | No server, HTTPS included | Mac must stay on; Funnel is in beta; the free plan is [for non-commercial use only](https://tailscale.com/pricing) |
| [Oracle Always Free](https://docs.oracle.com/en-us/iaas/Content/FreeTier/freetier_topic-Always_Free_Resources.htm) | $0 | Official | 2 OCPUs, 12 GB | An idle server may be reclaimed (CPU, network and memory all under 20% over 7 days), which a quiet beta would likely meet |
| [DigitalOcean](https://www.digitalocean.com/pricing/droplets) 1 GB | $6, or $7.20 with weekly backups | Official | Fixed monthly cap; Bangalore data centre | You look after the server. Confirm this size is offered in Bangalore |
| [AWS Lightsail](https://aws.amazon.com/lightsail/pricing/) 2 GB, Mumbai | $12 | Official | More memory; fixed price | Costs more; Mumbai includes half the usual data transfer (1.5 TB) |
| [Render](https://actualdatabase.com/render-free-vs-starter-pricing/) web and database | about $13 | Secondhand | Little server upkeep | Costs more. Its free database is deleted after 30 days |
| [Hetzner](https://northflank.com/blog/hetzner-cloud-server-price-increases) Singapore | not established | Secondhand | | Prices rose twice in 2026; no current figure for a small server |

Fly.io, Railway and hosted databases such as Neon were not compared closely.

## How the server is set up

| Part | Choice |
| --- | --- |
| Machine | One server, Docker Compose |
| HTTPS | Caddy, which gets and renews certificates itself |
| App | A new Dockerfile; the same code as on the Mac |
| Database | PostgreSQL in the same Compose file, not reachable from the internet |
| Firewall | The provider's firewall: ports 80 and 443, and SSH by key only |

## Changes the app needs

- Take the visitor's address from the proxy, trusting only the proxy. Without this, five wrong keys from anyone would lock out everyone.
- Secure cookies (`COOKIE_SECURE` left unset) and `ALLOWED_HOSTS` set to the real name.
- Tell browsers to use HTTPS only.

## Data, keys and backups

- Copy the Mac database to the server once, without the access keys. **After that the server is the master**: review and load only there.
- New passwords, session secret and access keys on the server. Nothing from the Mac's `.env` is reused.
- A nightly database dump, kept 14 days, with a copy pulled to the Mac. Restore one before the first tester is invited.
- Back up before every update.
- Keep web logs for 7 days: they hold visitors' addresses and the currency chosen.

## Keeping money from leaking

- One server with a fixed monthly price. No managed database, load balancer or other add-ons.
- Set a billing alert at US$10.
- A switched-off server is still billed: delete it to stop paying.
- Look at the bill monthly for stray snapshots, volumes or addresses.

## Leaves room for chat?

Not fully. The engine design assumes a GPU for one hour a day at about US$21. With US$7.20 for this server, that is US$28.20, over the US$25 ceiling. Running chat on weekdays only is about US$15, for US$22.40 in total. Decide this in the chat work package.

## Where the model runs

The 1 GB server cannot run the model. During the trial the model runs on the Mac, next to the app, at no cost. Where it runs once the server exists is decided in the chat work package's follow-up: either a GPU by the hour, or the server calling the Mac over a private network during the chat hour.

## Build order

1. Chat with a local model, on the Mac.
2. Trial: publish the Mac app with Tailscale Funnel, with the proxy handling and HTTPS settings above.
3. Later: the Dockerfile, server Compose file, Caddy, backups and the move to DigitalOcean.

## Decisions at freeze

| Question | Decision |
| --- | --- |
| Free trial week first? | Yes, taking the use to be non-commercial, as the Tailscale free plan requires |
| Server | DigitalOcean 1 GB, Bangalore, created later |
| A domain of your own? | Yes, when the server is created |
| Weekly provider backups as well as dumps? | Yes, US$1.20 |
| Order of work | Chat first, then the trial, then the server |
