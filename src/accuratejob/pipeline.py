"""夜间流水线：① 发现 → ② 过滤+打分 → ③ 定制 → ④ 自检 → 早上的队列。"""

from __future__ import annotations

import json
import logging
from dataclasses import asdict
from collections import defaultdict
from pathlib import Path
from typing import Any

from . import cancel
from .checks.style_metrics import homogeneity
from .config import Settings, load_personal
from .db import JobDB
from .discovery import collect
from .bronze import load_bronze
from .embeddings import Embedder
from .filters import apply_filters
from .llm import LLMRouter
from .matching import score_job, semantic_key
from .models import ApplicationPackage, Job
from .profile_rules import derive_fields, stale_fields
from .report import queue_dir, write_index, write_package
from .tailoring import AnswerBank, tailor_job, cover_letter_from_facts
from .routing import route
from .resume import tailor_resume

log = logging.getLogger(__name__)


def run(settings: Settings, *, sample: Path | None = None, offline: bool = False,
        tailor: bool = True, limit: int | None = None, rescore: bool = False,
        bronze_run: Path | None = None, require_ollama: bool = False, refresh_llm: bool = False) -> dict[str, Any]:
    pd = load_personal(settings)
    if pd.using_examples:
        log.warning("以下个人数据还在用 example 文件：%s（复制为 .yaml 并填写）", ", ".join(pd.using_examples))
    if sample is not None and bronze_run is not None:
        raise ValueError("Choose sample or bronze_run, not both")
    if require_ollama and offline:
        raise ValueError("Cannot combine offline and require_ollama")
    if sample is None:
        basics = pd.profile.get("basics", {}) or {}
        if "profile" in pd.using_examples or not basics.get("first_name") or basics["first_name"] == "YOUR_FIRST_NAME":
            raise ValueError("真实职位运行前必须填写个人资料（accuratejob init），不能使用 example 身份")
    llm = LLMRouter(settings, force_offline=offline, require_local=require_ollama)
    emb = Embedder(settings, force_offline=offline, require_local=require_ollama)
    log.info("模型：%s · embedding：%s", llm.describe(), emb.backend)
    if limit is not None and limit < 0:
        raise ValueError("limit must be nonnegative")
    resolver = None
    if not offline and sample is None and settings.get("dedupe.resolve_web", True):
        from .identity import WebResolver
        resolver = WebResolver(max_fetches=int(settings.get("dedupe.max_web_fetches", 40)))
    with JobDB(settings.db_path) as db:
        return _run(settings, pd, llm, emb, db, sample, tailor, limit, rescore or refresh_llm, bronze_run, resolver, refresh_llm)


