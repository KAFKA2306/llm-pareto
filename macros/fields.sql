{% macro j(obj, path) %}json_extract_string({{ obj }}, '{{ path }}'){% endmacro %}
{% macro num(obj, path) %}try_cast({{ j(obj,path) }} as decimal(38,12)){% endmacro %}
{% macro records(source, path) %}
select r.*, e.key as source_key, e.value as record
from {{ ref('stg_snapshots__sources') }} r, lateral json_each(r.payload, '{{ path }}') e
where r.source = '{{ source }}'
{% endmacro %}
