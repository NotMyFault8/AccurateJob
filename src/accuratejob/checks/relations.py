"""Whether a source sentence says the same as a claim, or only uses the same words. Shared words, a high retention and a real quote prove
nothing by themselves: "I used Kubernetes but not SQL" has every word of "I used SQL but not Kubernetes".

mismatch() compares who did it, what was done, to what, whether it was denied, for whom, and which number belongs where.
It knows the common ways of overstating and returns "" when it finds none, so "" is no proof; checks.evidence asks for more."""
from __future__ import annotations

import re

from ..matching import COMMON_SKILLS, _mentions
from ..negation import asserted
from .facts import NUM_RE, STOP, _norm_num, _stem, tokens, words_to_digits

# What was done, from the least to the most. A claim may say less than its source, never more
_ACTS = {k: re.compile(p, re.I) for k, p in {
    "learn": r"\b(?:learn(?:ed|t|ing)?|stud(?:y|ied|ying)|(?:took|taking) (?:a |an |some )?(?:\w+ )?(?:course|class|training)s?|coursework|taught myself|read about|explor(?:ed|ing))\b",
    "assist": r"\b(?:help(?:ed|ing)?|assist(?:ed|ing)?|support(?:ed|ing)?|contribut(?:ed|ing)|participat(?:ed|ing)|took part|shadow(?:ed|ing))\b",
    "use": r"\b(?:us(?:ed|ing)|work(?:ed|ing) (?:with|in|on)|appl(?:ied|ying)|quer(?:ied|ying)|ran|running|tested|tried|prototyped)\b",
    "build": r"\b(?:built|building|develop(?:ed|ing)|creat(?:ed|ing)|design(?:ed|ing)|implement(?:ed|ing)|wrote|written|writing|made|automat(?:ed|ing)|engineered)\b",
    "deploy": r"\b(?:deploy(?:ed|ing|s)?|launch(?:ed|ing)|releas(?:ed|ing)|shipp(?:ed|ing)|productioni[sz](?:ed|ing)|(?:in|into|to) production|roll(?:ed|ing) out|went live)\b",
    "lead": r"\b(?:led(?! to\b)|lead(?:ing)?|manag(?:ed|ing)(?! to\b)|headed|direct(?:ed|ing)|supervis(?:ed|ing)|spearhead(?:ed|ing)|oversaw|overseeing|owned|in charge|responsible for)\b",
    "sole": r"\b(?:independently|solely|single-?handed(?:ly)?|on my own|by myself|alone)\b",
}.items()}
_COVERS = {"learn": {"learn"}, "assist": {"assist"}, "use": {"use", "learn"}, "build": {"build", "use"}, "deploy": {"deploy", "use"}, "lead": {"lead"}, "sole": {"sole"}}
_CLAUSE = re.compile(r"\s*[,;:]\s*(?:and\s+|but\s+|then\s+|while\s+)?|\s+(?:and|but|while|whereas|although|though|then)\s+", re.I)
_OTHERS = re.compile(r"\b(?:(?:my|the|our|a|another)\s+(?:[\w-]+\s+){0,2}?(?:team|manager|colleagues?|supervisor|mentor|boss|co-?workers?|classmates?|partners?|director|department|company)|they|he|she|we|someone(?: else)?)\s+"
                     r"(?:(?:then|also|later|already)\s+)?((?:\w+ed|built|wrote|led|ran|made|won|cut|did|grew|drove|sold|set|got|chose|began)\b)", re.I)
_MINE = re.compile(r"\bI\s+(?:(?:then|also|later|already|have|had)\s+)*(\w+)", re.I)
_WHO = re.compile(r"\b([A-Z][a-z]+)\s+(\w+ed|led|taught|paid|beat)\s+([A-Z][a-z]+)\b")
_TOWARD = re.compile(r"\b(to|for|from)\s+((?:(?!to\b|for\b|from\b|by\b|with\b|in\b|on\b|at\b|and\b|so\b|that\b|which\b)[\w'’&-]+\s*){1,5})", re.I)


