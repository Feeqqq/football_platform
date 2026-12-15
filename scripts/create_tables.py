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
  select distinct
    event_id,
    json_extract_scalar(payload, '$.team.name') as team,
    cast(json_extract_scalar(payload, '$.minute') as integer) as minute,
    cast(json_extract_scalar(payload, '$.shot.statsbomb_xg') as double) as xg
  from football_live.events
  where json_extract_scalar(payload, '$.type.name') = 'Shot'
)
select team, minute,
  sum(xg) over (partition by team order by minute) as running_xg
from shots
''')