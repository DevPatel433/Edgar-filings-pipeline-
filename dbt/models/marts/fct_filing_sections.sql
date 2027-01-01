select
    accession,
    ticker,
    section,
    count(*)     as n_chunks,
    sum(n_chars) as n_chars
from {{ ref('stg_chunks') }}
group by 1, 2, 3
