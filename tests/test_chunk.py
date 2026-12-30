import pytest

from edgar_pipeline.chunk import chunk_sections, chunk_text


def test_chunk_text_window_and_overlap():
    text = " ".join(f"w{i}" for i in range(1000))
    chunks = chunk_text(text, size=300, overlap=50)
    assert len(chunks) == 4
    assert all(len(c.split()) <= 300 for c in chunks)
    assert chunks[0].split()[0] == "w0"
    assert chunks[1].split()[0] == "w250"  # 50-word overlap


def test_chunk_sections_keeps_labels():
    out = chunk_sections([("1A", "alpha " * 500)], size=300, overlap=50)
    assert {c["section"] for c in out} == {"1A"}
    assert [c["ord"] for c in out] == list(range(len(out)))


def test_invalid_overlap_raises():
    with pytest.raises(ValueError):
        chunk_text("a b c", size=10, overlap=10)
