import json
import boto3
import requests
from botocore.exceptions import ClientError
from common import *

BASE = 'https://raw.githubusercontent.com/statsbomb/open-data/master/data'
TARGETS = [(43, 3), (43, 106)]   # (competition_id, season_id): World Cup 2018 and 2022

s3 = boto3.client('s3', region_name=REGION)

def get(path):
    r = requests.get(f'{BASE}/{path}', timeout=60)
    r.raise_for_status()
    return r.json()

def exists(key):
    try:
        s3.head_object(Bucket=BUCKET_RAW, Key=key)
        return True
    except ClientError as e:
        if e.response['Error']['Code'] in ('404', 'NoSuchKey', 'NotFound'):
            return False
        raise

def put(key, rows):
    body = '\n'.join(json.dumps(r) for r in rows).encode('utf-8')
    s3.put_object(Bucket=BUCKET_RAW, Key=key, Body=body)

for comp, season in TARGETS:
    matches = get(f'matches/{comp}/{season}.json')
    rows = [{'match_id': m['match_id'], 'payload': json.dumps(m)} for m in matches]
    put(f'raw/matches/{comp}_{season}.ndjson', rows)
    for m in matches:
        mid = m['match_id']
        key = f'raw/events/{mid}.ndjson'
        if exists(key):
            print('skipped (already there)', mid)
            continue
        events = get(f'events/{mid}.json')
        rows = [{'match_id': mid, 'event_id': e['id'], 'payload': json.dumps(e)} for e in events]
        put(key, rows)
        print('uploaded', mid, len(rows))