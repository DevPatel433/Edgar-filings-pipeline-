def chunk_text(text: str, size: int = 300, overlap: int = 50) -> list:
    """Word-window chunking with overlap."""
    if size <= overlap:
        raise ValueError("size must be greater than overlap")
    words = text.split()
    step = size - overlap
    chunks = []
    for start in range(0, len(words), step):
        chunks.append(" ".join(words[start:start + size]))
        if start + size >= len(words):
            break
    return chunks


def chunk_sections(sections: list, size: int = 300, overlap: int = 50) -> list:
    return [
        {"section": name, "ord": i, "text": piece}
        for name, body in sections
        for i, piece in enumerate(chunk_text(body, size, overlap))
    ]
