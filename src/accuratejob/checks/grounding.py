"""核对求职信里的个人陈述。每条陈述必须由同一条资料原文支撑。"""
from __future__ import annotations

import re

from ..matching import COMMON_SKILLS, _mentions
from .facts import NUM_RE, STOP, _norm_num, _stem, tokens

_BOUNDARY = re.compile(r"\n+|(?<=[.!?])\s+(?=\S)")
_FIRST = re.compile(r"\b(?:i|my|me|we|our|mine)\b", re.I)
_CLOSING = re.compile(r"^(?:best(?: regards)?|sincerely|kind regards|regards|thanks|thank you)[,.! ]*$", re.I)
# W4：没有 I 的过去成果句（主动或被动）也是在讲经历。现在时的一般道理不算。
_OUTCOME = re.compile(r"\b(?:reduced|improved|increased|helped|enabled|saved|drove|delivered|resulted in|led to|"
                      r"boosted|lowered|decreased|doubled|halved|accelerated|streamlined|eliminated|achieved|"
                      r"grew|raised|automated|optimized|optimised)\b", re.I)
# W3：“我在这个岗位会怎么做”。不讲过去，但不能借机带出经历。
_PLAN = re.compile(r"^(?:I would|I[’']d|I want to|I[’']m curious|I am curious|I[’']ll|I will|I plan to|I hope to)\b", re.I)
_PLAN_PAST = re.compile(r"\b(?:my|again|previously|already|before|as I (?:did|have)|have|had|used to|years?|"
                        r"did|was|were|helped)\b", re.I)
_ACTION = re.compile(r"^(?:built|wrote|led|made|managed|developed|created|designed|implemented|used|trained|delivered|automated|presented)\b", re.I)


def _kind(sentence, employer, signed):
    if signed and not _FIRST.search(sentence) and not _ACTION.match(sentence) and len(sentence.split()) <= 6 and not sentence.endswith((".", "?", "!")):
        return "closing"
    if re.fullmatch(r"(?:dear|hello|hi)\s+[^.!?,\n]{1,80}[,!]?", sentence, re.I):
        return "greeting"
    if _CLOSING.fullmatch(sentence):
        return "closing"
    if re.match(r"^I(?:['’]m| am)? (?:applying|writing to apply) for\b", sentence, re.I) and not re.search(
            r"\b(?:and I|because|where I|having|my|with my)\b", sentence, re.I):
        return "intent"
    # 面向团队的前瞻提问可以用 we。含个人经历或过去行为的反问仍需溯源。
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
    if _PLAN.match(sentence) and not _PLAN_PAST.search(sentence) and not _FIRST.search(sentence[2:].replace("I’d", "")):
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
    tools = {s for s in skills if _mentions(text, s)}
    negated = any(w in {"never", "not", "no", "without"} or w.endswith(("n't", "n’t")) for w in terms)
    return content, numbers, tools, negated


def ground_sentences(text, facts, employer="", *, skills=(), units=()) -> list[dict]:
    """保留原句和最佳单条出处；不能跨行凑齐技能、数字或否定条件。"""
    vocabulary = set(COMMON_SKILLS).union(skills)
    owners = {}
    names = {}
    for kind, owner, fact in units:
        owners.setdefault(fact, set()).add(owner)
        name = owner.rpartition(" at ")[2] if kind == "experience" else owner.removeprefix("Project ")
        if name.strip() and kind in {"experience", "project"}:
            names[owner] = name
    sources = [(f, _features(f, vocabulary)) for f in dict.fromkeys([*facts, *owners]) if f and f.strip()]
    labels = {f: {_stem(w) for o in os for w in tokens(o)} for f, os in owners.items()}

    def support(sentence):
        words, nums, tools, neg = _features(sentence, vocabulary)
        # 多数词相同也不能把参与改写成带队、独立完成或获奖。
        responsibilities = words & {"led", "manag", "own", "direct", "independently", "solely", "won", "supervis"}
        best, score = None, 0.0
        for fact, (known, values, known_tools, negative) in sources:
            if not words or not nums <= values or not tools <= known_tools or neg != negative:
                continue
            if not responsibilities <= known:
                continue
            ratio = len(words & known) / max(1, len(words - (labels.get(fact, set()) - known)))
            if ratio >= .60 and ratio > score:
                best, score = fact, ratio
        return best

    rows = []
    signed = False
    for piece in _BOUNDARY.split(text):
        sentence = piece.strip()
        if not sentence:
            continue
        kind = _kind(sentence, employer, signed)
        signed = bool(_CLOSING.fullmatch(sentence))
        source = None
        if kind == "claim":
            source = support(sentence)
            # 不能用前半句的高重合度掩盖后面另起的个人断言。
            clauses = re.split(r"(?:[,;]\s*|\s+(?:and|but)\s+)(?=I\s|we\s)", sentence, flags=re.I)
            if len(clauses) > 1 and any(not support(c) for c in clauses if _FIRST.search(c)):
                source = None
        problem = ""
        if kind == "plan":
            # 打算句里的工具和数字也必须出自资料，否则就是借“我会”带出没做过的事。
            _, nums, tools, _ = _features(sentence, vocabulary)
            known_nums = set().union(*(v for _, (_, v, _, _) in sources)) if sources else set()
            known_tools = set().union(*(t for _, (_, _, t, _) in sources)) if sources else set()
            if not (nums <= known_nums and tools <= known_tools):
                rows.append(dict(sentence=sentence, kind=kind, supported=False, source=None,
                                 problem="打算句里的工具或数字资料里没有：" + sentence))
                continue
        if source in owners:
            for owner, name in names.items():
                if any(names.get(o, "").casefold() == name.casefold() for o in owners[source]):
                    continue
                pattern = r"(?<!\w)" + re.escape(name) + r"(?!\w)"
                if re.search(pattern, sentence, re.I) and not re.search(pattern, source, re.I):
                    problem = f"归属错误：这件事出自『{sorted(owners[source])[0]}』，信里写成了『{name}』：{sentence}"
                    source = None
                    break
        rows.append(dict(sentence=sentence, problem=problem, kind=kind, supported=kind != "claim" or source is not None,
                         source=source))
    return rows


def remove_unsupported(text, rows):
    """按原始偏移删除整句，不重新拼写相邻句子或段落。"""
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