def _run(settings, pd, llm, emb, db, sample, tailor, limit, rescore, bronze_run, resolver=None, refresh_llm=False):

    # ① 发现
    focus_min = settings.get("routing.focus_min_score", settings.get("matching.min_score_to_tailor", 4))
    threshold = min(focus_min, settings.get("routing.quick_min_score", 3))
    discovery_error = None
    if bronze_run:
        jobs = load_bronze(bronze_run)
        bronze_path = bronze_run
    else:
        try:
            jobs, bronze_path = collect(settings, sample=sample)
        except (RuntimeError, OSError) as exc:
            if sample or not db.pending(threshold):
                raise
            discovery_error = str(exc)
            jobs, bronze_path = [], None
            log.warning("Discovery unavailable, processing backlog: %s", exc)
    if not jobs and sample is None and not db.pending(threshold):
        raise RuntimeError(f"No usable jobs; inspect {bronze_path / 'manifest.json'}")
    fresh = db.insert_new(jobs, resolver=resolver,
                          window_days=int(settings.get("dedupe.fuzzy_window_days", 120)))
    pending = {j.id: j for j in db.pending(threshold)}
    if rescore:
        for job in jobs:
            jid = db.canonical[job.id]
            row = db.get(jid)
            if row["status"] in {"new", "scored", "filtered_out", "deferred"}:
                pending[jid] = db.refresh_pending(jid, job)
    summary: dict[str, Any] = {"scraped": len(jobs), "new": len(fresh), "pending": len(pending), "bronze_run": str(bronze_path),
                               "merged": db.merges, "possible_duplicates": db.possible_dups,
                               "web_fetches": resolver.fetched if resolver else 0}
    if not jobs and not sample:
        summary["discovery_error"] = discovery_error or "No usable new listings"
    log.info("抓取 %d 条，新职位 %d 条，待处理 %d 条", len(jobs), len(fresh), len(pending))

    # ② 过滤 + 打分
    score_options = {"refresh_llm": True} if refresh_llm else {}
    scored = []
    summary["routes"] = dict(focus=0, quick=0, skip=0)
    for job in pending.values():
        cancel.check()
        f = apply_filters(job, settings, pd.profile)
        if not f.passed:
            db.update(job.id, pending_only=True, status="filtered_out", notes={"filter": f.reasons},
                      score=None, raw_score=None, components=None, match_detail=None)
            continue
        m = score_job(job, pd, settings, llm, emb, **score_options)
        plan = route(job, m, settings, pd, emb, same_company=db.recent_company_count(job.id))
        tier = plan["tier"]
        clear_filter = {"notes": None} if db.get(job.id)["status"] == "filtered_out" else {}
        if db.update(job.id, pending_only=True, status="deferred" if tier != "skip" else "scored",
                     score=m.score, raw_score=m.raw, components=m.components,
                     match_detail=json.dumps({**asdict(m), "route": plan, "notes": f.notes, "backend": semantic_key(emb)}, ensure_ascii=False),
                     **clear_filter):
            scored.append((job, f, m, plan))
            summary["routes"][tier] += 1
    if scored:
        from .calibration import calibrate_semantic
        calibrate_semantic(db.conn, settings.output_dir)
    summary["passed_filter"] = len(scored)

    quotas = {"focus": settings.get("tailoring.max_jobs_per_night", 15),
              "quick": settings.get("routing.quick_max_per_night", 10)}
    ranked = sorted(scored, key=lambda s: (-s[2].score, -s[2].raw))
    selected = []
    for tier, cap in quotas.items():
        selected.extend([item for item in ranked if item[3]["tier"] == tier][:cap])
    selected = selected[:limit]
    summary["above_threshold"] = len(scored) - summary["routes"]["skip"]

    # ③④ 定制 + 自检 → 报告
    qdir = queue_dir(settings.output_dir)
    bank = AnswerBank(pd.answers, pd.stories, emb)
    stale = stale_fields(pd.profile)
    by_type = defaultdict(list)
    generated = 0
    for job, f, m, plan in selected:
        cancel.check()
        quick = plan["tier"] == "quick"
        count = db.recent_company_count(job.id)
        if count:
            plan["reminders"] = [x for x in plan["reminders"] if not x.startswith("这家公司已经有")]
            plan["reminders"].append(f"同一家公司近 30 天已有 {count} 个其他职位在队列、已投递或面试，请确认是否重复")
        pkg = ApplicationPackage(job=job, filter=f, match=m, route=plan,
                                 derived_fields=derive_fields(pd.profile, job.title, job.location, job.is_remote))
        pkg.resume = tailor_resume(job, pd.profile, emb, m.highlights, settings.get("resume", {}) or {})
        if not tailor:
            pkg.warnings.append("仅打分；尚未生成申请材料")
        else:
            hook = None
            if not quick:
                use_base = plan["write_letter"] and bool(bank.by_type("cover_letter"))
                pkg.answers, pkg.cover_letter, hook = tailor_job(job, settings, pd, llm, bank, write_letter=use_base)
                if not bank.answers:
                    pkg.warnings.append("预回答库为空，请手写开放题回答")
            if plan["write_letter"] and not pkg.cover_letter:
                pkg.cover_letter = cover_letter_from_facts(job, settings, pd, llm, bank, m.highlights,
                    short=quick, requirements=m.requirements, plan=pkg.resume, hook=hook)
            for a in pkg.answers + ([pkg.cover_letter] if pkg.cover_letter else []):
                if a.text:
                    by_type[a.question_type].append(a.text)
        if plan["write_letter"]:
            letter = pkg.cover_letter
            drafted = bool(letter and letter.text and letter.model != "none")
            plan["letter_state"] = "已拟稿，见 cover_letter.md" if drafted else "待手写或完善底稿"
            if drafted and letter.model == "extractive":
                plan["letter_state"] = "摘录式草稿，需人工修改"
            if not drafted:
                plan["reminders"].append("求职信尚未完成，请先补写并核实")
            elif letter.needs_review:
                plan["reminders"].append("求职信需人工核实事实、开头和动机句")
        else:
            plan["letter_state"] = "不写"
        pkg.warnings += [f"资料过期 · {s}" for s in stale]
        d = write_package(pkg, qdir)
        if db.update(job.id, pending_only=True, status="tailored" if tailor else "deferred", package_dir=str(d)):
            generated += int(tailor)

    from .report import pending_rows
    rows = pending_rows(db, qdir)
    summary["tailored"] = generated
    summary["queue_size"] = len(rows)
    summary["deferred"] = len(db.by_status("deferred"))
    summary["homogeneity"] = {t: homogeneity(v) for t, v in by_type.items() if len(v) > 1}
    summary["llm_usage"] = dict(llm.usage)
    summary["llm_tasks"] = dict(llm.task_usage)
    summary["embedding_backend"] = emb.backend
    summary["embedding_calls"] = emb.calls
    summary["stale"] = stale
    idx = write_index(qdir, rows, summary)
    summary["index"] = str(idx)
    return summary
