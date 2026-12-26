"""Fact check: every hard fact about you in generated text must have a source in your materials.

These rules always run:
  - numbers / percentages → must appear in the profile, story bank or base answer
  - technology names (Python, Spark...) → must be among your skills or stories
    (skills in the JD that you don't have are what models most easily slip in; these are the main target)
The verdict on each sentence, with a quote from your materials, is in sentence_verifier.py.
"""

from __future__ import annotations

import re
from enum import Enum
from typing import Any

from ..matching import COMMON_SKILLS, _mentions
from ..negation import asserted
from ..skill_evidence import ALIASES

NUM_RE = re.compile(r"(?<!\w)[$€£]?\d+(?:,\d{3})*(?:\.\d+)?(?:\s*(?:%|×|percent(?:age points?)?\b|million\b|billion\b|[kmx]\b|times\b|years?\b|projects?\b|people\b|engineers?\b|teams?\b|clients?\b|users?\b|reports?\b|rows?\b|months?\b|weeks?\b|days?\b|hours?\b|minutes?\b|seconds?\b|ms\b|gb\b|tb\b|fold\b|\+))?", re.I)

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


def same_number(n: str, numbers: set[str], words: set[str]) -> bool:
    """n as _norm_num gives it. "800,000 rows" is backed by "800K+ rows": the value and, by itself, the thing counted."""
    m = re.fullmatch(r"([$€£]?\d+(?:\.\d+)?)([a-z]{3,})", n)
    return n in numbers or bool(m) and m[1] in numbers and _stem(m[2] + "s") in words


def years_line(profile: dict[str, Any]) -> str:
    """The years of experience you entered yourself, as a line that may be cited."""
    years = ((profile or {}).get("target") or {}).get("years_of_experience")
    return f"I have {years:g} years of experience" if isinstance(years, (int, float)) and years > 0 else ""


def allowed_text(profile: dict[str, Any], stories: list[dict[str, Any]], base: str = "") -> str:
    import yaml

    kept = {k:profile[k] for k in ("education","experience","skills","projects") if k in profile}
    own = yaml.safe_dump(kept, allow_unicode=True, width=1000000) + "\n" + yaml.safe_dump(stories, allow_unicode=True, width=1000000)
    return own + "\n" + years_line(profile) + "\n" + (base or "")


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


class Permission(Enum):
    """Whether a text may say that you have a skill. Decided by your own words only: matching weights, related skills and a model's "met" have no say."""
    ALLOW = "allow"                # you wrote it, in this or an equivalent spelling
    DENY = "deny"                  # you wrote that you don't have it
    UNKNOWN = "unknown"            # you wrote nothing about it


def skill_permission(skill: str, allowed: str, shown: str | None = None) -> Permission:
    """allowed: your materials. shown: the same without what they deny (worked out here when left out)."""
    names = _spellings(skill)
    if any(_mentions(asserted(allowed, "own", names) if shown is None else shown, x) for x in names):
        return Permission.ALLOW
    return Permission.DENY if any(_mentions(allowed, x) for x in names) else Permission.UNKNOWN


_ALL_SPELLINGS = tuple(dict.fromkeys(x for s in COMMON_SKILLS for x in _spellings(s)))


def rule_check(text: str, allowed: str, jd: str = "", *, number_text=None, names: str = "") -> list[str]:
    """names: the employer and job title, which a sentence about you may mention.
    "I have never used Spark" in your materials is no source for having used it, only for saying the same."""
    problems = []
    allowed_nums, allowed_words = {_norm_num(m) for m in NUM_RE.findall(allowed)}, {_stem(w) for w in tokens(allowed)}
    for m in NUM_RE.findall((text or "") if number_text is None else number_text):
        n = _norm_num(m)
        bare = re.sub(r"[^\d.]", "", n)
        if not bare or re.fullmatch(r"\d", n):
            continue
        if not same_number(n, allowed_nums, allowed_words):
            problems.append(f"Number without a source: {m.strip()}")

    text, jd = text or "", jd or ""
    found = set()
    sentences = [x for x in re.split(r"\n+|(?<=[.!?])\s+", text) if _ABOUT_ME.search(x)]
    vocabulary = [*_ALL_SPELLINGS, *dict.fromkeys(n for x in sentences for n in named_tools(x))]
    shown, claimed = asserted(allowed, "own", vocabulary), asserted(text, "own", vocabulary)
    for s in COMMON_SKILLS:
        spelled = [x for x in _spellings(s) if _mentions(text, x)]
        found.update(x.casefold() for x in _spellings(s))
        if not spelled:
            continue
        may = skill_permission(s, allowed, shown)
        if may is Permission.UNKNOWN or may is Permission.DENY and any(_mentions(claimed, x) for x in spelled):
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


