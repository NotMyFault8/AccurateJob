"""Evaluate the same local retrieval/editor pipeline used in production."""
import argparse
import hashlib
import itertools
import json
from pathlib import Path
from difflib import SequenceMatcher

from accuratejob.config import load_settings, load_personal
from accuratejob.models import Job
from accuratejob.checks.style_metrics import words
from accuratejob.llm import LLMRouter
from accuratejob.embeddings import Embedder
from accuratejob.tailoring import AnswerBank, Rewriter


def split_feedback(path):
    latest = {}
    for line in path.read_text().splitlines() if path.exists() else []:
        if not line.strip():
            continue
        r = json.loads(line)
        needs_detail = r.get("question_type") in {"why_role", "why_company", "cover_letter"}
        hook = r.get("hook", "")
        if (r.get("edited") and r.get("final") and "hook" in r and r.get("description")
                and (hook or not needs_detail) and hook in r["description"] and r.get("company")):
            latest[r["job_id"], r["question"]] = r
    rows = list(latest.values())
    companies = list(dict.fromkeys(r["company"].strip().casefold() for r in rows))
    held = set(companies[-max(1, len(companies)//5):])
    return [[r for r in rows if (r["company"].strip().casefold() in held) == flag] for flag in (False, True)]


def metric(example, pred, trace=None):
    a = pred.draft
    if not a.check or not a.check.passed or a.needs_review or not a.model.startswith("ollama:"):
        return 0.0
    similarity = SequenceMatcher(None, words(example.final), words(a.text), autojunk=False).ratio()
    return 0.5 * similarity + 0.35 * a.check.metrics["style_similarity"] + 0.15 * a.check.metrics["retention"]


def optimize(train, held, editor, current):
    import dspy

    class Writer(dspy.Module):
        def __init__(self, policy):
            super().__init__()
            self.policy = policy

        def forward(self, job, question, kind, hook):
            return dspy.Prediction(draft=editor(self.policy, job, question, kind, hook))

    def evaluate(rows):
        ds = []
        for r in rows:
            job = Job(r["job_id"], r["title"], r["company"], r["location"], "", r["description"])
            ds.append(dspy.Example(job=job, question=r["question"], kind=r["question_type"],
                                   hook=r["hook"], final=r["final"]).with_inputs("job", "question", "kind", "hook"))
        return dspy.Evaluate(devset=ds, metric=metric, num_threads=1, max_errors=1)

    search = evaluate(train)
    candidates = [dict(k=k, voice=v, edit=e) for k,v,e in itertools.product(
        (2,3), ("full","description"), ("direct","decision"))]
    results = [{"policy":p, "score":search(Writer(p)).score} for p in candidates]
    winner = max(results, key=lambda x:x["score"])["policy"]
    test = evaluate(held)
    before = test(Writer(current)).score
    after = test(Writer(winner)).score if winner != current else before
    return dict(policy=winner, baseline=before, candidate=after, promoted=after > before,
                search=results, train=len(train), held=len(held))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--config", type=Path)
    parser.add_argument("--min-rows", type=int, default=20)
    args = parser.parse_args()
    cfg = load_settings(args.config)
    pd = load_personal(cfg)
    train, held = split_feedback(cfg.output_dir / "feedback.jsonl")
    if not train or not held or len(train)+len(held) < args.min_rows:
        print(f"Skipped: {len(train)+len(held)} eligible edits. Need {args.min_rows} and two companies.")
        return
    if pd.using_examples or not pd.style.get("description") or not cfg.get("tailoring.llm_fact_check", True):
        raise SystemExit("Personal data, style profile and fact checking required")
    out = cfg.output_dir / "dspy"
    out.mkdir(parents=True, exist_ok=True)
    key = hashlib.sha256(json.dumps([train,held,pd.answers,pd.style,pd.stories,pd.profile,cfg.raw],
                                    sort_keys=True,default=str).encode()).hexdigest()
    report = out / "evaluation.json"
    if report.exists() and json.loads(report.read_text())["fingerprint"] == key:
        print("Skipped: unchanged tuning inputs")
        return
    llm = LLMRouter(cfg, require_local=True)
    bank = AnswerBank(pd.answers, pd.stories, Embedder(cfg, require_local=True))
    if len(bank.answers) < 2:
        raise SystemExit("Need at least two original answers")
    rw = Rewriter(cfg, pd, llm, bank)
    def editor(policy, *inputs):
        rw.policy = policy
        job, q, kind, hook = inputs
        return rw.tailor(q, kind, job, hook)
    result = optimize(train, held, editor, rw.policy)
    result["fingerprint"] = key
    for target in ([out/"policy.json"] if result["promoted"] else []) + [report]:
        tmp = target.with_suffix(".tmp")
        tmp.write_text(json.dumps(result, indent=2))
        tmp.replace(target)
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
