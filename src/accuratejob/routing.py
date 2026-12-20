"""Routing: after scoring, decide how each job is handled.

Two tiers (jobs below quick_min_score are not handled):

| Tier | Condition | What is prepared |
|---|---|---|
| focus | score ≥ focus_min_score and not clearly overqualified | resume bullets ordered for the job, resume version, highlights, open question answers; a fact-based letter if the form can take one. You review each one |
| quick | score from quick_min_score to focus_min_score-1, or overqualified | resume version and highlights; a short letter only if the form clearly has a cover letter field. You confirm and submit |

Submitting: a channel could only be automatic if it needed no sign-in and had no CAPTCHA / Turnstile.
No major ATS qualifies: Workday and SuccessFactors need an account; hosted forms on Greenhouse, Lever and others have a CAPTCHA.
This module only judges and explains. It submits nothing and never tries to get around a CAPTCHA.
"""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit

from .config import PersonalData, Settings
from .embeddings import Embedder
from .models import Job, MatchReport

COVER_REQUIRED = re.compile(
    r"cover letters?\s+(?:is|are)\s+(?:required|mandatory)|(?:must|please|be sure to|required to)\s+"
    r"(?:include|submit|attach|upload|provide)\s+(?:a|an|your)?\s*(?:resume\s+and\s+)?cover letter", re.I)
COVER_NONE = re.compile(r"(?:no|without(?: a)?)\s+cover letters?|cover letters?\s+(?:is|are)\s+not\s+(?:required|needed|necessary|accepted)", re.I)
JUNIOR_TITLE = re.compile(r"\b(?:junior|jr\.?|entry[- ]level|intern(?:ship)?|co-?op|student|assistant|clerk|"
                          r"coordinator|technician|trainee|apprentice|new grad(?:uate)?)\b", re.I)

# judged by ATS type when the form isn't opened (importing from Greenhouse does read the form, see ats.greenhouse_application)
CHANNELS = {
    "workday": ("login", "Workday applications need an account on this company's Workday site"),
    "successfactors": ("login", "SuccessFactors applications need an account and sign-in"),
    "greenhouse": ("captcha", "Greenhouse-hosted forms have a CAPTCHA (reCAPTCHA / Turnstile)"),
    "lever": ("captcha", "Lever-hosted forms have a CAPTCHA (hCaptcha)"),
    "linkedin": ("login", "LinkedIn applications need sign-in; its terms forbid automation"),
    "indeed": ("login", "Indeed applications need sign-in; its terms forbid automation"),
}


def cover_letter_slot(job: Job) -> dict[str, str]:
    """Can a cover letter be attached on the application page: required / optional / none / unknown, with the evidence."""
    app = job.extra.get("application") or {}
    if app.get("cover_letter") in {"required", "optional", "none"}:
        return {"slot": app["cover_letter"], "why": f"Application form ({app.get('source', 'ATS')})"
                + {"required": " has a required cover letter field", "optional": " has an optional cover letter field", "none": " has no cover letter field"}[app["cover_letter"]]}
    text = job.description or ""
    if COVER_NONE.search(text):
        return {"slot": "none", "why": "JD says no cover letter needed"}
    if COVER_REQUIRED.search(text):
        return {"slot": "required", "why": "JD asks for a cover letter"}
    if re.search(r"cover letter", text, re.I):
        return {"slot": "optional", "why": "JD mentions a cover letter"}
    return {"slot": "unknown", "why": "Form not opened; unsure whether there's a cover letter field (most ATSs allow attachments)"}


JOB_SITES = {"indeed", "linkedin", "glassdoor", "zip_recruiter", "ziprecruiter", "google"}


def apply_site(job: Job) -> str:
    """Where the apply link really leads: a job found on Indeed is often applied to on the company's own site."""
    site = (job.site or "").casefold()
    host = (urlsplit(job.url or "").hostname or "").casefold()
    if site not in JOB_SITES or not host or site.replace("_", "") in host:
        return site
    if "successfactors" in host:
        return "successfactors"
    from .ats import detect_ats
    ats = detect_ats(job.url)
    return ats if ats in CHANNELS and (ats != "greenhouse" or host.endswith("greenhouse.io")) else "company_site"


