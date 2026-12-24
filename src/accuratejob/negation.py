"""Skills a text names only to deny them: "Java is not required", "no experience with Spark", "不需要 Python", "没有 Kubernetes 经验".

asserted() blanks those names out, so whoever looks for skills afterwards doesn't find them. Everything else keeps its place.
Two sides, because the same words mean different things:
  job → the posting doesn't need the skill. "没有 X 经验者请勿投递" does need it, so a plain "no experience" is not enough here.
  own → you don't have the skill.
Only clear wording counts. When a sentence is unclear the skill stays, as before."""

from __future__ import annotations

import re
from functools import lru_cache

PLUS_CN = r"优先(?!级)|加分"          # "preferred", "a plus"
QUICK = re.compile(r"\b(?:no|not|none|never|cannot|without|lack\w*|unfamiliar)\b|n['’]t\b|[不没沒无無未缺]", re.I)
SENTENCE = re.compile(r"(?<=[.!?;])\s+|[\n。；！？]")
# what may stand between two skills of one list
JOINER = re.compile(r"\s*(?:(?:,|/|、|&|\+)\s*)?(?:(?:and/or|and|or|nor)\b|和|或者|或|及|以及|与|跟)?\s*", re.I)

NOUN = r"(?:experience|knowledge|skills?|expertise|background|exposure|proficiency|familiarity|programming|certifications?)"
# words between a negation and the skill. Degrees ("an expert in", "deep") are left out: "you needn't be an expert in X" still asks for X
FILL = (rf"(?:\s+(?:any|a|an|the|prior|previous|professional|hands-on|commercial|direct|actual|real|to|know|have|use|used|using|"
        rf"in|with|of|on|working|work|for|yet|{NOUN}))*\s+")
NOT = r"(?:\s+not|n['’]t)"
CN_FILL = r"(?:有|具备|会|懂|掌握|熟悉|了解|使用|用|任何|相关|过|的|\s)*"
CN_NOUN = r"\s*(?:的|相关|实际|项目|使用|工作|开发|编程|\s)*(?:经验|经历|基础|背景|知识|技能)"

JOB_BEFORE = re.compile(
    rf"(?:\b(?:(?:do|does|did|will|would){NOT}(?:\s+(?:currently|actually|strictly))?\s+(?:need|require|expect)|(?:do|does){NOT}\s+use)"
    rf"|\bno\s+need|\bneedn['’]t|\bnot\s+(?:looking|required|expected|necessary|needed)\s*:?){FILL}$"
    rf"|(?:不需要|无需|无须|不要求|不必|不用|没有要求|没要求|不强制要求|不强制){CN_FILL}$", re.I)
JOB_NO = re.compile(rf"\bno{FILL}$", re.I)                                  # needs "… required" after the skill
NEEDED = r"(?:required|needed|necessary|mandatory|expected|essential|a\s+(?:must|requirement|prerequisite))\b"
JOB_NO_AFTER = re.compile(rf"(?:\s+{NOUN})*(?:\s+(?:is|are))?\s+{NEEDED}", re.I)
JOB_AFTER = re.compile(
    rf"(?:\s+{NOUN})*\s*[,:(–—-]?\s*(?P<verb>is|are)?(?:\s*\bnot|n['’]t)(?:\s+\w+ly)?\s+{NEEDED}"
    rf"|(?:{CN_NOUN})?\s*(?:都|均|并|也)?(?:不是必须|不是必需|不是必要|非必须|非必需|不需要|不作要求|不做要求|不作硬性要求|不要求)的?"
    r"(?=\s*(?:$|[,，、)）]))", re.I)
JOB_CN_NONE = re.compile(rf"(?:没有|没|无){CN_FILL}$")                       # needs "经验也可以" after the skill
JOB_CN_NONE_AFTER = re.compile(rf"{CN_NOUN}\s*(?:的人)?\s*(?:也|亦|都)?\s*(?:可以|可|行|欢迎|没关系|没问题|要求)")

OWN_BEFORE = re.compile(
    rf"(?:\b(?:have|has|had)(?:\s+not|n['’]t|\s+never)(?:\s+(?:yet|really|actually))?\s+(?:used|worked|learn(?:ed|t)|tried|written|touched)"
    rf"|\bnever\s+(?:used|worked|learn(?:ed|t)|tried|wrote|written|touched)"
    rf"|\b(?:do|does|did){NOT}\s+(?:know|have|use|work)"
    rf"|\bnot\s+(?:yet\s+)?(?:familiar|experienced|proficient|skilled)|\bunfamiliar|\black(?:s|ed|ing)?|\bwithout\s+(?:using|any)"
    rf"|\bno(?=\s+(?:\S+\s+){{0,3}}{NOUN}\b)){FILL}$"
    r"|(?:从未|从没|未曾|没有|没|未)(?:有)?\s*(?:使用|接触|学习|用|学|做|写)过?\s*$"
    r"|(?:不会|不懂|不熟悉|不了解|未掌握|没有掌握|不具备|缺乏|缺少)\s*(?:使用|用|写|任何|相关)?\s*$", re.I)
