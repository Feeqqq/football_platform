import boto3
from botocore.exceptions import ClientError
from common import *

s3 = boto3.resource('s3', region_name=REGION)
for name in (BUCKET_RAW, BUCKET_LIVE, BUCKET_MARTS, BUCKET_RESULTS):
    try:
        bucket = s3.Bucket(name)
        bucket.objects.all().delete()
        bucket.delete()
        print('deleted bucket', name)
    except ClientError as e:
        print('skipped', name, e.response['Error']['Code'])

athena = boto3.client('athena', region_name=REGION)
try:
    athena.delete_work_group(WorkGroup=WORKGROUP, RecursiveDeleteOption=True)
    print('deleted workgroup')
except ClientError as e:
    print('skipped workgroup', e.response['Error']['Code'])

glue = boto3.client('glue', region_name=REGION)
for db in ('football_raw', 'football_live', 'football_analytics'):
    try:
        glue.delete_database(Name=db)
        print('deleted database', db)
    except ClientError as e:
        print('skipped', db, e.response['Error']['Code'])

sqs = boto3.client('sqs', region_name=REGION)
try:
    sqs.delete_queue(QueueUrl=sqs.get_queue_url(QueueName=QUEUE_NAME)['QueueUrl'])
    print('deleted queue')
except ClientError as e:
    print('skipped queue', e.response['Error']['Code'])