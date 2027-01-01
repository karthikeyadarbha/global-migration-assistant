#!/bin/sh
# A nightly dump, kept 14 days. Logged questions are left out, so that they are
# never kept longer than the app promises.
set -eu
cd "$(dirname "$0")/.."
dir="${BACKUP_DIR:-$HOME/backups}"
umask 077
mkdir -p "$dir"
out="$dir/gma-$(date +%F).dump"
docker compose -f compose.server.yaml exec -T postgres \
  pg_dump -U postgres -Fc --exclude-table-data=question_log \
  --exclude-table-data=answer_report gma > "$out.part"
mv "$out.part" "$out"
find "$dir" -name 'gma-*.dump' -mtime +13 -delete
