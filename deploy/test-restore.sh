#!/bin/sh
# Check that the newest backup restores, into a database that is then removed.
# The live database is not touched. On the server:
#   sh deploy/test-restore.sh
set -eu
cd "$(dirname "$0")/.."
dir="${BACKUP_DIR:-$HOME/backups}"
dump=$(ls -t "$dir"/gma-*.dump 2>/dev/null | head -1)
[ -n "$dump" ] || { echo "no backup in $dir: run sh deploy/backup.sh" >&2; exit 1; }
pg() {
  docker compose -f "${COMPOSE_FILE:-compose.server.yaml}" exec -T postgres "$@"
}
pg createdb -U postgres -O gma_owner restore_test
trap 'pg dropdb -U postgres restore_test' EXIT
pg pg_restore -U postgres -d restore_test --exit-on-error < "$dump"
count=$(pg psql -U postgres -d restore_test -tAc "select count(*) from money_figure")
[ "$count" -gt 0 ] || { echo "restored, but there are no money figures" >&2; exit 1; }
echo "$dump restores: $count money figures."
