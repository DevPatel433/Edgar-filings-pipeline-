from .chunk import chunk_sections
from .parse import html_to_text, split_sections


def index_filing_html(html: str, meta: dict, store, embedder, chunk_size: int = 300, overlap: int = 50) -> int:
    """Parse -> section -> chunk -> embed -> store. Returns the number of chunks written."""
    sections = split_sections(html_to_text(html))
    chunks = chunk_sections(sections, chunk_size, overlap)
    if chunks:
        vectors = embedder.embed([c["text"] for c in chunks])
        for c, vec in zip(chunks, vectors):
            c["chunk_id"] = f"{meta['accession']}:{c['section']}:{c['ord']}"
            c["embedding"] = vec
    store.upsert_filing(meta)
    store.replace_chunks(meta["accession"], chunks, embedder.name)
    return len(chunks)
