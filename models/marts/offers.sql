-- All prices are USD per 1M text tokens. No coalesce-to-zero, no guessed offer identity.
with md as (
    select r.*, p.key as provider, m.key as id, m.value as record
    from {{ ref('stg_snapshots__sources') }} r, lateral json_each(r.payload) p,
    lateral json_each(p.value, '$.models') m where r.source = 'modelsdev'
), orows as ({{ records('openrouter','$.data') }}),
lt as ({{ records('litellm','$') }}),
api as ({{ records('api_price_index','$.models') }}),
aa as ({{ records('artificial_analysis','$.data') }}),
sp as ({{ records('llm_prices','$.prices') }}),
all_offers as (
    select source, provider || '/' || id as source_model_id, provider,
        {{ j('record','$.name') }} as model_name,
        {{ num('record','$.cost.input') }} as input_usd_mtok,
        {{ num('record','$.cost.output') }} as output_usd_mtok,
        {{ num('record','$.cost.cache_read') }} as cached_input_usd_mtok,
        {{ num('record','$.cost.cache_write') }} as cache_write_usd_mtok,
        'catalog' as tariff, null::varchar as verified_at, url, retrieved_at, license, record
    from md where json_contains(json_extract(record,'$.modalities.output'), '"text"'::json)
    union all
    select source, {{ j('record','$.id') }}, 'openrouter', {{ j('record','$.name') }},
        {{ num('record','$.pricing.prompt') }} * 1000000,
        {{ num('record','$.pricing.completion') }} * 1000000,
        {{ num('record','$.pricing.input_cache_read') }} * 1000000,
        {{ num('record','$.pricing.input_cache_write') }} * 1000000,
        case
          when ends_with({{ j('record','$.id') }}, ':free') or
            ({{ num('record','$.pricing.prompt') }} = 0 and {{ num('record','$.pricing.completion') }} = 0)
            then 'marketplace_zero_price'
          when contains({{ j('record','$.id') }}, ':') then 'marketplace_variant:' || split_part({{ j('record','$.id') }}, ':', 2)
          else 'marketplace_listing'
        end, null, url, retrieved_at, license, record
    from orows where json_contains(json_extract(record,'$.architecture.output_modalities'), '"text"'::json)
    union all
    select source, source_key, {{ j('record','$.litellm_provider') }}, source_key,
        {{ num('record','$.input_cost_per_token') }} * 1000000,
        {{ num('record','$.output_cost_per_token') }} * 1000000,
        {{ num('record','$.cache_read_input_token_cost') }} * 1000000,
        {{ num('record','$.cache_creation_input_token_cost') }} * 1000000,
        'catalog', null, url, retrieved_at, license, record
    from lt where {{ j('record','$.mode') }} = 'chat'
    union all
    select source, {{ j('record','$.id') }}, {{ j('record','$.provider.id') }}, {{ j('record','$.name') }},
        {{ num('record','$.pricing.input_per_mtok') }}, {{ num('record','$.pricing.output_per_mtok') }},
        {{ num('record','$.pricing.cached_input_per_mtok') }}, null,
        {{ j('record','$.pricing.tier') }}, {{ j('record','$.pricing.verified_at') }},
        coalesce({{ j('record','$.pricing.source_url') }},url), retrieved_at, license, record
    from api where {{ j('record','$.pricing.currency') }} = 'USD'
      and {{ j('record','$.pricing.not_listed_at_source_since') }} is null
    union all
    select source, {{ j('record','$.id') }}, null, {{ j('record','$.name') }},
        {{ num('record','$.pricing.price_1m_input_tokens') }}, {{ num('record','$.pricing.price_1m_output_tokens') }},
        {{ num('record','$.pricing.price_1m_cache_hit_tokens') }}, {{ num('record','$.pricing.price_1m_cache_write_tokens') }},
        'benchmark_source_quote', null, url, retrieved_at, license, record
    from aa
    union all
    select source, {{ j('record','$.id') }}, {{ j('record','$.vendor') }}, {{ j('record','$.name') }},
        {{ num('record','$.input') }}, {{ num('record','$.output') }}, {{ num('record','$.input_cached') }}, null,
        'catalog', {{ j('payload','$.updated_at') }}, url, retrieved_at, license, record
    from sp
)
select * exclude(record) from all_offers where source_model_id is not null
  and input_usd_mtok >= 0 and output_usd_mtok >= 0
  and (cached_input_usd_mtok is null or cached_input_usd_mtok >= 0)
  and (cache_write_usd_mtok is null or cache_write_usd_mtok >= 0)
