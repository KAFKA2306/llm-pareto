select source,source_model_id from {{ ref('model_aliases') }}
where source <> '__sentinel__' group by 1,2 having count(*) > 1
