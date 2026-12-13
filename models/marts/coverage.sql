-- Raw-only sources remain visible and cannot silently masquerade as integrated observations.
with raw as (select source, count(*) as payloads, max(retrieved_at) as observed_at from {{ ref('stg_snapshots__sources') }} group by 1),
prices as (select source,count(*) as price_rows from {{ ref('offers') }} group by 1),
scores as (select source,count(*) as score_rows from {{ ref('benchmarks') }} group by 1)
select raw.*, coalesce(price_rows,0) as price_rows, coalesce(score_rows,0) as score_rows
from raw left join prices using(source) left join scores using(source)
