# Running the beta from the Mac, at no cost

31 December 2026. Tailscale Funnel gives the app an `https` address without a server or a domain. Its free Personal plan is for [non-commercial use only](https://tailscale.com/pricing), and Funnel was marked beta in [its documentation](https://tailscale.com/kb/1223/funnel) when last checked.

## Once

1. Install Tailscale on the Mac from [tailscale.com/download](https://tailscale.com/download) and sign in with a personal account. Funnel needs particular macOS builds; if the command below is refused, see the documentation above.
2. Find the Mac's full name, ending `.ts.net`: `tailscale status --json | grep DNSName`, first line.

## Each time

Start the database, then the two models, each in its own terminal (see the README). Then:

```sh
sh scripts/beta-public.sh <your-mac>.<your-tailnet>.ts.net
```

In one more terminal:

```sh
tailscale funnel --bg 8001
```

The first run opens a page asking you to allow Funnel and HTTPS certificates. The address can take 10 minutes to start working.

To review records meanwhile, run a second copy that only this Mac can reach, and open http://127.0.0.1:8002:

```sh
set -a; source .env; set +a; .venv/bin/uvicorn app.api.main:create_app --factory --port 8002
```

## Check before sharing the link

- From a phone on mobile data: the page opens with `https`, "Try the beta" works, and a question is answered.
- A reviewer key is refused on the public address.
- Ask from two networks and compare: each should have its own question limit. Tailscale's documentation does not say whether it passes on the visitor's address. If it does not, all visitors share one limit of 20 questions an hour.

## Stop

`tailscale funnel reset`, then Ctrl+C on the app. With `--bg`, Funnel comes back after a restart until you reset it.
