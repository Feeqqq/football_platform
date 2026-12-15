select player_id, max(player_name) as player_name
from {{ ref('stg_events') }}
where player_id is not null
group by player_id