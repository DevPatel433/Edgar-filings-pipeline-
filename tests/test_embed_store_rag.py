import numpy as np

from edgar_pipeline.embed import HashingEmbedder
from edgar_pipeline.indexer import index_filing_html
from edgar_pipeline.rag import RagService
from edgar_pipeline.store import Store


def _filing(topic_sentence: str) -> str:
    body = " ".join([topic_sentence] * 40)
    return f"<html><body><p>Item 1A. Risk Factors</p><p>{body}</p></body></html>"


def test_hashing_embedder_is_normalised_and_deterministic():
    emb = HashingEmbedder(dim=64)
    a = emb.embed(["semiconductor lithography capacity"])[0]
    b = emb.embed(["semiconductor lithography capacity"])[0]
    assert np.allclose(a, b)
    assert abs(np.linalg.norm(a) - 1.0) < 1e-5


def test_index_is_idempotent_and_retrieval_finds_right_company():
    store = Store(":memory:")
    emb = HashingEmbedder(dim=256)
    chip = {"accession": "0000000001-24-000001", "ticker": "CHIP", "cik": 1, "company": "Chip Co",
            "form": "10-K", "filing_date": "2024-02-01", "raw_path": "x"}
    shop = {"accession": "0000000002-24-000001", "ticker": "SHOP", "cik": 2, "company": "Shop Co",
            "form": "10-K", "filing_date": "2024-02-02", "raw_path": "x"}
    index_filing_html(_filing("semiconductor lithography wafer fabrication yield"), chip, store, emb)
    index_filing_html(_filing("grocery stores perishable inventory shelf"), shop, store, emb)
    n_before = store.count()
    index_filing_html(_filing("semiconductor lithography wafer fabrication yield"), chip, store, emb)
    assert store.count() == n_before  # re-indexing does not duplicate

    result = RagService(store, emb).ask("lithography wafer yield risks", k=2)
    assert result["citations"][0]["ticker"] == "CHIP"
    assert result["citations"][0]["section"] == "1A"
    assert result["passages"]  # extractive mode when no API key is set