def submission_channel(job: Job | None = None) -> dict[str, Any]:
    """Could a program submit this? Only channels without sign-in and CAPTCHA could; none qualifies today, so you always submit yourself."""
    app = (job.extra.get("application") or {}) if job else {}
    site = apply_site(job) if job else ""
    if app.get("hosted") == "company":
        kind, why = "unknown", "Company-built application page (Greenhouse behind it); CAPTCHA not confirmed"
    elif app.get("human_check") in {"captcha", "login"}:
        kind = app["human_check"]
        why = app.get("human_check_detail") or CHANNELS.get(site, (kind, ""))[1]
    elif app.get("human_check") == "unknown":
        kind, why = "unknown", "Couldn't verify the form's verification method; check on the application page"
    elif site in CHANNELS:
        kind, why = CHANNELS[site]
    elif site == "company_site":
        kind, why = "unknown", "Applies on the company's own site, not read; check there whether it needs sign-in or a CAPTCHA"
    else:
        kind, why = "unknown", "Application page not read; can't tell whether sign-in or a CAPTCHA is needed"
    return {"auto_submit": False, "human_check": kind, "why": why,
            "how": "Open the apply link → upload the chosen resume → add the cover letter and answers as needed → you click submit → `accuratejob mark <id> applied`"}


def overqualified(job: Job, match: MatchReport, profile: dict[str, Any]) -> list[str]:
    """Signals that the job asks for clearly less than your level (empty list if there are none)."""
    reasons = []
    target = (profile.get("target") or {}).get("years_of_experience")
    rows = [r for r in match.requirements if r.get("kind") not in {"years", "soft"}]
    must = [r for r in rows if r.get("priority") == "must"]
    all_met = bool(must) and all(r["status"] == "met" for r in must)
    from .filters import required_years
    need = required_years(job.description)
    if type(target) in (int, float) and need is not None and target - need >= 2:
        reasons.append(f"Requires {need} years; you have {target:g}")
    if JUNIOR_TITLE.search(job.title) and all_met and type(target) in (int, float) and target >= 2:
        reasons.append(f"Title is junior ({JUNIOR_TITLE.search(job.title).group()}) and all required criteria are met")
    if all_met and not match.missing_skills and match.components.get("skills", 0) >= 0.95 and need is not None and type(target) in (int, float) and target > need:
        reasons.append("You have every JD skill and more than the required years")
    return reasons


