import pandas as pd
import streamlit as st
from mplsoccer import Pitch

st.title('Football data platform (StatsBomb open data)')
team_match = pd.read_csv('data_snapshots/team_match.csv')
matches = pd.read_csv('data_snapshots/matches.csv')
shots = pd.read_csv('data_snapshots/shots.csv')

st.header('Total xG vs goals by team (top 15 by xG)')
by_team = team_match.groupby('team_name')[['total_xg', 'goals']].sum().sort_values('total_xg', ascending=False).head(15)
st.bar_chart(by_team)

st.header('Shot map')
matches['label'] = matches['home_team_name'] + ' vs ' + matches['away_team_name'] + ' (' + matches['match_date'].astype(str) + ')'
choice = st.selectbox('Match', matches['label'])
match_id = matches.loc[matches['label'] == choice, 'match_id'].iloc[0]
ms = shots[shots['match_id'] == match_id]

pitch = Pitch(pitch_type='statsbomb')
fig, ax = pitch.draw(figsize=(10, 7))
for team, grp in ms.groupby('team_name'):
    pitch.scatter(grp['x'], grp['y'], s=grp['xg'] * 800 + 40, ax=ax, label=team, alpha=0.7)
ax.legend()
st.pyplot(fig)
st.caption('Data: StatsBomb open data. Bubble size shows xG.')