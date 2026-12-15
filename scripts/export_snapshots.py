import os
import boto3
import awswrangler as wr
from common import *

session = boto3.Session(region_name=REGION)
os.makedirs('data_snapshots', exist_ok=True)

queries = {
    'team_match': 'select * from football_analytics.fact_match_team',
    'matches': 'select * from football_analytics.dim_match',
    'shots': 'select * from football_analytics.fact_shots',
}
for name, sql in queries.items():
    df = wr.athena.read_sql_query(sql, database='football_analytics', workgroup=WORKGROUP, ctas_approach=False, boto3_session=session)
    df.to_csv(f'data_snapshots/{name}.csv', index=False)
    print(name, len(df), 'rows')