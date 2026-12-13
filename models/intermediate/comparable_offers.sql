-- No fuzzy matching. Use source-native exact IDs, or a reviewed evidence-backed alias.
with identities as (
    select source, source_model_id, model_variant_id, evidence_url
    from {{ ref('model_aliases') }} where source <> '__sentinel__'
), b as (
    select b.*, coalesce(i.model_variant_id, b.source || ':' || b.source_model_id) as variant_id,
      i.evidence_url as score_alias_evidence
    from {{ ref('benchmarks') }} b left join identities i using (source,source_model_id)
    where b.scope in ('published_index','source_curated_index') and b.benchmark_version is not null
), o as (
    select o.*, coalesce(i.model_variant_id, o.source || ':' || o.source_model_id) as variant_id,
      i.evidence_url as price_alias_evidence
    from {{ ref('offers') }} o left join identities i using (source,source_model_id)
    where o.tariff is not null
)
select o.variant_id, o.source, o.source_model_id, o.model_name, o.provider, o.tariff,
       o.input_usd_mtok, o.output_usd_mtok, o.cached_input_usd_mtok, o.cache_write_usd_mtok,
       b.source as benchmark_source, b.metric, b.benchmark_version, b.score,
       b.evidence_url as score_url, o.url as price_url,
       o.retrieved_at as price_observed_at, b.retrieved_at as score_observed_at,
       o.price_alias_evidence, b.score_alias_evidence
from o join b on o.variant_id=b.variant_id
where (o.source=b.source and o.source_model_id=b.source_model_id)
   or (o.price_alias_evidence is not null and b.score_alias_evidence is not null)
