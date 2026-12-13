select * from {{ ref('offers') }} where input_usd_mtok < 0 or output_usd_mtok < 0 or source_model_id is null
