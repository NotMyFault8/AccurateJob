"""Experiment: metrics of different model profiles × min_retention values on the same jobs.

  accuratejob experiment --jobs samples/jobs.json --profiles baseline,local --retention 0.6,0.7,0.8

- Jobs come from a sample JSON or a verified Bronze batch (--bronze-run); no fetching, no database writes, nothing added to the review queue
- Scoring runs once per profile (it doesn't depend on min_retention); tailoring runs once per (profile, retention) pair
- An unavailable profile is recorded as skipped, never silently replaced (that would make the comparison meaningless)
- Output in output/experiments/<time>/: report.md (people), results.json / results.csv (machines), drafts/ (every draft)

Metrics:
  scoring  distribution by score, rank agreement with baseline (Spearman), time
  writing  retention, style similarity, check pass rate, share needing review, avg attempts, words, homogeneity across companies, time, model calls
"""

from __future__ import annotations

import csv
import json
import logging
import re
import time
from urllib.parse import quote
from dataclasses import asdict
from datetime import datetime
from pathlib import Path
from typing import Any

from .checks.style_metrics import homogeneity
from .config import Settings, load_personal
from .embeddings import Embedder
from .filters import apply_filters
from .llm import LLMRouter
from .matching import score_job
from .model_profiles import apply_profile, availability, with_overrides
from .models import Job

log = logging.getLogger(__name__)
BASELINE = "baseline"                # no model: rule scores and your own text, only to compare the profiles with
UNSOURCED = ("Number without a source", "Skill without a source", "Claim without a source:", "Sentence without a source:", "Couldn't be confirmed from your materials:")


def load_jobs(jobs: Path | None = None, bronze_run: Path | None = None) -> list[Job]:
    if bronze_run:
        from .bronze import load_bronze
        return load_bronze(bronze_run)
    from .discovery import load_sample
    return load_sample(jobs)


def _spearman(a: list[float], b: list[float]) -> float | None:
    if len(a) < 3:
        return None
    from scipy.stats import spearmanr  # scikit-learn depends on scipy
    r = spearmanr(a, b).statistic
    return None if r != r else round(float(r), 3)


def _mean(xs: list[float]) -> float | None:
    xs = [x for x in xs if x is not None]
    return round(sum(xs) / len(xs), 3) if xs else None


def run_experiment(settings: Settings, jobs: list[Job], profiles: list[str], retentions: list[float],
                   *, limit: int | None = None, out_root: Path | None = None) -> Path:
    if limit is not None and limit < 0:
        raise ValueError("limit must be nonnegative")
    if not profiles or not retentions or any(not 0 <= r <= 1 for r in retentions):
        raise ValueError("Choose a model and a retention between 0 and 1")
    pd = load_personal(settings)
    out = (out_root or settings.output_dir / "experiments") / datetime.now().strftime("%Y%m%dT%H%M%S%f")
    (out / "drafts").mkdir(parents=True, exist_ok=False)
    passed = [j for j in jobs if apply_filters(j, settings, pd.profile).passed]
    filtered = [{"id": j.id, "company": j.company, "title": j.title,
                 "reasons": apply_filters(j, settings, pd.profile).reasons} for j in jobs if j not in passed]
    results: dict[str, Any] = {"created": datetime.now().isoformat(timespec="seconds"), "jobs_total": len(jobs),
                               "jobs_passed_filter": len(passed), "filtered": filtered,
                               "profiles": {}, "runs": [], "personal_data_examples": pd.using_examples}
    scores_by_profile: dict[str, dict[str, float]] = {}
    for name in profiles:
        baseline = name == BASELINE
        s = settings if baseline else apply_profile(settings, name)
        ready = {"ready": True} if baseline else availability(settings, name)
        results["profiles"][name] = {"availability": ready}
        if not ready["ready"]:
            log.warning("Profile %s unavailable, skipped: %s", name, ready)
            results["profiles"][name]["skipped"] = True
            continue
        llm = LLMRouter(s, force_offline=baseline)
        emb = Embedder(s, force_offline=baseline)
        t0 = time.time()
        scored = []
        for j in passed:
            m = score_job(j, pd, s, llm, emb)
            scored.append((j, m))
        results["profiles"][name]["scoring"] = {
            "seconds": round(time.time() - t0, 1), "llm_calls": dict(llm.usage),
            "jobs": [{"id": j.id, "company": j.company, "title": j.title, "score": m.score, "raw": m.raw,
                      "components": m.components, "rationale": m.rationale, "requirements": m.requirements} for j, m in scored]}
        scores_by_profile[name] = {j.id: m.raw for j, m in scored}
        threshold = int(s.get("matching.min_score_to_tailor", 4))
        chosen = sorted([x for x in scored if x[1].score >= threshold], key=lambda x: (-x[1].score, -x[1].raw))
        chosen = chosen[:limit]
        results["profiles"][name]["models"] = {"local": getattr(llm.local, "model", None), "cloud": getattr(llm.cloud, "model", None) if llm.cloud.available() else None,
                                               "embeddings": emb.model if emb.backend == "ollama" else emb.backend}
        for i, ret in enumerate(retentions):
            row = _tailor_grid(with_overrides(s, {"tailoring.min_retention": ret}), pd, name, ret, chosen, baseline, out)
            if i == 0 and row["answers"] and not row["written_by_model"]:
                # your own text comes back unchanged, whatever the limit: one row instead of the same numbers again
                results["runs"].append({**row, "min_retention": None})
                break
            results["runs"].append(row)
    base = scores_by_profile.get(BASELINE)
    for name, sc in scores_by_profile.items():
        if base and name != BASELINE:
            ids = [i for i in sc if i in base]
            results["profiles"][name]["spearman_vs_baseline"] = _spearman([sc[i] for i in ids], [base[i] for i in ids])
    (out / "results.json").write_text(json.dumps(results, ensure_ascii=False, indent=2, default=str), encoding="utf-8")
    _write_csv(out / "results.csv", results["runs"])
    (out / "report.md").write_text(render_report(results, out), encoding="utf-8")
    return out


