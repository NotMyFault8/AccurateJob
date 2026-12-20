"""Fact check: every hard fact about you in generated text must have a source in your materials.

Rule layer (always runs):
  - numbers / percentages → must appear in the profile, story bank or base answer
  - technology names (Python, Spark...) → must be among your skills or stories
    (skills in the JD that you don't have are what models most easily slip in; these are the main target)
LLM layer (optional): the local model lists unsupported claims about the candidate one by one.
"""

from __future__ import annotations

import re
from typing import Any

from ..llm import LLMRouter
from ..matching import COMMON_SKILLS, _mentions

NUM_RE = re.compile(r"(?<!\w)[$€£]?\d+(?:,\d{3})*(?:\.\d+)?(?:\s*(?:%|×|percent(?:age points?)?\b|million\b|billion\b|[kmx]\b|times\b|years?\b|projects?\b|people\b|engineers?\b|teams?\b|clients?\b|users?\b|reports?\b|rows?\b|months?\b|weeks?\b|days?\b|hours?\b|minutes?\b|seconds?\b|ms\b|gb\b|tb\b|fold\b|\+))?", re.I)

CLAIM_SCHEMA = {
    "type": "object",
    "properties": {"unsupported": {"type": "array", "items": {"type": "string"}}},
    "required": ["unsupported"],
}
CLAIM_SYSTEM = (
    "You verify a job application answer. List every claim ABOUT THE CANDIDATE (their experience, "
    "skills, results, numbers, employers, tools used) that is NOT supported by the SOURCE FACTS. "
    "Statements about the employer or the job are fine and must not be listed. "
    "Return an empty list if everything is supported."
)


def _norm_num(s: str) -> str:
    return re.sub(r"[,\s]", "", s.lower())


def skill_claims(profile: dict[str, Any], stories: list[dict[str, Any]], present: str = "") -> list[str]:
    """Skills you show at the "have" level without writing the word (machine learning ← XGBoost in a project): a letter may name them.
    Related evidence (0.3–0.8) is never a claim, so naming such a skill is still flagged."""
    from ..config import PersonalData
    from ..matching import evidence_units, skill_groups
    from ..skill_evidence import EvidenceTable, claim_lines
    pd = PersonalData(profile=profile or {}, stories=[s for s in stories or [] if isinstance(s, dict)])
    return claim_lines(evidence_units(pd), skill_groups(pd.profile), EvidenceTable(), present=present)


def allowed_text(profile: dict[str, Any], stories: list[dict[str, Any]], base: str = "") -> str:
    import yaml

    kept = {k:profile[k] for k in ("education","experience","skills","projects") if k in profile}
    own = yaml.safe_dump(kept, allow_unicode=True, width=1000000) + "\n" + yaml.safe_dump(stories, allow_unicode=True, width=1000000)
    if own not in _CLAIMS:              # checks run for every answer and draft: the evidence lines depend only on your materials
        if len(_CLAIMS) > 32:
            _CLAIMS.clear()
        _CLAIMS[own] = skill_claims(profile, stories, present=own)
    claims = _CLAIMS[own]
    return (own + "\n" + (base or "") + ("\nShown by evidence:\n" + "\n".join(claims) if claims else "")).lower()


_CLAIMS: dict[str, list[str]] = {}


def rule_check(text: str, allowed: str, jd: str = "", *, number_text=None) -> list[str]:
    problems = []
    allowed_nums = {_norm_num(m) for m in NUM_RE.findall(allowed)}
    for m in NUM_RE.findall((text or "") if number_text is None else number_text):
        n = _norm_num(m)
        bare = re.sub(r"[^\d.]", "", n)
        if not bare or re.fullmatch(r"\d", n):
            continue
        if n not in allowed_nums:
            problems.append(f"Number without a source: {m.strip()}")

    t, jd_l = (text or "").lower(), (jd or "").lower()
    for s in COMMON_SKILLS:
        if _mentions(t, s) and not _mentions(allowed, s):
            src = " (from the JD)" if _mentions(jd_l, s) else ""
            problems.append(f"Skill without a source{src}: {s}")
    return problems


STOP = set("""a an the and or but of to in on at for with by from as is are was were be been being i i'm i've
my me we our you your it its this that these those than then so very really just about into over after before
up down out more most less do did does have has had will would can could should which who what when how""".split())


def tokens(text):
    return re.findall(r"[a-z0-9]+(?:['’-][a-z]+)*", text.lower())


def _stem(w: str) -> str:
    w = w.strip(".'-")
    return re.sub(r"(ing|ed|es|s)$", "", w) if len(w) > 4 else w


def literally_supported(claim: str, allowed: str, min_cover: float = 0.85) -> bool:
    """Clear a warning only when a single source sentence supports the claim by itself; keep it when in doubt."""
    def neg(text):
        return {w for w in tokens(text) if w in {"not", "no", "never", "without", "neither", "nor"} or w.endswith(("n't", "n’t"))}
    def content(text):
        return [_stem(w) for w in tokens(text) if w not in STOP]
    wanted = content(claim)
    if not wanted:
        return False
    # YAML strings are kept unwrapped by allowed_text; split at sentence/field boundaries.
    for sentence in re.split(r"[\n;]+|(?<=[.!?])\s+", allowed):
        if neg(claim) != neg(sentence):
            continue
        if {_norm_num(n) for n in NUM_RE.findall(claim)} - {_norm_num(n) for n in NUM_RE.findall(sentence)}:
            continue
        source = content(sentence)
        # Keep word order and require complete coverage, avoiding bag-of-words role swaps.
        if any(source[i:i + len(wanted)] == wanted for i in range(len(source) - len(wanted) + 1)):
            return True
    return False


def llm_check(text: str, allowed: str, llm: LLMRouter, employer: str = "", *, include_literal=False) -> list[str]:
    res = llm.complete_json("fact_check", CLAIM_SYSTEM,
                            f"EMPLOYER CONTEXT (not evidence of personal experience, ignore employer details and proposed future work when checking claims):\n{employer[:1800]}\nSOURCE FACTS:\n{allowed[:7000]}\n\nANSWER:\n{text}", CLAIM_SCHEMA)
    if isinstance(res, dict):
        claims = [c for c in res.get("unsupported", []) if isinstance(c, str) and (include_literal or not literally_supported(c, allowed))]
        return [f"LLM judged unsupported: {c}" for c in claims][:5]
    return ["LLM fact check unavailable; please confirm by hand"]
