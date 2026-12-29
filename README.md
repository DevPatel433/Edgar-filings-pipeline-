# EDGAR Filings Pipeline

A small financial document pipeline over SEC EDGAR filings (10-K, 10-Q, 8-K). It ingests filings in batch and from the live feed, parses them into Item-level sections, chunks and embeds them, and serves a retrieval API that answers questions with source citations.

## Architecture

```
EDGAR submissions API ─┐                       ┌─> Parquet (Spark) ─> BigQuery ─> dbt marts
EDGAR Atom feed (poll)─┼─> raw HTML (GCS) ─┬───┘
                       │                   └─> parse -> sections -> chunks -> embeddings
backfill (batch)  ─────┘                                  │
                                                          v
                                    vector index (local SQLite here; BigQuery/pgvector in prod)
                                                          │
                                  Cloud Run API: GET /health, POST /ask  (citations, optional LLM)
```

## Layout

| Path | What it is |
|---|---|
| `src/edgar_pipeline/edgar_client.py` | SEC client: required User-Agent, 8 req/s throttle, retries with backoff |
| `src/edgar_pipeline/ingest.py` | `backfill` (batch) and `poll` (stream); both skip filings already loaded |
| `src/edgar_pipeline/parse.py`, `chunk.py` | HTML to text, Item splitting (drops table of contents), word-window chunking |
| `src/edgar_pipeline/embed.py` | Dependency-free hashing embedder, or any sentence-transformers model |
| `src/edgar_pipeline/store.py` | Idempotent store and similarity search (local SQLite) |
| `src/edgar_pipeline/rag.py` | Retrieval with citations; Claude synthesis when `ANTHROPIC_API_KEY` is set; optional Langfuse trace |
| `src/edgar_pipeline/api.py`, `cli.py` | FastAPI service and command-line entry points |
| `spark/chunk_batch.py` | PySpark job that turns raw filings into Parquet chunks |
| `dbt/` | Staging and mart models on the curated chunks, with schema and data tests |
| `infra/terraform/` | GCS bucket, BigQuery dataset, service account, Cloud Run service and job, Cloud Scheduler |
| `.github/workflows/ci.yml` | Lint and test, Terraform validate, dbt parse, deploy on merge to main |
| `evals/` | 10-question seed set and a retrieval hit-rate runner |

## Running locally

```bash
pip install -e ".[dev]"
export SEC_USER_AGENT="Your Name you@example.com"   # SEC requires a real contact
export WATCHLIST="AAPL,MSFT"
python -m edgar_pipeline.cli backfill --max-per-company 3
python -m edgar_pipeline.cli poll
python -m edgar_pipeline.cli ask "What supply chain risks does the company disclose?"
uvicorn edgar_pipeline.api:app --reload
pytest -q
```

Set `EMBED_MODEL=sentence-transformers/all-MiniLM-L6-v2` (with the `st` extra) for semantic retrieval. The default `hashing` embedder is a lexical baseline with no model download.

## Batch and stream

- **Batch:** `backfill` pulls each company's recent filings from `data.sec.gov/submissions`. Spark (`spark/chunk_batch.py`) processes the raw files at scale.
- **Stream:** `poll` reads the SEC's latest-filings Atom feeds and ingests anything new for watched companies. Schedule it with Cloud Scheduler (see Terraform).

Both paths are idempotent: a re-run skips filings already stored and replaces chunks rather than duplicating them.

## Evaluation

```bash
python evals/run_eval.py evals/questions.jsonl --k 5
```

This reports hit rate at k, where a hit means a top-k citation matches the expected ticker and Item. The seed set has 10 questions. Expand it to about 50 by writing questions against filings you have actually read, because the expected sections are assumptions until checked against the source documents.

## Cost estimate (per month, rough)

- Cloud Run (API and poll job): under $5 at low traffic
- Cloud Storage for raw filings: under $1 for 30 companies
- BigQuery storage and queries: under $5 at this scale
- Embeddings: free with the hashing embedder; a hosted embedding API adds per-token cost
- LLM synthesis (optional): a few dollars at low query volume

## Known limits and what I would change at scale

- The local store is SQLite. Cloud Run's filesystem is ephemeral, so production should use BigQuery vector search or pgvector on Cloud SQL, not the local file.
- Similarity search loads all vectors into memory. That is fine for thousands of chunks, not millions.
- Section splitting uses Item headings. Filings with unusual formatting may fall back to one full-document chunk. The "FULL" label shows when this happens.
- The Atom feed regex in `ingest.py` extracts accession numbers from archive links. Check it against a live feed before relying on the stream path.
- Langfuse tracing follows the v2 Python SDK. Update it if you use v3.
- Spark is included for the batch path, but the local pipeline runs without it. Run it on Dataproc or a local Spark install.
- Add a Terraform remote state backend (GCS) before running `apply` from CI.
