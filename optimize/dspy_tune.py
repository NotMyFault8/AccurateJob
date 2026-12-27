"""Evaluate the same local retrieval/editor pipeline used in production."""
import argparse
import hashlib
import itertools
import json
from pathlib import Path
from difflib import SequenceMatcher

from accuratejob.checks.style_metrics import words
from accuratejob.config import load_settings, load_personal
from accuratejob.models import Job
from accuratejob.llm import LLMRouter
from accuratejob.embeddings import Embedder
from accuratejob.model_profiles import apply_profile
from accuratejob.nightly import night_settings
from accuratejob.tailoring import AnswerBank, Rewriter
from accuratejob.tailoring.voice import LIMITS

UNSOURCED = ("Number without a source", "Skill without a source", "Claim without a source:", "Sentence without a source:",
             "Couldn't be confirmed from your materials:", "Answer is empty")
STANDING = (*LIMITS.values(), "Based on a final you wrote for another job")      # true of your data, not of this draft
MIN_GAIN = 1.0              # points out of 100 on edits the search didn't see; less is noise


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
    if not a.text or not a.check or not a.model.startswith(("builtin:", "ollama:", "openai_local:")):
        return 0.0
    problems = [p for p in a.check.problems if not p.startswith(STANDING)]
    if any(p.startswith(UNSOURCED) for p in problems):
        return 0.0
    # "Needs review" says nothing here: with a style profile every draft carries it. What the checks found does count.
    similarity = SequenceMatcher(None, words(example.final), words(a.text), autojunk=False).ratio()
    quality = 0.5 * similarity + 0.35 * a.check.metrics["style_similarity"] + 0.15 * a.check.metrics["retention"]
    return quality * 0.85 ** min(len(problems), 6)


def candidates(rows, habits, current):
    """Policies that can make a difference. With writing habits, answers are your text plus new sentences, and only the number of
    examples matters there; the other two settings still shape letters."""
    rewritten = not habits or any(r["question_type"] == "cover_letter" for r in rows)
    grid = itertools.product((2, 3), ("full", "description") if rewritten else (current["voice"],),
                             ("direct", "decision") if rewritten else (current["edit"],))
    return [dict(k=k, voice=v, edit=e) for k, v, e in grid]


def optimize(train, held, editor, current, habits=None):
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
    results = [{"policy":p, "score":search(Writer(p)).score} for p in candidates(train, habits, current)]
    winner = max(results, key=lambda x:x["score"])["policy"]
    test = evaluate(held)
    before = test(Writer(current)).score
    after = test(Writer(winner)).score if winner != current else before
    return dict(policy=winner, baseline=before, candidate=after, promoted=after >= before + MIN_GAIN,
                search=results, train=len(train), held=len(held))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--config", type=Path)
    parser.add_argument("--min-rows", type=int, default=20)
    args = parser.parse_args()
    cfg = load_settings(args.config)
    cfg.raw.setdefault("nightly", {})["allow_cloud"] = False         # your edits and samples are only shown to a model on this computer
    cfg = night_settings(apply_profile(cfg, None))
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
    strict = cfg.get("llm.local.backend") in ("builtin", "ollama")    # other local servers have no strict mode: checked here and per draft
    llm = LLMRouter(cfg, require_local=strict)
    if not llm.local.available():
        raise SystemExit("The local model isn't running")
    bank = AnswerBank(pd.answers, pd.stories, Embedder(cfg, require_local=strict))
    if len(bank.answers) < 2:
        raise SystemExit("Need at least two original answers")
    rw = Rewriter(cfg, pd, llm, bank)
    def editor(policy, *inputs):
        rw.policy = policy
        job, q, kind, hook = inputs
        calls = sum(llm.usage.values())
        draft = rw.tailor(q, kind, job, hook)
        if draft.base_answer_id and sum(llm.usage.values()) == calls:
            stopped.append(q)
        return draft
    stopped = []
    result = optimize(train, held, editor, dict(rw.policy), pd.style.get("habits"))
    if stopped:
        raise SystemExit("The local model stopped answering; nothing was changed")
    result["fingerprint"] = key
    for target in ([out/"policy.json"] if result["promoted"] else []) + [report]:
        tmp = target.with_suffix(".tmp")
        tmp.write_text(json.dumps(result, indent=2))
        tmp.replace(target)
    print(json.dumps(result, indent=2))
    print(f"Tuning: {result['baseline']:.1f} → {result['candidate']:.1f} points; " +
          ("the new settings are used from now on" if result["promoted"] else "the current settings stay"))


if __name__ == "__main__":
    main()
