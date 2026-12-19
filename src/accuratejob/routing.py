"""投递分档：打完分之后，每个职位走哪条路。

两档（低于 quick_min_score 的不处理）：

| 档位 | 条件 | 准备什么 |
|---|---|---|
| 精投 focus | 分数 ≥ focus_min_score，且不是明显的 overqualified | 按职位排简历 bullet、选简历版本、突出内容、开放题回答；投递页能附求职信就按事实写一封。逐份人工审查 |
| 快投 quick | 分数 = quick_min_score… focus_min_score-1，或者 overqualified | 选简历版本和突出内容；投递页明确有求职信栏时拟一封短信。你确认后提交 |

提交：只有投递渠道不需要登录、也没有人机验证（CAPTCHA / Turnstile）时，才算“可自动提交”。
主流 ATS 都不满足：Workday、SuccessFactors 要先注册登录；Greenhouse、Lever 等托管表单带人机验证。
本模块只判断和说明，不提交任何东西，也不做任何绕过人机验证的事。
"""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

from .config import PersonalData, Settings
from .embeddings import Embedder
from .models import Job, MatchReport

COVER_REQUIRED = re.compile(
    r"cover letters?\s+(?:is|are)\s+(?:required|mandatory)|(?:must|please|be sure to|required to)\s+"
    r"(?:include|submit|attach|upload|provide)\s+(?:a|an|your)?\s*(?:resume\s+and\s+)?cover letter", re.I)
COVER_NONE = re.compile(r"(?:no|without(?: a)?)\s+cover letters?|cover letters?\s+(?:is|are)\s+not\s+(?:required|needed|necessary|accepted)", re.I)
JUNIOR_TITLE = re.compile(r"\b(?:junior|jr\.?|entry[- ]level|intern(?:ship)?|co-?op|student|assistant|clerk|"
                          r"coordinator|technician|trainee|apprentice|new grad(?:uate)?)\b", re.I)

# 不打开投递页时按 ATS 类型判断（Greenhouse 导入时会实际读取投递表单，见 ats.greenhouse_application）
CHANNELS = {
    "workday": ("login", "Workday 投递要先在这家公司的 Workday 站点注册账号并登录"),
    "successfactors": ("login", "SuccessFactors 投递要先注册账号并登录"),
    "greenhouse": ("captcha", "Greenhouse 托管投递表单带人机验证（reCAPTCHA / Turnstile）"),
    "lever": ("captcha", "Lever 托管投递表单带人机验证（hCaptcha）"),
    "linkedin": ("login", "LinkedIn 投递要登录，平台条款禁止自动化操作"),
    "indeed": ("login", "Indeed 投递要登录，平台条款禁止自动化操作"),
}


def cover_letter_slot(job: Job) -> dict[str, str]:
    """投递页能不能附求职信：required / optional / none / unknown，附判断依据。"""
    app = job.extra.get("application") or {}
    if app.get("cover_letter") in {"required", "optional", "none"}:
        return {"slot": app["cover_letter"], "why": f"投递表单（{app.get('source', 'ATS')}）"
                + {"required": "有必填的 Cover Letter 栏", "optional": "有选填的 Cover Letter 栏", "none": "没有 Cover Letter 栏"}[app["cover_letter"]]}
    text = job.description or ""
    if COVER_NONE.search(text):
        return {"slot": "none", "why": "JD 写明不需要求职信"}
    if COVER_REQUIRED.search(text):
        return {"slot": "required", "why": "JD 要求附求职信"}
    if re.search(r"cover letter", text, re.I):
        return {"slot": "optional", "why": "JD 提到求职信"}
    return {"slot": "unknown", "why": "没打开投递表单，不确定有没有求职信栏（多数 ATS 允许附加文件）"}


def submission_channel(job: Job | None = None) -> dict[str, Any]:
    """能不能由程序提交。只有“不用登录、没有人机验证”的渠道才可能；目前没有任何渠道满足，一律人工提交。"""
    app = (job.extra.get("application") or {}) if job else {}
    site = (job.site or "").casefold() if job else ""
    if app.get("hosted") == "company":
        kind, why = "unknown", "公司自建投递页（后台是 Greenhouse），未确认是否有人机验证"
    elif app.get("human_check") in {"captcha", "login"}:
        kind = app["human_check"]
        why = app.get("human_check_detail") or CHANNELS.get(site, (kind, ""))[1]
    elif app.get("human_check") == "unknown":
        kind, why = "unknown", "未能核实表单的验证方式，请在投递页确认"
    elif site in CHANNELS:
        kind, why = CHANNELS[site]
    else:
        kind, why = "unknown", "没有读取投递页，无法确认是否需要登录或人机验证"
    return {"auto_submit": False, "human_check": kind, "why": why,
            "how": "打开投递链接 → 上传选定的简历 → 按需填写求职信和回答 → 你自己点提交 → `accuratejob mark <id> applied`"}


def overqualified(job: Job, match: MatchReport, profile: dict[str, Any]) -> list[str]:
    """职位要求明显低于你当前水平的信号（没有任何信号时返回空列表）。"""
    reasons = []
    target = (profile.get("target") or {}).get("years_of_experience")
    rows = [r for r in match.requirements if r.get("kind") not in {"years", "soft"}]
    must = [r for r in rows if r.get("priority") == "must"]
    all_met = bool(must) and all(r["status"] == "met" for r in must)
    from .filters import required_years
    need = required_years(job.description)
    if type(target) in (int, float) and need is not None and target - need >= 2:
        reasons.append(f"要求 {need} 年，你有 {target:g} 年")
    if JUNIOR_TITLE.search(job.title) and all_met and type(target) in (int, float) and target >= 2:
        reasons.append(f"职位名是初级岗（{JUNIOR_TITLE.search(job.title).group()}），必要条件都已满足")
    if all_met and not match.missing_skills and match.components.get("skills", 0) >= 0.95 and need is not None and type(target) in (int, float) and target > need:
        reasons.append("JD 技能你全都有，年限也超过要求")
    return reasons


