select team_id, max(team_name) as team_name
from {{ ref('stg_events') }}
where team_id is not null
group by team_id