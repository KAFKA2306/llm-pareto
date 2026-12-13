-- Separate 2D frontiers: input, output, cached input. Unknown cache prices are excluded, not zero.
with points as (
  {% for axis in ['input_usd_mtok','output_usd_mtok','cached_input_usd_mtok','cache_write_usd_mtok'] %}
  select *, '{{ axis }}' as axis, {{ axis }} as price from {{ ref('comparable_offers') }} where {{ axis }} is not null
  {% if not loop.last %}union all{% endif %}
  {% endfor %}
)
select a.* from points a where not exists (
  select 1 from points b where b.axis=a.axis and b.metric=a.metric
    and b.benchmark_version=a.benchmark_version and b.benchmark_source=a.benchmark_source
    and b.source=a.source and b.tariff=a.tariff
    and b.score>=a.score and b.price<=a.price and (b.score>a.score or b.price<a.price)
)
