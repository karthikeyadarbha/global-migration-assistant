#!/bin/sh
# Run the test questions against the hosted model. Run on the Mac:
#   sh scripts/test-hosted-eval.sh
# It reads the facts in the local database, changing nothing, and asks for
# the OpenRouter key, which is not shown or saved.
set -eu
cd "$(dirname "$0")/.."
docker compose up -d --wait postgres
set -a
. ./.env
set +a
printf 'Paste your OpenRouter key, then press Enter: '
trap 'stty echo' EXIT INT TERM
stty -echo
read -r key
stty echo
echo
echo "Testing 110 questions. This takes a few minutes."
MODEL_API_KEY="$key" MODEL_URL=https://openrouter.ai/api \
  MODEL_NAME=ibm-granite/granite-4.2-8b PYTHONDONTWRITEBYTECODE=1 \
  .venv/bin/python -m app.eval --name hosted-granite --out reports/eval_hosted.md
