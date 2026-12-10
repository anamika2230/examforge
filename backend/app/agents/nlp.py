"""Lazy singletons for the local models (spaCy, QG T5, extractive QA, NLI)."""
from functools import lru_cache

from app.config import settings


@lru_cache
def spacy_nlp():
    import spacy

    return spacy.load("en_core_web_sm")


@lru_cache
def qg(name: str | None = None):
    from transformers import AutoModelForSeq2SeqLM, AutoTokenizer

    name = name or settings.qg_model
    model = AutoModelForSeq2SeqLM.from_pretrained(name).eval()
    try:
        tok = AutoTokenizer.from_pretrained(name)
    except ValueError:  # no sentencepiece wheel: use t5-small's prebuilt fast tokenizer (same vocab) + QG marker tokens
        from huggingface_hub import hf_hub_download
        from transformers import T5TokenizerFast

        tok = T5TokenizerFast(tokenizer_file=hf_hub_download("t5-small", "tokenizer.json"))
        tok.add_tokens(["<sep>", "<hl>"])  # ids 32100/32101, as in valhalla's added_tokens.json
    return tok, model


@lru_cache
def qa():
    from transformers import pipeline

    return pipeline("question-answering", model=settings.qa_model)


@lru_cache
def nli():
    from sentence_transformers import CrossEncoder

    return CrossEncoder(settings.nli_model)  # logits: contradiction, entailment, neutral


def nli_probs(premise: str, hypothesis: str) -> tuple[float, float]:
    """(entailment, contradiction) probabilities."""
    import numpy as np

    logits = np.asarray(nli().predict([(premise, hypothesis)]))[0]
    e = np.exp(logits - logits.max())
    p = e / e.sum()
    return float(p[1]), float(p[0])
