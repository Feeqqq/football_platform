select
  match_id,
  team_id,
  team_name,
  count(*)                        as shots,
  sum(xg)                         as total_xg,
  count_if(shot_outcome = 'Goal') as goals
from {{ ref('stg_events') }}
where event_type = 'Shot'
group by 1, 2, 3