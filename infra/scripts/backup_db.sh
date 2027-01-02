# Owner: P1 - PostgreSQL backup script
#!/usr/bin/env bash
set -euo pipefail
: "${DATABASE_URL:?Set DATABASE_URL before making a backup}"
out="${1:-assessiq-backup-$(date -u +%Y%m%dT%H%M%SZ).sql}"
pg_dump --no-owner --no-privileges "$DATABASE_URL" > "$out"
echo "Wrote database backup to $out"

