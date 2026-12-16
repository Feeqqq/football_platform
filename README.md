## Football Data Platform (StatsBomb open data on AWS)

[![CI](https://github.com/Feeqqq/football_platform/actions/workflows/ci.yml/badge.svg)](https://github.com/Feeqqq/football_platform/actions/workflows/ci.yml)

An end-to-end data engineering project: raw football event data goes into S3, is modelled and tested with dbt on Athena, and ends up in a dashboard. A second path replays a match as a live stream. It covers the World Cups of 2018 and 2022 (128 matches).

<img width="788" height="778" alt="image" src="https://github.com/user-attachments/assets/bef3de8a-5aaa-4994-b466-5b276979ff24" />



## What it does?

- Downloads match and event data for two World Cups from StatsBomb's open data.
- Stores it raw in S3, queries it in place with Athena, and builds clean Parquet tables with dbt.
- Tests the data (unique keys, valid xG values, exactly two teams per match, goals reconcile to the scoreline).
- Replays a finished match at 30x speed through a queue to simulate a live feed, with a running xG chart.
- Shows team xG vs goals and an interactive shot map in a Streamlit app, plus a live-replay tab that reads the streaming tables.

## Architecture

<img width="7200" height="1851" alt="image" src="https://github.com/user-attachments/assets/4b284995-d137-4d94-9dfe-7223e32fae57" />


## Tech stack

Python (boto3, requests), AWS S3, Athena, Glue Data Catalog, SQS, dbt Core (dbt-athena), Streamlit, mplsoccer.

## Data

Data: [StatsBomb open data](https://github.com/statsbomb/open-data). StatsBomb requires credit when you publish work based on their data, so follow the wording and logo rules in the user agreement in their repository.

## Project structure

```
scripts/          Python scripts: AWS setup, ingest, Athena tables, streaming, export
dbt_football/     dbt project: staging and mart models, tests
data_snapshots/   small CSV exports of the marts (the dashboard reads these)
tests/            snapshot contract tests and a dashboard smoke test
app.py            Streamlit dashboard (batch and live-replay tabs)
run_all.sh        runs the whole batch pipeline end to end
requirements*.txt dependencies for the dashboard, the pipeline and CI
env.sh.example    template for the local env.sh (not committed)
.github/          CI: pytest, Python compile check and dbt parse
```

## Data model

- Staging: `stg_events` (one row per match event, unpacked from raw JSON), `stg_matches`.
- Marts: `dim_match`, `dim_team`, `dim_player`, `fact_shots`, `fact_match_team` (shots, total xG and goals per team per match).

### Metric definitions

Getting these right matters more than the pipeline itself, because penalty shootouts and own goals are easy to count twice or not at all:

- `fact_match_team.goals` = goals scored by that team, including own goals awarded to it and **excluding penalty shootout kicks**. It reconciles with `dim_match.home_score + away_score` for all 128 matches.
- `goals_from_shots` + `own_goals_for` = `goals`, so the two components stay auditable.
- `fact_match_team.total_xg` and `fact_shots.xg` exclude shootout kicks (`fact_shots.is_shootout` flags them).
- `dim_match` scores are the 90/120-minute scoreline, not the result after a penalty shootout.
- `fact_match_team` is built on a match/team spine, so a team with no shots still gets a row with zeros.

Test coverage: unique and not-null keys, relationships between facts and dimensions, xG between 0 and 1, exactly two teams per match, and goals vs scoreline reconciliation.

### Streaming path

`publisher.py` reads one match's events, sorts them by `index` and sends one SQS message per event at 30x real time. `consumer.py` batches messages and writes NDJSON files to the live bucket every 15 seconds or every 1000 events, then deletes the messages. It deletes only after a successful S3 write, so a failure means redelivery rather than data loss.

`football_live.running_xg` deduplicates by `event_id`, orders by `minute, second, event_index` (SQS does not guarantee order) and computes a cumulative xG per team and match. The dashboard's **Live replay** tab polls that view every 5 seconds.

## Run the dashboard (no AWS needed)

The repository includes CSV snapshots of the marts, so the **Batch** tab works without an AWS account:

```
python3.12 -m venv .venv
source .venv/bin/activate
pip install -r requirements-dashboard.txt
streamlit run app.py
```

The **Live replay** tab additionally needs `boto3`, `FOOTBALL_SUFFIX`/`FOOTBALL_REGION` and AWS credentials; without them it shows a message and the batch tab keeps working.

## Run the full pipeline (needs an AWS account)

```
python3.12 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
aws login
```

1. `cp env.sh.example env.sh`, fill in `FOOTBALL_SUFFIX` and `FOOTBALL_REGION`, then run `source ./env.sh`.
2. `python scripts/setup_aws.py` creates the S3 buckets and an Athena workgroup with a 10 GB per-query scan limit.
3. `python scripts/to_s3.py` downloads the data into S3.
4. `python scripts/create_tables.py` creates the Athena raw tables and the live view.
5. `cd dbt_football`, then `dbt run` and `dbt test`.
6. `python scripts/export_snapshots.py` exports the CSV snapshots, then `streamlit run app.py`.

Steps 2-6 are also available as `./run_all.sh`, which checks that the environment variables are set.

For the live replay, start `python scripts/consumer.py` in one terminal and `python scripts/publisher.py MATCH_ID` in another, then open the dashboard's **Live replay** tab (it refreshes every 5 seconds).

## Tests

Install the dev dependencies once (`pip install -r requirements-dev.txt`), then `pytest` runs without AWS. It checks the committed snapshots (row counts, required columns, goals vs scoreline, shootout flags) and renders the dashboard in batch mode. `dbt parse` also works without AWS because the profile falls back to placeholder bucket names. `dbt test` needs AWS and runs the dbt tests against Athena.

## Results

| Metric | Value |
| --- | --- |
| Matches | 128 (World Cup 2018 and 2022) |
| Events | 462462 |
| Shots (excl. penalty shootouts) | 3120 |
| Goals (incl. own goals, excl. shootouts) | 341 |
| Teams / players | 40 / 1091 |
| Raw data in S3 | 130 Objects and 371.2 MiB |
| dbt models | 7 |
| dbt tests | passing |
| dbt build time | 26.08 seconds |
| AWS cost | 0.01$ of 100$, inside the Free plan |

<img width="680" height="625" alt="image" src="https://github.com/user-attachments/assets/898c6d5e-a9f5-487f-8e28-8954c0a81de4" />

## Design decisions and trade-offs

- **Raw JSON first:** each event is stored whole as a JSON string and unpacked in dbt. This survives the changing event schema and keeps the raw layer replayable.
- **Athena over a warehouse:** queries run directly on S3 with no cluster to pay for. dbt materialises Parquet marts so dashboard queries scan little data.
- **Cost guard:** the Athena workgroup cancels any query that scans over 10 GB.
- **Idempotent ingest:** re-running the download skips matches already in S3.
- **Explicit goal semantics:** goals are shot goals outside the shootout plus own goals, and xG excludes shootout kicks. A singular test asserts that per-match goals reconcile with every scoreline; the first version of the model disagreed with it in 23 matches.
- **SQS instead of Kinesis:** Kinesis Data Streams is not available on the new AWS Free plan, and SQS fits a replay demo. The cost is no strict ordering and at-least-once delivery, so `running_xg` deduplicates by `event_id` and orders by minute, second and event index. The consumer acknowledges messages only after the S3 write succeeds, trading possible duplicates for no data loss.
- **CSV snapshots:** AWS resources on a free plan expire, so the dashboard reads exported snapshots and still runs afterwards.

## Limitations and next steps

- The streaming path is a replay of historical data, not a real live feed.
- SQS delivery is at-least-once: if the consumer stops between the S3 write and the delete, events are replayed and deduplicated by `event_id` in the view. There is no checkpoint, so the view always recomputes the whole live table.
- The live tab needs AWS credentials and `boto3`; the batch tab and the committed snapshots do not.
- Orchestration is a shell script. Airflow is a natural next step.
- At larger scale I would add partitioned incremental loads, least-privilege IAM and infrastructure as code (Terraform), and consider Kinesis or Kafka with Flink for real streaming.
- `dim_match` stores the 90/120-minute scoreline; penalty shootout kicks are excluded from the marts rather than modelled as their own event type.
