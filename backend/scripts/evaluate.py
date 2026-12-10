"""Evaluation report from the DB: validation rates, coverage, distributions, faculty accept/edit/reject rates.

Usage: .venv/bin/python scripts/evaluate.py [quiz_id ...]   (default: all quizzes)
Hand-graded gate CSVs are scored separately: quality_gate.py --score FILE
"""
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app.db import SessionLocal  # noqa: E402
from app.models import Chunk, Question, Quiz, ReviewEvent  # noqa: E402


def pct(n: int, d: int) -> str:
    return f"{n / d:.0%}" if d else "n/a"


def main(ids: list[int]) -> None:
    with SessionLocal() as db:
        quizzes = [q for q in db.query(Quiz) if not ids or q.id in ids]
        for quiz in quizzes:
            qs: list[Question] = quiz.questions
            n = len(qs)
            events = Counter(e.action for e in db.query(ReviewEvent).filter(ReviewEvent.question_id.in_([q.id for q in qs])))
            doc_chunks = db.query(Chunk).filter_by(document_id=quiz.document_id).count()
            print(f"\n== quiz {quiz.id} '{quiz.title}' ({quiz.status}) n={n}")
            for flag in ["source_grounded", "answer_verified", "distractors_checked"]:
                print(f"  {flag}: {pct(sum(getattr(q, flag) for q in qs), n)}")
            print(f"  coverage: {len({q.chunk_id for q in qs})}/{doc_chunks} chunks, {len({q.topic for q in qs})} topics")
            print(f"  duplicate stems: {n - len({q.stem for q in qs})}")
            print(f"  bloom: {dict(Counter(q.bloom_level for q in qs))}  difficulty: {dict(Counter(q.difficulty for q in qs))}")
            rev = max(events["approve"] + events["reject"], 1)
            print(f"  faculty: approve {pct(events['approve'], rev)}, reject {pct(events['reject'], rev)}, "
                  f"edited {events['edit']} of {n} (edit rate {pct(events['edit'], n)})")
    print("\nInter-rater: have a 2nd reviewer grade the same gate CSV and compare grade_accept columns (Cohen's kappa).")


if __name__ == "__main__":
    main([int(a) for a in sys.argv[1:]])
