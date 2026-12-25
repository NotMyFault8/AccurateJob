"""Nightly pipeline: 1. discover → 2. filter + score → 3. tailor → 4. self-check → the morning queue."""

from __future__ import annotations

import json
import logging
from dataclasses import asdict
from collections import defaultdict
from pathlib import Path
from typing import Any

from . import cancel
from .checks.style_metrics import homogeneity
from .config import Explained, Settings, load_personal
from .db import JobDB
from .discovery import collect
from .bronze import load_bronze
from .embeddings import Embedder
from .filters import apply_filters
from .llm import LLMRouter
from .matching import score_job, semantic_key
from .model_profiles import EMBED_STOPPED, cloud_failure_notice, embedding_stopped, model_mode
from .models import ApplicationPackage
from .profile_rules import derive_fields, stale_fields
from .ats import is_import
from .report import queue_dir, write_index, write_package
from .tailoring import AnswerBank, tailor_job, cover_letter_from_facts
from .routing import route
from .resume import tailor_resume
from .tailoring.style import private_style

log = logging.getLogger(__name__)


def require_own_profile(pd) -> None:
    """Real jobs are never prepared with the example identity."""
    basics = pd.profile.get("basics", {}) or {}
    if "profile" in pd.using_examples or not basics.get("first_name") or basics["first_name"] == "YOUR_FIRST_NAME":
        raise Explained("Fill in your own profile (accuratejob init) before running on real jobs; the example identity can't be used")


def run(settings: Settings, *, sample: Path | None = None, offline: bool = False,
        tailor: bool = True, limit: int | None = None, rescore: bool = False,
        bronze_run: Path | None = None, require_ollama: bool = False, refresh_llm: bool = False) -> dict[str, Any]:
    """offline=True calls no model at all: only for tests and the baseline, never offered to users."""
    pd = load_personal(settings)
    if pd.using_examples:
        log.warning("Still using example files for: %s (copy to .yaml and fill in)", ", ".join(pd.using_examples))
    if sample is not None and bronze_run is not None:
        raise Explained("Choose sample or bronze_run, not both")
    if require_ollama and offline:
        raise Explained("Cannot combine offline and require_ollama")
    real = sample is None or is_import(settings.output_dir, sample)      # jobs imported by link are read from a file but are real
    if real:
        require_own_profile(pd)
    llm = LLMRouter(settings, force_offline=offline, require_local=require_ollama)
    emb = Embedder(settings, force_offline=offline, require_local=require_ollama)
    log.info("Model: %s · embedding: %s", llm.describe(), emb.backend)
    models = model_mode(llm, emb, style_private=private_style(pd.style))
    if models.get("notice"):
        log.warning(models["notice"])
    elif models.get("info"):
        log.info("Writing: %s", models["info"])
    if limit is not None and limit < 0:
        raise Explained("limit must be nonnegative")
    resolver = None
    if not offline and real and settings.get("dedupe.resolve_web", True):
        from .identity import WebResolver
        resolver = WebResolver(max_fetches=int(settings.get("dedupe.max_web_fetches", 40)))
    with JobDB(settings.db_path) as db:
        return _run(settings, pd, llm, emb, db, sample, tailor, limit, rescore or refresh_llm, bronze_run, resolver, refresh_llm,
                    models, live=real and bronze_run is None)


class NoJobs(RuntimeError):
    """Nothing came back and nothing waits: a quiet day, not a fault in the program."""
    for_user = True


