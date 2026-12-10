# """LangGraph: plan -> retrieve -> generate -> distractors -> verify -> (retry | done), one run per question slot."""
from typing import TypedDict

from langgraph.graph import END, START, StateGraph

from app.agents import steps
from app.config import settings


class S(TypedDict, total=False):
    document_id: int
    topic: str
    chunk_id: int         # planned chunk (spread across the document)
    chunk_text: str       # text of the planned chunk, source of the pool
    used: set             # normalised answers already asked, so repeat slots on one chunk differ
    pool: list            # distractor pool for the whole document
    texts: dict           # chunk_id -> text
    evidence_id: int
    evidence: str
    cands: list
    attempt: int
    stem: str
    answer: str
    label: str
    item: object
    result: dict | None
    error: str


def plan(s: S) -> S:  # slot (topic) is supplied by the caller; this stage only resets per-slot state
    return {"attempt": 0, "result": None, "error": ""}


def retrieve(s: S) -> S:
    # Evidence is the planned chunk itself: re-searching by topic keyword collapsed every slot onto the same
    # front-matter chunk of long books. Retrieval (retrieval.retrieve) stays available for topic-driven requests.
    ev = s["texts"][s["chunk_id"]]
    return {"evidence_id": s["chunk_id"], "evidence": ev, "cands": steps.candidates(ev)}


def generate(s: S) -> S:
    i = s["attempt"]
    while i < len(s.get("cands", [])):
        ans, label = s["cands"][i]
        if steps.norm(ans) in s.get("used", ()):
            i += 1
            continue
        q = steps.generate_question(s["evidence"], ans)
        if q and ans.lower() not in q.lower():
            return {"stem": q, "answer": ans, "label": label, "attempt": i, "error": ""}
        i += 1
    return {"attempt": i, "error": "no question"}


def distract(s: S) -> S:
    item = steps.Item(s["stem"], s["answer"])
    steps.distractors(item, s["label"], s["pool"], s["evidence"])
    return {"item": item, "error": "" if item.distractors_checked else "distractors"}


def verify(s: S) -> S:
    item = s["item"]
    item.answer_verified, item.source_grounded, item.qa_answer, item.nli = steps.verify(item.stem, item.answer, s["evidence"])
    if not item.answer_verified:
        return {"error": "unverified"}
    bloom, diff, why = steps.label_question(item.stem, s["evidence"])
    return {"error": "", "result": {"item": item, "chunk_id": s["evidence_id"], "bloom": bloom, "difficulty": diff,
                                    "why": why, "topic": s["topic"], "evidence": s["evidence"]}}


def route_gen(s: S) -> str:
    return END if s["error"] else "distract"


def bump(s: S) -> S:
    return {"attempt": s["attempt"] + 1}


def build():
    g = StateGraph(S)
    for n, f in [("plan", plan), ("retrieve", retrieve), ("generate", generate), ("distract", distract), ("verify", verify), ("bump", bump)]:
        g.add_node(n, f)
    g.add_edge(START, "plan")
    g.add_edge("plan", "retrieve")
    g.add_conditional_edges("retrieve", lambda s: END if s["error"] else "generate", {END: END, "generate": "generate"})
    g.add_conditional_edges("generate", route_gen, {END: END, "distract": "distract"})
    g.add_conditional_edges("distract", lambda s: "bump" if s["error"] else "verify", {"bump": "bump", "verify": "verify"})
    g.add_conditional_edges("verify", lambda s: END if s.get("result") else "bump", {END: END, "bump": "bump"})
    g.add_conditional_edges("bump", lambda s: "generate" if s["attempt"] < settings.max_attempts else END,
                            {END: END, "generate": "generate"})
    return g.compile()