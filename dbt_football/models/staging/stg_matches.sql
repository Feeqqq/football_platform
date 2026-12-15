select
  match_id,
  cast(json_extract_scalar(payload, '$.match_date') as date) as match_date,
  json_extract_scalar(payload, '$.competition.competition_name') as competition_name,
  json_extract_scalar(payload, '$.season.season_name') as season_name,
  json_extract_scalar(payload, '$.competition_stage.name') as stage,
  cast(json_extract_scalar(payload, '$.home_team.home_team_id') as bigint) as home_team_id,
  json_extract_scalar(payload, '$.home_team.home_team_name') as home_team_name,
  cast(json_extract_scalar(payload, '$.away_team.away_team_id') as bigint) as away_team_id,
  json_extract_scalar(payload, '$.away_team.away_team_name') as away_team_name,
  cast(json_extract_scalar(payload, '$.home_score') as bigint) as home_score,
  cast(json_extract_scalar(payload, '$.away_score') as bigint) as away_score
from {{ source('raw', 'matches') }}