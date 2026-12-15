select match_id, count(distinct team_id) as n_teams
from {{ ref('stg_events') }}
where team_id is not null
group by match_id
having count(distinct team_id) <> 2