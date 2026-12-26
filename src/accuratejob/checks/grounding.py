"""Check personal statements in a cover letter. Each one must be backed by a single source text."""
from __future__ import annotations

import re

from ..matching import COMMON_SKILLS, _mentions
from ..negation import asserted
from .facts import NUM_RE, STOP, _norm_num, _numbers, _stem, missing_claims, named_tools, same_number, tokens, words_to_digits
from .relations import _ANY_GROUP, _ACTS, _content, _covered, _root, _toward, acts, did, done_with_it, mismatch, without_turned_down

_BOUNDARY = re.compile(r"\n+|(?<=[.!?])\s+(?=\S)")
_FIRST = re.compile(r"\b(?:i|my|me|we|our|mine)\b", re.I)
_CLOSING = re.compile(r"^(?:best(?: regards)?|sincerely|kind regards|regards|thanks|thank you)[,.! ]*$", re.I)
# W4: sentences about past results without "I" (active or passive) also describe experience. General present-tense truths don't.
_OUTCOME = re.compile(r"\b(?:reduced|improved|increased|helped|enabled|saved|drove|delivered|resulted in|led to|"
                      r"boosted|lowered|decreased|doubled|halved|accelerated|streamlined|eliminated|achieved|"
                      r"grew|raised|automated|optimized|optimised)\b", re.I)
# W3: "what I would do in this job". It isn't about the past, but must not smuggle in experience.
_PLAN = re.compile(r"^(?:I would|I[’']d|I want to|I[’']m curious|I am curious|I[’']ll|I will|I plan to|I hope to)\b", re.I)
_STILL_PLAN = re.compile(r"\bI[’']d\b|\bwhat I (?:find|see|learn|notice)\b")      # "…, and I'd explain what I find"
_PLAN_PAST = re.compile(r"\b(?:my|again|previously|already|before|as I (?:did|have)|have|had|used to|years?|"
                        r"did|was|were|helped)\b", re.I)
_ACTION = re.compile(r"^(?:built|wrote|led|made|managed|developed|created|designed|implemented|used|trained|delivered|automated|presented)\b", re.I)


# Words that speak of a career, and sentence shapes that tell of one without "I": "With ten years in banking, …",
# "Leading large teams taught this lesson.", "Spearheaded a migration."
_CAREER = re.compile(r"\b(?:experience|background|expertise|track record|career|veteran|seasoned|fluent|years?|decades?)\b", re.I)
_FRAGMENT = re.compile(r"^(?:as an?|with|having|bringing)\b", re.I)
_LESSON = re.compile(r"^(?:[A-Z][a-z]+ing\b.*|\w+\s+)\b(?:taught|showed|gave|made|built|meant|helped|led|was|were|proved|sharpened|prepared)\b")
_PAST_ACTION = re.compile(r"^(?:[A-Z][a-z]+ed|Oversaw|Ran|Won|Grew|Taught|Sold|Drove|Led|Built)\s+(?:an?|the|all|over|more|teams?|people|\d+)\b")
_ABOUT_JOB = re.compile(r"^(?:the|this|your|that)\s+(?:[\w-]+\s+){0,2}?(?:role|posting|position|job|team|opening|company|description)\b", re.I)
_INTENT = re.compile(r"^I(?:['’]m| am)? (?:applying|writing to apply) for\b", re.I)
_INTENT_WORDS = {"the", "a", "an", "your", "role", "position", "job", "opening", "at", "with", "in", "team", "on", "of"}


# Small words an edit may add without saying more about you
_HARMLESS = {_stem(w) for w in """also first then later next finally once while because since when where which mainly mostly often usually again part time
    work job role there here there's i'd i'll during within along together myself own each every other another both two same different such only still even
    using used use as well like some any all one way thing things kind get got""".split()}
_IRREGULAR = (r"was|were|had|did|got|gave|made|took|told|said|saw|won|led|built|wrote|ran|grew|drove|cut|held|kept|came|became|began|chose|found|brought|bought|"
              r"taught|thought|sent|sold|spoke|stood|went|relied|loved|knew|felt|heard|met|paid|lost|left")
