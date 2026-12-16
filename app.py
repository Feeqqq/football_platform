import os
import time
from datetime import datetime

import pandas as pd
import streamlit as st
from mplsoccer import Pitch

LIVE_DB = 'football_live'
WORKGROUP = os.environ.get('FOOTBALL_WORKGROUP', 'football')

st.set_page_config(page_title='Football data platform', layout='wide')
st.title('Football data platform (StatsBomb open data)')

team_match = pd.read_csv('data_snapshots/team_match.csv')
matches = pd.read_csv('data_snapshots/matches.csv')
shots = pd.read_csv('data_snapshots/shots.csv')
matches['label'] = (matches['home_team_name'] + ' vs ' + matches['away_team_name']
                    + ' (' + matches['match_date'].astype(str) + ')')
label_to_match_id = dict(zip(matches['label'], matches['match_id']))


def athena_query(sql, region):
    """Run a query on the football workgroup and return (header, rows)."""
    import boto3

    client = boto3.client('athena', region_name=region)
    query_id = client.start_query_execution(
        QueryString=sql,
        QueryExecutionContext={'Database': LIVE_DB},
        WorkGroup=WORKGROUP,
    )['QueryExecutionId']

    status = {'State': 'QUEUED'}
    for _ in range(60):
        status = client.get_query_execution(
            QueryExecutionId=query_id)['QueryExecution']['Status']
        if status['State'] in ('SUCCEEDED', 'FAILED', 'CANCELLED'):
            break
        time.sleep(0.5)
    if status['State'] != 'SUCCEEDED':
        raise RuntimeError(status.get('StateChangeReason') or status['State'])

    def read_page(result):
        return [[cell.get('VarCharValue', '') for cell in row['Data']]
                for row in result['ResultSet']['Rows']]

    result = client.get_query_results(QueryExecutionId=query_id, MaxResults=1000)
    values = read_page(result)
    while 'NextToken' in result:
        result = client.get_query_results(
            QueryExecutionId=query_id, NextToken=result['NextToken'], MaxResults=1000)
        values += read_page(result)
    return values[0], values[1:]


@st.cache_data(ttl=5, show_spinner=False)
def live_match_ids(suffix, region):
    _, rows = athena_query(
        'select distinct match_id from football_live.events order by 1', region)
    return sorted(int(row[0]) for row in rows if row and row[0])


@st.cache_data(ttl=5, show_spinner=False)
def live_running_xg(suffix, region, match_id):
    header, rows = athena_query(
        'select team, minute, second, running_xg from football_live.running_xg '
        f'where match_id = {int(match_id)} '
        'order by team, minute, second, event_index', region)
    df = pd.DataFrame(rows, columns=header)
    if df.empty:
        return df
    for column in ('minute', 'second', 'running_xg'):
        df[column] = pd.to_numeric(df[column])
    df['minute_float'] = df['minute'] + df['second'] / 60
    return df


@st.fragment(run_every='5s')
def render_live():
    st.header('Live replay: running xG from the streaming path')
    suffix = os.environ.get('FOOTBALL_SUFFIX')
    region = os.environ.get('FOOTBALL_REGION')
    if not suffix or not region:
        st.info('Set FOOTBALL_SUFFIX and FOOTBALL_REGION (for example with '
                '`source ./env.sh`) to read the live tables. The batch tab needs no AWS.')
        return

    try:
        match_ids = live_match_ids(suffix, region)
    except Exception as e:
        st.warning(f'Athena query failed: {e}')
        return
    if not match_ids:
        st.info('No live events yet. Start `python scripts/consumer.py`, then run '
                '`python scripts/publisher.py MATCH_ID`.')
        return

    labels = {}
    for mid in match_ids:
        row = matches.loc[matches['match_id'] == mid, 'label']
        labels[mid] = row.iloc[0] if len(row) else f'Match {mid}'
    choice = st.selectbox('Replayed match', list(labels.values()), key='live_match')
    match_id = next(mid for mid, label in labels.items() if label == choice)

    try:
        df = live_running_xg(suffix, region, match_id)
    except Exception as e:
        st.warning(f'Athena query failed: {e}')
        return
    if df.empty:
        st.info('No shots for this match yet.')
        return

    st.line_chart(df, x='minute_float', y='running_xg', color='team', height=380)

    latest = df.sort_values('minute_float').groupby('team').tail(1)
    for column, (_, row) in zip(st.columns(len(latest)), latest.iterrows()):
        column.metric(row['team'], f"{row['running_xg']:.2f} xG")

    st.caption(f'Updated {datetime.now():%H:%M:%S}, refreshed every 5s. '
               'Shootout kicks excluded; duplicates removed by event_id.')


batch_tab, live_tab = st.tabs(['Batch (CSV snapshots)', 'Live replay (Athena)'])

with batch_tab:
    chart_col, map_col = st.columns([1, 1.1], gap='large')

    with chart_col:
        st.subheader('Goals vs xG by team')
        st.caption('Top 15 by xG · World Cups 2018 and 2022 · own goals included, '
                   'shootouts excluded')
        by_team = (team_match.groupby('team_name')[['total_xg', 'goals']]
                   .sum().sort_values('total_xg', ascending=False).head(15))
        st.bar_chart(by_team, horizontal=True, height=380)

    with map_col:
        st.subheader('Shot map')
        choice = st.selectbox('Match', matches['label'], key='batch_match')
        match_id = label_to_match_id[choice]
        ms = shots[(shots['match_id'] == match_id) & (~shots['is_shootout'])]

        pitch = Pitch(pitch_type='statsbomb')
        fig, ax = pitch.draw(figsize=(6, 4))
        for team, grp in ms.groupby('team_name'):
            pitch.scatter(grp['x'], grp['y'], s=grp['xg'] * 400 + 25, ax=ax,
                          label=team, alpha=0.7)
        ax.legend(loc='lower left', fontsize=7, framealpha=0.6)
        st.pyplot(fig)
        st.caption('Data: StatsBomb open data. Bubble size shows xG. '
                   'Penalty shootout kicks excluded.')

with live_tab:
    render_live()
