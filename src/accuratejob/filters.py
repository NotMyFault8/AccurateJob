"""② 硬条件过滤：纯规则，零成本，先砍掉明显不合适的职位。"""

from __future__ import annotations

import re
from datetime import date
from typing import Any

from .config import Settings
from .models import FilterResult, Job
from .profile_rules import can_relocate_to

# "3+ years", "minimum of 5 years", "5-7 years of experience", "at least two years"
WORDNUM = {"one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7,
           "eight": 8, "nine": 9, "ten": 10}
YEARS_RE = re.compile(
    r"(?<![\w.])(\d{1,2}|" + "|".join(WORDNUM) + r")\s*(?:\+|plus)?\s*"
    r"(?:(?:-|–|to)\s*\d{1,2}\+?\s*)?(?:years?|yrs?)\b", re.I)
US = r"(?:united states|u\.?s\.?(?:a\.?)?)(?!\w)"
US_ONLY = re.compile(
    rf"\b{US}[- ](?:based (?:applicants|candidates|residents) |residents? |citizens? |applicants? )?only|\bonly (?:in |within )?(?:the )?{US}|"
    rf"\b(?:must|required to|need to) (?:be |currently )?(?:located|based|reside|live|work) (?:in|within) (?:the )?{US}|"
    rf"\b(?:must be|only) (?:legally )?authorized to work in (?:the )?{US}|"
    rf"\b(?:remote|residents?|candidates?) (?:in|within) (?:the )?{US}\s+only", re.I)
BLOCKERS = [
    (re.compile(r"security clearance|secret clearance|top secret", re.I), "需要安全许可（security clearance）"),
    (re.compile(r"must be a (?:u\.?s\.?|us) citizen", re.I), "要求美国公民"),
    (re.compile(r"(?:phd|ph\.d\.?)\s+(?:is\s+)?required", re.I), "要求博士学位"),
]


def required_years(text: str) -> int | None:
    """取明确年限要求的最大下限；忽略明确标为偏好的条件。"""
    vals = []
    from .matching import COMMON_SKILLS, _mentions
    preferred = False
    for chunk in re.split(r"\n|;|(?<=[.!?])\s+|…|,\s+(?=\d)",text or ""):
        clause = chunk.strip(" #*-").lower()
        if re.fullmatch(r"(?:preferred qualifications|nice to have|preferred skills|bonus):?", clause):
            preferred = True
            continue
        if re.match(r"(?:requirements|qualifications|minimum|required|what you need|responsibilities)\b",clause):
            preferred = False
        if preferred or re.search(r"\b(preferred|nice to have|optional|a plus|desirable)\b",clause):
            continue
        for m in YEARS_RE.finditer(clause):
            before, after = clause[:m.start()], clause[m.end():]
            explicit = re.search(r"\b(you have|you bring|candidate|minimum|at least|required|must|need|seeking|looking for)\b",before)
            if not explicit and re.search(r"\b(we|our|company|firm|team|combined|founded|serving|has|brings)\b",before):
                continue
            if not explicit and re.match(r"\s+of industry experience",after) and not re.search(r"required",after):
                continue
            if not (explicit or not (before.strip() or after.strip(" .:")) or re.match(r"['’]?\s*(?:of\s+)?(?:[\w-]+\s+){0,4}experience\b",after)
                    or any(_mentions(after[:55], skill) for skill in COMMON_SKILLS)
                    or re.search(r"\bexperience\b",before)):
                continue
            v = m.group(1)
            vals.append(WORDNUM[v] if v in WORDNUM else int(v))
    return max(vals) if vals else None


# 仅限在读学生的职位（co-op / 实习 / 夏季学生岗）。只认明确的在读要求；
# 同一句里如果也接受已毕业（completed、recent graduate、or equivalent…），就不算。
STUDENT_ONLY = re.compile(
    r"currently (?:enrolled|registered|attending|studying|pursuing)\b|"
    r"\b(?:must|need to|required to|should) be (?:a |an )?(?:current(?:ly)?|full[- ]time|part[- ]time|registered|enrolled)\b"
    r"[^.\n]{0,30}?\b(?:student|enrolled|in (?:a|an) [^.\n]{0,40}?program)|"
    r"\breturning (?:back )?to (?:school|studies|university|college|full[- ]time studies)\b|"
    r"\bworking towards? (?:a |an |your )?(?:bachelor|master|undergraduate|graduate|post-secondary|college|university|"
    r"degree|diploma)|"
    r"\beligible for (?:these|this) (?:student|co-?op|internship) positions?\b|"
    r"\bstudent\s*/\s*co-?op\b|"
    r"\b(?:co-?op|internship) (?:work term|placement)s? (?:through|with|from) (?:your|an? (?:accredited )?)"
    r"(?:school|university|college|institution|post-secondary)", re.I)
GRADS_OK = re.compile(r"\b(?:completed|recent(?:ly)? graduat|new grad|graduated|or equivalent|"
                      r"have (?:a|an) (?:bachelor|degree))", re.I)


# Internship / Co-op 岗位：标题里写明，或 JD 写明只招学生（Student/Coop、在读要求）。
INTERN_TITLE = re.compile(r"\b(?:intern|interns|internship|co-?op|coop|summer students?|student|work term|placement)\b", re.I)


