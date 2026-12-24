"""2. Hard filters: rules only, no cost; removes clearly unsuitable jobs first."""

from __future__ import annotations

import re
from datetime import date
from typing import Any

from .config import Settings
from .models import FilterResult, Job
from .negation import affirmed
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
    (re.compile(r"must be a (?:u\.?s\.?|us) citizen", re.I), "Requires US citizenship"),
    # "Master's or PhD required" / "MS/PhD required" also accepts the lower degree
    (re.compile(r"(?<!\bor )(?<!\bor a )(?<!/)(?<!/ )\b(?:phd|ph\.d\.?)\s+(?:is\s+)?required", re.I), "Requires a PhD"),
]
OPTIONAL = re.compile(r"\b(?:preferred|nice[- ]to[- ]have|optional|a plus|desirable|desired|an asset|a bonus|an advantage|advantageous|beneficial)\b", re.I)
CLEARANCE = r"(?:security clearance|secret clearance|top[- ]secret(?: clearance)?)"
CLEARANCE_NEEDED = re.compile(      # stated as required, whatever else the sentence calls optional
    rf"{CLEARANCE}[^,.;\n]{{0,30}}(?<!not )\b(?:required|mandatory|a must)\b|"
    rf"\b(?:must|required|requires?|need(?:s|ed)? to|mandatory)\b[^,.;\n]{{0,50}}{CLEARANCE}", re.I)
AGE = re.compile(r"\s*(?:of age\b|old\b|(?:or|and) (?:older|over|above)\b)", re.I)


def _clauses(text: str):
    """Each clause of a posting, lower case, with whether it is optional: worded that way or under a heading such as "Nice to have"."""
    preferred = False
    for chunk in re.split(r"\n|;|(?<=[.!?])\s+|…|,\s+(?=\d)",text or ""):
        clause = chunk.strip(" #*-").lower()
        if re.fullmatch(r"(?:preferred(?: qualifications| skills)?|nice[- ]to[- ]haves?|bonus(?: points)?|assets?):?", clause):
            preferred = True
            continue
        if re.match(r"(?:requirements|qualifications|minimum|required|what you need|responsibilities)\b",clause):
            preferred = False
        yield clause, preferred or bool(OPTIONAL.search(clause))


def needs_clearance(text: str) -> bool:
    """A security clearance is required; one that is only an asset, preferred or not required doesn't count."""
    text = re.sub(rf"\bno (?:active )?{CLEARANCE} (?:is )?(?:required|needed)\b|{CLEARANCE} (?:is )?not (?:required|needed)\b",
                  "", text or "", flags=re.I)
    return any(re.search(CLEARANCE, clause) and (not optional or CLEARANCE_NEEDED.search(clause))
               for clause, optional in _clauses(affirmed(text, "job")))


def required_years(text: str) -> int | None:
    """The largest minimum among explicit year requirements; conditions marked as preferred or not required are ignored."""
    vals = []
    from .matching import COMMON_SKILLS, _mentions
    for clause, optional in _clauses(affirmed(text, "job")):
        if optional:
            continue
        for m in YEARS_RE.finditer(clause):
            before, after = clause[:m.start()], clause[m.end():]
            if AGE.match(after):             # "at least 18 years of age", "a 25 years old firm"
                continue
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


# Jobs only for current students (co-op / internship / summer student). Only explicit enrolment requirements count;
# a sentence that also accepts graduates (completed, recent graduate, or equivalent...) does not.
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


# Internship / co-op jobs: stated in the title, or the JD only takes students (Student/Coop, enrolment required).
INTERN_TITLE = re.compile(r"\b(?:intern|interns|internship|co-?op|coop|summer students?|student|work term|placement)\b", re.I)


def internship(job: Job) -> str:
    """Returns the evidence if it is an internship / co-op job, otherwise an empty string."""
    if m := INTERN_TITLE.search(job.title or ""):
        return f"title contains {m.group(0)}"
    if only := student_only(job.description):
        return only
    return ""


def _yyyymm(value: Any) -> str | None:
    m = re.match(r"(\d{4})(?:-(\d{1,2}))?", str(value or "").strip())
    return f"{m.group(1)}-{int(m.group(2) or 12):02d}" if m else None


