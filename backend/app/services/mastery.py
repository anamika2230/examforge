import random

from sqlalchemy.orm import Session

from app.models import Question, TopicMastery

ALPHA = 0.3  # EMA weight of the newest answer


def update(db: Session, student: str, topic: str, correct: bool) -> None:
    m = db.query(TopicMastery).filter_by(student=student, topic=topic).first()
    if not m:
        m = TopicMastery(student=student, topic=topic, mastery=0.5, n=0)
        db.add(m)
    m.mastery = (1 - ALPHA) * m.mastery + ALPHA * float(correct)
    m.n += 1


def gaps(db: Session, student: str, thr: float = 0.6) -> list[dict]:
    rows = db.query(TopicMastery).filter_by(student=student).order_by(TopicMastery.mastery).all()
    return [{"topic": r.topic, "mastery": round(r.mastery, 2), "n": r.n, "gap": r.mastery < thr} for r in rows]


def practice(db: Session, student: str, k: int = 5) -> list[Question]:
    """Weighted sample of approved questions: weight = 1 - topic mastery (unseen topics count as 0.5)."""
    mastery = {m.topic: m.mastery for m in db.query(TopicMastery).filter_by(student=student)}
    pool = db.query(Question).filter_by(review_status="approved").all()
    weights = [max(1 - mastery.get(q.topic, 0.5), 0.05) for q in pool]
    picked: list[Question] = []
    while pool and len(picked) < k:
        i = random.choices(range(len(pool)), weights)[0]
        picked.append(pool.pop(i))
        weights.pop(i)
    return picked
