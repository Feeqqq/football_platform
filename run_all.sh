#!/usr/bin/env bash
set -euo pipefail

# Full batch pipeline: setup, ingest, Athena tables, dbt run/test, snapshot export.
# Needs AWS credentials and FOOTBALL_SUFFIX / FOOTBALL_REGION:
#   cp env.sh.example env.sh   # edit it
#   source ./env.sh
#   ./run_all.sh

cd "$(dirname "$0")"

if [ -z "${FOOTBALL_SUFFIX:-}" ] || [ -z "${FOOTBALL_REGION:-}" ]; then
  echo "Set FOOTBALL_SUFFIX and FOOTBALL_REGION first (source ./env.sh)" >&2
  exit 1
fi

python scripts/setup_aws.py
python scripts/to_s3.py
python scripts/create_tables.py

cd dbt_football
dbt run
dbt test
cd ..

python scripts/export_snapshots.py