def enrolled(profile: dict[str, Any], today: date | None = None) -> tuple[bool | None, str]:
    """Whether you are currently a student. Uses target.currently_student if set, otherwise the (expected) graduation date under education.
    Returns (True / False / None, evidence); None = no date in the profile, can't tell."""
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
    """Returns the sentence if the JD explicitly takes only current students, otherwise an empty string."""
    for sentence in re.split(r"(?<=[.!?])\s+|\n+", description or ""):
        if STUDENT_ONLY.search(sentence) and not GRADS_OK.search(sentence):
            return sentence.strip(" *-•\t")[:160]
    return ""


def title_has(title: str, word: str) -> bool:
    """Whole-word match; a trailing dot is optional ("sr." also catches "Sr Analyst" and "Sr. Analyst")."""
    w = word.lower().strip()
    core = re.escape(w.rstrip(".")) + (r"\.?" if w.endswith(".") else "")
    return re.search(rf"(?<!\w){core}(?!\w)", title.lower()) is not None


def apply_filters(job: Job, settings: Settings, profile: dict[str, Any]) -> FilterResult:
    cfg = settings.get("filters", {}) or {}
    reasons, notes = [], []
    title = job.title.lower()

    for bad in cfg.get("title_exclude", []):
        if title_has(title, bad):
            reasons.append(f"Title has an excluded word: {bad}")
            break
    inc = cfg.get("title_include_any") or []
    if inc and not any(w.lower() in title for w in inc):
        reasons.append("Title has none of the target keywords")
    if job.company.lower() in {c.lower() for c in cfg.get("company_blocklist", [])}:
        reasons.append("Company is blocklisted")

    stale_days = settings.get("filters.stale_posting_days", 45)
    try:
        posted = date.fromisoformat(str(job.date_posted)[:10])
    except ValueError:
        posted = None
    if posted and (date.today() - posted).days > stale_days:
        notes.append(f"Posted over {stale_days} days ago; may be filled")
    yrs = required_years(job.description)
    max_yrs = cfg.get("max_years_required", 3)
    if yrs is not None and yrs > max_yrs:
        reasons.append(f"Requires {yrs}+ years (limit {max_yrs})")
    elif yrs:
        notes.append(f"JD asks for about {yrs} years")

    if needs_clearance(job.description):
        reasons.append("Needs security clearance")
    asked = affirmed(job.description, "job")            # "No PhD required" is no reason to reject
    for pat, msg in BLOCKERS:
        if pat.search(asked):
            reasons.append(msg)

    remote = job.is_remote or bool(re.search(r"\bremote\b", job.location+" "+job.title, re.I))
    restricted = US_ONLY.search(job.title+" "+job.description)
    if remote or restricted:
        from .profile_rules import is_canada
        country = (profile.get("basics") or {}).get("country", "Canada").casefold()
        from .profile_rules import detect_province
        us_location = re.search(rf"\b{US}|,\s*(?:WA|CA|TX|NY|FL|MA|IL|NJ|PA)\b",job.location,re.I)
        if remote and (profile.get("relocation") or {}).get("remote_ok") is False:
            reasons.append("Your settings don't accept remote jobs")
        elif country in {"canada","ca"} and (restricted or (us_location and not is_canada(job.location))):
            reasons.append("Remote role limited to the US")
        rule = profile.get("relocation") or {}
        province = detect_province(job.location)
        if remote and rule.get("rule") == "provinces" and province and province not in rule.get("provinces", []):
            reasons.append("Remote role outside your chosen provinces")
    intern = "" if cfg.get("include_internships", False) else internship(job)
    if intern:
        reasons.append(f"Internship / co-op jobs are off: {intern}")
    only = "" if intern else student_only(job.description)
    if only:
        is_student, when = enrolled(profile)
        if is_student is False:
            reasons.append(f"Students only; you graduated in {when}: {only}")
        elif is_student is None:
            notes.append(f"Students only; no graduation date in your profile, please confirm: {only}")
    reloc = can_relocate_to(profile, job.location, remote)
    if reloc is False:
        reasons.append(f"Location outside your relocation range: {job.location}")
    elif reloc is None:
        notes.append(f"Rules can't judge location {job.location!r}; please confirm")

    return FilterResult(passed=not reasons, reasons=reasons, notes=notes)