def _tailor_grid(s: Settings, pd, name: str, ret: float, chosen, baseline: bool, out: Path) -> dict[str, Any]:
    from .tailoring import AnswerBank, tailor_job

    llm = LLMRouter(s, force_offline=baseline)
    emb = Embedder(s, force_offline=baseline)
    bank = AnswerBank(pd.answers, pd.stories, emb)
    t0 = time.time()
    items, by_type = [], {}
    for j, m in chosen:
        answers, cover, hook = tailor_job(j, s, pd, llm, bank)
        for a in answers + ([cover] if cover else []):
            mt = (a.check.metrics if a.check else {}) or {}
            items.append({"job_id": j.id, "company": j.company, "question_type": a.question_type, "question": a.question,
                          "passed": bool(a.check and a.check.passed), "needs_review": a.needs_review,
                          "attempts": a.attempts, "model": a.model, "retention": mt.get("retention"),
                          "style_similarity": mt.get("style_similarity"), "words": mt.get("words"),
                          "problems": (a.check.problems if a.check else [])})
            if a.text:
                by_type.setdefault(a.question_type, []).append(a.text)
        tag = f"{quote(name, safe='')}_r{ret}_{quote(j.id, safe='')}"
        (out / "drafts" / f"{tag}.json").write_text(json.dumps(
            {"profile": name, "min_retention": ret, "job": {"id": j.id, "company": j.company, "title": j.title},
             "hook": hook, "answers": [asdict(a) for a in answers], "cover_letter": asdict(cover) if cover else None},
            ensure_ascii=False, indent=2, default=str), encoding="utf-8")
    n = len(items)
    problems: dict[str, int] = {}
    for i in items:
        for kind in {re.split(r":|\s\d", p)[0] for p in i["problems"]}:
            problems[kind] = problems.get(kind, 0) + 1
    unsourced = sum(any(p.startswith(UNSOURCED) for p in i["problems"]) for i in items)
    return {"profile": name, "min_retention": ret, "jobs": len(chosen), "answers": n,
            "written_by_model": sum(i["model"] not in ("none", "error", "", None) for i in items),
            "unsourced_rate": round(unsourced / n, 3) if n else None, "problem_counts": problems,
            "seconds": round(time.time() - t0, 1), "llm_calls": dict(llm.usage),
            "pass_rate": round(sum(i["passed"] for i in items) / n, 3) if n else None,
            "needs_review_rate": round(sum(i["needs_review"] for i in items) / n, 3) if n else None,
            "mean_retention": _mean([i["retention"] for i in items]),
            "mean_style_similarity": _mean([i["style_similarity"] for i in items]),
            "mean_attempts": _mean([i["attempts"] for i in items]), "mean_words": _mean([i["words"] for i in items]),
            "homogeneity": {t: round(homogeneity(v), 3) for t, v in by_type.items() if len(v) > 1},
            "items": items}


def _write_csv(path: Path, runs: list[dict]) -> None:
    cols = ["profile", "min_retention", "jobs", "answers", "written_by_model", "pass_rate", "unsourced_rate", "needs_review_rate", "mean_retention",
            "mean_style_similarity", "mean_attempts", "mean_words", "seconds"]
    with path.open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=cols)
        w.writeheader()
        for r in runs:
            w.writerow({c: r.get(c) for c in cols})


def _fmt(v, pct=False):
    if v is None:
        return "—"
    return f"{v:.0%}" if pct else (f"{v:.3f}" if isinstance(v, float) else str(v))