# The same in the past and the present, or rare: they begin an action after "and", but alone don't tell of the past
_ALSO_VERBS = (r"read|set(?! of\b)|put|let|hit|split|spread|shut|cost|bid|quit|spent|swept|caught|dealt|fought|sought|threw|drew|flew|hung|lent|bent|shot|sang|spun|stuck|struck|swore|tore|woke|wore|wove|fed|"
               r"bred|dug|froze|hid|rode|rose|shook|slid|sped|strove|withdrew|overcame|undertook|undid|redid|rewrote|rebuilt|reran|oversaw|foresaw|broke|laid|lit|meant|understood|learnt|began|gathered")
_PAST = re.compile(rf"\b(?:{_IRREGULAR})\b|\b(?!(?:need|requir|bas|relat|detail|advanc|unit|embedd|distribut|automat)ed\b)[a-z]{{2,}}ed\b", re.I)
_NOT_PAST = re.compile(r"\b(?:an?|the|is|are|be|been|being|get|gets|by|of|with|your|well|to|for|and|or|in|on|how|more|most|clearly|properly|not|can|will|would)\s+$", re.I)
_COMPARED = re.compile(r"\b(?:nobody|no one|no-one|everyone|everybody|(?:any|some)(?:one|body)(?: else)?|(?:the|my|our) (?:last|former|previous|old)\b|than (?:others|anyone|anybody|my|the rest|peers)|as (?:fast|well|good) as)\b", re.I)
_OUTSIDER = re.compile(r"\b(?:board|executives?|ceo|cfo|cto|leadership|clients?|customers?|banks?|investors?|managers?|directors?|colleagues?|peers?|judges?|partners?|users?|press)\b", re.I)
_POINTS_BACK = re.compile(r"\b(?:it|this|these|those|them)\b", re.I)


def tells_the_past(sentence: str) -> bool:
    """A sentence without "I" that still tells what happened: "The board praised it.", "Trusted by three banks."."""
    if re.match(r"^[A-Z]\w+ed\s+(?:by|across|for|at|in|with)\b", sentence):
        return True
    for m in _PAST.finditer(sentence):
        if not _NOT_PAST.search(sentence[:m.start()]):
            return True
    return False


def _about_others(sentence: str, known: str) -> bool:
    """What people did with your work, how you compare, what happened: claims, unless the posting says the same."""
    if _content(sentence) <= _content(known) | _HARMLESS:
        return False
    outsiders = {_stem(w.lower()) for w in _OUTSIDER.findall(sentence)} - _content(known)
    return tells_the_past(sentence) or bool(_COMPARED.search(sentence)) or bool(outsiders and _POINTS_BACK.search(sentence))


_DENIAL = {_stem(w) for w in ("not", "never")}


def added_words(sentence: str, source: str, labels=frozenset()) -> set[str]:
    """What the sentence says beyond its source, as stems. Numbers are compared elsewhere, by value."""
    mild = _covered(set().union(*(acts(c) for c in re.split(r"[,;]|\band\b", source))))
    allowed = {_stem(w) for k in mild for m in _ACTS[k].finditer(sentence) for w in tokens(m[0])}
    allowed |= {_stem(w) for m in _ACTS["assist"].finditer(sentence) for w in tokens(m[0])}
    done = did(source)
    allowed |= {_stem(m[1].lower()) for m in re.finditer(r"\bto (\w+)", sentence, re.I) if _root(m[1]) in done}          # "used Python to automate it" for "automated it in Python"
    return {w for w in _content(sentence) if not w[0].isdigit()} - _content(source) - set(labels) - _HARMLESS - allowed - _DENIAL          # mismatch() compares denials


