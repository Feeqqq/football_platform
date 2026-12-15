import sys
import time
import boto3
from common import *

athena = boto3.client('athena', region_name=REGION)
qid = athena.start_query_execution(QueryString=sys.argv[1], WorkGroup=WORKGROUP)['QueryExecutionId']
while True:
    st = athena.get_query_execution(QueryExecutionId=qid)['QueryExecution']['Status']
    if st['State'] in ('SUCCEEDED', 'FAILED', 'CANCELLED'):
        break
    time.sleep(1)
if st['State'] != 'SUCCEEDED':
    raise SystemExit(st.get('StateChangeReason', st['State']))
for r in athena.get_query_results(QueryExecutionId=qid)['ResultSet']['Rows']:
    print([c.get('VarCharValue') for c in r['Data']])
