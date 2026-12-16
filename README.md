# Football Data Platform (StatsBomb open data on AWS)

[![CI](https://github.com/Feeqqq/football_platform/actions/workflows/ci.yml/badge.svg)](https://github.com/Feeqqq/football_platform/actions/workflows/ci.yml)

An end-to-end data engineering project on the 2018 and 2022 World Cups (128 matches). StatsBomb's open event data is ingested to S3, modelled and tested with dbt on Athena, and served in a Streamlit dashboard. A second path replays a match's event log through SQS to demonstrate a streaming pipeline, including a running-xG chart.

<img width="788" height="778" alt="Dashboard screenshot" src="https://github.com/user-attachments/assets/bef3de8a-5aaa-4994-b466-5b276979ff24" />

## What it does

- Ingests match and event data for two World Cups from StatsBomb's open data.
- Stores every event as raw JSON in S3 and queries it in place with Athena.
- Models it with dbt into dimensions and facts materialised as Parquet, with tests for keys, relationships, xG ranges and goal reconciliation.
- Replays a finished match at 30x speed through SQS to simulate a live feed, with a running-xG view.
- Serves two dashboard tabs: team goals vs xG and an interactive shot map (batch), and a running-xG line chart fed by the streaming tables.
- Ships CSV snapshots of the marts so the batch dashboard runs with no AWS account.

## Architecture

```mermaid
flowchart TD
    SB["StatsBomb open data"]

    subgraph BATCH["Batch"]
        ING["to_s3.py"] --> RAW[("S3 raw +<br/>Athena")]
        RAW --> DBT["dbt marts"]
        DBT --> SNAP["CSV snapshots"]
    end

    subgraph LIVE["Live replay"]
        PUB["publisher 30x"] --> SQS[["SQS"]]
        SQS --> CON["consumer"]
        CON --> VIEW[("S3 live +<br/>running_xg")]
    end

    DASH["Streamlit dashboard"]
    SB --> ING
    SB --> PUB
    SNAP --> DASH
    VIEW --> DASH
```

**Batch path.** `to_s3.py` → S3 raw → Athena raw tables → dbt staging and marts (Parquet) → `export_snapshots.py` → Streamlit **Batch** tab.

**Live path.** `publisher.py` → SQS → `consumer.py` → S3 live → Athena `football_live.events` → `running_xg` view → Streamlit **Live replay** tab.

## Tech stack

Python (boto3, requests), AWS S3, Athena, Glue Data Catalog, SQS, dbt Core (dbt-athena), Streamlit, mplsoccer.

## Data

Data: [StatsBomb open data](https://github.com/statsbomb/open-data). StatsBomb requires credit when you publish work based on their data, so follow the wording and logo rules in the user agreement in their repository.

## Batch vs live replay

| | Batch | Live replay |
| --- | --- | --- |
| Source | all 128 matches | one match, re-sent event by event |
| Storage | raw NDJSON in S3, Parquet marts | NDJSON files in the live bucket |
| Query | dbt models on Athena | `football_live.running_xg` view |
| Dashboard | committed CSV snapshots | polls Athena every 5 seconds |
| Needs AWS | no | yes |

The replay is an **event log, not video**. Each message is a JSON row such as a pass or a shot with a minute, second and pitch coordinates; a match is roughly 4,000 rows. The publisher paces them by match clock at 30x, so a 90-minute match takes about 3 minutes to play. What you see is xG accumulating on a line chart, not footage.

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

```mermaid
erDiagram
    dim_match ||--o{ fact_match_team : "match_id"
    dim_match ||--o{ fact_shots : "match_id"
    dim_team ||--o{ fact_match_team : "team_id"
    dim_team ||--o{ fact_shots : "team_id"
    dim_player ||--o{ fact_shots : "player_id"

    dim_match {
        bigint match_id PK
        date match_date
        bigint home_team_id FK
        bigint away_team_id FK
        bigint home_score
        bigint away_score
    }
    dim_team {
        bigint team_id PK
        string team_name
    }
    dim_player {
        bigint player_id PK
        string player_name
    }
    fact_match_team {
        bigint match_id FK
        bigint team_id FK
        int shots
        double total_xg
        int goals_from_shots
        int own_goals_for
        int goals
    }
    fact_shots {
        string event_id PK
        bigint match_id FK
        bigint team_id FK
        bigint player_id FK
        double xg
        string shot_outcome
        boolean is_shootout
    }
```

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

## What's in data_snapshots

These are exports of the marts (`select * from football_analytics.<mart>`), committed so the dashboard works without AWS. Total size: about 400 KB.

| File | Mart | Rows | Used for |
| --- | --- | --- | --- |
| `matches.csv` | `dim_match` | 128 | match labels and scorelines |
| `team_match.csv` | `fact_match_team` | 256 | goals vs xG chart |
| `shots.csv` | `fact_shots` | 3200 | shot map (80 rows are flagged as shootout kicks) |

They can go stale if a dbt model changes without a re-export, which is why `tests/test_snapshots.py` checks their shape and semantics, and `run_all.sh` finishes with the export.

## Run the dashboard (no AWS needed)

The repository includes the CSV snapshots, so the **Batch** tab works without an AWS account:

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

Install the dev dependencies once (`pip install -r requirements-dev.txt`), then:

- `pytest` runs without AWS. It checks the committed snapshots (row counts, required columns, goals vs scoreline, shootout flags) and renders the dashboard in batch mode.
- `dbt parse` validates the dbt project without AWS, because the profile falls back to placeholder bucket names.
- `dbt test` needs AWS and runs the dbt tests against Athena.

CI runs pytest, a Python compile check and `dbt parse` on every push.

## Results

| Metric | Value |
| --- | --- |
| Matches | 128 (World Cup 2018 and 2022) |
| Events | 462462 |
| Shots (excl. penalty shootouts) | 3120 |
| Goals (incl. own goals, excl. shootouts) | 341 |
| Teams / players | 40 / 1091 |
| Raw data in S3 | 130 objects and 371.2 MiB |
| dbt models | 7 |
| dbt tests | all passing |
| dbt run + test time | ~26 seconds |
| AWS cost | 0.01$ of 100$, inside the Free plan |

<img width="680" height="625" alt="Results screenshot" src="https://github.com/user-attachments/assets/898c6d5e-a9f5-487f-8e28-8954c0a81de4" />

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
- The replay publisher re-downloads events from StatsBomb instead of reading the ingested raw copy, so the two paths could diverge if the upstream data changes.
- The live tab needs AWS credentials and `boto3`; the batch tab and the committed snapshots do not.
- Orchestration is a shell script. Airflow is a natural next step.
- At larger scale I would add partitioned incremental loads, least-privilege IAM and infrastructure as code (Terraform), and consider Kinesis or Kafka with Flink for real streaming.
- `dim_match` stores the 90/120-minute scoreline; penalty shootout kicks are excluded from the marts rather than modelled as their own event type.
