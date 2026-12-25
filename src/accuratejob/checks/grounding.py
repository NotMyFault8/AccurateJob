"""Check personal statements in a cover letter. Each one must be backed by a single source text."""
from __future__ import annotations

import re

from ..matching import COMMON_SKILLS, _mentions
from ..negation import asserted
from .facts import NUM_RE, STOP, _norm_num, _numbers, _stem, missing_claims, named_tools, same_number, tokens, words_to_digits
from .relations import _ACTS, _content, _covered, _toward, acts, mismatch, without_turned_down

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
    return {w for w in _content(sentence) if not w[0].isdigit()} - _content(source) - set(labels) - _HARMLESS - allowed - _DENIAL          # mismatch() compares denials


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

    everything = {}
    for f, os in owners.items():
        for o in os:
            everything.setdefault(o, set()).update(_content(f))
    loose = set().union(*(_content(f) for f in facts if f and f not in owners))       # the text being adapted, one piece of writing

    elsewhere = {_stem(w) for name in names.values() for w in tokens(name)}

    def beyond(sentence, fact):
        """("exact" | "near" | "", words): nothing added; only words from the same work or answer, for the model to confirm; more than that."""
        words = added_words(sentence, fact, labels.get(fact, set()) | (elsewhere if fact in owners else set()))      # another employer's name: see "Wrong attribution"
        same = set().union(*(everything[o] for o in owners[fact])) if fact in owners else loose
        wider = {w for w in _content(sentence) if w in {"two", "both"}} - _content(fact)
        reached = _toward(sentence).get("to", set()) - _content(fact) - labels.get(fact, set()) - _HARMLESS
        if words - same or reached:
            return "", words
        new_verb = {_stem(w) for p in _ACTS.values() for m in p.finditer(sentence) for w in tokens(m[0]) if w not in STOP} - _content(fact) - {"us"}
        return ("near" if words or wider or new_verb else "exact"), words

    def support(sentence):
        whole = _support(sentence)
        if whole[0] is not None:
            return whole
        # "I wrote X, and I presented Y": true when each half is, about the same work
        halves = [h for h in re.split(r"\s*[,;]?\s+(?:and|but|then)\s+(?=I\b)|;\s*(?=I\b)", sentence) if h]
        got = [_support(h) for h in halves] if len(halves) > 1 else []
        if not got or any(f is None for f, *_ in got):
            return whole
        shared = set.intersection(*(owners.get(f, {"your text"}) for f, *_ in got))
        return (got[0][0], "exact" if all(p == "exact" for _, p, _ in got) else "near", set().union(*(a for *_, a in got))) if shared else whole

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
    signed = False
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