# ---------------------------------------------------------------- what belongs together: an action, its object, and for whom
_VERB = rf"(?:(?:I|we)\s+)?(?:(?:then|later|also|often|first|finally|once)\s+)*(?:{_IRREGULAR}|{_ALSO_VERBS}|(?!(?:need|requir|bas|relat|detail|advanc|unit|embedd|distribut|automat|weight|combin|unstructur|structur|varied|limit)(?:ed)?\b)[a-z]{{2,}}ed)\b"
_NEXT_ACTION = re.compile(rf"\s*[,;]?\s+(?:and|but|then)\s+(?={_VERB})|\s*[,;]\s*(?=(?:then\s+)?{_VERB})", re.I)
_REFERS_BACK = re.compile(r"\b(?:it|them|this|that|these|those)\b(?=\s*(?:$|[.,;!?)]|(?:to|for|in|at|with|by|on|from|and|so|every|each|weekly|monthly|daily)\b))", re.I)

_SIDE_CLAUSE = re.compile(r"\b(?:so|because|while|when|where|which|after|before|until|if)\b", re.I)       # "packaged the script so teammates could rerun it": "it" is the script


# A line in the present, "Build dashboards and present findings": only where the line itself begins with such a verb
_BASE = (r"(?:analy[sz]e|archive|assist|audit|automate|build|check|clean|coach|collect|compile|configure|coordinate|create|debug|define|deliver|deploy|design|develop|document|draft|evaluate|explain|explore|extract|forecast|"
         r"gather|help|identify|implement|improve|integrate|investigate|join|launch|lead|load|maintain|manage|measure|merge|migrate|model|monitor|optimi[sz]e|organi[sz]e|own|plan|prepare|present|process|produce|program|"
         r"query|read|report|research|review|run|schedule|sell|ship|support|teach|test|track|train|translate|update|use|validate|visuali[sz]e|write)")
_PRESENT = re.compile(rf"^\W*(?:(?:I|we)\s+)?{_BASE}\s", re.I)
_NEXT_PRESENT = re.compile(rf"\s*[,;]?\s+(?:and|but|then)\s+(?=(?:(?:I|we)\s+)?(?:(?:then|also|later)\s+)?{_BASE}\s+(?!(?:and|or|with|for|in|to)\b)\w)", re.I)


_WITH_WHAT = re.compile(r"\s*(?:I\s+)?(?:using|with|via|through)\s+[^,.;]+?,?\s*", re.I)


def actions(text: str) -> list[str]:
    """The text cut where another action begins: "wrote the report | presented the findings to the team". What says "it" stays with what it refers to,
    and so does a verb without an object of its own ("built and deployed the API")."""
    out: list[str] = []
    for sentence in split_sentences(text):
        parts = [p for q in _NEXT_ACTION.split(sentence) if q for p in (_NEXT_PRESENT.split(q) if _PRESENT.match(sentence) else [q]) if p and p.strip()]
        here: list[str] = []
        for part in parts:
            if len(here) == 1 and _WITH_WHAT.fullmatch(here[0]):          # "Using SQL, joined the tables"
                here[0] += ", " + part
            elif here and (_REFERS_BACK.search(_SIDE_CLAUSE.split(part)[0]) or len(_content(here[-1])) < 2):
                here[-1] += " and " + part
            else:
                here.append(part)
        if len(here) > 1 and len(_content(here[-1])) < 2:
            here[-2:] = [" and ".join(here[-2:])]
        out += here
    return out


def spoken_labels(sentence: str, owners) -> set[str]:
    """The words of the employer, title or project that this sentence uses to say where: "at Northwind", "as a Data Analyst", "the Weather Pipeline project".
    "Data" in a job title says nothing about "presented the data"."""
    said, out = [_stem(w) for w in tokens(sentence)], set()
    words = tokens(sentence)
    for owner in owners:
        title, _, employer = owner.rpartition(" at ")
        out |= {_stem(w) for w in tokens(employer if title else "Project" if owner.startswith("Project ") else "")}
        name = [_stem(w) for w in tokens(title or owner.removeprefix("Project "))]
        pairs = set(zip(name, name[1:]))
        for i, w in enumerate(said):
            beside = said[i + 1] if i + 1 < len(said) else ""
            if w in name and ((w, beside) in pairs or i and (said[i - 1], w) in pairs or beside in {_stem(x) for x in ("project", "role", "job", "internship", "position")}
                              or i and words[i - 1] == "as" or i > 1 and words[i - 2] == "as" and words[i - 1] in {"a", "an", "the", "my"} or w in {_stem("intern"), _stem("internship")}):
                out.add(w)
        if len(name) == 1:
            out |= set(name)
    return out


