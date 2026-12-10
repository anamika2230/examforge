"""Phase-4 quality gate: file -> chunks -> answers -> questions (per model) -> distractors -> verify -> CSV for hand grading.

Usage: .venv/bin/python scripts/quality_gate.py FILE.pdf [--n 40] [--ft path/to/finetuned] [--out data/gate.csv]
Grade the CSV by hand (fill grade_* columns with 1/0), then run: scripts/quality_gate.py --score data/gate.csv
"""
import argparse
import csv
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app.agents import steps  # noqa: E402
from app.config import settings  # noqa: E402
from app.services import ingest  # noqa: E402

GRADES = ["grade_grounded", "grade_correct", "grade_clear", "grade_distractors_ok", "grade_accept"]


def run(path: str, n: int, ft: str | None, out: str) -> None:
    pieces = ingest.chunk_pages(ingest.extract_pages(Path(path).read_bytes(), path))
    texts = [t for _, t in pieces]
    pool = [x for t in texts for x in steps.candidates(t)]
    models = {"base_t5": ("t5-small", "plain"), "qg_t5": (settings.qg_model, "hl")}
    if ft:
        models["finetuned"] = (ft, "hl")
    step = max(len(texts) / max(n, 1), 1)
    rows = []
    for i in range(n):
        ev = texts[int(i * step) % len(texts)]
        cands = steps.candidates(ev)
        if not cands:
            continue
        ans, label = cands[(i // len(texts)) % len(cands)]
        for name, (m, style) in models.items():
            q = steps.generate_question(ev, ans, m, style)
            if not q:
                rows.append({"model": name, "answer": ans, "stem": "(none)", "evidence": ev[:300]})
                continue
            item = steps.Item(q, ans)
            steps.distractors(item, label, pool, ev)
            item.answer_verified, item.source_grounded, item.qa_answer, item.nli = steps.verify(q, ans, ev)
            bloom, diff, why = steps.label_question(q, ev)
            rows.append({"model": name, "answer": ans, "stem": q, "options": " | ".join(item.options),
                         "rejected_distractors": " | ".join(item.rejected), "qa_answer": item.qa_answer,
                         "nli": round(item.nli, 2), "answer_verified": item.answer_verified,
                         "source_grounded": item.source_grounded, "distractors_checked": item.distractors_checked,
                         "bloom": bloom, "difficulty": diff, "why": why, "evidence": ev[:300]})
    cols = ["model", "answer", "stem", "options", "rejected_distractors", "qa_answer", "nli", "answer_verified",
            "source_grounded", "distractors_checked", "bloom", "difficulty", "why", "evidence", *GRADES]
    Path(out).parent.mkdir(exist_ok=True)
    with open(out, "w", newline="") as f:
        w = csv.DictWriter(f, cols)
        w.writeheader()
        w.writerows(rows)
    auto = {m: [r for r in rows if r["model"] == m] for m in models}
    for m, rs in auto.items():
        ok = sum(1 for r in rs if r.get("answer_verified") and r.get("distractors_checked"))
        print(f"{m}: {len(rs)} items, {ok} pass automated checks")
    print(f"wrote {out}; grade {', '.join(GRADES)} then run --score")


def score(path: str) -> None:
    rows = [r for r in csv.DictReader(open(path)) if r["grade_accept"] in {"0", "1"}]
    for m in sorted({r["model"] for r in rows}):
        rs = [r for r in rows if r["model"] == m]
        print(m, f"n={len(rs)}", *(f"{g[6:]}={sum(r[g] == '1' for r in rs) / len(rs):.0%}" for g in GRADES))
    print("GO if best model accept >= 60%; else narrow to factual MCQs + faculty edit.")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("file", nargs="?")
    ap.add_argument("--n", type=int, default=40)
    ap.add_argument("--ft")
    ap.add_argument("--out", default="data/gate.csv")
    ap.add_argument("--score")
    a = ap.parse_args()
    score(a.score) if a.score else run(a.file, a.n, a.ft, a.out)