def _run(settings, pd, llm, emb, db, sample, tailor, limit, rescore, bronze_run, resolver=None, refresh_llm=False, models=None, live=False):
    models = models or {}

    # 1. Discover
    focus_min = settings.get("routing.focus_min_score", settings.get("matching.min_score_to_tailor", 4))
    threshold = min(focus_min, settings.get("routing.quick_min_score", 3))
    retry = llm.has("score")             # a model is there again: jobs it couldn't read before get another try
    reopened = db.reopen_filtered(lambda job: apply_filters(job, settings, pd.profile).passed)
    discovery_error, notices = None, []
    if bronze_run:
        jobs = load_bronze(bronze_run)
        bronze_path = bronze_run
    else:
        try:
            jobs, bronze_path = collect(settings, sample=sample)
        except (RuntimeError, OSError) as exc:
            if sample or not db.pending(threshold, retry=retry):
                raise
            discovery_error = str(exc)
            jobs, bronze_path = [], None
            notices = [discovery_error] if getattr(exc, "for_user", False) else []
            log.warning("Discovery unavailable, processing backlog: %s", exc)
    if bronze_path and sample is None and not bronze_run:
        manifest = bronze_path / "manifest.json"
        notices = (json.loads(manifest.read_text(encoding="utf-8")).get("notices") or []) if manifest.exists() else []
    if not jobs and sample is None and not db.pending(threshold, retry=retry):
        raise NoJobs("\n".join([*notices, f"No usable jobs; inspect {bronze_path / 'manifest.json'}"]))
    fresh = db.insert_new(jobs, resolver=resolver,
                          window_days=int(settings.get("dedupe.fuzzy_window_days", 120)))
    gone = None
    if live:
        from .postings import review_with
        gone = review_with(settings, db, web=resolver is not None and settings.get("queue.check_open", True))
        log.info("Still open? checked %d, closed %d, not seen for long %d", gone["checked"], len(gone["closed"]), len(gone["expired"]))
    pending = {j.id: j for j in db.pending(threshold, retry=retry)}
    if rescore:
        for job in jobs:
            jid = db.canonical[job.id]
            row = db.get(jid)
            if row["status"] == "closed":
                continue
            if row["status"] in {"new", "scored", "filtered_out", "deferred"}:
                pending[jid] = db.refresh_pending(jid, job)
    summary: dict[str, Any] = {"scraped": len(jobs), "new": len(fresh), "pending": len(pending), "reopened": reopened, "bronze_run": str(bronze_path),
                               "merged": db.merges, "possible_duplicates": db.possible_dups,
                               "web_fetches": resolver.fetched if resolver else 0, "models": models}
    if gone:
        summary["postings"] = gone
    if notices:
        summary["discovery_notice"] = "\n".join(notices)
    if not jobs and not sample:
        summary["discovery_error"] = discovery_error or "No usable new listings"
    log.info("Fetched %d, new %d, to process %d", len(jobs), len(fresh), len(pending))

    # 2. Filter + score
    score_options = {"refresh_llm": True} if refresh_llm else {}
    scored = []
    summary["unscored"] = 0
    summary["routes"] = dict(focus=0, quick=0, skip=0)
    for i, job in enumerate(pending.values(), 1):
        cancel.check()
        f = apply_filters(job, settings, pd.profile)
        if not f.passed:
            db.update(job.id, pending_only=True, status="filtered_out", notes={"filter": f.reasons},
                      score=None, raw_score=None, components=None, match_detail=None)
            continue
        if models.get("mode") != "none":           # minutes per job on a computer without a graphics chip; without a model it takes no time
            log.info("Scoring job %d of %d: %s · %s", i, len(pending), job.title, job.company)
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
            summary["unscored"] += m.model_failed
    embedding_stopped(models, emb)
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

    # 3–4. Tailor + self-check → report
    qdir = queue_dir(settings.output_dir)
    bank = AnswerBank(pd.answers, pd.stories, emb)
    stale = stale_fields(pd.profile)
    by_type = defaultdict(list)
    generated = 0
    for i, (job, f, m, plan) in enumerate(selected, 1):
        cancel.check()
        if tailor:
            log.info("Preparing job %d of %d: %s · %s", i, len(selected), job.title, job.company)
        failed_before = len(llm.cloud_failures)
        quick = plan["tier"] == "quick"
        count = db.recent_company_count(job.id)
        if count:
            plan["reminders"] = [x for x in plan["reminders"] if not x.startswith("Already queued or applied at this company")]
            plan["reminders"].append(f"{count} other job(s) at this company were queued, applied to or in interviews in the last 30 days; check this isn't a duplicate")
        pkg = ApplicationPackage(job=job, filter=f, match=m, route=plan, model_notice=models.get("notice", ""),
                                 derived_fields=derive_fields(pd.profile, job.title, job.location, job.is_remote))
        pkg.resume = tailor_resume(job, pd.profile, emb, m.highlights, settings.get("resume", {}) or {})
        if not tailor:
            pkg.warnings.append("Scored only; no materials generated yet")
        else:
            hook = None
            if not quick:
                use_base = plan["write_letter"] and bool(bank.by_type("cover_letter"))
                pkg.answers, pkg.cover_letter, hook = tailor_job(job, settings, pd, llm, bank, write_letter=use_base)
                if not bank.answers:
                    pkg.warnings.append("Answer bank is empty; write the open questions by hand")
            if plan["write_letter"] and not pkg.cover_letter:
                pkg.cover_letter = cover_letter_from_facts(job, settings, pd, llm, bank, m.highlights,
                    short=quick, requirements=m.requirements, plan=pkg.resume, hook=hook)
            for a in pkg.answers + ([pkg.cover_letter] if pkg.cover_letter else []):
                if a.text:
                    by_type[a.question_type].append(a.text)
        if plan["write_letter"]:
            letter = pkg.cover_letter
            drafted = bool(letter and letter.text and letter.model != "none")
            plan["letter_state"] = "Drafted, see cover_letter.md" if drafted else (
                "Your general letter, ready to adapt" if letter and letter.text else "To be written by hand")
            if drafted and letter.model == "extractive":
                plan["letter_state"] = "Draft made of excerpts; needs editing"
            if not drafted and letter and letter.text:
                plan["reminders"].append("No model drafted this letter: adapt your general letter to this job before submitting")
            elif not drafted:
                plan["reminders"].append("Cover letter is unfinished; write it by hand")
            elif letter.needs_review:
                plan["reminders"].append("Check the cover letter's facts, opening and motivation yourself")
        else:
            plan["letter_state"] = "None"
        embedding_stopped(models, emb)
        if models.get("notice") and EMBED_STOPPED in models["notice"] and EMBED_STOPPED not in pkg.model_notice:
            pkg.model_notice = "\n".join(x for x in (pkg.model_notice, EMBED_STOPPED) if x)
        failed = cloud_failure_notice(llm.cloud_failures[failed_before:], llm.cloud.name)
        pkg.model_notice = "\n".join(x for x in (pkg.model_notice, failed) if x)      # one line each: the interface translates by line
        pkg.warnings += [f"Outdated profile info · {s}" for s in stale]
        d = write_package(pkg, qdir)
        if db.update(job.id, pending_only=True, status="tailored" if tailor else "deferred", package_dir=str(d)):
            generated += int(tailor)

    if llm.cloud_failures:
        failed = cloud_failure_notice(llm.cloud_failures, llm.cloud.name)
        log.warning(failed)
        models["notice"] = "\n".join(x for x in (models.get("notice"), failed) if x)
        if models.get("mode") == "model":
            models["mode"] = "partial"

    from .report import pending_rows
    rows = pending_rows(db, qdir)
    summary["tailored"] = generated
    summary["queue_size"] = len(rows)
    summary["deferred"] = len(db.by_status("deferred"))
    summary["homogeneity"] = {t: homogeneity(v) for t, v in by_type.items() if len(v) > 1}
    summary["llm_usage"] = dict(llm.usage)
    summary["llm_tasks"] = dict(llm.task_usage)
    embedding_stopped(models, emb)
    summary["embedding_backend"] = emb.backend
    summary["embeddings"] = emb.status()
    summary["embedding_calls"] = emb.calls
    summary["stale"] = stale
    idx = write_index(qdir, rows, summary)
    summary["index"] = str(idx)
    return summary