_OF_THE = {"regional": "region", "seasonal": "season", "departmental": "department"}          # "differences between regions" are regional differences


def _stem(w: str) -> str:
    w = w.strip(".'-")
    w = _OF_THE.get(w, w)
    return re.sub(r"(ing|ed|es|s)$", "", w) if len(w) > 4 else w


# ---------------------------------------------------------------- hard claims: numbers, credentials, job titles, organizations
_UNITS = {w: i for i, w in enumerate("zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen "
                                     "sixteen seventeen eighteen nineteen".split())}
_TENS = {w: 10 * i for i, w in enumerate("twenty thirty forty fifty sixty seventy eighty ninety".split(), 2)}
_WORD_NUMBER = re.compile(rf"\b(?:({'|'.join(_TENS)})(?:[- ]({'|'.join(list(_UNITS)[1:10])}))?|({'|'.join(_UNITS)}))\b", re.I)


def words_to_digits(text: str) -> str:
    """"Eight years" and "a decade" claim as much as digits do. "One" stays a word unless a year follows."""
    text = re.sub(r"\b(?:a|one) decade\b", "10 years", text, flags=re.I)
    text = re.sub(r"\b(?:(\w+) )?decades\b", lambda m: f"{10 * _UNITS[m[1].lower()]} years" if (m[1] or "").lower() in _UNITS
                  else f"{m[1] + ' ' if m[1] else ''}20 years", text, flags=re.I)
    text = re.sub(r"\b(?:a )?dozen\b", "12", text, flags=re.I)

    def value(m):
        if m[1]:
            return str(_TENS[m[1].lower()] + _UNITS.get((m[2] or "zero").lower(), 0))
        if m[3].lower() == "one" and not re.match(r"\s*years?\b", m.string[m.end():], re.I):
            return m[0]
        return str(_UNITS[m[3].lower()])
    text = _WORD_NUMBER.sub(value, text)
    for pattern, digits in ((r"doubled", "2x"), (r"tripled", "3x"), (r"halved|(?:by|in) half", "50%")):
        text = re.sub(rf"\b(?:{pattern})\b", digits, text, flags=re.I)
    return text


_CREDENTIALS = {k: re.compile(rf"(?<!\w)(?:{p})(?!\w)", re.I) for k, p in {
    "PhD": r"ph\.?\s?d\.?|doctorate|doctoral", "MBA": r"mba",
    "master's degree": r"master['’]?s?(?: degree| of \w+)|master['’]s|m\.?sc\.?|ms in",
    "bachelor's degree": r"bachelor['’]?s?|b\.?sc\.?|b\.?a\.? in",
    "CPA": r"cpa|(?:certified|chartered) (?:public |professional )?accountant", "CFA": r"cfa", "PMP": r"pmp",
    "certification": r"certifi(?:ed|cations?|cates?)", "license": r"licen[sc]ed", "award": r"awards?|award-winning"}.items()}
_JOB = (r"((?:[\w-]+\s+){0,3}?(?:manager|director|lead|leader|head|vp|president|"
        r"engineer|scientist|consultant|accountant|founder|officer|architect|supervisor|executive|analyst|developer)"
        r"(?:\s+(?:intern|trainee|apprentice|assistant|associate|student|volunteer|co-?op))?)")
# "as an analyst", "as Northwind's analyst" | "my analyst role", "the analyst position at Northwind" | "Analyst at Northwind, I built …"
_TITLE = [re.compile(x, re.I) for x in (rf"\b(?:as|was|am|became|been|being)\s+(?:(?:an?|the|their|its)\s+)?(?:[\w-]+['’]s\s+)?{_JOB}\b",
                                        rf"\bmy\s+{_JOB}\s+(?:role|position|job|post)\b", rf"\b(?:the|an?)\s+{_JOB}\s+(?:role|position|job|post)\s+(?:at|with)\b",
                                        rf"^(?![^,]*?\b(?:as|in|for|with|my|the|an?)\b[^,]*?\bat\b){_JOB}\s+at\s+\w[^,]*,\s+I\b")]
