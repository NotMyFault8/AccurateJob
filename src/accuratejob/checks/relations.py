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


def _counts_another(claim: str, source: str) -> bool:
    """ "800K+ sensors" from "800K+ sensor readings": the number belongs to the thing the words end with, not to what only describes it."""
    def heads(text: str) -> dict[str, tuple[str, set[str]]]:
        text, out = words_to_digits(text), {}
        for m in _AMOUNT.finditer(text):
            said = []
            for w in re.findall(r"[\w'’&/-]+|[^\w\s]", text[m.end():]):
                if not re.match(r"\w", w) or _NP_ENDS.match(w) or w.lower() == "of" and said or _stem(w.lower()) in _HOW_OFTEN or len(said) == 6:
                    break
                if w.lower() != "of":
                    said.append(_stem(w.lower()))
            if said:
                out[_norm_num(m[2] + (m[3] or ""))] = (said[-1], set(said[:-1]))
        return out
    known = heads(source)
    return any(n in known and head != known[n][0] and head in known[n][1] for n, (head, _) in heads(claim).items())


_BREAKS = STOP | set(_ANY_GROUP) - {"company", "client", "customer", "user", "people", "staff"} | set("with to for in on at by from and or but so that which who while when as into across per every each using via through over under within than of about then after before because".split())
_WHOLE = _BREAKS - _ANY_GROUP             # "data team standups" in one piece
_OF = {"of", "for", "on", "about", "from", "in"}
_VERB_FORM = re.compile(r"(?:\w{2,}(?:ed|ing)|wrote|built|ran|led|made|read|taught|won|cut|sold|set|kept|found|took|gave|got|did|grew|drove|spoke|held|brought|sent|told|met|began|chose|saw|showed|put|paid|spent)", re.I)


def _pieces(text: str, breaks: set[str] = _BREAKS) -> list[tuple[str, list[str], list[str]]]:
    """The word groups of a text, "sensor readings", "weather tables": (what stands before, stems, words), cut at small words and punctuation."""
    out, between, now = [], "", []
    for w in [*re.findall(r"[^\W_][\w'’+#&-]*|[^\w\s]", words_to_digits(text)), "."]:
        if w.lower() in breaks or not re.match(r"\w", w):
            if now:
                out.append((between, [_stem(x.lower()) for x in now], now))
                between, now = "", []
            between += " " + w.lower()
        else:
            now.append(w)
    return out


# "a dashboard to track sales" is a sales dashboard, "a model that predicts churn" a churn model. Not "a script to join sensor readings"
_IS_ABOUT = re.compile(r"(?:track|monitor|report|show|display|visuali[sz]e|analy[sz]e|measure|predict|forecast|explain|compare|summari[sz]e|present|follow|detect|flag|estimate|study|evaluate|assess|examine|explore|review|describe|cover|plan)s?", re.I)


def _recombined(claim: str, source: str, skills) -> bool:
    """Words of the source put together into something it doesn't have: "sensor reports" from "sensor readings … for KPI reports"."""
    known, groups = _content(source), _pieces(source, _WHOLE)
    often = {s[-1] for _, s, _ in groups} & _HOW_OFTEN          # "the report that finance needs monthly": said of the whole
    tools = {_stem(w) for s in skills for w in tokens(s)}

    def together(a: str, b: str) -> bool:
        for i, (_, stems, _) in enumerate(groups):
            if a in stems and b in stems:
                return True
            if i and b in groups[i - 1][1] and a in stems:           # "reports for the pricing team": pricing reports
                link = set(groups[i][0].split())
                if link & _OF and a == stems[-1]:
                    return True
            if i and a in stems[1:] and _IS_ABOUT.fullmatch(groups[i][2][0]) and groups[i][0].split()[-1:] in (["to"], ["that"], ["which"]) and b == groups[i - 1][1][-1]:
                return True
            if i and a == groups[i - 1][1][-1] and b == stems[-1] and set(groups[i][0].split()) <= {"and", "or", "&", ",", "/"}:       # "sensor and weather readings"
                return True
        return False
    for link, stems, words in _pieces(claim):
        said = [(i, x) for i, x in enumerate(stems) if x not in tools | _PERIOD_WORDS]                       # "sensor SQL reports" are sensor reports, too
        for (i, a), (j, b) in zip(said, said[1:]):
            if a not in known or b not in known or {a, b} & often or a[0].isdigit() or b[0].isdigit():
                continue
            if _VERB_FORM.fullmatch(words[i]) or _VERB_FORM.fullmatch(words[j]) or i == 0 and link.split()[-1:] in (["to"], ["i"], ["we"]):
                continue
            head = said[-1][1]
            if not together(a, b) and not (b != head and together(a, head) and together(b, head)):          # "internal churn reports": two words for one thing
                return True
    return False


_JOINS = re.compile(r"\b(?:join|merg|combin|blend|match|link|integrat|reconcil)(?:e|es|s|ed|ing)?\b", re.I)
_MAKES = re.compile(r"(?:build|create|produce|generate|make|prepare|write|feed|power|support|deliver|get|give|update|inform|automate|improve|populate|answer|calculate|compute|find)s?", re.I)
_JOIN_ENDS = {"so", "which", "that", "then", "while", "because", "when", "where", "who", "before", "after", ".", ";", ":", "?", "!"}
_MEANS = {"using", "via", "in", "by", "through"}


