#!/usr/bin/env bash
set -euo pipefail

# Backup Postgres dump and Qdrant storage into ./backups/<timestamp>/
# Requirements: docker compose, running stack

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")"/.. && pwd)"
cd "$ROOT_DIR"

# Load env to get PG vars (optional but useful)
if [[ -f .env ]]; then
  # shellcheck disable=SC1091
  source .env
fi

TS="$(date +%Y%m%d-%H%M%S)"
OUT_DIR="$ROOT_DIR/backups/$TS"
mkdir -p "$OUT_DIR"

# Postgres dump
PGUSER_ENV="${PG_USER:-rag}"
PGDB_ENV="${PG_DB:-rag}"
PGPASSWORD_ENV="${PG_PASSWORD:-ragpass}"

echo "[+] Dumping Postgres database ($PGDB_ENV) ..."
# -T for no TTY so we can redirect output cleanly
# Use custom format for smaller file or plain SQL; choose plain SQL for readability
if ! docker compose exec -T -e PGPASSWORD="$PGPASSWORD_ENV" postgres pg_dump -U "$PGUSER_ENV" -d "$PGDB_ENV" > "$OUT_DIR/postgres.sql"; then
  echo "[-] Postgres dump failed" >&2
  exit 1
fi

# Qdrant storage archive
echo "[+] Archiving Qdrant storage ..."
# Create a tar.gz from inside the container to avoid volume path discovery
if ! docker compose exec -T qdrant sh -c 'tar -C / -czf - qdrant/storage' > "$OUT_DIR/qdrant_storage.tgz"; then
  echo "[-] Qdrant archive failed" >&2
  exit 1
fi

# Optional: Redis RDB (if persistence enabled; we store the raw dump if exists)
echo "[+] Capturing Redis dump (if any) ..."
if docker compose exec -T redis sh -c 'test -f /data/dump.rdb'; then
  docker compose cp redis:/data/dump.rdb "$OUT_DIR/redis_dump.rdb" || true
fi

# Summarize
echo "[✓] Backup completed: $OUT_DIR"
ls -lh "$OUT_DIR"
