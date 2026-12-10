from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.api.quizzes import get_quiz, qdict
from app.db import get_db
from app.models import Attempt, Question
from app.services import mastery

router = APIRouter(tags=["student"])


class Submit(BaseModel):
    student: str
    answers: dict[int, int]  # question_id -> chosen option index


def approved(quiz) -> list[Question]:
    if quiz.status != "final":
        raise HTTPException(409, "quiz is not published")
    return [q for q in quiz.questions if q.review_status == "approved"]


@router.get("/quizzes/{quiz_id}/take")
def take(quiz_id: int, db: Session = Depends(get_db)):
    quiz = get_quiz(db, quiz_id)
    return {"id": quiz.id, "title": quiz.title, "questions": [qdict(q, db, answer=False) for q in approved(quiz)]}


def grade(db: Session, student: str, qs: list[Question], answers: dict[int, int]) -> dict:
    results = []
    for q in qs:
        ok = answers.get(q.id) == q.answer_index
        mastery.update(db, student, q.topic, ok)
        results.append({"question_id": q.id, "correct": ok, "answer_index": q.answer_index, "explanation": q.explanation})
    db.flush()
    return {"score": sum(r["correct"] for r in results) / max(len(results), 1), "results": results}


@router.post("/quizzes/{quiz_id}/attempts")
def submit(quiz_id: int, body: Submit, db: Session = Depends(get_db)):
    qs = approved(get_quiz(db, quiz_id))
    out = grade(db, body.student, qs, body.answers)
    db.add(Attempt(quiz_id=quiz_id, student=body.student, score=out["score"], answers=body.answers))
    db.commit()
    return out | {"gaps": mastery.gaps(db, body.student)}


@router.get("/students/{student}/gaps")
def gaps(student: str, db: Session = Depends(get_db)):
    return mastery.gaps(db, student)


@router.get("/students/{student}/practice")
def practice(student: str, k: int = 5, db: Session = Depends(get_db)):
    return [qdict(q, db, answer=False) for q in mastery.practice(db, student, k)]


@router.post("/students/{student}/practice")
def submit_practice(student: str, body: Submit, db: Session = Depends(get_db)):
    qs = [q for q in db.query(Question).filter(Question.id.in_(body.answers)) if q.review_status == "approved"]
    out = grade(db, student, qs, body.answers)
    db.commit()
    return out | {"gaps": mastery.gaps(db, student)}
