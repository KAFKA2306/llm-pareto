-- Strict 3-dimensional Pareto dominance. Equal points survive. No blended price.
select a.* from {{ ref('comparable_offers') }} a
where not exists (
    select 1 from {{ ref('comparable_offers') }} b
    where b.metric = a.metric and b.benchmark_version = a.benchmark_version
      and b.benchmark_source = a.benchmark_source and b.source = a.source and b.tariff = a.tariff
      and b.score >= a.score
      and b.input_usd_mtok <= a.input_usd_mtok and b.output_usd_mtok <= a.output_usd_mtok
      and (b.score > a.score or b.input_usd_mtok < a.input_usd_mtok or b.output_usd_mtok < a.output_usd_mtok)
)
