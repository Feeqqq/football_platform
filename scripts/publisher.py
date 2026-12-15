import json
import sys
import time
import boto3
import requests
from common import *

SPEED = 30   # 30 times faster than real time
match_id = int(sys.argv[1])
url = f'https://raw.githubusercontent.com/statsbomb/open-data/master/data/events/{match_id}.json'
events = sorted(requests.get(url, timeout=60).json(), key=lambda e: e['index'])

sqs = boto3.client('sqs', region_name=REGION)
queue_url = sqs.create_queue(QueueName=QUEUE_NAME)['QueueUrl']

prev = 0
for e in events:
    t = e['minute'] * 60 + e['second']
    time.sleep(max(t - prev, 0) / SPEED)
    prev = max(prev, t)
    row = {'match_id': match_id, 'event_id': e['id'], 'payload': json.dumps(e)}
    sqs.send_message(QueueUrl=queue_url, MessageBody=json.dumps(row))
print('published', len(events), 'events')