def render_report(res: dict[str, Any], out: Path) -> str:
    ran = [n for n, p in res["profiles"].items() if not p.get("skipped")]
    L = [f"# Experiment · {out.name}", "",
         *(["**No model took part.** These numbers only show the baseline: rule scores and the applicant's own text, unchanged. "
            "They say nothing about how well a model writes.", ""] if ran == [BASELINE] else []),
         f"{res['jobs_total']} jobs, {res['jobs_passed_filter']} passed filters."
         + (f" Profile uses example files: {res['personal_data_examples']}" if res["personal_data_examples"] else ""), ""]
    if res["filtered"]:
        L += ["Filtered out: ", *[f"- {f['company']} · {f['title']}: {'; '.join(f['reasons'])}" for f in res["filtered"]], ""]
    L += ["## Model profile", "", "| profile | Available | Models | Scoring time | Rank agreement with baseline | Score |", "|---|---|---|---|---|---|"]
    for name, p in res["profiles"].items():
        sc = p.get("scoring", {})
        dist = ", ".join(f"{j['company'][:14]}={j['score']}" for j in sc.get("jobs", []))
        models = ", ".join(f"{k} {v}" for k, v in (p.get("models") or {}).items() if v) or "—"
        L.append(f"| {name} | {"No " + json.dumps(p['availability']) if p.get('skipped') else "Yes"} | {models} | "
                 f"{sc.get('seconds', '—')}s | {_fmt(p.get('spearman_vs_baseline'))} | {dist or '—'} |")
    L += ["", "## Scores per job", "",
          "| Job | Mode | Skills | Semantic | Model | Met / partly / not met | Years short | Weighted | Final |",
          "|---|---|---:|---:|---:|---|---:|---:|---:|"]
    for name, p in res["profiles"].items():
        for job in p.get("scoring", {}).get("jobs", []):
            c = job["components"]
            statuses = [r["status"] for r in job.get("requirements", [])]
            counts = " / ".join(str(statuses.count(s)) for s in ("met", "partial", "unmet")) if statuses else "—"
            label = f"{job['company']} · {job['title']}".replace("|", "｜").replace("\n", " ")
            L.append(f"| {label} | **{name}** | {_fmt(c['skills'])} | {_fmt(c['semantic'])} | "
                     f"{_fmt(c.get('llm'))} | {counts} | {_fmt(c.get('experience_gap'))} | "
                     f"{_fmt(job['raw'])} | {job['score']} |")
    L += ["", "Component and weighted scores are 0–1; final scores are 1–5. Required items and missing years can cap the final score. A dash means no data. Each requirement and its evidence is in results.json."]
    L += ["", "## Writing: profile × min_retention", "",
          "| profile | min_retention | Answers | Written by a model | Checks passed | With an unsourced claim | Needs review | Avg retention | Style similarity | Avg attempts | Avg words | Time |",
          "|---|---|---|---|---|---|---|---|---|---|---|---|"]
    for r in res["runs"]:
        limit = "any" if r["min_retention"] is None else f"{r['min_retention']:.2f}"
        L.append(f"| {r['profile']} | {limit} | {r['answers']} | {r.get('written_by_model', '—')} | {_fmt(r['pass_rate'], True)} | {_fmt(r.get('unsourced_rate'), True)} | "
                 f"{_fmt(r['needs_review_rate'], True)} | {_fmt(r['mean_retention'])} | {_fmt(r['mean_style_similarity'])} | "
                 f"{_fmt(r['mean_attempts'])} | {_fmt(r['mean_words'])} | {r['seconds']}s |")
    for r in res["runs"]:
        if r.get("problem_counts"):
            limit = "any" if r["min_retention"] is None else f"{r['min_retention']:.2f}"
            L += ["", f"**What the checks found · {r['profile']} · {limit}** (answers with this problem)", ""]
            L += [f"- {k}: {v}" for k, v in sorted(r["problem_counts"].items(), key=lambda kv: -kv[1])]
    L += ["", "## How to read this", "",
          "- Checks passed counts what the automatic checks found. Needs review also counts drafts a person must read anyway: your unchanged text, and every answer extended with a style profile.",
          "- min_retention only matters where a model rewrites your text. With \"any\" no model wrote, so the limit had nothing to act on. With a style profile, answers keep all your sentences and gain new ones, so only letters can differ.",
          "- baseline is not a model profile: it uses the base text as is, to compare with. Different modes may send different numbers of jobs to the writing stage.",
          "- min_retention is the minimum retention required. When comparing actual retention and pass rates, also look at the number of answers and the manual review.",
          "- Homogeneity is the highest similarity between answers to the same question type at different companies. With few samples it says little about writing quality.",
          "- Drafts are kept in drafts/ in the original run folder. The published summaries are results.json and results.csv.", ""]
    return "\n".join(L)
