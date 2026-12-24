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
from ..negation import asserted
from ..skill_evidence import ALIASES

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


_SCALE = {"k": 1_000, "m": 1_000_000, "million": 1_000_000, "b": 1_000_000_000, "billion": 1_000_000_000}


def _norm_num(s: str) -> str:
    """One spelling per value: 30 percent = 30%, 2 million = 2M = 2,000,000, 3 times = 3x, 1 year = 1 years.
    Percentage points stay apart from percent: they are different claims."""
    n = re.sub(r"[,\s]", "", s.lower())
    m = re.fullmatch(r"([$€£]?)(\d+(?:\.\d+)?)(\D*)", n)
    if not m:
        return n
    cur, value, unit = m.groups()
    if unit in _SCALE:
        value, unit = f"{float(value) * _SCALE[unit]:.0f}", ""
    if unit.startswith("percentage"):
        unit = "pp"
    elif unit == "percent":
        unit = "%"
    elif unit in {"×", "times"}:
        unit = "x"
    elif len(unit) > 3 and unit.endswith("s"):
        unit = unit[:-1]
    return cur + value + unit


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
    return (own + "\n" + (base or "") + ("\nShown by evidence:\n" + "\n".join(claims) if claims else ""))


_CLAIMS: dict[str, list[str]] = {}


# Aliases that are broader than the skill: "statistical" or "forecasts" in a sentence is not a claim to know a tool.
CONCEPTS = {"machine learning", "deep learning", "predictive modeling", "llm", "statistics", "a/b testing", "forecasting", "time series",
            "data visualization", "data warehouse", "etl", "big data"}
_ABOUT_ME = re.compile(r"\b(?:I|[Mm]y|[Mm]e)\b|^(?:Built|Wrote|Led|Made|Developed|Created|Designed|Implemented|Used|Trained|Automated)\b")
_SLOT = re.compile(r"\b(?:in|with|using|used|use|via|through|on|learned|know)\s+(?=\S)", re.I)
_NAME = re.compile(r"(?:[A-Z][\w.+#-]*|[a-z]+[A-Z][\w.+#-]*)(?:\s+[A-Z][\w.+#-]*)*")
_NOT_TOOLS = set("""january february march april may june july august september october november december monday tuesday wednesday
    thursday friday saturday sunday canada canadian ontario quebec alberta manitoba saskatchewan nova scotia british columbia toronto
    vancouver montreal ottawa calgary edmonton waterloo mississauga markham america american north us usa uk europe new york california
    boston seattle chicago san francisco i""".split())


def named_tools(sentence: str) -> list[str]:
    """Names in the place where a tool goes ("in Dagster", "with SQL, Kestra and FooDB"), for names no skill list knows."""
    out = []
    for slot in _SLOT.finditer(sentence):
        rest = re.split(r"[;:!?]|\.(?:\s|$)|\s(?:for|to|at|from|by|because|when|where|that|which|so)\s", sentence[slot.end():])[0]
        for part in re.split(r",\s*(?:and\s+|or\s+)?|\s+(?:and|or)\s+|/", rest):
            m = _NAME.match(part.strip())
            if m and not {w for w in re.findall(r"\w+", m.group().lower())} <= _NOT_TOOLS:
                out.append(m.group().rstrip(".-"))
    return list(dict.fromkeys(out))


def _spellings(skill: str) -> list[str]:
    return [skill] if skill in CONCEPTS else list(dict.fromkeys([skill, *ALIASES.get(skill, [])]))


_ALL_SPELLINGS = tuple(dict.fromkeys(x for s in COMMON_SKILLS for x in _spellings(s)))