def resume_versions(settings: Settings) -> list[dict[str, Any]]:
    """data/resume/.parsed/ 里每份简历的解析记录（原文 + 文件名 + 是否需要重新解析）。"""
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
    """常见技能 + matching.extra_skills 同义词组（与打分用同一张表）。"""
    from .matching import COMMON_SKILLS
    groups = [[t] for t in COMMON_SKILLS]
    for g in settings.get("matching.extra_skills", []) or []:
        aliases = [str(a).strip().casefold() for a in ([g] if isinstance(g, str) else g) if str(a).strip()]
        hit = [x for x in groups if set(x) & set(aliases)]
        groups = [x for x in groups if x not in hit] + ([list(dict.fromkeys(aliases + [a for x in hit for a in x]))] if aliases else [])
    return groups


def pick_resume_file(job: Job, settings: Settings, pd: PersonalData, emb: Embedder) -> dict[str, Any]:
    """在你上传过的几份简历里选最贴这个职位的一份：JD 技能命中数为主，语义相似度为辅。
    选定版本里没写的 JD 技能分两类：你资料里有（可以加进这份简历）和资料里也没有（是差距，不能写进去）。"""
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
        return {"tier": "skip", "why": f"{match.score} 分，低于快投线 {quick_min} 分"}
    slot = cover_letter_slot(job)
    channel = submission_channel(job)
    write_letter = slot["slot"] != "none" if tier == "focus" else slot["slot"] in {"required", "optional"}
    resume_file = pick_resume_file(job, settings, pd, emb)
    reminders = []
    if tier == "focus":
        why = f"{match.score} 分，达到精投线 {focus_min} 分"
        reminders.append("精投：逐条核对求职信和回答里的每个事实，把开头和动机句改成你自己的话，再提交")
        if not write_letter:
            reminders.append("投递页没有求职信栏，提交前请审查其余材料")
    else:
        why = (f"{match.score} 分，在快投区间（{quick_min}–{focus_min - 1}）" if not over
               else "偏 overqualified：" + "；".join(over))
        reminders.append("快投：核实简历版本" + ("和短求职信" if write_letter else "，无需准备求职信")
                         + "，确认无误后由你提交")
    if slot["slot"] == "unknown" and tier == "focus":
        reminders.append("没确认投递页有没有求职信栏：有就附上，没有就不用")
    if not resume_file:
        reminders.append("没有可用的已解析简历，请手动选择并核实简历版本")
    if resume_file.get("stale"):
        reminders.append(f"简历 {resume_file['file']} 改过但没重新解析：先在“简历库”重新解析")
    if resume_file.get("addable"):
        reminders.append("JD 提到、你资料里有、但这份简历没写：" + ", ".join(resume_file["addable"][:6])
                         + "（可以从资料里挑对应的 bullet 加进去）")
    if resume_file.get("gaps"):
        reminders.append("JD 提到、你资料里也没有：" + ", ".join(resume_file["gaps"][:6]) + "（是差距，不要写进简历或求职信）")
    application = job.extra.get("application") or {}
    if application.get("ai_disclaimer"):
        reminders.append("表单有 AI 使用声明，请如实说明使用情况")
    for question in application.get("required_questions") or []:
        reminders.append(f"投递表单必答：{question}")
    if same_company:
        reminders.append(f"这家公司已经有 {same_company} 个职位在队列或已投递：同一家公司短时间内投太多，招聘方会看到")
    if channel["human_check"] != "none":
        reminders.append(f"不能自动提交：{channel['why']}")
    return {"tier": tier, "why": why, "overqualified": over, "cover_letter": slot, "write_letter": write_letter,
            "channel": channel, "resume_file": resume_file, "highlights": match.highlights, "reminders": reminders}


TIER_LABEL = {"focus": "精投", "quick": "快投", "skip": "不投"}


def route_markdown(r: dict[str, Any]) -> list[str]:
    if not r or r.get("tier") == "skip":
        return []
    rf = r.get("resume_file") or {}
    lines = [f"## 投递方案：{TIER_LABEL[r['tier']]}", f"- 原因：{r['why']}"]
    if rf:
        lines.append(f"- 投这份简历：**{rf['file']}**（JD 技能命中 {len(rf['skill_hits'])}/{len(rf['jd_terms'])}，"
                     f"相似度 {rf['similarity']:.2f}）")
        if rf.get("others"):
            lines.append("  - 其他版本：" + "；".join(f"{o['file']} {o['score']:.2f}" for o in rf["others"]))
    else:
        lines.append("- 投这份简历：没有可用的已解析简历（“简历与资料 → 简历库”）")
    lines.append(f"- 突出：{', '.join(r.get('highlights') or []) or '—'}（顺序见 resume.md）")
    cl = r["cover_letter"]
    state = r.get("letter_state", "计划拟稿" if r["write_letter"] else "不写")
    lines.append(f"- 求职信：{state}（{cl['why']}）")
    lines.append(f"- 提交：由你提交。{r['channel']['why']}")
    lines += ["", "**提交前请人工审查：**", *[f"- [ ] {x}" for x in r["reminders"]]]
    return lines