def _head(stems: list[str]) -> str:
    """What a word group is about: "reports" in "weekly KPI reports" and in "KPI reports weekly"."""
    return next((x for x in reversed(stems) if x not in _HOW_OFTEN), stems[-1])


def _join_roles(text: str) -> tuple[list[tuple[str, str, list[str]]], bool]:
    """What stands where around "join": (goes in | means | comes out | first, small word before it, stems) for each word group; whether there is a join at all.
    A comma, "and" and "of" go on with what came before; "to" and "with" bring another input, "for" and "to build" what it was done for."""
    out, found = [], False
    text = words_to_digits(text)
    for m in _JOINS.finditer(text):
        found = True
        role = "in"
        for link, stems, words in _pieces(text[m.end():]):
            small = link.split()
            if _JOIN_ENDS & set(small) or small and small[-1] in {"and", "but", ",", "i", "we"} and _VERB_FORM.fullmatch(words[0]) and not words[0].lower().endswith("ing"):
                break
            last = next((w for w in reversed(small) if w not in {"the", "a", "an", "my", "our", "their", "its", "these", "those", "this", "both", "all", "some"}), "")
            if last in {"for", "into"} or last == "to" and (_MAKES.fullmatch(words[0]) or _IS_ABOUT.fullmatch(words[0])) or re.fullmatch(r"(?:build|creat|produc|generat|prepar|writ|feed|mak)ing", words[0], re.I):
                role = "out"
            elif last in _MEANS:
                role = "means"
            elif last and last not in {"and", "or", "&", "/", ",", "of", "(", ")"}:
                role = "in"
            out.append((role, last, stems))
        before = re.split(r"[.;:,]|\b(?:and|but)\b", text[:m.start()])[-1]
        passive = re.search(r"\b(?:is|are|was|were|been|being|got|get)\s+(?:\w+ly\s+|then\s+|also\s+)?$", before, re.I)
        if passive:
            before = re.split(r"[.;:]", text[:m.start()])[-1]
        out += [("in" if passive else "first", (link.split() or [""])[-1], stems) for link, stems, _ in _pieces(before) if passive or re.search(r"\bto\s+(?:\w+ly\s+)?$", before)]
    return out, found


def _joins_another(claim: str, source: str, skills=()) -> bool:
    """What goes in and what comes out: "joined weather tables with KPI reports", "… to KPI reports", "weather tables, KPI reports and readings"
    from "joined readings with weather tables for KPI reports"."""
    (mine, said), (theirs, known) = _join_roles(claim), _join_roles(source)
    if not said or not known:
        return False
    everything, tools = _content(source), {_stem(w) for x in skills for w in tokens(x)}
    inside = {w for role, _, stems in theirs if role in {"in", "means"} for w in stems}
    results = {w for role, _, stems in theirs if role == "out" for w in stems} - inside
    first = _content(_JOINS.split(source)[0])
    for role, link, stems in mine:
        head = _head(stems)
        if head not in everything or head[0].isdigit() or head in _HOW_OFTEN:
            continue
        if role == "in" and head not in inside and not (set(stems) <= tools | _HOW_OFTEN and head not in results):
            return True
        if role == "means" and head in results or role == "first" and link != "for" and head in results - first:
            return True
        if role == "out" and link == "for" and results and head not in results and any(head == _head(s) for r, _, s in theirs if r == "in"):
            return True
    return False


_PERIODS = {"day": "daily", "week": "weekly", "month": "monthly", "quarter": "quarterly", "year": "yearly"}
_PERIOD_WORDS = {_stem(w) for w in (*_PERIODS.values(), "annual", "annually", "hourly", "nightly")}


def _another_rhythm(claim: str, source: str) -> bool:
    """ "joined the readings every week", "wrote weekly SQL" from "SQL to join readings for weekly KPI reports": the week belongs to the reports."""
    # which things of the source each period is said of; at the end of its words it is said of the whole ("the report that finance needs monthly")
    of: dict[str, set[str]] = {}
    for _, stems, _ in _pieces(source, _WHOLE):
        for p in _PERIOD_WORDS & set(stems):
            of.setdefault(p, set()).update({"*"} if stems[-1] == p else set(stems) - _PERIOD_WORDS)
    def wrong(period: str, stems: list[str]) -> bool:
        return period in of and "*" not in of[period] and _head(stems) not in of[period]
    for part in re.split(r"[.;]", claim):
        groups = _pieces(part, _WHOLE)
        for i, (_, stems, _) in enumerate(groups):
            for p in _PERIOD_WORDS & set(stems):
                rest = stems if set(stems) - _PERIOD_WORDS else groups[i + 1][1] if i + 1 < len(groups) else groups[i - 1][1] if i else []
                if rest and wrong(p, rest):
                    return True
        for m in re.finditer(r"\b(?:every|each|per|an?|once an?)\s+(day|week|month|quarter|year)\b", part, re.I):
            if re.search(rf"\b{m[1]}s?\b", source, re.I):
                continue
            before = _pieces(re.split(r"[,:]|\band\b", part[:m.start()])[-1], _WHOLE)
            near = before[-1:] or _pieces(part[m.end():], _WHOLE)[:1]          # "Every week I wrote …": what follows
            if near and wrong(_stem(_PERIODS[m[1].lower()]), near[0][1]):
                return True
    return False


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
    """polarity | action | actor | number | object | recipient, or "" when nothing speaks against the source."""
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
    if _counts_another(claim, source) or _another_rhythm(claim, source):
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
    return "object" if _joins_another(claim, source, vocabulary) or _recombined(claim, source, vocabulary) else ""
