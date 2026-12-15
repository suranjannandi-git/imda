#!/bin/sh
# Same provisioning start.sh does for the backend. The seed runs inside the app at startup
# (SEED_ON_START, idempotent, skipped in staging/production).
set -e
alembic upgrade head
exec "$@"
