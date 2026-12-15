import requests

BASE = 'https://raw.githubusercontent.com/statsbomb/open-data/master/data'

comps = requests.get(f'{BASE}/competitions.json', timeout=60).json()
for c in comps:
    if c['competition_id'] == 43:
        print(c['competition_id'], c['season_id'], c['competition_name'], c['season_name'])

matches = requests.get(f'{BASE}/matches/43/3.json', timeout=60).json()
print('matches in 43/3:', len(matches))
m = matches[0]
print(m['match_id'], m['home_team']['home_team_name'], 'vs', m['away_team']['away_team_name'], m['home_score'], m['away_score'])

events = requests.get(f'{BASE}/events/' + str(m['match_id']) + '.json', timeout=60).json()
print('events in that match:', len(events))
shots = [e for e in events if e['type']['name'] == 'Shot']
print('shots:', len(shots))
print('first shot xG:', shots[0]['shot']['statsbomb_xg'], 'location:', shots[0]['location'])