def clauses(text: str) -> list[str]:
    """Parts with a verb and an object each; "built and deployed the report" stays one part."""
    out: list[str] = []
    for part in _CLAUSE.split(text):
        if not part.strip():
            continue
        if out and len(tokens(out[-1])) < 3:
            out[-1] += " and " + part
        else:
            out.append(part)
    return out


def acts(clause: str) -> set[str]:
    found = {k for k, p in _ACTS.items() if p.search(clause)}
    for weak in ("learn", "assist"):              # "helped build", "learned to deploy": the weaker word is what you did
        if weak in found and (found - {weak, "sole"}) and _ACTS[weak].search(clause).start() < min(_ACTS[k].search(clause).start() for k in found - {weak, "sole"}):
            return {weak}
    return found


def _with_acts(text: str) -> list[tuple[str, set[str]]]:
    """Each clause with what was done in it; one without a verb of its own ("…and dashboards in SQL") goes on with the one before."""
    out, last = [], set()
    for c in clauses(text):
        last = acts(c) or last
        out.append((c, last))
    return out


def _covered(done: set[str]) -> set[str]:
    return set().union({"assist"}, *(_COVERS[k] for k in done)) if done else {"assist", "use", "learn"}


def _by_others(text: str) -> tuple[set[str], set[str]]:
    others = {_stem(m[1].lower()) for m in _OTHERS.finditer(text)}
    return others, {_stem(m[1].lower()) for m in _MINE.finditer(text)}


def _content(text: str) -> set[str]:
    return {_stem(w) for w in tokens(text) if w not in STOP}


_ANY_GROUP = {"team", "group", "department", "people", "manager", "staff", "client", "customer", "user", "company"}


def _toward(text: str) -> dict[str, set[str]]:
    out: dict[str, set[str]] = {}
    for m in _TOWARD.finditer(text):
        out.setdefault(m[1].lower(), set()).update(_content(m[2]))
    return {k: v - _ANY_GROUP or v for k, v in out.items() if v}


def _numbers_of(clause: str) -> set[str]:
    return {_norm_num(n) for n in NUM_RE.findall(words_to_digits(clause))}


_AMOUNT = re.compile(r"(?:\b(over|more than|at least|above|under|less than|fewer than|nearly|almost|about|around|approximately|roughly|up to)\s+)?"
                     r"(?<![\w.,])[$€£]?(\d+(?:,\d{3})*(?:\.\d+)?)\s*(k|m|million|billion)?\b\s*(\+)?", re.I)
_MORE, _LESS = {"over", "more than", "at least", "above", "+"}, {"under", "less than", "fewer than", "nearly", "almost", "up to"}


def _amounts(text: str) -> dict[str, str]:
    """value → more | less | about | "" ("800K+" and "over 800,000" are the same)."""
    out = {}
    for m in _AMOUNT.finditer(words_to_digits(text)):
        word = (m[1] or m[4] or "").lower()
        out[_norm_num(m[2] + (m[3] or ""))] = "more" if word in _MORE else "less" if word in _LESS else "about" if word else ""
    return out


_NP_ENDS = re.compile(r"^(?:with|to|for|in|on|at|by|from|and|or|but|so|that|which|who|while|when|as|into|across|per|every|each|using|via|through|over|under|within|than|the|a|an|is|are|was|were|then|after|before|because)$", re.I)
_UNIT_OF_TIME = {_stem(w) for w in ("hours", "hour", "minutes", "minute", "days", "day", "weeks", "week", "months", "month", "years", "year", "seconds", "dollars", "points", "times")}
_HOW_OFTEN = {_stem(w) for w in ("weekly", "daily", "monthly", "quarterly", "yearly", "annually", "total", "overall", "together")}


