import time
import boto3
from common import *

athena = boto3.client('athena', region_name=REGION)
SERDE = "row format serde 'org.openx.data.jsonserde.JsonSerDe'"

def run(sql):
    qid = athena.start_query_execution(QueryString=sql, WorkGroup=WORKGROUP)['QueryExecutionId']
    while True:
        status = athena.get_query_execution(QueryExecutionId=qid)['QueryExecution']['Status']
        if status['State'] in ('SUCCEEDED', 'FAILED', 'CANCELLED'):
            break
        time.sleep(1)
    if status['State'] != 'SUCCEEDED':
        raise RuntimeError(status.get('StateChangeReason', status['State']))
    print('ok:', sql.strip().splitlines()[0])

run('create database if not exists football_raw')
run('create database if not exists football_live')

run(f'''
create external table if not exists football_raw.events (
  match_id bigint,
  event_id string,
  payload string
)
{SERDE}
location 's3://{BUCKET_RAW}/raw/events/'
''')

run(f'''
create external table if not exists football_raw.matches (
  match_id bigint,
  payload string
)
{SERDE}
location 's3://{BUCKET_RAW}/raw/matches/'
''')

run(f'''
create external table if not exists football_live.events (
  match_id bigint,
  event_id string,
  payload string
)
{SERDE}
location 's3://{BUCKET_LIVE}/live/events/'
''')

run('''
create or replace view football_live.running_xg as
with shots as (
  select
    event_id,
    match_id,
    json_extract_scalar(payload, '$.team.name') as team,
    cast(json_extract_scalar(payload, '$.minute') as integer) as minute,
    cast(json_extract_scalar(payload, '$.second') as integer) as second,
    cast(json_extract_scalar(payload, '$.index') as bigint) as event_index,
    cast(json_extract_scalar(payload, '$.shot.statsbomb_xg') as double) as xg
  from football_live.events
  where json_extract_scalar(payload, '$.type.name') = 'Shot'
    and cast(json_extract_scalar(payload, '$.period') as integer) <> 5
),
deduped as (
  select event_id, match_id, team, minute, second, event_index, xg
  from (
    select *, row_number() over (partition by event_id order by event_index) as rn
    from shots
  )
  where rn = 1
)
select
  match_id,
  team,
  minute,
  second,
  event_index,
  sum(xg) over (
    partition by match_id, team
    order by minute, second, event_index
    rows between unbounded preceding and current row
  ) as running_xg
from deduped
''')