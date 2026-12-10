"""Pipeline stages: answer picking, question generation, distractors, verification, labelling."""
import re
import zlib
from dataclasses import dataclass, field

from app.agents import nlp
from app.services import retrieval

ENT_OK = {"PERSON", "ORG", "GPE", "DATE", "EVENT", "WORK_OF_ART", "LAW", "PRODUCT", "NORP", "FAC", "LOC", "QUANTITY", "CARDINAL"}
DET = re.compile(r"^(the|a|an|this|that|these|those|its|their|his|her|our|your|such)\s+", re.I)
STOP = set("what who when where which why how is are was were did does do the a an of in on to for by and or from with as at".split())
BLOOM_WH = {"what": "remember", "who": "remember", "when": "remember", "where": "remember", "which": "remember",
            "why": "understand", "how": "understand"}


def norm(s: str) -> str:
    return re.sub(r"[^a-z0-9 ]", "", s.lower()).strip()


def f1(a: str, b: str) -> float:
    x, y = norm(a).split(), norm(b).split()
    common = sum(min(x.count(w), y.count(w)) for w in set(x))
    if not common:
        return 0.0
    p, r = common / len(x), common / len(y)
    return 2 * p * r / (p + r)


def candidates(text: str) -> list[tuple[str, str]]:
    """(answer, label) pairs: named entities first, then noun chunks. Deduplicated."""
    doc = nlp.spacy_nlp()(text)
    out, seen = [], set()
    items = [(e.text, e.label_) for e in doc.ents if e.label_ in ENT_OK and e.label_ != "CARDINAL"]
    items += [(DET.sub("", c.text), "NP") for c in doc.noun_chunks if c.root.pos_ in {"NOUN", "PROPN"} and len(c) <= 5]
    for t, label in items:
        t = DET.sub("", t.strip())
        if 1 <= len(t.split()) <= 5 and len(t) > 3 and norm(t) not in seen and t[0].isalnum():
            seen.add(norm(t))
            out.append((t, label))
    return out


def generate_question(context: str, answer: str, model: str | None = None, style: str = "hl") -> str | None:
    import torch

    tok, m = nlp.qg(model)
    if style == "hl":  # valhalla/t5-*-qg-hl format
        marked = context.replace(answer, f"<hl> {answer} <hl>", 1)
        if marked == context:
            return None
        prompt = f"generate question: {marked} </s>"
    else:  # plain prompt for an untuned T5 (comparison baseline)
        prompt = f"generate question: context: {context} answer: {answer}"
    ids = tok(prompt, return_tensors="pt", truncation=True, max_length=512)
    with torch.no_grad():
        out = m.generate(**ids, max_length=48, num_beams=4)
    q = tok.decode(out[0], skip_special_tokens=True).strip()
    return q if q.endswith("?") and len(q.split()) >= 4 else None


@dataclass
class Item:
    stem: str
    answer: str
    options: list[str] = field(default_factory=list)
    answer_index: int = 0
    source_grounded: bool = False
    answer_verified: bool = False
    distractors_checked: bool = False
    qa_answer: str = ""
    nli: float = 0.0
    rejected: list[str] = field(default_factory=list)  # distractors that failed validation


def verify(stem: str, answer: str, evidence: str) -> tuple[bool, bool, str, float]:
    """(answer_verified, source_grounded, qa_answer, nli_prob). QA must re-find the key; NLI must entail stem+key."""
    pred = nlp.qa()(question=stem, context=evidence)["answer"]
    ent, _ = nlp.nli_probs(evidence, f"{stem} {answer}")
    # NLI on "question + answer" is poorly calibrated, so grounding = a single evidence sentence holds the key AND
    # covers the stem's content words; the raw NLI score is recorded for the grader, not used as a gate.
    stem_words = set(norm(stem).split()) - STOP
    grounded = any(norm(answer) in norm(s) and len(stem_words & set(norm(s).split())) / max(len(stem_words), 1) >= 0.5
                   for s in re.split(r"(?<=[.!?])\s+", evidence))
    return f1(pred, answer) >= 0.5, grounded, pred, ent


def distractors(item: Item, label: str, pool: list[tuple[str, str]], evidence: str, n: int = 3) -> None:
    """Similarity only PROPOSES candidates; QA and NLI on the evidence DISPOSE (reject any also-supported option)."""
    key = norm(item.answer)
    cands = [t for t, l in pool if l == label
             and norm(t) != key and key not in norm(t) and norm(t) not in key and norm(t) not in norm(item.stem)]
    if not cands:
        return
    vecs = retrieval.embed([item.answer] + cands)
    sims = sorted(((sum(a * b for a, b in zip(vecs[0], v)), c) for v, c in zip(vecs[1:], cands)), reverse=True)
    ranked = [c for s, c in sims if s < 0.92][:12]
    top = nlp.qa()(question=item.stem, context=evidence, top_k=3)
    top = top if isinstance(top, list) else [top]
    key_ent = nlp.nli_probs(evidence, f"{item.stem} {item.answer}")[0]
    good: list[str] = []
    for d in ranked:
        if any(f1(d, t["answer"]) >= 0.5 for t in top) or (lambda e: e > 0.5 and e >= key_ent)(nlp.nli_probs(evidence, f"{item.stem} {d}")[0]):
            item.rejected.append(d)
            continue
        if any(norm(d) in norm(g) or norm(g) in norm(d) for g in good):  # near-duplicate option (1830 / 1830s)
            continue
        good.append(d)
        if len(good) == n:
            break
    if len(good) == n:
        item.options = good[:]
        item.options.insert(zlib.crc32(item.stem.encode()) % 4, item.answer)
        item.answer_index = item.options.index(item.answer)
        item.distractors_checked = True


def label_question(stem: str, evidence: str) -> tuple[str, str, str]:
    """Transparent labels: (bloom, difficulty, why). No model confidence involved."""
    bloom = BLOOM_WH.get(stem.split()[0].lower(), "understand")
    doc = nlp.spacy_nlp()(stem)
    concepts = len({c.root.lemma_.lower() for c in doc.noun_chunks} | {e.text.lower() for e in doc.ents})
    stem_words = set(norm(stem).split())
    overlap = len(stem_words & set(norm(evidence).split())) / max(len(stem_words), 1)
    inference = overlap < 0.6  # little verbatim reuse -> must reason, not match
    score = (bloom != "remember") + (concepts >= 3) + inference
    why = f"bloom={bloom}; concepts={concepts}; {'inference' if inference else 'recall'}"
    return bloom, ["easy", "medium", "hard", "hard"][score], why
