"""Stand-ins for the local model that checks facts, in the fact_check_v2 protocol. agree() is the weak model the checks must survive: it calls every
sentence supported and quotes a real line of yours for it, or says that it claims nothing."""
import json

from accuratejob.checks.facts import STOP, _stem, tokens


def _words(text):
    return {_stem(w) for w in tokens(text) if w not in STOP}


def reply(prompt, verdict):
    """verdict(sentence, evidence) → (verdict, [(fact_id, quote)])"""
    data = json.loads(prompt) if isinstance(prompt, str) else prompt
    out = []
    for s in data["sentences"]:
        kind, quotes = verdict(s["text"], data["evidence"])
        out.append({"sentence_id": s["sentence_id"], "verdict": kind, "reason_code": "x",
                    "claims": [{"claim": s["text"], "fact_id": f, "quote": q} for f, q in quotes]})
    return {"schema_version": data["schema_version"], "batch_id": data["batch_id"], "draft_id": data["draft_id"], "verdicts": out}


def agreeing(text, evidence):
    best = max(evidence, key=lambda e: len(_words(text) & _words(e["text"])), default=None)
    if best is None or len(_words(text) & _words(best["text"])) < 2:
        return "not_a_claim", []
    same = [e for e in evidence if e["owner_id"] == best["owner_id"] and e is not best and _words(text) & _words(e["text"])]
    return "supported", [(e["fact_id"], e["text"]) for e in [best, *same[:4]]]


def agree(prompt):
    return reply(prompt, agreeing)


def says(kind):
    return lambda prompt: reply(prompt, lambda *_: (kind, []))


def json_task(checker=agree):
    """side_effect for a fake LLMRouter.complete_json."""
    return lambda task, system, prompt, *a, **k: checker(prompt) if task == "fact_check" else None
