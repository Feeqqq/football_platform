select event_id, xg
from {{ ref('fact_shots') }}
where xg < 0 or xg > 1