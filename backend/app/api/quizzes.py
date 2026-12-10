from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Response
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.db import get_db
from app.models import Chunk, Document, Question, Quiz, ReviewEvent
from app.services import export, generate

router = APIRouter(tags=["quizzes"])


class NewQuiz(BaseModel):
    document_id: int
    title: str = "Untitled quiz"
    n: int = Field(10, ge=1, le=50)


class Edit(BaseModel):
    stem: str | None = None
    options: list[str] | None = Field(None, min_length=4, max_length=4)
    answer_index: int | None = Field(None, ge=0, le=3)
    topic: str | None = None
    difficulty: str | None = None


def qdict(q: Question, db: Session, answer: bool = True) -> dict:
    d = {"id": q.id, "stem": q.stem, "options": q.options, "topic": q.topic, "bloom": q.bloom_level,
         "difficulty": q.difficulty, "difficulty_why": q.difficulty_why}
    if answer:
        c = db.get(Chunk, q.chunk_id)
        d |= {"answer_index": q.answer_index, "explanation": q.explanation, "review_status": q.review_status,
              "evidence": c.text, "page": c.page,
              "badges": {"source_grounded": q.source_grounded, "answer_verified": q.answer_verified,
                         "distractors_checked": q.distractors_checked, "faculty_reviewed": q.faculty_reviewed}}
    return d


def get_quiz(db: Session, quiz_id: int) -> Quiz:
    quiz = db.get(Quiz, quiz_id)
    if not quiz:
        raise HTTPException(404, "quiz not found")
    return quiz


@router.post("/quizzes")
def create(body: NewQuiz, bg: BackgroundTasks, db: Session = Depends(get_db)):
    if not db.get(Document, body.document_id):
        raise HTTPException(404, "document not found")
    quiz = Quiz(document_id=body.document_id, title=body.title, status="generating")
    db.add(quiz)
    db.commit()
    bg.add_task(generate.run_quiz, quiz.id, body.n)
    return {"id": quiz.id, "status": quiz.status}


@router.get("/quizzes")
def list_quizzes(db: Session = Depends(get_db)):
    return [{"id": q.id, "title": q.title, "status": q.status, "questions": len(q.questions),
             "approved": sum(x.review_status == "approved" for x in q.questions)} for q in db.query(Quiz)]


@router.get("/quizzes/{quiz_id}")
def detail(quiz_id: int, db: Session = Depends(get_db)):
    quiz = get_quiz(db, quiz_id)
    return {"id": quiz.id, "title": quiz.title, "status": quiz.status, "questions": [qdict(q, db) for q in quiz.questions]}


@router.patch("/questions/{qid}")
def edit(qid: int, body: Edit, db: Session = Depends(get_db)):
    q = db.get(Question, qid) or (_ for _ in ()).throw(HTTPException(404, "question not found"))
    for k, v in body.model_dump(exclude_none=True).items():
        setattr(q, k, v)
    db.add(ReviewEvent(question_id=qid, action="edit"))
    db.commit()
    return qdict(q, db)


@router.post("/questions/{qid}/{action}")
def review(qid: int, action: str, db: Session = Depends(get_db)):
    if action not in {"approve", "reject", "revalidate"}:
        raise HTTPException(400, "action must be approve|reject|revalidate")
    q = db.get(Question, qid) or (_ for _ in ()).throw(HTTPException(404, "question not found"))
    if action == "revalidate":
        generate.revalidate(db, q)
    else:
        q.review_status = "approved" if action == "approve" else "rejected"
        q.faculty_reviewed = True
    db.add(ReviewEvent(question_id=qid, action=action))
    db.commit()
    return qdict(q, db)


@router.post("/quizzes/{quiz_id}/finalize")
def finalize(quiz_id: int, db: Session = Depends(get_db)):
    quiz = get_quiz(db, quiz_id)
    if not any(q.review_status == "approved" for q in quiz.questions):
        raise HTTPException(422, "approve at least one question first")
    quiz.status = "final"
    db.commit()
    return {"id": quiz.id, "status": quiz.status}


@router.get("/quizzes/{quiz_id}/export")
def export_quiz(quiz_id: int, fmt: str = "json", db: Session = Depends(get_db)):
    quiz = get_quiz(db, quiz_id)
    if fmt == "json":
        return Response(export.to_json(quiz), media_type="application/json")
    if fmt == "csv":
        return Response(export.to_csv(quiz), media_type="text/csv", headers={"Content-Disposition": "attachment; filename=quiz.csv"})
    if fmt == "pdf":
        return Response(export.to_pdf(quiz), media_type="application/pdf", headers={"Content-Disposition": "attachment; filename=quiz.pdf"})
    raise HTTPException(400, "fmt must be json|csv|pdf")