# "presented these findings", "presented the data": which ones stands before it
_THESE = re.compile(r"\b(?:this|these|those|such|both)\s+(?:same\s+)?([\w'’-]+)\b", re.I)
_MY_OWN = re.compile(r"\b(?:my|our|the resulting|the)\s+(?:own\s+|main\s+|key\s+)?(findings?|results?|analys[ie]s|conclusions?|insights?|recommendations?)\b", re.I)          # "joined the tables and presented my findings": of that work
_RESULT = re.compile(r"\b(findings?|results?|analys[ie]s|conclusions?|insights?|recommendations?)\b", re.I)
_THE_BARE = re.compile(rf"{_VERB}\s+the\s+(?:same\s+)?([\w'’-]+)(?=\s*(?:$|[.,;!?)]|(?:to|for|in|at|with|by|on|from|and|so|every|each|weekly|monthly|daily)\b))", re.I)
_NO_THING = {_stem(w) for w in ("time", "year", "month", "week", "day", "summer", "way", "role", "job", "position", "team", "internship", "company", "reason", "experience", "is", "was", "taught", "helped", "meant", "people")}


def points_at(part: str) -> str:
    """The word that speaks of something named before ("findings" in "presented these findings"), or ""."""
    m = _THESE.search(part)
    if m and _stem(m[1].lower()) not in _NO_THING and m[1].lower() not in STOP:
        return m[1]
    if (m := _MY_OWN.search(part)) and not m[0].lower().startswith("the ") or m and "resulting" in m[0].lower():
        return m[1]
    m = _THE_BARE.search(part)
    return m[1] if m and _stem(m[1].lower()) not in _NO_THING | _ANY_GROUP else ""


def _which_ones(thing: str, source: str) -> set[str]:
    """The words by which a source tells which findings it means: "my churn findings", "the findings on churn" → churn."""
    word = re.escape(thing)
    said: set[str] = set()
    for m in re.finditer(rf"((?:[\w'’+-]+\s+){{0,4}})\b{word}\b(?:\s+(?:on|about|of|from|regarding|for)\s+((?:(?!(?:to|for|with|in|at|by|and)\b)[\w'’+-]+\s*){{1,4}}))?", source, re.I):
        for w in reversed(m[1].split()):
            if w.lower() in STOP or re.fullmatch(_VERB, w, re.I) or any(p.fullmatch(w) for p in _ACTS.values()) or re.fullmatch(_BASE, w, re.I):
                break
            said.add(_stem(w.lower()))
        said |= _content(m[2] or "")
    return said - _HARMLESS - {_stem(w) for w in ("main", "key", "final", "initial", "own", "clear")}


def in_full(part: str, thing: str, before: str) -> str:
    """The part with "these findings" written out as the text before it names them: "churn findings". "" when nothing there has that name."""
    words = re.findall(r"[\w'’+-]+|[^\w\s]", before)
    for i in range(len(words) - 1, -1, -1):
        if _stem(words[i].lower()) != _stem(thing.lower()):
            continue
        more: list[str] = []
        for w in reversed(words[max(i - 4, 0):i]):
            if not re.match(r"\w", w) or w.lower() in STOP or w[0].isdigit() or re.fullmatch(_VERB, w, re.I) or any(p.fullmatch(w) for p in _ACTS.values()):
                break
            more.insert(0, w)
        return re.sub(rf"\b(?:this|these|those|such|both|the)\s+(?:same\s+)?{re.escape(thing)}\b", lambda m: " ".join(["the", *more, thing]), part, count=1, flags=re.I)
    return ""


_ACTS_ON_IT = re.compile(rf"^\W*(?:(?:at|in|for)\s+[^,.;]{{1,40}},?\s+)?{_VERB}\s+{_REFERS_BACK.pattern}", re.I)


