#!/bin/sh
set -e
echo "Applying database migrations..."
alembic upgrade head
if [ "${SEED_DEMO_DATA:-false}" = "true" ]; then
  echo "Seeding synthetic demo data (skipped automatically if data exists)..."
  python -m app.seed
fi
exec uvicorn app.main:app --host 0.0.0.0 --port 8000 --workers "${WEB_CONCURRENCY:-2}" --proxy-headers
