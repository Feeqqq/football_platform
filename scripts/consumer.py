import time

import boto3

from common import *

sqs = boto3.client('sqs', region_name=REGION)
s3 = boto3.client('s3', region_name=REGION)
queue_url = sqs.create_queue(QueueName=QUEUE_NAME)['QueueUrl']

MAX_BUFFER = 1000
FLUSH_SECONDS = 15
IDLE_LIMIT = 6

# (body, receipt_handle). Messages are deleted only after a successful S3 write,
# so a crash or an S3 error leaves them on the queue for redelivery.
pending = []
last_flush = time.time()
idle = 0


def flush():
    """Write the buffer to S3, then acknowledge the messages.

    Returns True when the buffer is empty. On an S3 failure the messages stay on
    the queue and are redelivered, so no event is lost; the trade-off is that a
    redelivery after a successful write but before the delete shows up twice,
    which the running_xg view removes by event_id.
    """
    global pending, last_flush
    if not pending:
        last_flush = time.time()
        return True

    key = f'live/events/{int(time.time() * 1000)}.ndjson'
    body = '\n'.join(b for b, _ in pending).encode('utf-8')
    try:
        s3.put_object(Bucket=BUCKET_LIVE, Key=key, Body=body)
    except Exception as e:
        print(f'S3 write failed, keeping {len(pending)} messages for retry:', e)
        return False
    print('flushed', len(pending), 'events to', key)

    for i in range(0, len(pending), 10):
        batch = pending[i:i + 10]
        entries = [{'Id': str(j), 'ReceiptHandle': handle}
                   for j, (_, handle) in enumerate(batch)]
        try:
            resp = sqs.delete_message_batch(QueueUrl=queue_url, Entries=entries)
        except Exception as e:
            print('delete failed, duplicates will be removed by event_id:', e)
            continue
        if resp.get('Failed'):
            print('some deletes failed, duplicates will be removed by event_id:',
                  resp['Failed'])

    pending = []
    last_flush = time.time()
    return True


print('waiting for messages...')
while True:
    resp = sqs.receive_message(QueueUrl=queue_url, MaxNumberOfMessages=10, WaitTimeSeconds=10)
    msgs = resp.get('Messages', [])
    if msgs:
        idle = 0
        pending += [(m['Body'], m['ReceiptHandle']) for m in msgs]
    else:
        idle += 1

    if len(pending) >= MAX_BUFFER or time.time() - last_flush >= FLUSH_SECONDS:
        flush()

    if idle >= IDLE_LIMIT:
        if flush():
            print('queue quiet for about a minute, stopping')
            break
        idle = 0
