from pathlib import Path

from pydantic_settings import BaseSettings

DATA_DIR = Path(__file__).resolve().parents[1] / "data"


class Settings(BaseSettings):
    database_url: str = f"sqlite:///{DATA_DIR / 'examforge.db'}"
    qdrant_path: str = str(DATA_DIR / "qdrant")
    embed_model: str = "sentence-transformers/all-MiniLM-L6-v2"
    chunk_words: int = 350
    chunk_overlap: int = 50
    qg_model: str = "valhalla/t5-small-qg-hl"  # swap for a fine-tuned checkpoint path
    qa_model: str = "distilbert-base-cased-distilled-squad"
    nli_model: str = "cross-encoder/nli-MiniLM2-L6-H768"
    max_attempts: int = 12  # candidate answers tried per slot


settings = Settings()
DATA_DIR.mkdir(exist_ok=True)
