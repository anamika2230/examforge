# ExamForge

Local-only, syllabus-grounded quiz generator (React + FastAPI + LangGraph + T5 + MiniLM + Qdrant). No external APIs.

## Setup (macOS/Linux, Python 3.10-3.12, Node 18+)
    ./setup.sh   # once; downloads models on first use (~500 MB total)
    ./run.sh     # backend http://localhost:8000/docs, frontend http://localhost:5173

## Layout
- `backend/app/api` routes · `services` ingest/retrieval · `agents` pipeline stages · `graph` LangGraph
- `backend/scripts/quality_gate.py` phase-4 quality experiment (grade 30-50 items by hand before building on)
- `backend/tests` run with `cd backend && .venv/bin/pytest`
- Data (SQLite, Qdrant) lives in `backend/data/` and is git-ignored; each person has their own.

## Flow
Upload PDF/txt -> Generate quiz (LangGraph: plan -> retrieve -> generate -> distractors -> verify -> retry) -> faculty review
(approve/edit/reject/re-validate, evidence + validation badges) -> publish -> export JSON/CSV/PDF -> student quiz,
auto-grade, per-topic EMA mastery, gap list, adaptive practice (weighted to weak topics).

## Quality gate (do this before trusting output)
    cd backend && .venv/bin/python scripts/quality_gate.py your.pdf --n 40   # compares base T5 vs QG T5 (+ --ft path)
    # grade grade_* columns in data/gate.csv by hand (1/0), then:
    .venv/bin/python scripts/quality_gate.py --score data/gate.csv
    .venv/bin/python scripts/evaluate.py     # DB-level rates after real use

## Docker
    docker compose up --build   # http://localhost:8080 (unverified in this repo's CI)

## Known limits
Text PDFs only (no OCR). Factual/wh- MCQs; Bloom is heuristic (remember/understand). Distractors come from same-type
entities in the document, so type mix can still be off (e.g. a country among cities) - faculty review is the safety net.
Fine-tuned T5 is not included; pass `--ft` to the gate and set `QG_MODEL` to use one.
