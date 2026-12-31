"""Batch backfill and streaming poll of EDGAR filings. Both paths are idempotent."""
import logging
import re
from pathlib import Path

from .indexer import index_filing_html

log = logging.getLogger(__name__)

# Archive links look like /Archives/edgar/data/<cik>/<18-digit accession without dashes>/
ACCESSION_RE = re.compile(r"/Archives/edgar/data/(\d+)/(\d{18})/")


def _with_dashes(acc_nodash: str) -> str:
    return f"{acc_nodash[:10]}-{acc_nodash[10:12]}-{acc_nodash[12:]}"


def ingest_one(client, store, embedder, meta: dict, raw_dir: str, chunk_size: int = 300, overlap: int = 50) -> int:
    html = client.fetch_document(meta)
    path = Path(raw_dir) / meta["ticker"] / f"{meta['accession']}.html"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(html, encoding="utf-8")
    meta["raw_path"] = str(path)
    n = index_filing_html(html, meta, store, embedder, chunk_size, overlap)
    log.info("filing indexed", extra={"ticker": meta["ticker"], "form": meta["form"],
                                       "accession": meta["accession"], "chunks": n})
    return n


def backfill(client, store, embedder, tickers, forms, raw_dir, max_per_company=None,
             chunk_size=300, overlap=50) -> int:
    cmap = client.ticker_map()
    total = 0
    for ticker in tickers:
        cik = cmap.get(ticker.upper())
        if cik is None:
            log.warning("unknown ticker", extra={"ticker": ticker})
            continue
        done = 0
        for meta in client.recent_filings(cik, forms):
            if store.has_filing(meta["accession"]):
                continue
            meta["ticker"] = ticker.upper()
            ingest_one(client, store, embedder, meta, raw_dir, chunk_size, overlap)
            total += 1
            done += 1
            if max_per_company and done >= max_per_company:
                break
    return total


def poll(client, store, embedder, tickers, forms, raw_dir, chunk_size=300, overlap=50) -> int:
    """Stream mode: read the latest-filings Atom feeds and ingest anything new for tracked companies."""
    cmap = client.ticker_map()
    cik_to_ticker = {cmap[t.upper()]: t.upper() for t in tickers if t.upper() in cmap}
    feed = "".join(client.latest_atom(form) for form in forms)

    new_by_cik = {}
    for cik_s, acc_nodash in ACCESSION_RE.findall(feed):
        cik = int(cik_s)
        if cik in cik_to_ticker:
            new_by_cik.setdefault(cik, set()).add(acc_nodash)

    total = 0
    for cik, accs in new_by_cik.items():
        for meta in client.recent_filings(cik, forms):
            if meta["accession"].replace("-", "") in accs and not store.has_filing(meta["accession"]):
                meta["ticker"] = cik_to_ticker[cik]
                ingest_one(client, store, embedder, meta, raw_dir, chunk_size, overlap)
                total += 1
    log.info("poll complete", extra={"new_filings": total})
    return total
