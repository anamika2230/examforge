"""End-to-end through the API with the real local models (slow first run: model load)."""
from pathlib import Path

from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)
SAMPLE = Path(__file__).parent / "sample_notes.txt"


def test_full_flow():
    doc = client.post("/documents", files={"file": ("notes.txt", SAMPLE.read_bytes())}).json()
    qid = client.post("/quizzes", json={"document_id": doc["id"], "title": "T", "n": 5}).json()["id"]
    quiz = client.get(f"/quizzes/{qid}").json()
    assert quiz["status"] == "review" and quiz["questions"], quiz
    q = quiz["questions"][0]
    assert len(q["options"]) == 4 and set(q["badges"]) == {"source_grounded", "answer_verified", "distractors_checked", "faculty_reviewed"}

    assert client.post(f"/quizzes/{qid}/finalize").status_code == 422  # nothing approved yet
    for x in quiz["questions"]:
        client.post(f"/questions/{x['id']}/approve")
    assert client.post(f"/questions/{q['id']}/revalidate").json()["review_status"] == "approved"
    assert client.patch(f"/questions/{q['id']}", json={"stem": "Edited?"}).json()["stem"] == "Edited?"
    assert client.post(f"/quizzes/{qid}/finalize").json()["status"] == "final"

    for fmt, marker in [("json", b"questions"), ("csv", b"stem"), ("pdf", b"%PDF")]:
        assert marker in client.get(f"/quizzes/{qid}/export?fmt={fmt}").content

    take = client.get(f"/quizzes/{qid}/take").json()
    assert all("answer_index" not in x for x in take["questions"])  # no answer leak to students
    wrong = {x["id"]: (x["answer_index"] + 1) % 4 for x in quiz["questions"]}
    res = client.post(f"/quizzes/{qid}/attempts", json={"student": "s1", "answers": wrong}).json()
    assert res["score"] == 0 and res["gaps"] and res["gaps"][0]["gap"]
    assert client.get("/students/s1/practice?k=3").json()
    assert client.get("/students/s1/gaps").json()
