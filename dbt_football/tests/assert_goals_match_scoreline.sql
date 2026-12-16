-- Team goals must reconcile to the scoreline for every match.
-- fact_match_team.goals excludes penalty shootouts and includes own goals,
-- so it is comparable with dim_match.home_score + away_score (90/120 min).
select m.match_id
from {{ ref('dim_match') }} m
left join (
  select match_id, sum(goals) as goals
  from {{ ref('fact_match_team') }}
  group by 1
) f on m.match_id = f.match_id
where coalesce(f.goals, -1) <> m.home_score + m.away_score
