from app.services.ingest import chunk_pages, clean


def test_clean_rejoins_hyphenation():
    assert clean("exam-\nple  text") == "example text"


def test_chunk_drops_tiny_and_keeps_page():
    long = " ".join(f"w{i}" for i in range(800))
    chunks = chunk_pages([(1, "page number 1"), (2, long)])
    assert chunks and all(page == 2 for page, _ in chunks)
