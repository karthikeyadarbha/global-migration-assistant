#!/bin/sh
# The copy of the app that Tailscale Funnel publishes.
#   sh scripts/beta-public.sh <your-mac>.<your-tailnet>.ts.net
# Secure cookies, this one host name, and no reviewer sign-in. caffeinate keeps
# the Mac from idle sleep while it runs; closing the lid still sleeps it.
set -eu
[ $# -eq 1 ] || { echo "usage: sh scripts/beta-public.sh <host name>" >&2; exit 2; }
cd "$(dirname "$0")/.."
set -a; . ./.env; set +a
unset COOKIE_SECURE
export REVIEWER_ACCESS=off GUEST_ACCESS=on ALLOWED_HOSTS="$1,localhost,127.0.0.1"
exec caffeinate -is .venv/bin/uvicorn app.api.main:create_app --factory \
  --host 127.0.0.1 --port 8001
