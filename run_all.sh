set -e
python scripts/to_s3.py
cd dbt_football
dbt run
dbt test
cd ..