def _named_in_full(word: str, claim: str, source: str, others) -> bool:
    """"changed the weekly KPI report" for "changed the weekly report", when "weekly KPI report" is what you call it elsewhere: the same thing by its longer name.
    A word that takes the place of another one ("sales findings" for "churn findings") is no such name."""
    said = [_stem(w) for w in tokens(claim)]
    for i, w in enumerate(said):
        if w == word and 0 < i < len(said) - 1:
            before, after = said[i - 1], said[i + 1]
            short = [_stem(x) for x in tokens(source)]
            if any(short[j:j + 2] == [before, after] for j in range(len(short))) and any(
                    [before, word, after] == full[j:j + 3] for full in ([_stem(x) for x in tokens(o)] for o in others) for j in range(len(full))):
                return True
    return False


def unlinked(sentence: str, source: str, labels=frozenset(), others=()) -> set[str]:
    """What this one source doesn't connect. Each action of the sentence, with its object and for whom, must be in one action of the source:
    "wrote reports" and "presented findings to the team" don't make "presented reports to the team"."""
    left: set[str] = set()
    done = actions(source)
    for part in actions(sentence):
        missing = [{w for w in added_words(part, one, labels) if not _named_in_full(w, part, one, others)} for one in (done if len(done) > 1 else [source])]
        # the verbs of the whole source: "helped", "used" for "built" are weaker words for the same work
        left |= min(missing, key=len, default=set())
    return left


def split_sentences(text: str) -> list[str]:
    return [p.strip() for p in _BOUNDARY.split(text or "") if p.strip()]


def _kind(sentence, employer, signed, title="", posting=""):
    """What a sentence is; whatever its form, it becomes a claim when it says something about you that the posting doesn't say."""
    form = _form(sentence, employer, signed)
    names = f"{employer} {title}"
    if form in {"greeting", "closing"}:
        return "claim" if missing_claims(sentence, "", names) else form
    if form == "intent" and title:
        rest = _INTENT.sub("", sentence)
        for name in (title, employer.rstrip(".")):
            rest = re.sub(re.escape(name), "", rest, flags=re.I) if name else rest
        return "claim" if set(tokens(rest)) - _INTENT_WORDS else form
    if form == "plan":                      # "I would use the pipeline that saved the bank millions"
        return "claim" if tells_the_past(sentence) and not _content(sentence) <= _content(f"{posting} {names}") | _HARMLESS else form
    if form not in {"bridge", "question"}:
        return form
    if form == "bridge" and _about_others(sentence, f"{posting} {names}"):
        return "claim"
    if form == "question" and re.search(r"\b(?:that|which|who|after|since|because)\b", sentence, re.I) and tells_the_past(sentence) and not _content(sentence) <= _content(f"{posting} {names}") | _HARMLESS:
        return "claim"
    digits = words_to_digits(sentence)
    missing = missing_claims(sentence, posting, names)
    career = _CAREER.search(digits)
    if form == "question":                      # "How can we check 100 reports?" claims nothing
        return "claim" if any(kind != "number" or career for kind, _ in missing) else form
    if missing:
        return "claim"
    if _ABOUT_JOB.match(sentence) or employer and sentence.casefold().startswith(employer.casefold() + " "):
        return "claim" if career and not {_stem(w) for w in tokens(career[0])} <= {_stem(w) for w in tokens(posting)} else form
    return "claim" if career or any(p.match(digits) for p in (_FRAGMENT, _LESSON, _PAST_ACTION)) else form


