import time
import boto3
from common import *

sqs = boto3.client('sqs', region_name=REGION)
s3 = boto3.client('s3', region_name=REGION)
queue_url = sqs.create_queue(QueueName=QUEUE_NAME)['QueueUrl']

buf = []
last_flush = time.time()
idle = 0

def flush():
    global buf, last_flush
    if buf:
        key = f'live/events/{int(time.time() * 1000)}.ndjson'
        s3.put_object(Bucket=BUCKET_LIVE, Key=key, Body='\n'.join(buf).encode('utf-8'))
        print('flushed', len(buf))
    buf = []
    last_flush = time.time()

print('waiting for messages...')
while True:
    resp = sqs.receive_message(QueueUrl=queue_url, MaxNumberOfMessages=10, WaitTimeSeconds=10)
    msgs = resp.get('Messages', [])
    if msgs:
        idle = 0
        buf += [m['Body'] for m in msgs]
        entries = [{'Id': str(i), 'ReceiptHandle': m['ReceiptHandle']} for i, m in enumerate(msgs)]
        sqs.delete_message_batch(QueueUrl=queue_url, Entries=entries)
    else:
        idle += 1
    if time.time() - last_flush >= 15:
        flush()
    if idle >= 6:
        flush()
        print('queue quiet for about a minute, stopping')
        break