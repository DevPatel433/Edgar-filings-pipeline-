select
    concat(accession, ':', section, ':', cast(ord as string)) as chunk_key,
    accession,
    ticker,
    section,
    ord,
    text,
    length(text) as n_chars
from {{ source('edgar', 'chunks') }}
