import re

import fitz  # PyMuPDF

from app.config import settings


def extract_pages(data: bytes, filename: str) -> list[tuple[int, str]]:
    if filename.lower().endswith(".pdf"):
        with fitz.open(stream=data, filetype="pdf") as pdf:
            return [(i + 1, page.get_text()) for i, page in enumerate(pdf)]
    return [(1, data.decode("utf-8", errors="ignore"))]


def clean(text: str) -> str:
    text = re.sub(r"-\n(\w)", r"\1", text)  # rejoin hyphenated line breaks
    return re.sub(r"\s+", " ", text).strip()


def chunk_pages(pages: list[tuple[int, str]]) -> list[tuple[int, str]]:
    size, step = settings.chunk_words, settings.chunk_words - settings.chunk_overlap
    out = []
    for page, text in pages:
        words = clean(text).split()
        for start in range(0, max(len(words), 1), step):
            piece = words[start : start + size]
            if len(piece) >= 30:  # drop tiny fragments (headers, page numbers)
                out.append((page, " ".join(piece)))
    return out