def _form(sentence, employer, signed):
    if signed and not _FIRST.search(sentence) and not _ACTION.match(sentence) and len(sentence.split()) <= 6 and not sentence.endswith((".", "?", "!")):
        return "closing"
    if re.fullmatch(r"(?:dear|hello|hi)\s+[^.!?,\n]{1,80}[,!]?", sentence, re.I):
        return "greeting"
    if _CLOSING.fullmatch(sentence):
        return "closing"
    if re.match(r"^I(?:['’]m| am)? (?:applying|writing to apply) for\b", sentence, re.I) and not re.search(
            r"\b(?:and I|because|where I|having|my|with my)\b", sentence, re.I):
        return "intent"
    # Forward-looking questions to the team may use "we". Questions containing personal experience or past actions still need a source.
    if (sentence.endswith("?") and re.match(r"^(?:(?:how|when|where|why|what|which)\b.{0,55} )?"
            r"(?:can|could|should|would|will|do)\s+we\b", sentence, re.I)
            and not re.search(r"\b(?:i|my|me|our|did|had|have|previously|already|before|used to|"
                              r"achieved|built|delivered|increased|reduced|led|won|saved|created|managed)\b", sentence, re.I)):
        return "question"
    question = re.match(r"^I(?: would|['’]d| will) (?:ask|like to ask|want to know|be curious)\b", sentence, re.I)
    if question and not _FIRST.search(sentence[question.end():]):
        return "question"
    if employer and sentence.casefold().startswith(employer.casefold() + " ") and not _FIRST.search(sentence):
        return "bridge"
    if _PLAN.match(sentence) and not _PLAN_PAST.search(sentence) and not _FIRST.search(_STILL_PLAN.sub("", sentence[2:])):
        return "plan"
    if re.match(r"^(?:this|that|these|those|the (?:work|project|reports?|model|dashboard|analysis|change))\b"
                r".{0,55}\b(?:helped|reduced|improved|saved|increased|enabled|allowed|ensured|led|resulted|cut|raised|required|achieved)\b",
                sentence, re.I):
        return "claim"
    if _FIRST.search(sentence) or _ACTION.match(sentence):
        return "claim"
    if not sentence.endswith("?") and _OUTCOME.search(sentence):
        return "claim"
    if sentence.endswith("?"):
        return "question"
    return "bridge"


def _features(text, skills):
    terms = tokens(text)
    content = {_stem(w) for w in terms if w not in STOP}
    numbers = {_norm_num(n) for n in NUM_RE.findall(text)}
    named = {s for s in skills if _mentions(text, s)}
    shown = asserted(text, "own", sorted(skills)) if named else text
    tools = {s for s in named if _mentions(shown, s)}           # used
    denied = named - tools                                      # "never used Spark"
    negated = any(w in {"never", "not", "no", "without"} or w.endswith(("n't", "n’t")) for w in terms)
    return content, numbers, tools, denied, negated