def rule_check(text: str, allowed: str, jd: str = "", *, number_text=None, names: str = "") -> list[str]:
    """names: the employer and job title, which a sentence about you may mention.
    "I have never used Spark" in your materials is no source for having used it, only for saying the same."""
    problems = []
    allowed_nums = {_norm_num(m) for m in NUM_RE.findall(allowed)}
    for m in NUM_RE.findall((text or "") if number_text is None else number_text):
        n = _norm_num(m)
        bare = re.sub(r"[^\d.]", "", n)
        if not bare or re.fullmatch(r"\d", n):
            continue
        if n not in allowed_nums:
            problems.append(f"Number without a source: {m.strip()}")

    text, jd = text or "", jd or ""
    found = set()
    sentences = [x for x in re.split(r"\n+|(?<=[.!?])\s+", text) if _ABOUT_ME.search(x)]
    vocabulary = [*_ALL_SPELLINGS, *dict.fromkeys(n for x in sentences for n in named_tools(x))]
    shown, claimed = asserted(allowed, "own", vocabulary), asserted(text, "own", vocabulary)
    for s in COMMON_SKILLS:
        spelled = [x for x in _spellings(s) if _mentions(text, x)]
        found.update(x.casefold() for x in _spellings(s))
        source = shown if any(_mentions(claimed, x) for x in spelled) else allowed
        if spelled and not any(_mentions(source, x) for x in _spellings(s)):
            src = " (from the JD)" if any(_mentions(jd, x) for x in _spellings(s)) else ""
            problems.append(f"Skill without a source{src}: {s}")
    # Tools no list knows: a name from the posting, or one written like a product (LangSmith), in a sentence about you
    known, named = set(tokens(shown)) | set(tokens(names)), set(tokens(allowed))
    for sentence in sentences:
        said = asserted(sentence, "own", vocabulary)
        for name in named_tools(sentence):
            from_jd = re.search(rf"(?<!\w){re.escape(name)}(?!\w)", jd) is not None
            if name.casefold() in found or set(tokens(name)) <= (known if name in said else known | named) or not (from_jd or re.search(r"[a-z][A-Z]", name)):
                continue
            found.add(name.casefold())
            problems.append(f"Skill without a source{' (from the JD)' if from_jd else ''}: {name}")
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


SOURCE_BUDGET = 9000


def relevant_source(text: str, allowed: str, budget: int = SOURCE_BUDGET) -> str:
    """The source facts for one answer. Materials that fit are sent whole; longer ones by relevance to the answer, in their own
    order. Cutting at a fixed length would drop the stories and the original answer, which come last, and flag true claims."""
    if len(allowed) <= budget:
        return allowed
    wanted = {_stem(w) for w in tokens(text) if w not in STOP}

    def overlap(part: str) -> int:
        return len(wanted & {_stem(w) for w in tokens(part)})
    blocks = re.split(r"\n(?=\S)", allowed)           # one role, project, story or paragraph each
    kept: dict[int, str] = {i: b for i, b in enumerate(blocks) if len(b) < 40}        # section names, company lines
    left = budget - sum(len(b) + 1 for b in kept.values())
    for i in sorted((i for i in range(len(blocks)) if i not in kept), key=lambda i: (-overlap(blocks[i]), i)):
        block = blocks[i]
        if len(block) + 1 > left:                     # too long for what is left: its most relevant lines
            lines, room, chosen = block.split("\n"), left, set()
            for n in sorted(range(len(lines)), key=lambda n: (-overlap(lines[n]), n)):
                if overlap(lines[n]) and len(lines[n]) + 1 <= room:
                    chosen.add(n)
                    room -= len(lines[n]) + 1
            block = "\n".join(lines[n] for n in sorted(chosen))
        if block:
            kept[i] = block
            left -= len(block) + 1
    return "\n".join(kept[i] for i in sorted(kept))[:budget]


def llm_check(text: str, allowed: str, llm: LLMRouter, employer: str = "", *, include_literal=False) -> list[str]:
    res = llm.complete_json("fact_check", CLAIM_SYSTEM,
                            f"EMPLOYER CONTEXT (not evidence of personal experience, ignore employer details and proposed future work when checking claims):\n{employer[:1800]}\nSOURCE FACTS:\n{relevant_source(text, allowed)}\n\nANSWER:\n{text}", CLAIM_SCHEMA)
    if isinstance(res, dict):
        claims = [c for c in res.get("unsupported", []) if isinstance(c, str) and (include_literal or not literally_supported(c, allowed))]
        return [f"LLM judged unsupported: {c}" for c in claims][:5]
    return ["LLM fact check unavailable; please confirm by hand"]
