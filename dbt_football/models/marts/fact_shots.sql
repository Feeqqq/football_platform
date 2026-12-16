select
  event_id, match_id, team_id, team_name, player_id, player_name,
  period, minute, second, x, y, xg, shot_outcome, is_shootout
from {{ ref('stg_events') }}
where event_type = 'Shot'