def ground_sentences(text, facts, employer="", *, skills=(), units=(), title="", posting="", background="") -> list[dict]:
    """Keep the sentence and its single best source; skills, numbers and negations can't be pieced together across lines.

    title and posting are the job's, for sentences about the job. background: more of your own text, which may back a name, title,
    number or credential in a sentence that has a source, but is no source itself."""
    vocabulary = set(COMMON_SKILLS).union(skills)
    owners = {}
    names = {}
    for kind, owner, fact in units:
        owners.setdefault(fact, set()).add(owner)
        name = owner.rpartition(" at ")[2] if kind == "experience" else owner.removeprefix("Project ")
        if name.strip() and kind in {"experience", "project"}:
            names[owner] = name
    sources = []
    for f in dict.fromkeys([*facts, *owners]):
        if f and f.strip():
            words, numbers, *rest = _features(f, vocabulary)
            sources.append((f, (words, numbers | _numbers(f), *rest)))
    mine = "\n".join([background, *(f for f, _ in sources), *(o for os in owners.values() for o in os)])
    labels = {f: {_stem(w) for o in os for w in tokens(o)} for f, os in owners.items()}

    def spoken(sentence, fact):
        """Names in this sentence that say where the work was done; another employer's name: see "Wrong attribution"."""
        return spoken_labels(sentence, owners[fact]) | elsewhere if fact in owners else set()

    everything = {}
    for f, os in owners.items():
        for o in os:
            everything.setdefault(o, set()).update(_content(f))
    loose = set().union(*(_content(f) for f in facts if f and f not in owners))       # the text being adapted, one piece of writing

    elsewhere = {_stem(w) for name in names.values() for w in tokens(name)}

    def beyond(sentence, fact):
        """("exact" | "near" | "", words): nothing added; only words from the same work or answer, for the model to confirm; more than that."""
        where = spoken(sentence, fact)
        words = added_words(sentence, fact, where)
        same = set().union(*(everything[o] for o in owners[fact])) if fact in owners else loose
        if unlinked(sentence, fact, where, () if fact in owners else [f for f in facts if f and f not in owners]):
            return "", words
        wider = {w for w in _content(sentence) if w in {"two", "both"}} - _content(fact)
        reached = set().union(*(_toward(sentence).get(k, set()) for k in ("to", "for"))) - _content(fact) - where - _HARMLESS
        if words - same or reached:
            return "", words
        new_verb = {_stem(w) for p in _ACTS.values() for m in p.finditer(sentence) for w in tokens(m[0]) if w not in STOP} - _content(fact) - {"us"}
        if done_with_it(sentence, fact, vocabulary):          # "used Python to forecast demand" for "forecasted demand with Python"
            new_verb -= {"used"}
        return ("near" if words or wider or new_verb else "exact"), words

    def support(sentence):
        whole = _support(sentence)
        if whole[0] is not None:
            return whole
        # "I wrote X, and I presented Y": true when each half is, about the same work
        halves = actions(sentence)
        got = [_support(h) if not i or follows(h, halves[:i], True) else (None, "", set()) for i, h in enumerate(halves)] if len(halves) > 1 else []
        if not got or any(f is None for f, *_ in got):
            return whole
        shared = set.intersection(*(owners.get(f, {"your text"}) for f, *_ in got))
        return (got[0][0], "exact" if all(p == "exact" for _, p, _ in got) else "near", set().union(*(a for *_, a in got))) if shared else whole

    def follows(part, before: list[str], same_sentence=False):
        """Whether what the part points back at ("these findings", "the data") is what its own evidence speaks of. Two true halves can make a false whole
        when the second names the first one's result."""
        thing = points_at(part)
        bare = not thing and same_sentence and _RESULT.search(part)          # "joined the tables and presented findings": whose?
        if not thing and not bare:
            return True
        thing = thing or bare[1]
        source = _support(part)[0]
        # Your own words say which ones they are: "my churn findings". Without "churn", they become those of what was said before
        if source is not None and (which := _which_ones(thing, source) - _content(part)):
            return which <= _content(" ".join(before))
        if bare:
            return True
        mine = _MY_OWN.search(part)
        if source is not None and mine and not mine[0].lower().startswith("the "):          # "the churn findings" in your own words doesn't make them those of this work
            if re.search(rf"\b(?:my|our)\s+(?:[\w-]+\s+){{0,3}}?{re.escape(thing)}\b", source, re.I):
                return True
        elif source is None or re.search(rf"\b(?:the|this|these|those|such|both|my|our)\s+(?:[\w-]+\s+){{0,3}}?{re.escape(thing)}\b", source, re.I) and (not _THESE.search(part) or _THESE.search(source)):
            return True                                      # nothing to keep, or your own words speak of it that way
        named = in_full(part, thing, " and ".join(before))
        return bool(named and _support(named)[0]) or bool(before) and _support(before[-1].rstrip(".!? ") + " and " + part)[0] is not None

    def _support(sentence):
        words, nums, tools, denied, neg = _features(sentence, vocabulary)
        named = {w for name in named_tools(sentence) for w in tokens(name)} - set(tokens(employer))
        # Sharing most words doesn't allow turning "took part" into leading, doing it alone or winning an award.
        responsibilities = words & {"led", "manag", "own", "direct", "independently", "solely", "won", "supervis"}
        best, score = (None, "", set()), 0.0
        for fact, (known, values, known_tools, known_denied, negative) in sources:
            if not words or not all(same_number(n, values, known) for n in nums) or not tools <= known_tools or not denied <= known_denied:
                continue
            if neg != negative and neg != _features(without_turned_down(fact, sentence, vocabulary), vocabulary)[4]:
                continue
            if not responsibilities <= known:
                continue
            if not {_stem(w) for w in named} <= known | labels.get(fact, set()) | STOP:
                continue
            ratio = len(words & known) / max(1, len(words - (labels.get(fact, set()) - known)))
            if ratio >= .60 and ratio > score and not mismatch(sentence, fact, skills):
                proof, added = beyond(sentence, fact)
                if proof:
                    best, score = (fact, proof, added), ratio
        return best

    rows = []
    signed, before, before_kind = False, "", ""
    for piece in _BOUNDARY.split(text):
        sentence = piece.strip()
        if not sentence:
            continue
        kind = _kind(sentence, employer, signed, title, posting)
        signed = bool(_CLOSING.fullmatch(sentence))
        source, proof, added = None, "", set()
        if kind == "claim":
            source, proof, added = support(sentence)
            # High overlap in the first half can't cover up a new personal claim in the second.
            clauses = re.split(r"(?:[,;]\s*|\s+(?:and|but)\s+)(?=I\s|we\s)", sentence, flags=re.I)
            if len(clauses) > 1 and any(support(c)[0] is None for c in clauses if _FIRST.search(c)):
                source = None
            # "I presented it to the team": what "it" is stands in the sentence before, and one source has to say both
            if source and _ACTS_ON_IT.match(actions(sentence)[0]) and not _REFERS_BACK.search(source) and support(before.rstrip(".!? ") + " and " + sentence)[0] is None:
                source = None
            first = actions(sentence)[0]
            if source and (_THESE.search(first) or before_kind == "claim") and not follows(first, actions(before)):
                source = None
        before, before_kind = sentence, kind
        problem = ""
        if kind == "plan":
            # Tools and numbers in a plan sentence must come from your materials too, or "I would" would introduce things you never did.
            _, nums, tools, _, _ = _features(sentence, vocabulary)
            known_nums = set().union(*(v for _, (_, v, *_) in sources)) if sources else set()
            known_tools = set().union(*(t for _, (_, _, t, *_) in sources)) if sources else set()
            if not (nums <= known_nums and tools <= known_tools):
                rows.append(dict(sentence=sentence, kind=kind, supported=False, source=None,
                                 problem="Tool or number in a plan sentence isn't in your materials: " + sentence))
                continue
        if source in owners:
            for owner, name in names.items():
                if any(names.get(o, "").casefold() == name.casefold() for o in owners[source]):
                    continue
                pattern = r"(?<!\w)" + re.escape(name) + r"(?!\w)"
                if re.search(pattern, sentence, re.I) and not re.search(pattern, source, re.I):
                    problem = f"Wrong attribution: this comes from “{sorted(owners[source])[0]}”, but the letter says “{name}”: {sentence}"
                    source = None
                    break
        if source is not None or kind == "plan":
            # One true half can't carry an invented employer, title, credential or number: "… to the product team at Google"
            missing = missing_claims(sentence, mine + ("\n" + posting if kind == "plan" else ""), f"{employer} {title}")
            if missing:
                problem = f"Claim without a source: {', '.join(v for _, v in missing)} · {sentence}"
                rows.append(dict(sentence=sentence, problem=problem, kind=kind, supported=False, source=None))
                continue
        rows.append(dict(sentence=sentence, problem=problem, kind=kind, supported=kind != "claim" or source is not None,
                         source=source, proof=proof if source else "", added=sorted(added), sources=[source] if source else []))
    return rows


def remove_unsupported(text, rows):
    """Delete whole sentences by their original offsets; neighbouring sentences and paragraphs aren't rebuilt."""
    out, pos = [], 0
    for row in rows:
        start = text.index(row["sentence"], pos)
        end = start + len(row["sentence"])
        if row["supported"]:
            gap = text[pos:start]
            if out and out[-1].endswith("\n"):
                gap = ""
            out.append(gap + text[start:end])
        elif "\n" in text[pos:start] and out and not out[-1].endswith("\n"):
            out.append(text[pos:start].rstrip(" \t"))
        pos = end
    return "".join(out).strip()
