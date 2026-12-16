"""Contract tests for the committed CSV snapshots and the dashboard.

These run without AWS: they guard the files the dashboard reads against going
stale or being regenerated with different semantics.
"""
import os
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
MATCHES = pd.read_csv(ROOT / 'data_snapshots/matches.csv')
SHOTS = pd.read_csv(ROOT / 'data_snapshots/shots.csv')
TEAM_MATCH = pd.read_csv(ROOT / 'data_snapshots/team_match.csv')


def test_snapshot_shapes():
    assert len(MATCHES) == 128
    assert len(TEAM_MATCH) == 256
    assert len(SHOTS) == 3200
    assert MATCHES['match_id'].is_unique
    assert SHOTS['event_id'].is_unique


def test_required_columns():
    assert {'match_id', 'match_date', 'home_team_name', 'away_team_name',
            'home_score', 'away_score'} <= set(MATCHES.columns)
    assert {'match_id', 'team_id', 'team_name', 'goals', 'total_xg',
            'goals_from_shots', 'own_goals_for'} <= set(TEAM_MATCH.columns)
    assert {'event_id', 'match_id', 'team_id', 'x', 'y', 'xg', 'period',
            'is_shootout'} <= set(SHOTS.columns)


def test_every_match_has_two_team_rows():
    counts = TEAM_MATCH.groupby('match_id').size()
    assert (counts == 2).all()
    assert set(counts.index) == set(MATCHES['match_id'])


def test_goals_reconcile_with_scoreline():
    scored = TEAM_MATCH.groupby('match_id')['goals'].sum()
    matches = MATCHES.set_index('match_id')
    expected = (matches['home_score'] + matches['away_score']).reindex(scored.index)
    assert (scored == expected).all()


def test_goal_components_add_up():
    assert (TEAM_MATCH['goals'] == TEAM_MATCH['goals_from_shots'] + TEAM_MATCH['own_goals_for']).all()
    assert (TEAM_MATCH['total_xg'] >= 0).all()
    assert (TEAM_MATCH['shots'] >= 0).all()
    assert TEAM_MATCH['goals'].notna().all()


def test_shootout_flag_matches_period():
    assert SHOTS['is_shootout'].dtype == bool
    assert (SHOTS['is_shootout'] == (SHOTS['period'] == 5)).all()
    assert SHOTS['is_shootout'].sum() > 0


def test_dashboard_renders_without_aws(monkeypatch):
    monkeypatch.chdir(ROOT)
    monkeypatch.delenv('FOOTBALL_SUFFIX', raising=False)
    monkeypatch.delenv('FOOTBALL_REGION', raising=False)

    from streamlit.testing.v1 import AppTest

    app = AppTest.from_file(str(ROOT / 'app.py'), default_timeout=60).run()
    assert len(app.exception) == 0
    assert [tab.label for tab in app.tabs] == ['Batch (CSV snapshots)', 'Live replay (Athena)']
    assert len(app.selectbox[0].options) == 128
    assert 'FOOTBALL_SUFFIX' in app.info[0].value
