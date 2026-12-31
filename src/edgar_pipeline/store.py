"""SQLite store for local development. Production mapping: BigQuery tables plus a vector index (or pgvector)."""
import sqlite3
from pathlib import Path

import numpy as np

SCHEMA = """
CREATE TABLE IF NOT EXISTS filings (
    accession   TEXT PRIMARY KEY,
    ticker      TEXT NOT NULL,
    cik         INTEGER NOT NULL,
    company     TEXT,
    form        TEXT NOT NULL,
    filing_date TEXT NOT NULL,
    raw_path    TEXT,
    loaded_at   TEXT DEFAULT CURRENT_TIMESTAMP
);
CREATE TABLE IF NOT EXISTS chunks (
    chunk_id  TEXT PRIMARY KEY,
    accession TEXT NOT NULL,
    section   TEXT NOT NULL,
    ord       INTEGER NOT NULL,
    text      TEXT NOT NULL,
    embedding BLOB NOT NULL,
    embedder  TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_chunks_accession ON chunks(accession);
"""


class Store:
    def __init__(self, path: str):
        if path != ":memory:":
            Path(path).parent.mkdir(parents=True, exist_ok=True)
        self.conn = sqlite3.connect(path, check_same_thread=False)
        self.conn.executescript(SCHEMA)

    def has_filing(self, accession: str) -> bool:
        return self.conn.execute("SELECT 1 FROM filings WHERE accession = ?", (accession,)).fetchone() is not None

    def upsert_filing(self, meta: dict) -> None:
        keys = ("accession", "ticker", "cik", "company", "form", "filing_date", "raw_path")
        with self.conn:
            self.conn.execute(
                "INSERT OR REPLACE INTO filings (accession, ticker, cik, company, form, filing_date, raw_path) "
                "VALUES (:accession, :ticker, :cik, :company, :form, :filing_date, :raw_path)",
                {k: meta.get(k) for k in keys},
            )

    def replace_chunks(self, accession: str, chunks: list, embedder_name: str) -> None:
        """Idempotent: re-running a filing replaces its chunks rather than duplicating them."""
        with self.conn:
            self.conn.execute("DELETE FROM chunks WHERE accession = ?", (accession,))
            self.conn.executemany(
                "INSERT INTO chunks (chunk_id, accession, section, ord, text, embedding, embedder) "
                "VALUES (?, ?, ?, ?, ?, ?, ?)",
                [
                    (c["chunk_id"], accession, c["section"], c["ord"], c["text"],
                     np.asarray(c["embedding"], dtype=np.float32).tobytes(), embedder_name)
                    for c in chunks
                ],
            )

    def search(self, query_vec: np.ndarray, embedder_name: str, k: int = 5) -> list:
        rows = self.conn.execute(
            "SELECT c.chunk_id, c.section, c.text, c.embedding, f.ticker, f.form, f.filing_date "
            "FROM chunks c JOIN filings f ON f.accession = c.accession WHERE c.embedder = ?",
            (embedder_name,),
        ).fetchall()
        if not rows:
            return []
        matrix = np.stack([np.frombuffer(r[3], dtype=np.float32) for r in rows])
        scores = matrix @ np.asarray(query_vec, dtype=np.float32)
        top = np.argsort(-scores)[:k]
        return [
            {"chunk_id": rows[i][0], "section": rows[i][1], "text": rows[i][2],
             "ticker": rows[i][4], "form": rows[i][5], "filing_date": rows[i][6],
             "score": float(scores[i])}
            for i in top
        ]

    def count(self) -> int:
        return self.conn.execute("SELECT COUNT(*) FROM chunks").fetchone()[0]
