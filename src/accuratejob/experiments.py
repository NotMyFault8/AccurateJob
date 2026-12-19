"""对比实验：不同模型 profile × 不同 min_retention 在同一批职位上的指标。

  accuratejob experiment --jobs samples/jobs.json --profiles offline,local --retention 0.6,0.7,0.8

- 职位来自 sample JSON 或已校验的 Bronze 批次（--bronze-run），不联网抓取、不写数据库、不进早上的队列
- 打分每个 profile 只跑一次（与 min_retention 无关）；定制在每个 (profile, retention) 组合下各跑一次
- profile 不可用时整组记为 skipped，不静默回落（否则对比没有意义）
- 输出 output/experiments/<时间>/：report.md（人看）、results.json / results.csv（机器读）、drafts/（每份草稿原文）

指标：
  打分   各分数段分布、与 offline 的排序一致性（Spearman）、耗时
  写作   保留率、风格相似度、自检通过率、需人工比例、平均尝试次数、字数、跨公司同质化、耗时、模型调用数
"""

from __future__ import annotations

import csv
import json
import logging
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


def load_jobs(jobs: Path | None = None, bronze_run: Path | None = None) -> list[Job]:
    if bronze_run:
        from .bronze import load_bronze
        return load_bronze(bronze_run)
    from .discovery import load_sample
    return load_sample(jobs)


def _spearman(a: list[float], b: list[float]) -> float | None:
    if len(a) < 3:
        return None
    from scipy.stats import spearmanr  # scikit-learn 依赖 scipy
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
        raise ValueError("请选择模型和 0 到 1 之间的保留率")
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
        s = apply_profile(settings, name)
        ready = availability(settings, name)
        results["profiles"][name] = {"availability": ready}
        if not ready["ready"]:
            log.warning("profile %s 不可用，跳过：%s", name, ready)
            results["profiles"][name]["skipped"] = True
            continue
        offline = name == "offline"
        llm = LLMRouter(s, force_offline=offline)
        emb = Embedder(s, force_offline=offline)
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
        for ret in retentions:
            results["runs"].append(_tailor_grid(with_overrides(s, {"tailoring.min_retention": ret}), pd, name, ret,
                                                chosen, offline, out))
    base = scores_by_profile.get("offline")
    for name, sc in scores_by_profile.items():
        if base and name != "offline":
            ids = [i for i in sc if i in base]
            results["profiles"][name]["spearman_vs_offline"] = _spearman([sc[i] for i in ids], [base[i] for i in ids])
    (out / "results.json").write_text(json.dumps(results, ensure_ascii=False, indent=2, default=str), encoding="utf-8")
    _write_csv(out / "results.csv", results["runs"])
    (out / "report.md").write_text(render_report(results, out), encoding="utf-8")
    return out


def _tailor_grid(s: Settings, pd, name: str, ret: float, chosen, offline: bool, out: Path) -> dict[str, Any]:
    from .tailoring import AnswerBank, tailor_job

    llm = LLMRouter(s, force_offline=offline)
    emb = Embedder(s, force_offline=offline)
    bank = AnswerBank(pd.answers, pd.stories, emb)
    t0 = time.time()
    items, by_type = [], {}
    for j, m in chosen:
        answers, cover, hook = tailor_job(j, s, pd, llm, bank)
        for a in answers + ([cover] if cover else []):
            mt = (a.check.metrics if a.check else {}) or {}
            items.append({"job_id": j.id, "company": j.company, "question_type": a.question_type, "question": a.question,
                          "passed": bool(a.check and a.check.passed and not a.needs_review), "needs_review": a.needs_review,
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
    return {"profile": name, "min_retention": ret, "jobs": len(chosen), "answers": n,
            "seconds": round(time.time() - t0, 1), "llm_calls": dict(llm.usage),
            "pass_rate": round(sum(i["passed"] for i in items) / n, 3) if n else None,
            "needs_review_rate": round(sum(i["needs_review"] for i in items) / n, 3) if n else None,
            "mean_retention": _mean([i["retention"] for i in items]),
            "mean_style_similarity": _mean([i["style_similarity"] for i in items]),
            "mean_attempts": _mean([i["attempts"] for i in items]), "mean_words": _mean([i["words"] for i in items]),
            "homogeneity": {t: round(homogeneity(v), 3) for t, v in by_type.items() if len(v) > 1},
            "items": items}


def _write_csv(path: Path, runs: list[dict]) -> None:
    cols = ["profile", "min_retention", "jobs", "answers", "pass_rate", "needs_review_rate", "mean_retention",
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
    L = [f"# 对比实验 · {out.name}", "",
         f"职位 {res['jobs_total']} 条，通过过滤 {res['jobs_passed_filter']} 条。"
         + (f" 个人资料使用 example：{res['personal_data_examples']}" if res["personal_data_examples"] else ""), ""]
    if res["filtered"]:
        L += ["被过滤：", *[f"- {f['company']} · {f['title']}：{'; '.join(f['reasons'])}" for f in res["filtered"]], ""]
    L += ["## 模型 profile", "", "| profile | 可用 | 打分耗时 | 与 offline 排序一致性 | 分数 |", "|---|---|---|---|---|"]
    for name, p in res["profiles"].items():
        sc = p.get("scoring", {})
        dist = ", ".join(f"{j['company'][:14]}={j['score']}" for j in sc.get("jobs", []))
        L.append(f"| {name} | {'否 ' + json.dumps(p['availability']) if p.get('skipped') else '是'} | "
                 f"{sc.get('seconds', '—')}s | {_fmt(p.get('spearman_vs_offline'))} | {dist or '—'} |")
    L += ["", "## 逐岗打分", "",
          "| 职位 | 模式 | 技能 | 语义 | 模型 | 满足 / 部分 / 未满足 | 年限缺口 | 加权分 | 最终分 |",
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
    L += ["", "分项与加权分为 0–1，最终分为 1–5。必要条件和年限缺口可能限制最终分。"
          "破折号表示没有可用数据。逐条要求与证据见 results.json。"]
    L += ["", "## 写作：profile × min_retention", "",
          "| profile | min_retention | 回答数 | 自检通过 | 需人工 | 平均保留率 | 风格相似度 | 平均尝试 | 平均字数 | 耗时 |",
          "|---|---|---|---|---|---|---|---|---|---|"]
    for r in res["runs"]:
        L.append(f"| {r['profile']} | {r['min_retention']:.2f} | {r['answers']} | {_fmt(r['pass_rate'], True)} | "
                 f"{_fmt(r['needs_review_rate'], True)} | {_fmt(r['mean_retention'])} | {_fmt(r['mean_style_similarity'])} | "
                 f"{_fmt(r['mean_attempts'])} | {_fmt(r['mean_words'])} | {r['seconds']}s |")
    L += ["", "## 怎么读", "",
          "- offline 直接使用底稿，作为对照。不同模式可能有不同数量的职位进入写作环节。",
          "- min_retention 是最低保留率要求。比较实际保留率和自检通过率时，也要看回答数与人工复核结果。",
          "- 同质化指同类题在不同公司之间的最大相似度。样本少时不能据此判断写作质量。",
          "- 原始运行目录的 drafts/ 保存草稿。发布的汇总文件为 results.json 和 results.csv。", ""]
    return "\n".join(L)
