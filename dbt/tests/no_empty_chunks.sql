-- Fails if any chunk is suspiciously short (usually a parsing problem).
select chunk_key, n_chars
from {{ ref('stg_chunks') }}
where n_chars < 20