def internship(job: Job) -> str:
    """是 Internship / Co-op 岗位就返回依据，否则返回空串。"""
    if m := INTERN_TITLE.search(job.title or ""):
        return f"标题含 {m.group(0)}"
    if only := student_only(job.description):
        return only
    return ""


def _yyyymm(value: Any) -> str | None:
    m = re.match(r"(\d{4})(?:-(\d{1,2}))?", str(value or "").strip())
    return f"{m.group(1)}-{int(m.group(2) or 12):02d}" if m else None


def enrolled(profile: dict[str, Any], today: date | None = None) -> tuple[bool | None, str]:
    """你现在是否在读。target.currently_student 明确写了就用它；否则看教育经历的毕业 / 预计毕业时间。
    返回 (True / False / None, 依据)；None = 资料里没有日期，判断不了。"""
    explicit = (profile.get("target") or {}).get("currently_student")
    if isinstance(explicit, bool):
        return explicit, "target.currently_student"
    now = (today or date.today()).strftime("%Y-%m")
    ends = [d for e in profile.get("education") or []
            if (d := _yyyymm(e.get("graduated") or e.get("expected") or e.get("end")))]
    if not ends:
        return None, ""
    last = max(ends)
    return (last > now), last


def student_only(description: str) -> str:
    """JD 里明确只招在读学生时，返回那句原文；否则返回空串。"""
    for sentence in re.split(r"(?<=[.!?])\s+|\n+", description or ""):
        if STUDENT_ONLY.search(sentence) and not GRADS_OK.search(sentence):
            return sentence.strip(" *-•\t")[:160]
    return ""


def title_has(title: str, word: str) -> bool:
    """整词匹配；末尾的点可省略（"sr." 也拦 "Sr Analyst"、"Sr. Analyst"）。"""
    w = word.lower().strip()
    core = re.escape(w.rstrip(".")) + (r"\.?" if w.endswith(".") else "")
    return re.search(rf"(?<!\w){core}(?!\w)", title.lower()) is not None


def apply_filters(job: Job, settings: Settings, profile: dict[str, Any]) -> FilterResult:
    cfg = settings.get("filters", {}) or {}
    reasons, notes = [], []
    title = job.title.lower()

    for bad in cfg.get("title_exclude", []):
        if title_has(title, bad):
            reasons.append(f"标题含排除词：{bad}")
            break
    inc = cfg.get("title_include_any") or []
    if inc and not any(w.lower() in title for w in inc):
        reasons.append("标题不含任何目标关键词")
    if job.company.lower() in {c.lower() for c in cfg.get("company_blocklist", [])}:
        reasons.append("公司在黑名单")

    stale_days = settings.get("filters.stale_posting_days", 45)
    try:
        posted = date.fromisoformat(str(job.date_posted)[:10])
    except ValueError:
        posted = None
    if posted and (date.today() - posted).days > stale_days:
        notes.append(f"发布已超过 {stale_days} 天，可能已招满")
    yrs = required_years(job.description)
    max_yrs = cfg.get("max_years_required", 3)
    if yrs is not None and yrs > max_yrs:
        reasons.append(f"要求 {yrs}+ 年经验（上限 {max_yrs}）")
    elif yrs is not None:
        notes.append(f"JD 要求约 {yrs} 年经验")

    requirements = re.sub(
        r"\b(?:no (?:active )?(?:security clearance|secret clearance|top secret clearance) (?:is )?(?:required|needed)|"
        r"(?:security clearance|secret clearance|top secret clearance) (?:is )?not (?:required|needed))\b",
        "", job.description or "", flags=re.I)
    for pat, msg in BLOCKERS:
        if pat.search(requirements):
            reasons.append(msg)

    remote = job.is_remote or bool(re.search(r"\bremote\b", job.location+" "+job.title, re.I))
    restricted = US_ONLY.search(job.title+" "+job.description)
    if remote or restricted:
        from .profile_rules import is_canada
        country = (profile.get("basics") or {}).get("country", "Canada").casefold()
        from .profile_rules import detect_province
        us_location = re.search(rf"\b{US}|,\s*(?:WA|CA|TX|NY|FL|MA|IL|NJ|PA)\b",job.location,re.I)
        if remote and (profile.get("relocation") or {}).get("remote_ok") is False:
            reasons.append("个人设置不接受远程职位")
        elif country in {"canada","ca"} and (restricted or (us_location and not is_canada(job.location))):
            reasons.append("远程职位限制在美国境内")
        rule = profile.get("relocation") or {}
        province = detect_province(job.location)
        if remote and rule.get("rule") == "provinces" and province and province not in rule.get("provinces", []):
            reasons.append("远程职位超出指定省份")
    intern = "" if cfg.get("include_internships", False) else internship(job)
    if intern:
        reasons.append(f"未开启 Internship / Co-op 岗位：{intern}")
    only = "" if intern else student_only(job.description)
    if only:
        is_student, when = enrolled(profile)
        if is_student is False:
            reasons.append(f"仅限在读学生，你已于 {when} 毕业：{only}")
        elif is_student is None:
            notes.append(f"仅限在读学生，资料里没有毕业时间，需确认：{only}")
    reloc = can_relocate_to(profile, job.location, remote)
    if reloc is False:
        reasons.append(f"地点不在可搬迁范围：{job.location}")
    elif reloc is None:
        notes.append(f"地点 {job.location!r} 规则无法判断，需人工确认")

    return FilterResult(passed=not reasons, reasons=reasons, notes=notes)
