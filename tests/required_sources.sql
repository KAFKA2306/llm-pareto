with expected as (select unnest(['modelsdev','openrouter']) as source)
select source from expected where source not in (select source from {{ ref('stg_snapshots__sources') }})

union all
select source from {{ ref('stg_snapshots__sources') }}
where format='json' and (payload is null or actual_sha256 is distinct from sha256)

-- A successful fetch with no usable prices is a failed data contract.
union all
select source from expected where source not in (select source from {{ ref('offers') }})