def counted(text: str) -> dict[str, set[str]]:
    """What each number counts: "800K+ sensor readings with weather tables" → {800000: {sensor, reading}}. Percentages count nothing."""
    text, out = words_to_digits(text), {}
    for m in _AMOUNT.finditer(text):
        after = text[m.end():]
        if re.match(r"\s*(?:%|percent\b)", after):
            continue
        said: list[str] = []
        for w in re.findall(r"[\w'’&/-]+|[^\w\s]", after):
            if not re.match(r"\w", w) or _NP_ENDS.match(w):
                break
            if w.lower() == "of":
                continue
            said.append(_stem(w.lower()))
            if said[-1] in _UNIT_OF_TIME or len(said) == 6:
                break
        while said and said[-1] in _HOW_OFTEN:
            said.pop()
        if not said:                                         # "readings (800K+)"
            said = [_stem(w) for w in tokens(re.split(r"[.;]", text[:m.start()])[-1])[-4:] if w not in STOP]
        out.setdefault(_norm_num(m[2] + (m[3] or "")), set()).update(said)
    return out


def _negative(text: str) -> bool:
    return any(w in {"never", "not", "no", "without", "neither", "nor", "nobody", "none"} or w.endswith(("n't", "n’t")) for w in tokens(text))


def without_turned_down(source: str, claim: str, vocabulary) -> str:
    """The source without skills it turns down in passing and the claim doesn't mention: "Used SQL but not Kubernetes" still says "used SQL"."""
    shown = asserted(source, "own", vocabulary)
    for s in vocabulary:
        if _mentions(source, s) and not _mentions(shown, s) and not _mentions(claim, s):
            source = re.sub(rf"(?:,\s*(?:but\s+|and\s+)?|\s+but\s+)(?:not|never)\s+{re.escape(s)}(?!\w),?", "", source, flags=re.I)
    return source


def mismatch(claim: str, source: str, skills=()) -> str:
    """polarity | action | actor | number | recipient, or "" when nothing speaks against the source."""
    vocabulary = sorted(set(COMMON_SKILLS).union(skills))
    named = [s for s in vocabulary if _mentions(claim, s)]
    said, shown = asserted(claim, "own", vocabulary), asserted(source, "own", vocabulary)
    for s in named:
        if _mentions(source, s) and _mentions(said, s) != _mentions(shown, s):
            return "polarity"
    if _negative(claim) != _negative(without_turned_down(source, claim, vocabulary)):
        return "polarity"
    mine, theirs = _with_acts(claim), _with_acts(source)
    allowed = _covered(set().union(*(a for _, a in theirs)))
    if not set().union(*(a for _, a in mine)) <= allowed:
        return "action"
    for s in named:
        places = [a for c, a in theirs if _mentions(c, s)]
        if places and any(places) and not set().union(*(a for c, a in mine if _mentions(c, s))) <= _covered(set().union(*places)):
            return "action"
    who = {(a, b) for a, _, b in _WHO.findall(source)}
    if any((b, a) in who and (a, b) not in who for a, _, b in _WHO.findall(claim)):
        return "actor"
    others, own = _by_others(source)
    claimed_others, _ = _by_others(claim)
    verbs = {_stem(w) for w in tokens(claim)}
    if (others - own - claimed_others) & verbs and not (own & verbs):
        return "actor"
    known = _amounts(source)
    if any(n in known and how != known[n] and (how, known[n]) != ("", "more") for n, how in _amounts(claim).items()):
        return "number"
    counts, everything = counted(source), _content(source)
    if any(counts.get(n) and (what & everything) - counts[n] for n, what in counted(claim).items()):
        return "number"                                  # "800K+ reports" from "800K+ sensor readings … for reports"
    for c, _ in mine:                                    # "A saved 20% and B saved 5%"
        for n in _numbers_of(c):
            with_n = [x for x, _ in theirs if n in _numbers_of(x)]
            other = [x for x, _ in theirs if n not in _numbers_of(x) and _numbers_of(x)]
            if with_n and other:
                right, wrong = set().union(*map(_content, with_n)), set().union(*map(_content, other))
                if _content(c) & (wrong - right) and not _content(c) & (right - wrong - {_stem(n)}) - {_stem(w) for w in tokens(n)}:
                    return "number"
    to, given = _toward(claim), _toward(source)
    if any(k in given and not v & given[k] and v <= everything for k, v in to.items()):
        return "recipient"
    return ""
