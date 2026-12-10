# """Quiz generation job: topic-plan slots across the document, run the graph per slot, persist questions."""
# from functools import lru_cache

# from langgraph.errors import GraphRecursionError
# from sqlalchemy.orm import Session

# from app.agents import steps
# from app.config import settings
# from app.db import SessionLocal
# from app.graph.quiz_graph import build
# from app.models import Chunk, Question, Quiz
# from app.services import retrieval


# @lru_cache
# def _keybert():
#     from keybert import KeyBERT

#     return KeyBERT(model=retrieval._model())


# def topic_of(text: str) -> str:
#     kw = _keybert().extract_keywords(text, keyphrase_ngram_range=(1, 2), stop_words="english", top_n=1)
#     return kw[0][0] if kw else text[:40]


# def plan_slots(chunks: list[Chunk], n: int) -> list[str]:
#     """Spread n slots evenly over the document (coverage); the slot topic is the chunk's top keyphrase."""
#     step = max(len(chunks) / n, 1)
#     return [topic_of(chunks[int(i * step) % len(chunks)].text) for i in range(n)]


# def persist(db: Session, quiz_id: int, r: dict) -> Question:
#     it = r["item"]
#     q = Question(quiz_id=quiz_id, chunk_id=r["chunk_id"], stem=it.stem, options=it.options, answer_index=it.answer_index,
#                  explanation=f"Evidence: {r['evidence'][:300]}", topic=r["topic"], bloom_level=r["bloom"],
#                  difficulty=r["difficulty"], difficulty_why=r["why"], source_grounded=it.source_grounded,
#                  answer_verified=it.answer_verified, distractors_checked=it.distractors_checked)
#     db.add(q)
#     db.commit()
#     return q


# def run_quiz(quiz_id: int, n: int) -> None:
#     with SessionLocal() as db:
#         quiz = db.get(Quiz, quiz_id)
#         try:
#             chunks = db.query(Chunk).filter_by(document_id=quiz.document_id).order_by(Chunk.id).all()
#             texts = {c.id: c.text for c in chunks}
#             pool = [x for c in chunks for x in steps.candidates(c.text)]
#             graph, seen, used = build(), set(), set()
#             for topic in plan_slots(chunks, n):
#                 try:  # each retry is ~3 graph steps; default limit of 25 is too low for max_attempts
#                     out = graph.invoke({"document_id": quiz.document_id, "topic": topic, "texts": texts, "pool": pool, "used": used},
#                                        {"recursion_limit": 4 * settings.max_attempts + 10})
#                 except GraphRecursionError:
#                     continue  # skip this slot, keep the rest of the quiz
#                 r = out.get("result")
#                 if r and r["item"].stem not in seen:  # duplicate-stem guard
#                     seen.add(r["item"].stem)
#                     used.add(steps.norm(r["item"].answer))
#                     persist(db, quiz_id, r)
#             quiz.status = "review"
#         except Exception:  # noqa: BLE001 - surface failure on the quiz row
#             quiz.status = "failed"
#             raise
#         finally:
#             db.commit()


# def revalidate(db: Session, q: Question) -> None:
#     ev = db.get(Chunk, q.chunk_id).text
#     key = q.options[q.answer_index]
#     q.answer_verified, q.source_grounded, _, _ = steps.verify(q.stem, key, ev)

"""Quiz generation job: topic-plan slots across the document, run the graph per slot, persist questions."""
from functools import lru_cache

from langgraph.errors import GraphRecursionError
from sqlalchemy.orm import Session

from app.agents import steps
from app.config import settings
from app.db import SessionLocal
from app.graph.quiz_graph import build
from app.models import Chunk, Question, Quiz
from app.services import retrieval


@lru_cache
def _keybert():
    from keybert import KeyBERT

    return KeyBERT(model=retrieval._model())


def topic_of(text: str) -> str:
    kw = _keybert().extract_keywords(text, keyphrase_ngram_range=(1, 2), stop_words="english", top_n=1)
    return kw[0][0] if kw else text[:40]


def is_prose(text: str) -> bool:
    """Skip title pages, TOCs, indexes, reference lists: need real sentences and few digits."""
    words = text.split()
    if len(words) < 100:
        return False
    sentences = sum(text.count(c) for c in ".!?")
    digits = sum(c.isdigit() for c in text) / len(text)
    return sentences / len(words) >= 1 / 40 and digits < 0.08


def spread(items: list, k: int) -> list:
    step = len(items) / k
    return [items[int(i * step)] for i in range(k)]


def plan_slots(chunks: list[Chunk], n: int) -> list[tuple[int, str]]:
    """Up to 3n candidate slots spread evenly over the prose chunks (coverage); extras backfill failed slots."""
    good = [c for c in chunks if is_prose(c.text)] or chunks
    picked = spread(good, min(len(good), 3 * n)) if len(good) > n else good * (3 * n // len(good) + 1)
    return [(c.id, "") for c in picked[: 3 * n]]


def persist(db: Session, quiz_id: int, r: dict) -> Question:
    it = r["item"]
    q = Question(quiz_id=quiz_id, chunk_id=r["chunk_id"], stem=it.stem, options=it.options, answer_index=it.answer_index,
                 explanation=f"Evidence: {r['evidence'][:300]}", topic=r["topic"], bloom_level=r["bloom"],
                 difficulty=r["difficulty"], difficulty_why=r["why"], source_grounded=it.source_grounded,
                 answer_verified=it.answer_verified, distractors_checked=it.distractors_checked)
    db.add(q)
    db.commit()
    return q


def run_quiz(quiz_id: int, n: int) -> None:
    with SessionLocal() as db:
        quiz = db.get(Quiz, quiz_id)
        try:
            chunks = db.query(Chunk).filter_by(document_id=quiz.document_id).order_by(Chunk.id).all()
            texts = {c.id: c.text for c in chunks}
            prose = [c for c in chunks if is_prose(c.text)] or chunks
            pool = [x for c in spread(prose, min(len(prose), 120)) for x in steps.candidates(c.text)]  # cap spaCy cost on big books
            graph, seen, used = build(), set(), set()
            for chunk_id, _ in plan_slots(chunks, n):
                if len(seen) >= n:
                    break
                try:  # each retry is ~3 graph steps; default limit of 25 is too low for max_attempts
                    out = graph.invoke({"document_id": quiz.document_id, "chunk_id": chunk_id, "topic": topic_of(texts[chunk_id]),
                                        "texts": texts, "pool": pool, "used": used},
                                       {"recursion_limit": 4 * settings.max_attempts + 10})
                except GraphRecursionError:
                    continue  # skip this slot, keep the rest of the quiz
                r = out.get("result")
                if r and r["item"].stem not in seen:  # duplicate-stem guard
                    seen.add(r["item"].stem)
                    used.add(steps.norm(r["item"].answer))
                    persist(db, quiz_id, r)
            quiz.status = "review"
        except Exception:  # noqa: BLE001 - surface failure on the quiz row
            quiz.status = "failed"
            raise
        finally:
            db.commit()


def revalidate(db: Session, q: Question) -> None:
    ev = db.get(Chunk, q.chunk_id).text
    key = q.options[q.answer_index]
    q.answer_verified, q.source_grounded, _, _ = steps.verify(q.stem, key, ev)