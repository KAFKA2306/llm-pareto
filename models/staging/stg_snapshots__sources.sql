with manifest as (
    select * from read_json('data/latest.ndjson', format='newline_delimited', columns={
        source:'VARCHAR', url:'VARCHAR', retrieved_at:'TIMESTAMPTZ', sha256:'VARCHAR',
        license:'VARCHAR', terms_url:'VARCHAR', format:'VARCHAR', path:'VARCHAR'
    })
), originals as (
    select filename, content::json as payload, sha256(content) as actual_sha256
    from read_text([{% for path in var('json_paths', ['data/fixture.json']) %}'{{ path | replace("'", "''") }}'{% if not loop.last %}, {% endif %}{% endfor %}])
)
select m.*, o.payload, o.actual_sha256
from manifest m left join originals o on m.path=o.filename