OWN_NO = re.compile(r"\b(?:no|without)\s+(?:(?:any|prior|previous|professional|hands-on|direct|real)\s+)*$|(?:没有|没|无)(?:任何|相关|实际|\s)*$", re.I)
OWN_NO_AFTER = re.compile(rf"\s+{NOUN}\b|{CN_NOUN}", re.I)
OWN_AFTER = re.compile(rf"(?:\s+{NOUN})*\s*[:：–—-]\s*(?:none\b|no\s+{NOUN}|never\s+used|无(?:经验)?\s*$|没有|不会)", re.I)

WANTED_AFTER = re.compile(rf"(?:\s+{NOUN})*\s+(?:is|are)\s+(?:also\s+)?(?:{NEEDED}|preferred)", re.I)
WANTED_BEFORE = re.compile(r"\b(?:need|must\s+have|must\s+know|must|require[sd]?:?|strong|solid|proficient\s+in)\s+$", re.I)
OF_LIST = re.compile(rf"\b{NOUN}\s+(?:in|with|of|using)\s+$", re.I)
BUT = re.compile(r"\bbut\b|\bthough\b|\balthough\b|\bhowever\b|[,，]|但|不过", re.I)


def _mentions(sentence: str, terms) -> list[tuple[int, int]]:
    """Where the sentence names a skill, overlapping names joined ("SQL Server" and "SQL")."""
    from .matching import _pattern
    out: list[tuple[int, int]] = []
    for a, b in sorted(m.span() for t in terms for m in _pattern(t).finditer(sentence)):
        a += len(sentence[a:b]) - len(sentence[a:b].lstrip(" -\t"))
        if out and a < out[-1][1]:
            out[-1] = (out[-1][0], max(b, out[-1][1]))
        else:
            out.append((a, b))
    return out


def _lists(sentence: str, spans) -> list[list[tuple[int, int]]]:
    groups: list[list[tuple[int, int]]] = []
    for span in spans:
        gap = sentence[groups[-1][-1][1]:span[0]] if groups else ""
        if groups and gap.strip() and JOINER.fullmatch(gap):
            groups[-1].append(span)
        else:
            groups.append([span])
    return groups


def _split_at_comma(sentence: str, group) -> int:
    """Index of the item after the last plain comma: "Java or Scala, Python and SQL" → 2. 0 without one."""
    return max((i for i in range(1, len(group)) if sentence[group[i - 1][1]:group[i][0]].strip() == ","), default=0)


def _still_a_plus(rest: str, terms) -> bool:
    """"… not required, but a plus": the skill stays, as nice to have. A plus for another skill doesn't count."""
    from .matching import PREFERRED
    plus = PREFERRED.search(rest)
    return bool(plus and BUT.search(rest[:plus.start()]) and not _mentions(rest[:plus.start()], terms)) or bool(
        re.match(r"\s*,?\s*(?:just|only)?\s*(?:an?\s+(?:asset|plus|bonus)|preferred)\b", rest, re.I))


def _denied_job(sentence: str, group, before: str, after: str, terms):
    if JOB_NO.search(before) and (m := JOB_NO_AFTER.match(after)) or JOB_CN_NONE.search(before) and (m := JOB_CN_NONE_AFTER.match(after)):
        return group, after[m.end():]
    if JOB_BEFORE.search(before):
        if WANTED_AFTER.match(after):               # "don't need Java or Scala, Python and SQL are a must"
            return group[:_split_at_comma(sentence, group) or 1], ""
        return group, after
    if m := JOB_AFTER.match(after):
        rest = after[m.end():]
        cut = _split_at_comma(sentence, group)
        if len(group) > 1 and not OF_LIST.search(before):
            joiner = sentence[group[-2][1]:group[-1][0]].casefold()
            if WANTED_BEFORE.search(before):        # "you need Python and SQL, Java is not required"
                return group[cut or -1:], rest
            if m["verb"] and m["verb"].casefold() == "is" and not re.search(r"\bn?or\b|/", joiner):
                return group[-1:], rest             # "Python, Java is not required": one skill, not the list
        return group, rest
    return [], ""


def _denied_own(before: str, after: str) -> bool:
    return bool(OWN_BEFORE.search(before) or OWN_NO.search(before) and OWN_NO_AFTER.match(after) or OWN_AFTER.match(after))


@lru_cache(maxsize=8192)
def _asserted(text: str, side: str, names: tuple[str, ...]) -> str:
    from .matching import COMMON_SKILLS
    terms = tuple(dict.fromkeys([*COMMON_SKILLS, *(n.casefold() for n in names)]))
    out, start = list(text), 0
    bounds = [m.span() for m in SENTENCE.finditer(text)] + [(len(text), len(text))]
    for end, following in bounds:
        sentence, offset, start = text[start:end], start, following
        if not QUICK.search(sentence):
            continue
        for group in _lists(sentence, _mentions(sentence, terms)):
            before, after = sentence[:group[0][0]], sentence[group[-1][1]:]
            if side == "job":
                denied, rest = _denied_job(sentence, group, before, after, terms)
                if denied and _still_a_plus(rest, terms):
                    denied = []
            else:
                denied = group if _denied_own(before, after) else []
            for a, b in denied:
                out[offset + a:offset + b] = " " * (b - a)
    return "".join(out)


def asserted(text: str, side: str, names=()) -> str:
    """The text with denied skill names blanked out (same length). side: "job" for a posting, "own" for your materials.
    names: skills to know besides COMMON_SKILLS."""
    if not text or not QUICK.search(text):
        return text or ""
    return _asserted(text, side, tuple(names))