# "Data Analyst Intern" is no source for "as a Data Analyst": these words next to a title make it a smaller one
_SMALLER = {"intern", "internship", "trainee", "apprentice", "assistant", "associate", "junior", "jr", "student", "volunteer", "co-op", "coop", "acting", "interim", "deputy", "vice", "aspiring",
            "placement", "practicum", "term"}
_AHEAD = re.compile(r"\b(?:would|will|appl(?:y|ying)|interested|hop(?:e|ing)|want|like to|look forward|excit\w+)\b|['’](?:d|ll)\b", re.I)
_ORG = re.compile(r"\b(?:[Aa]t|[Ff]or|[Ww]ith|[Jj]oin(?:ed|ing)?|[Ff]rom|[Bb]y)\s+(?:the\s+)?([A-Z][\w&'’-]*(?:\s+[A-Z][\w&'’-]*)*)")
_NOT_NAMES = {"i", "i'm", "i’m", "i've", "i’ve", "the", "my", "we", "our"}
_PRAISE = {"new", "better", "good", "great", "stronger", "careful"}


def _name_words(text: str) -> list[str]:
    return [re.sub(r"['’]s$", "", w) for w in tokens(text)]


def _numbers(text: str) -> set[str]:
    return {_norm_num(n) for n in NUM_RE.findall(words_to_digits(text))}


def hard_claims(text: str) -> set[tuple[str, str]]:
    """The parts of a sentence that are either in your materials or false: (number | credential | title | name, value)."""
    out = {("number", n) for n in _numbers(text) if re.search(r"\d", n) and not re.fullmatch(r"\d", n)}
    out |= {("credential", name) for name, pattern in _CREDENTIALS.items() if pattern.search(text)}
    out |= {("title", " ".join(w for w in tokens(m[1]) if w not in _PRAISE)) for pattern in _TITLE for m in pattern.finditer(text)}
    for m in _ORG.finditer(text):
        words = [w for w in _name_words(m[1]) if w not in _NOT_NAMES]
        if words and not set(words) <= _NOT_TOOLS:
            out.add(("name", " ".join(words)))
    return out


def _smaller(title: list[str], line: list[str]) -> bool:
    """Whether the line has the title only with a word next to it that the claim leaves out: an intern, an assistant, a junior."""
    if set(title) & _SMALLER:
        return False
    if line[:1] == ["title"] or len(line) <= 8:             # a line that is a title, not a sentence: "Data Analyst, Summer 2023 Intern"
        return bool(set(line) & _SMALLER)
    places = [i for i in range(len(line) - len(title) + 1) if line[i:i + len(title)] == title]
    return bool(places) and all(set(line[max(0, i - 1):i] + line[i + len(title):i + len(title) + 1]) & _SMALLER for i in places)


def missing_claims(text: str, allowed: str, names: str = "") -> list[tuple[str, str]]:
    """Hard claims with no source. names: the employer and job title, which any sentence may mention."""
    claims = hard_claims(text)
    if not claims:
        return []
    have, numbers = hard_claims(allowed), _numbers(allowed) | _numbers(names)
    lines = [tokens(x) for x in re.split(r"[\n;]+", allowed)]
    theirs = set(_name_words(names))
    orgs = [set(n.split()) <= theirs for kind, n in claims if kind == "name"]
    elsewhere, here = not all(orgs), any(orgs)              # it speaks of another employer, or of this one
    known = set(_name_words(allowed)) | set(_name_words(names))

    def sourced(kind, value):
        if kind != "title" and (kind, value) in have:
            return True
        if kind == "number":             # "two product teams" backs "two teams": a plain count next to the same count with a unit
            bare = re.match(r"\d+(?:\.\d+)?(?=[a-z]{3,}$|$)", value)
            return value in numbers or bool(bare) and (bare[0] in numbers or bare[0] == value and any(
                re.fullmatch(re.escape(value) + r"[a-z]{3,}", n) for n in numbers))
        if kind == "title":              # all words in one line of yours: "data" and "manager" from two lines are no title
            words = value.split()
            mine = [line for line in lines if set(words) <= set(line)]
            return any(not _smaller(words, line) for line in mine) or set(words) <= set(tokens(names)) and not elsewhere and (not mine or here or bool(_AHEAD.search(text)))
        return kind == "name" and set(value.split()) <= known
    return [c for c in sorted(claims) if not sourced(*c)]
