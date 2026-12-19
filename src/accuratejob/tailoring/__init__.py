"""③ 定制：对一个职位生成全部开放题回答 + 求职信。"""

from __future__ import annotations

import re

from ..config import PersonalData, Settings
from ..llm import LLMRouter
from ..models import Job, TailoredAnswer
from .questions import predict_questions
from .retrieval import AnswerBank
from .rewriter import Rewriter, find_hook


def tailor_job(job: Job, settings: Settings, pd: PersonalData, llm: LLMRouter,
               bank: AnswerBank, *, write_letter: bool = True) -> tuple[list[TailoredAnswer], TailoredAnswer | None, str]:
    rw = Rewriter(settings, pd, llm, bank)
    hook = find_hook(job, llm)
    n = int(settings.get("tailoring.predict_questions", 4))
    qs = predict_questions(job, llm, n)
    # Reserve the primary detail for the letter. Use non-overlapping JD excerpts
    # for motivation questions. Behavioural answers can stand on their own.
    pool = []
    for part in re.split(r"\n+|(?<=[.!?])\s+", job.description):
        part = part.strip()
        if not 6 <= len(part.split()) <= 45:
            continue
        if any(part.casefold() in old.casefold() or old.casefold() in part.casefold()
               for old in [hook,*pool] if old):
            continue
        pool.append(part)
    if not hook and pool:
        hook = pool.pop(0)
    answers = []
    for q, kind in qs:
        detail = ""
        if kind in {"why_role","why_company"} and pool:
            similarities = bank.embedder.similarity([f"{q} {job.title}"], pool)[0]
            detail = pool.pop(max(range(len(pool)), key=similarities.__getitem__))
        answers.append(rw.tailor(q, kind, job, detail))
    cover = rw.tailor("Cover letter", "cover_letter", job, hook) if write_letter and bank.answers else None
    return answers, cover, hook


def cover_letter_from_facts(job, settings, pd, llm, bank, highlights, short=False, *,
                            requirements=(), plan=None, hook=None) -> TailoredAnswer:
    from ..matching import education_lines, evidence_units
    from ..resume import tailor_resume
    from ..models import CheckResult

    units = [(kind, owner, text) for kind, owner, text in evidence_units(pd)
             if kind in {"experience", "project"} and text.strip() not in {"...", "…"}]
    selected = []
    for row in requirements:
        if row.get("status") not in {"met", "partial"} or not row.get("evidence"):
            continue
        for kind, owner, text in units:
            if (kind == row.get("source") and row.get("section", owner) == owner
                    and row["evidence"] in text):
                selected.append(text)
                break
    if plan is None:
        plan = tailor_resume(job, pd.profile, bank.embedder, highlights, settings.get("resume", {}))
    originals = {text for _, _, text in units}
    ranked = []
    for sec in plan["sections"] + plan["projects"]:
        if not sec.get("selected", True):
            continue
        owner = (f"{sec['title']} at {sec['company']}" if sec["kind"] == "experience" else f"Project {sec['title']}")
        for b in sec["bullets"]:
            if b["keep"] and b["text"] in originals:
                ranked.append((owner in highlights, b["score"], b["text"]))
    selected.extend(text for _, _, text in sorted(ranked, reverse=True))
    from .letters import select_bullets
    bullets = select_bullets(selected, bank.used_leads)
    openings = bank.by_type("letter_opening")
    opening = None
    if openings:
        sims = bank.embedder.similarity([job.title + " " + job.description], [a["answer"] for a in openings])[0]
        opening = openings[max(range(len(openings)), key=sims.__getitem__)]
    lines = bullets + education_lines(pd.profile)
    if not bullets:
        return TailoredAnswer("Cover letter", "cover_letter", "", "facts", model="none", needs_review=True,
                              check=CheckResult(False, {}, problems=["资料中没有可用事实，请手写求职信"]))
    base = dict(id="facts", question="facts", question_type="facts", answer="\n".join(lines), bullets=bullets, story_ids=[])
    base["opening"] = opening
    rw = Rewriter(settings, pd, llm, bank)
    ans = rw.tailor("Cover letter", "cover_letter", job, find_hook(job, llm) if hook is None else hook,
                    base=base, short=short)
    if ans.text:
        lead = next((r["source"] for r in ans.check.grounding if r["supported"]), bullets[0])
        bank.used_leads.add(lead)
    if opening:
        ans.source_ids.append(opening["id"])
    ans.needs_review = True
    ans.check.passed = False
    ans.check.problems.append("请核对本人开头、动机和正文事实" if opening else
                              "这封信的语气来自简历 bullet，不是你写的原话：投递前把开头和动机句改成你自己的话")
    return ans


__all__ = ["cover_letter_from_facts", "AnswerBank", "Rewriter", "tailor_job", "find_hook", "predict_questions"]
