## Football Data Platform (StatsBomb open data on AWS)

An end-to-end data engineering project: raw football event data goes into S3, is modelled and tested with dbt on Athena, and ends up in a dashboard. A second path replays a match as a live stream. It covers the World Cups of 2018 and 2022 (128 matches).

![Dashboard](docs/dashboard.png)


## What it does?

- Downloads match and event data for two World Cups from StatsBomb's open data.
- Stores it raw in S3, queries it in place with Athena, and builds clean Parquet tables with dbt.
- Tests the data (unique keys, valid xG values, exactly two teams per match).
- Replays a finished match at 30x speed through a queue to simulate a live feed, with a running xG view.
- Shows team xG vs goals and an interactive shot map in a Streamlit app.

## Architecture

```mermaid
flowchart LR
    A[StatsBomb open data on GitHub] --> B[Python ingest script]
    B --> C[S3 raw bucket]
    C --> D[Athena raw tables]
    D --> E[dbt staging models]
    E --> F[dbt marts: Parquet on S3]
    F --> G[CSV snapshots]
    G --> H[Streamlit dashboard]
    I[Replay publisher] --> J[SQS queue]
    J --> K[Consumer]
    K --> L[S3 live bucket]
    L --> M[Athena running xG view]
```

## Tech stack

Python (boto3, requests), AWS S3, Athena, Glue Data Catalog, SQS, dbt Core (dbt-athena), Streamlit, mplsoccer.

## Data

Data: [StatsBomb open data](https://github.com/statsbomb/open-data). StatsBomb requires credit when you publish work based on their data, so follow the wording and logo rules in the user agreement in their repository.

## Project structure

```
scripts/          Python scripts: AWS setup, ingest, Athena tables, streaming, export
dbt_football/     dbt project: staging and mart models, tests
data_snapshots/   small CSV exports of the marts (the dashboard reads these)
app.py            Streamlit dashboard
run_all.sh        runs ingest, dbt run and dbt test in order
```

## Data model

- Staging: `stg_events` (one row per match event, unpacked from raw JSON), `stg_matches`.
- Marts: `dim_match`, `dim_team`, `dim_player`, `fact_shots`, `fact_match_team` (shots, total xG and goals per team per match).
- Tests: unique and not-null keys, relationships between facts and dimensions, xG between 0 and 1, exactly two teams per match.

## Run the dashboard (no AWS needed)

The repository includes CSV snapshots of the marts, so you can see the dashboard without an AWS account:

```
python3.12 -m venv .venv
source .venv/bin/activate
pip install pandas mplsoccer streamlit
streamlit run app.py
```

## Run the full pipeline (needs an AWS account)

```
python3.12 -m venv .venv
source .venv/bin/activate
pip install boto3 'botocore[crt]' requests dbt-athena pandas awswrangler mplsoccer streamlit
aws login
```

1. Create an `env.sh` with `export FOOTBALL_SUFFIX='your-suffix'` and `export FOOTBALL_REGION='your-region'`, then run `source ./env.sh`.
2. `python scripts/setup_aws.py` creates the S3 buckets and an Athena workgroup with a 10 GB per-query scan limit.
3. `python scripts/to_s3.py` downloads the data into S3.
4. `python scripts/create_tables.py` creates the Athena raw tables.
5. `cd dbt_football`, then `dbt run` and `dbt test`.
6. `python scripts/export_snapshots.py` exports the CSV snapshots, then `streamlit run app.py`.

For the live replay, start `python scripts/consumer.py` in one terminal and `python scripts/publisher.py MATCH_ID` in another.

## Results

| Metric | Value |
| --- | --- |
| Matches | 128 |
| Events | [number from Athena] |
| Shots | [number from Athena] |
| dbt models | 7 |
| dbt tests passing | [number from dbt test] |
| Full pipeline runtime | [minutes] |
| AWS cost during development | [$0.00, confirm on your Billing page] |

![Shot map](docs/shot-map.png)
![dbt lineage](docs/dbt-lineage.png)

## Design decisions and trade-offs

- **Raw JSON first:** each event is stored whole as a JSON string and unpacked in dbt. This survives the changing event schema and keeps the raw layer replayable.
- **Athena over a warehouse:** queries run directly on S3 with no cluster to pay for. dbt materialises Parquet marts so dashboard queries scan little data.
- **Cost guard:** the Athena workgroup cancels any query that scans over 10 GB.
- **Idempotent ingest:** re-running the download skips matches already in S3.
- **SQS instead of Kinesis:** Kinesis Data Streams is not available on the new AWS Free plan, and SQS fits a replay demo. The cost is no strict ordering and possible duplicate delivery, so the running xG view removes duplicates and orders by minute.
- **CSV snapshots:** AWS resources on a free plan expire, so the dashboard reads exported snapshots and still runs afterwards.

## Limitations and next steps

- The streaming path is a replay of historical data, not a real live feed.
- The consumer deletes each message on receipt, so events are lost if it stops halfway.
- Orchestration is a shell script. Airflow is a natural next step.
- At larger scale I would add partitioned incremental loads, least-privilege IAM and infrastructure as code (Terraform), and consider Kinesis or Kafka with Flink for real streaming.
- Shot totals may include penalty shootout kicks. Filtering by period would separate them.