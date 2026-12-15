import boto3
from botocore.exceptions import ClientError
from common import *

s3 = boto3.client('s3', region_name=REGION)
for name in (BUCKET_RAW, BUCKET_LIVE, BUCKET_MARTS, BUCKET_RESULTS):
    try:
        if REGION == 'us-east-1':
            s3.create_bucket(Bucket=name)
        else:
            s3.create_bucket(Bucket=name, CreateBucketConfiguration={'LocationConstraint': REGION})
        print('created bucket', name)
    except ClientError as e:
        if e.response['Error']['Code'] == 'BucketAlreadyOwnedByYou':
            print('bucket already exists', name)
        else:
            raise

athena = boto3.client('athena', region_name=REGION)
try:
    athena.create_work_group(
        Name=WORKGROUP,
        Configuration={
            'ResultConfiguration': {'OutputLocation': f's3://{BUCKET_RESULTS}/'},
            'EnforceWorkGroupConfiguration': True,
            'BytesScannedCutoffPerQuery': 10000000000,
        },
    )
    print('created workgroup', WORKGROUP)
except ClientError as e:
    if 'already' in e.response['Error']['Message'].lower():
        print('workgroup already exists', WORKGROUP)
    else:
        raise