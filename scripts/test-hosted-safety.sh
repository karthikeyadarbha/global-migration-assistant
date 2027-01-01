#!/bin/sh
# Measure the safety checks against the hosted model. Run on the Mac:
#   sh scripts/test-hosted-safety.sh
# It asks for the OpenRouter key, which is not shown or saved.
set -eu
cd "$(dirname "$0")/.."
printf 'Paste your OpenRouter key, then press Enter: '
trap 'stty echo' EXIT INT TERM
stty -echo
read -r key
stty echo
echo
echo "Testing. This takes a few minutes."
MODEL_API_KEY="$key" MODEL_NAME=ibm-granite/granite-4.2-8b PYTHONDONTWRITEBYTECODE=1 \
  .venv/bin/python -m app.eval.safety --model-url https://openrouter.ai/api \
  --cases tests/eval/safety_cases_fresh.tsv --out reports/guard_hosted.md
