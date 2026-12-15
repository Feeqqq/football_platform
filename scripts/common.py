import os

SUFFIX = os.environ['FOOTBALL_SUFFIX']
REGION = os.environ['FOOTBALL_REGION']

BUCKET_RAW = f'football-{SUFFIX}-raw'
BUCKET_LIVE = f'football-{SUFFIX}-live'
BUCKET_MARTS = f'football-{SUFFIX}-marts'
BUCKET_RESULTS = f'football-{SUFFIX}-results'
WORKGROUP = 'football'
QUEUE_NAME = 'football-events'