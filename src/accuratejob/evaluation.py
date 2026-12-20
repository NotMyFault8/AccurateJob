"""Evaluation: turn "does it sound like me" into numbers you can compare.

accuratejob eval metrics : summarize check metrics of all generated materials
accuratejob eval blind   : blind test: your texts and generated ones mixed together; can you tell them apart?
"""

from __future__ import annotations

import json
import random
import re
import statistics
from pathlib import Path
from typing import Any

from .checks.style_metrics import homogeneity
from .config import Settings, load_personal
from .tailoring.retrieval import original


def _packages(settings: Settings) -> list[dict[str, Any]]:
    out = []
    for p in sorted((settings.output_dir / "queue").glob("*/*/package.json")):
        out.append(json.loads(p.read_text(encoding="utf-8")))
    return out


def metrics(settings: Settings) -> dict[str, Any]:
    pkgs = _packages(settings)
    answers = [a for p in pkgs for a in p.get("answers", []) if a.get("text")]
    checked = [a for a in answers if a.get("check")]
    if not checked:
        return {"packages": len(pkgs), "answers": len(answers), "note": "No answers with check results yet"}

    def col(k: str) -> list[float]:
        return [a["check"]["metrics"].get(k, 0.0) for a in checked]

    by_type: dict[str, list[str]] = {}
    for a in answers:
        by_type.setdefault(a["question_type"], []).append(a["text"])
    problems: dict[str, int] = {}
    for a in checked:
        for pr in a["check"]["problems"]:
            key = re.split(r":|\s\d", pr)[0]
            problems[key] = problems.get(key, 0) + 1
    fb = settings.output_dir / "feedback.jsonl"
    feedback = {}
    for line in fb.read_text(encoding="utf-8").splitlines() if fb.exists() else []:
        if line.strip():
            row = json.loads(line)
            if row.get("edited") and row.get("final","").strip() != row.get("draft","").strip():
                feedback[row["job_id"],row["question"]] = row
    edits = list(feedback.values())
    edit_retentions = [e["draft_retention_in_final"] for e in edits if e.get("draft_retention_in_final") is not None]
    return {
        "packages": len(pkgs),
        "answers": len(answers),
        "pass_rate": round(sum(a["check"]["passed"] and a.get("attempts", 1) == 1 for a in checked) / len(checked), 3),
        "final_pass_rate": round(sum(a["check"]["passed"] for a in checked) / len(checked), 3),
        "needs_review_rate": round(sum(a.get("needs_review", False) for a in answers) / len(answers), 3),
        "retention_mean": round(statistics.mean(col("retention")), 3),
        "style_similarity_mean": round(statistics.mean(col("style_similarity")), 3),
        "banned_hits_total": int(sum(col("banned_hits"))),
        "avg_attempts": round(statistics.mean(a.get("attempts", 1) for a in checked), 2),
        "homogeneity_by_type": {t: homogeneity(v) for t, v in by_type.items() if len(v) > 1},
        "problem_counts": problems,
        "feedback_rows": len(edits),
        "your_edit_rate": None,  # Unedited drafts are not recorded, so no denominator exists.
        "draft_kept_after_your_edits": round(statistics.mean(edit_retentions), 3) if edit_retentions else None,
    }


def blind_test(settings: Settings, n: int = 6, seed: int | None = None) -> None:
    pd = load_personal(settings)
    mine = [a["answer"].strip() for a in pd.answers
            if original(a)]   # only texts you originally wrote yourself
    gen = [a["text"] for p in _packages(settings) for a in p.get("answers", [])
           if a.get("text") and a.get("model") not in ("none", "")]
    k = min(n // 2, len(mine), len(gen))
    if k == 0:
        print("Not enough samples: at least 1 text of yours and 1 generated answer are needed.")
        return
    rng = random.Random(seed)
    items = [(t, "m") for t in rng.sample(mine, k)] + [(t, "g") for t in rng.sample(gen, k)]
    rng.shuffle(items)
    correct = 0
    for i, (text, label) in enumerate(items, 1):
        print(f"\n===== {i}/{len(items)} =====\n{text}\n")
        guess = ""
        while guess not in ("m", "g"):
            guess = input("Did you write this (m) or was it generated (g)? ").strip().lower()
        correct += guess == label
        print("✓" if guess == label else f"✗ (answer: {"you wrote it" if label == 'm' else "generated"})")
    acc = correct / len(items)
    print(f"\nIdentified correctly: {acc:.0%} ({correct}/{len(items)}). The closer to 50%, the more the generated text sounds like you.")
    log = settings.output_dir / "blind_tests.jsonl"
    log.parent.mkdir(parents=True, exist_ok=True)
    with log.open("a", encoding="utf-8") as f:
        f.write(json.dumps({"n": len(items), "accuracy": acc}) + "\n")


def save_metrics(settings: Settings, m: dict[str, Any]) -> Path:
    p = settings.output_dir / "eval_metrics.json"
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(m, ensure_ascii=False, indent=2), encoding="utf-8")
    return p


def voice_review(settings: Settings, n: int = 6) -> None:
    """Blind self-rating with same-question originals as controls."""
    from hashlib import sha256
    originals = {a["id"]:a for a in load_personal(settings).answers if original(a)}
    pairs = []
    for pkg in _packages(settings):
        for a in pkg["answers"] + ([pkg["cover_letter"]] if pkg.get("cover_letter") else []):
            base = originals.get(a.get("base_answer_id"))
            if not base or not a["text"] or a.get("model") in {"none","error","",None}:
                continue
            if base["question_type"] != a["question_type"] or base["answer"].strip() == a["text"].strip():
                continue
            pairs.append((pkg["job"]["id"], a, base))
    if not pairs or n < 1:
        print("No pairs of your text and a generated draft of the same type to compare.")
        return
    random.shuffle(pairs)
    items = []
    for jid, a, base in pairs[:n]:
        for label, body in (("original",base["answer"]), ("generated",a["text"])):
            items.append((jid, a["base_answer_id"], label, body.strip()))
    random.shuffle(items)
    results = []
    for jid, bid, label, body in items:
        print("\n"+body)
        rating = ""
        while rating not in {"1","2","3","4","5"}:
            rating = input("If an interviewer asked a follow-up, would I say it like this? 1 not at all, 5 completely ").strip()
        results.append(dict(job_id=jid, base_id=bid, kind=label, rating=int(rating),
                            sha256=sha256(body.encode()).hexdigest()))
    means = {k:statistics.mean(r["rating"] for r in results if r["kind"]==k)
             for k in ("original","generated")}
    with (settings.output_dir/"voice_reviews.jsonl").open("a", encoding="utf-8") as f:
        f.write(json.dumps(dict(means=means, ratings=results))+"\n")
    print(means)
