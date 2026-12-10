from functools import lru_cache

from qdrant_client import QdrantClient, models
from sentence_transformers import SentenceTransformer

from app.config import settings

COLLECTION = "chunks"


@lru_cache
def _model() -> SentenceTransformer:
    return SentenceTransformer(settings.embed_model)


@lru_cache
def _qdrant() -> QdrantClient:
    client = QdrantClient(path=settings.qdrant_path)  # local mode, no Docker
    if not client.collection_exists(COLLECTION):
        client.create_collection(
            COLLECTION,
            vectors_config=models.VectorParams(size=_model().get_sentence_embedding_dimension(), distance=models.Distance.COSINE),
        )
    return client


def embed(texts: list[str]) -> list[list[float]]:
    return _model().encode(texts, normalize_embeddings=True).tolist()


def index_chunks(chunks: list) -> None:
    vectors = embed([c.text for c in chunks])
    _qdrant().upsert(
        COLLECTION,
        [
            models.PointStruct(id=c.id, vector=v, payload={"document_id": c.document_id, "page": c.page})
            for c, v in zip(chunks, vectors)
        ],
    )


def retrieve(query: str, document_id: int, k: int = 5) -> list[tuple[int, float]]:
    """Return (chunk_id, score) pairs for the document, best first."""
    hits = _qdrant().query_points(
        COLLECTION,
        query=embed([query])[0],
        query_filter=models.Filter(
            must=[models.FieldCondition(key="document_id", match=models.MatchValue(value=document_id))]
        ),
        limit=k,
    ).points
    return [(h.id, h.score) for h in hits]
