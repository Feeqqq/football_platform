with teams as (
  select match_id, home_team_id as team_id, home_team_name as team_name
  from {{ ref('dim_match') }}
  union all
  select match_id, away_team_id as team_id, away_team_name as team_name
  from {{ ref('dim_match') }}
),

agg as (
  select
    match_id,
    team_id,
    count_if(event_type = 'Shot' and not is_shootout) as shots,
    sum(case when event_type = 'Shot' and not is_shootout then xg end) as total_xg,
    count_if(event_type = 'Shot' and shot_outcome = 'Goal' and not is_shootout) as goals_from_shots,
    count_if(event_type = 'Own Goal For') as own_goals_for
  from {{ ref('stg_events') }}
  where event_type in ('Shot', 'Own Goal For')
  group by 1, 2
)

select
  t.match_id,
  t.team_id,
  t.team_name,
  coalesce(a.shots, 0) as shots,
  coalesce(a.total_xg, 0) as total_xg,
  coalesce(a.goals_from_shots, 0) as goals_from_shots,
  coalesce(a.own_goals_for, 0) as own_goals_for,
  coalesce(a.goals_from_shots, 0) + coalesce(a.own_goals_for, 0) as goals
from teams t
left join agg a
  on t.match_id = a.match_id
 and t.team_id = a.team_id
