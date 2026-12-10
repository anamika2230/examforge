import csv
import io
import json

from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer

from app.models import Question, Quiz


def rows(quiz: Quiz) -> list[Question]:
    return [q for q in quiz.questions if q.review_status == "approved"]


def to_json(quiz: Quiz) -> str:
    return json.dumps({"title": quiz.title, "questions": [
        {"stem": q.stem, "options": q.options, "answer_index": q.answer_index, "explanation": q.explanation,
         "topic": q.topic, "bloom": q.bloom_level, "difficulty": q.difficulty} for q in rows(quiz)]}, indent=2)


def to_csv(quiz: Quiz) -> str:
    buf = io.StringIO()
    w = csv.writer(buf)
    w.writerow(["stem", "A", "B", "C", "D", "answer", "topic", "bloom", "difficulty"])
    for q in rows(quiz):
        w.writerow([q.stem, *q.options, "ABCD"[q.answer_index], q.topic, q.bloom_level, q.difficulty])
    return buf.getvalue()


def to_pdf(quiz: Quiz, with_key: bool = True) -> bytes:
    st = getSampleStyleSheet()
    flow = [Paragraph(quiz.title, st["Title"])]
    for i, q in enumerate(rows(quiz), 1):
        flow.append(Paragraph(f"{i}. {q.stem}", st["Heading4"]))
        flow += [Paragraph(f"{'ABCD'[j]}. {o}", st["Normal"]) for j, o in enumerate(q.options)]
        flow.append(Spacer(1, 8))
    if with_key:
        flow.append(Paragraph("Answer key", st["Heading2"]))
        flow.append(Paragraph(", ".join(f"{i}-{'ABCD'[q.answer_index]}" for i, q in enumerate(rows(quiz), 1)), st["Normal"]))
    buf = io.BytesIO()
    SimpleDocTemplate(buf, pagesize=A4).build(flow)
    return buf.getvalue()
