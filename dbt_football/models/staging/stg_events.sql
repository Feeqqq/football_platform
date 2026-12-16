select
  event_id,
  match_id,
  cast(json_extract_scalar(payload, '$.index') as bigint)   as event_index,
  cast(json_extract_scalar(payload, '$.period') as bigint)  as period,
  cast(json_extract_scalar(payload, '$.minute') as bigint)  as minute,
  cast(json_extract_scalar(payload, '$.second') as bigint)  as second,
  json_extract_scalar(payload, '$.type.name')               as event_type,
  cast(json_extract_scalar(payload, '$.team.id') as bigint) as team_id,
  json_extract_scalar(payload, '$.team.name')               as team_name,
  cast(json_extract_scalar(payload, '$.player.id') as bigint) as player_id,
  json_extract_scalar(payload, '$.player.name')             as player_name,
  cast(json_extract_scalar(payload, '$.location[0]') as double) as x,
  cast(json_extract_scalar(payload, '$.location[1]') as double) as y,
  cast(json_extract_scalar(payload, '$.shot.statsbomb_xg') as double) as xg,
  json_extract_scalar(payload, '$.shot.outcome.name')       as shot_outcome,
  cast(json_extract_scalar(payload, '$.period') as bigint) = 5 as is_shootout
from {{ source('raw', 'events') }}