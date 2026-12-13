with aa as ({{ records('artificial_analysis','$.data') }}),
tracker as ({{ records('tracker_results','$.results') }}),
api as ({{ records('api_price_index','$.models') }}),
orows as ({{ records('openrouter','$.data') }}),
all_scores as (
    select source, {{ j('record','$.id') }} as source_model_id,
      {{ j('record','$.name') }} as model_name, ev.key as metric,
      {{ j('payload','$.intelligence_index_version') }} as benchmark_version,
      try_cast(ev.value as double) as score, null::varchar as benchmark_date,
      url as evidence_url, retrieved_at, license, record as conditions,
      'published_index' as scope
    from aa, lateral json_each(record,'$.evaluations') ev
    where ev.key = 'artificial_analysis_intelligence_index'
    union all
    select source, {{ j('record','$.system') }}, {{ j('record','$.system') }},
      {{ j('payload','$.benchmark') }}, null, {{ num('record','$.value') }},
      {{ j('record','$.date') }}, {{ j('record','$.source.url') }}, retrieved_at, license,
      record, 'unverified_comparability'
    from tracker
    union all
    -- ECI is attached by the source; compare only within this one collection snapshot.
    select source, {{ j('record','$.id') }}, {{ j('record','$.name') }},
      'epoch_capabilities_index', cast(retrieved_at as varchar), {{ num('record','$.intelligence.score') }},
      null, 'https://apipriceindex.com/methodology/', retrieved_at, license, record, 'source_curated_index'
    from api
    union all
    -- OpenRouter supplies both price and benchmark under the same native model ID.
    -- Scope to model (not agent/builder) arenas, one category and one snapshot.
    select source, {{ j('record','$.id') }}, {{ j('record','$.name') }},
      'design_arena_elo:' || {{ j('ev.value','$.category') }},
      cast(retrieved_at as varchar), {{ num('ev.value','$.elo') }},
      null, url, retrieved_at, license, ev.value, 'source_curated_index'
    from orows, lateral json_each(record,'$.benchmarks.design_arena') ev
    where {{ j('ev.value','$.arena') }} = 'models'
      and nullif({{ j('ev.value','$.category') }}, '') is not null
    {% for arena,metric in [('arena_text','rating'),('arena_agent','score')] %}
    {% if var(arena,false) %}
    union all
    select '{{ arena }}', a.model_name, a.model_name, a.category,
      null, a.{{ metric }}, cast(a.leaderboard_publish_date as varchar), r.url,
      r.retrieved_at, r.license, to_json(a), 'unverified_comparability'
    from read_parquet('{{ var(arena ~ "_path") }}') a
    cross join (select * from {{ ref('stg_snapshots__sources') }} where source='{{ arena }}') r
    {% endif %}
    {% endfor %}
)
select * from all_scores where score is not null and isfinite(score) and source_model_id is not null