def resume_versions(settings: Settings) -> list[dict[str, Any]]:
    """Parse records of the resumes in data/resume/.parsed/ (text + file name + whether it must be parsed again)."""
    folder = settings.data_dir / "resume" / ".parsed"
    out = []
    for p in sorted(folder.glob("*.json")) if folder.is_dir() and not folder.is_symlink() else []:
        if p.is_symlink():
            continue
        try:
            rec = json.loads(p.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        if (isinstance(rec, dict) and isinstance(rec.get("text"), str) and rec["text"]
                and isinstance(rec.get("filename"), str) and rec["filename"]
                and Path(rec["filename"]).name == rec["filename"]):
            src = settings.data_dir / "resume" / rec["filename"]
            if src.is_symlink():
                continue
            stale = False
            if src.is_file() and rec.get("sha256"):
                import hashlib
                stale = hashlib.sha256(src.read_bytes()).hexdigest() != rec["sha256"]
            out.append({"file": rec["filename"], "text": rec["text"], "exists": src.is_file(), "stale": stale})
    return out


def _skill_terms(settings: Settings) -> list[list[str]]:
    """Common skills + synonym groups from matching.extra_skills (the same table scoring uses)."""
    from .matching import COMMON_SKILLS
    groups = [[t] for t in COMMON_SKILLS]
    for g in settings.get("matching.extra_skills", []) or []:
        aliases = [str(a).strip().casefold() for a in ([g] if isinstance(g, str) else g) if str(a).strip()]
        hit = [x for x in groups if set(x) & set(aliases)]
        groups = [x for x in groups if x not in hit] + ([list(dict.fromkeys(aliases + [a for x in hit for a in x]))] if aliases else [])
    return groups


def pick_resume_file(job: Job, settings: Settings, pd: PersonalData, emb: Embedder) -> dict[str, Any]:
    """Choose the resume you uploaded that fits this job best: mainly by JD skills matched, then by semantic similarity.
    JD skills missing from the chosen version fall into two groups: in your profile (can be added to this resume) and not in your profile (a gap that must not be written in)."""
    from .matching import _mentions, profile_text
    versions = [v for v in resume_versions(settings) if v["exists"]]
    if not versions:
        return {}
    jd_groups = [g for g in _skill_terms(settings) if any(_mentions(job.description, a) for a in g)]
    has = lambda text, g: any(_mentions(text, a) for a in g)  # noqa: E731
    sims = emb.similarity([f"{job.title}\n{job.description}"[:5000]], [v["text"][:5000] for v in versions])[0]
    ranked = []
    for v, sim in zip(versions, sims):
        hits = [g[0] for g in jd_groups if has(v["text"], g)]
        cov = len(hits) / len(jd_groups) if jd_groups else 0.0
        ranked.append({"file": v["file"], "skill_hits": hits, "coverage": round(cov, 3),
                       "similarity": round(float(sim), 3), "score": round(0.6 * cov + 0.4 * float(sim), 3),
                       "stale": v["stale"]})
    ranked.sort(key=lambda r: (-r["score"], r["stale"]))
    best = ranked[0]
    known = profile_text(pd)
    absent = [g for g in jd_groups if g[0] not in best["skill_hits"]]
    best = {**best, "jd_terms": [g[0] for g in jd_groups],
            "addable": [g[0] for g in absent if has(known, g)],
            "gaps": [g[0] for g in absent if not has(known, g)],
            "others": [{k: r[k] for k in ("file", "coverage", "similarity", "score")} for r in ranked[1:]]}
    return best


def route(job: Job, match: MatchReport, settings: Settings, pd: PersonalData, emb: Embedder,
          same_company: int = 0) -> dict[str, Any]:
    focus_min = int(settings.get("routing.focus_min_score", settings.get("matching.min_score_to_tailor", 4)))
    quick_min = int(settings.get("routing.quick_min_score", 3))
    over = overqualified(job, match, pd.profile)
    if match.score >= focus_min and not over:
        tier = "focus"
    elif match.score >= quick_min:
        tier = "quick"
    else:
        return {"tier": "skip", "why": f"Score {match.score}, below the quick cutoff {quick_min}"}
    slot = cover_letter_slot(job)
    channel = submission_channel(job)
    write_letter = slot["slot"] != "none" if tier == "focus" else slot["slot"] in {"required", "optional"}
    resume_file = pick_resume_file(job, settings, pd, emb)
    reminders = []
    if tier == "focus":
        why = f"Score {match.score}, meets the focus cutoff {focus_min}"
        reminders.append("Focus: check every fact in the cover letter and answers, rewrite the opening and motivation in your own words, then submit")
        if not write_letter:
            reminders.append("No cover letter field; review the other materials before submitting")
    else:
        why = (f"Score {match.score}, in the quick range ({quick_min}–{focus_min - 1})" if not over
               else "Possibly overqualified: " + "; ".join(over))
        reminders.append("Quick: confirm the resume version" + (" and short cover letter" if write_letter else " (no cover letter needed)")
                         + ", then you submit")
    if slot["slot"] == "unknown" and tier == "focus":
        reminders.append("Not sure the page has a cover letter field: attach one if it does")
    if not resume_file:
        reminders.append("No usable parsed resume; choose and check a resume version by hand")
    if resume_file.get("stale"):
        reminders.append(f"Resume {resume_file['file']} changed but wasn't re-parsed: parse it again in “Resume library”")
    if resume_file.get("addable"):
        reminders.append("In the JD and your profile but not on this resume: " + ", ".join(resume_file["addable"][:6])
                         + " (you can add the matching bullet from your profile)")
    if resume_file.get("gaps"):
        reminders.append("In the JD but not in your profile: " + ", ".join(resume_file["gaps"][:6]) + " (a gap; don't put it in the resume or letter)")
    application = job.extra.get("application") or {}
    if application.get("ai_disclaimer"):
        reminders.append("The form has an AI-use statement; answer it honestly")
    for question in application.get("required_questions") or []:
        reminders.append(f"Required on the form: {question}")
    if same_company:
        reminders.append(f"Already queued or applied at this company: {same_company} job(s). Too many at one company in a short time is noticeable")
    if channel["human_check"] != "none":
        reminders.append(f"Can't be submitted automatically: {channel['why']}")
    return {"tier": tier, "why": why, "overqualified": over, "cover_letter": slot, "write_letter": write_letter,
            "channel": channel, "resume_file": resume_file, "highlights": match.highlights, "reminders": reminders}


TIER_LABEL = {"focus": "Focus", "quick": "Quick", "skip": "Skip"}


def route_markdown(r: dict[str, Any]) -> list[str]:
    if not r or r.get("tier") == "skip":
        return []
    rf = r.get("resume_file") or {}
    lines = [f"## Plan: {TIER_LABEL[r['tier']]}", f"- Reason: {r['why']}"]
    if rf:
        lines.append(f"- Use this resume: **{rf['file']}** (JD skills matched {len(rf['skill_hits'])}/{len(rf['jd_terms'])}, similarity {rf['similarity']:.2f})")
        if rf.get("others"):
            lines.append("  - Other versions: " + "; ".join(f"{o['file']} {o['score']:.2f}" for o in rf["others"]))
    else:
        lines.append("- Use this resume: no parsed resume available (“Resume & profile → Resume library”)")
    lines.append(f"- Highlight: {', '.join(r.get('highlights') or []) or '—'} (order in resume.md)")
    cl = r["cover_letter"]
    state = r.get("letter_state", "Will draft" if r["write_letter"] else "None")
    lines.append(f"- Cover letter: {state} ({cl['why']})")
    lines.append(f"- Submit: you submit it yourself. {r['channel']['why']}")
    lines += ["", "**Review before submitting:**", *[f"- [ ] {x}" for x in r["reminders"]]]
    return lines
