"""Skills a text names only to deny them: "Java is not required", "no experience with Spark", "不需要 Python", "没有 Kubernetes 经验", "Python, not Java".

asserted() blanks those names out, so whoever looks for skills afterwards doesn't find them. Everything else keeps its place.
affirmed() goes further and blanks whole clauses that only deny something ("no degree required", "I have never led a team"), for
readers of the full text: semantic similarity, degrees, years. kept() is the same as clean text.
A list under a heading such as "Not required:" or "以下不要求：" is denied as a whole.
Two sides, because the same words mean different things:
  job → the posting doesn't need the skill. "没有 X 经验者请勿投递" does need it, so a plain "no experience" is not enough here.
  own → you don't have the skill.
Only clear wording counts. When a sentence is unclear the skill stays, as before."""

from __future__ import annotations

import re
from functools import lru_cache

PLUS_CN = r"优先(?!级)|加分"          # "preferred", "a plus"
QUICK = re.compile(r"\b(?:no|not|none|never|cannot|without|lack\w*|unfamiliar|rather|instead|opposed)\b|n['’]{1,2}t\b|[不没沒无無未缺]|而非", re.I)
SENTENCE = re.compile(r"(?<=[.!?;])\s+|[\n。；！？]")
# what may stand between two skills of one list
JOINER = re.compile(r"\s*(?:(?:,|/|、|&|\+)\s*)?(?:(?:and/or|and|or|nor)\b|和|或者|或|及|以及|与|跟)?\s*", re.I)

NOUN = r"(?:experience|knowledge|skills?|expertise|background|exposure|proficiency|familiarity|programming|certifications?)"
# words between a negation and the skill. Degrees ("an expert in", "deep") are left out: "you needn't be an expert in X" still asks for X
FILL = (rf"(?:\s+(?:any|a|an|the|prior|previous|professional|hands-on|commercial|direct|actual|real|to|know|have|use|used|using|"
        rf"in|with|of|on|working|work|for|yet|{NOUN}))*\s+")
NOT = r"(?:\s+not|n['’]{1,2}t)"
CN_FILL = r"(?:有|具备|会|懂|掌握|熟悉|了解|使用|用|任何|相关|过|的|\s)*"
CN_NOUN = r"\s*(?:的|相关|实际|项目|使用|工作|开发|编程|\s)*(?:经验|经历|基础|背景|知识|技能)"

JOB_BEFORE = re.compile(
    rf"(?:\b(?:(?:do|does|did|will|would){NOT}(?:\s+(?:currently|actually|strictly))?\s+(?:need|require|expect)|(?:do|does){NOT}\s+use)"
    rf"|\bno\s+need|\bneedn['’]{{1,2}}t|\bnot\s+(?:looking|required|expected|necessary|needed)\s*:?){FILL}$"
    rf"|(?:不需要|无需|无须|不要求|不必|不用|没有要求|没要求|不强制要求|不强制|不限){CN_FILL}[:：]?\s*$", re.I)
JOB_NO = re.compile(rf"\bno{FILL}$", re.I)                                  # needs "… required" after the skill
NEEDED = r"(?:required|needed|necessary|mandatory|expected|essential|a\s+(?:must|requirement|prerequisite))\b"
JOB_NO_AFTER = re.compile(rf"(?:\s+{NOUN})*(?:(?:\s+(?:is|are))?\s+{NEEDED}|\s+requirements?\b)", re.I)
JOB_AFTER = re.compile(
    rf"(?:\s+{NOUN})*\s*[,:(–—-]?\s*(?P<verb>is|are)?(?:\s*\bnot|n['’]{{1,2}}t)(?:\s+\w+ly)?\s+{NEEDED}"
    rf"|(?:{CN_NOUN})?\s*(?:都|均|并|也)?(?:不是必须|不是必需|不是必要|非必须|非必需|不需要|不作要求|不做要求|不作硬性要求|不要求|不限)的?"
    r"(?=\s*(?:$|[,，、)）]))", re.I)
JOB_CN_NONE = re.compile(rf"(?:没有|没|无){CN_FILL}$")                       # needs "经验也可以" after the skill
JOB_CN_NONE_AFTER = re.compile(rf"(?:{CN_NOUN})?\s*(?:的人)?\s*(?:也|亦|都)?\s*(?:可以|可|行|欢迎|没关系|没问题|要求)")

OWN_DID = (r"(?:used|worked|learn(?:ed|t)|tried|wrote|written|touched|built|deployed|run|ran|managed|led|developed|designed|created|implemented|"
           r"maintained|administered|operated|shipped|coded|programmed|studied|done|owned|configured|taught)")
OWN_BEFORE = re.compile(
    rf"(?:\b(?:have|has|had)(?:\s+not|n['’]{{1,2}}t|\s+never)(?:\s+(?:yet|really|actually))?\s+{OWN_DID}"
    rf"|\bnever\s+{OWN_DID}|\bneither(?:\s+{OWN_DID})?"
    rf"|\b(?:do|does|did){NOT}\s+(?:know|have|use|work)"
    rf"|\bnot\s+(?:yet\s+)?(?:familiar|experienced|proficient|skilled)|\bunfamiliar|\black(?:s|ed|ing)?|\bwithout\s+(?:using|any)"
    rf"|\bno(?=\s+(?:\S+\s+){{0,3}}{NOUN}\b)){FILL}$"
    r"|(?:从未|从没|未曾|没有|没|未)(?:有)?\s*(?:使用|接触|学习|用|学|做|写)过?\s*$"
    r"|(?:不会|不懂|不熟悉|不了解|未掌握|没有掌握|不具备|缺乏|缺少)\s*(?:使用|用|写|任何|相关)?\s*$", re.I)
OWN_NO = re.compile(r"\b(?:no|without)\s+(?:(?:any|prior|previous|professional|hands-on|direct|real)\s+)*$|(?:没有|没|无)(?:任何|相关|实际|\s)*$", re.I)
OWN_NO_AFTER = re.compile(rf"\s+{NOUN}\b|{CN_NOUN}", re.I)
OWN_AFTER = re.compile(rf"(?:\s+{NOUN})*\s*[:：–—-]\s*(?:none\b|no\s+{NOUN}|never\s+used|无(?:经验)?\s*$|没有|不会)", re.I)

# The alternative a sentence turns down: "Python, not Java", "Python rather than Java". "Not just Java" doesn't end here
TURNED_DOWN = re.compile(r"(?:(?:[,(–—-]\s*(?:and\s+|but\s+)?|\bbut\s+)not|\brather\s+than|\binstead\s+of|\bas\s+opposed\s+to)(?:\s+(?:in|with|using|on|for))?\s+$|(?:而不是|而非)\s*$", re.I)

WANTED_AFTER = re.compile(rf"(?:\s+{NOUN})*\s+(?:is|are)\s+(?:also\s+)?(?:{NEEDED}|preferred)", re.I)
WANTED_BEFORE = re.compile(r"\b(?:need|must\s+have|must\s+know|must|require[sd]?:?|strong|solid|proficient\s+in)\s+$", re.I)
OF_LIST = re.compile(rf"\b{NOUN}\s+(?:in|with|of|using)\s+$", re.I)
BUT = re.compile(r"\bbut\b|\bthough\b|\balthough\b|\bhowever\b|[,，]|但|不过", re.I)


# Degrees are denied the same way as skills, but never share a list with them: "Python, degree not required"
DEGREES = tuple(f"{level}{suffix}" for level in ("bachelor", "master", "associate") for suffix in ("'s degree", "’s degree", "s degree", " degree", "'s", "’s")) + (
    "bachelors", "masters", "phd", "ph.d", "ph.d.", "doctorate", "degree", "university degree", "college degree", "advanced degree", "graduate degree",
    "undergraduate degree", "post-secondary education", "post-secondary degree", "diploma", "college diploma",
    "本科", "硕士", "博士", "大专", "学历", "学位", "本科学历", "本科学位", "硕士学历", "硕士学位", "博士学历", "博士学位", "大专学历", "本科及以上学历", "硕士及以上学历")

# ---------------------------------------------------------------- whole clauses
CLAUSE = re.compile(r"[,;，；]|\b(?:but|however)\b|但是?|不过", re.I)
JOB_CLAUSE = re.compile(
    rf"^\W*(?:(?:and|also|there(?:'s|\s+is|\s+are)|you|we|candidates?|applicants?|(?:this|the)\s+(?:role|job|position))\s+)*"
    rf"(?:no(?!\s+(?:less|fewer|later|more|exceptions?|nonsense|doubt)\b)\b[^:]*?\b(?:{NEEDED}|requirements?\b)|no\s+need\b|needn't\b"
    rf"|(?:do|does|did|will|would){NOT}\s+(?:\w+ly\s+)?(?:need|require|expect|care)\b(?!\s+(?:only|just|(?:anything\s+)?less|(?:to\s+be\s+)?an?\s+expert)\b)"
    rf"|not\s+(?:looking|required|necessary|needed)\b)"
    r"|^\W*(?:我们|本岗位|该岗位|岗位|职位|并|也|对|另外|\s)*(?:不需要|无需|无须|不要求|不必|不限|不看|没有要求|没要求|不强制)"
    r"|(?:没有|没|无)[^，,。]{0,20}(?:也|亦|都)\s*(?:可以|可|行|欢迎|没关系|没问题)|(?:没有|无)[^，,。]{0,15}要求\s*$", re.I)
JOB_CLAUSE_END = re.compile(rf"(?:\bnot|n['’]t)(?:\s+\w+ly)?\s+{NEEDED}\W*(?:\b(?:for|to|at|in)\b.*)?$"
                            r"|(?:不要求|不需要|不限|不作要求|不做要求|不是必须|不是必需|非必须|非必需|不强制)的?\W*$", re.I)
ALSO_ASKED = re.compile(r"\b(?:must|requires|is\s+required|are\s+required)\b|(?<!不)(?:需要|要求|必须)", re.I)      # later in the same clause
ASKED = re.compile(r"\b(?:must|required?|requires|need|strong|proficien\w+|essential)\b|(?<!不)(?:需要|要求|必须|熟悉|精通|掌握)", re.I)
DID = (r"(?:used|worked|led|managed|built|written|wrote|learn(?:ed|t)|tried|touched|done|held|trained|deployed|designed|developed|run|ran|coded|"
       r"programmed|studied|owned|created|handled|supervised|taught|had\s+any)\b")
OWN_CLAUSE = re.compile(
    rf"^\W*(?:(?:note|and|also|though|although|while|currently|so\s+far)\W+|(?:i\s+have|i\s+am|i've|i'm|i|we)\s+)*"
    rf"(?:no(?:\s+[\w-]+){{0,3}}\s+{NOUN}\b|lack\w*\s|(?:have|has|had)(?:\s+not|n't|\s+never)\s+(?:(?:yet|really|actually)\s+)?{DID}|never\s+{DID}(?!.*\bagain\b)"
    rf"|(?:do|does|did){NOT}\s+(?:know|have)\b|(?:not\s+(?:yet\s+)?|un)(?:familiar|experienced|proficient|skilled)\b)"
    r"|^\W*(?:我|本人|目前|暂时|暂|还|尚|\s)*(?:(?:没有|没|无(?![缝人线监损])|缺乏|缺少)[^，,。；;]{0,20}(?:经验|经历|基础|背景|知识|技能)\W*$"
    r"|(?:从未|从没|未曾|没有?|尚?未)\s*(?:使用|接触|学习|用|学|做|写|参与|负责|管理|带)过?|不(?:懂|熟悉|了解|具备))"
    r"|[:：–—-]\s*(?:none|no\s+experience|无(?:经验)?|没有)\W*$", re.I)

# ---------------------------------------------------------------- lists under a heading
HEAD_WORDS = (r"(?:the|following|these|those|this|that|skills?|items?|things?|what|which|we|you|are|is|it's|experience|qualifications?|tools?|technologies|"
              r"requirements?|for|role|job|position|here|below|strictly|explicitly|currently|also|and|or|to|know|have)")
DENIED_HEAD = re.compile(
    rf"(?:{HEAD_WORDS}\s+)*(?:not\s+(?:\w+ly\s+)?(?:required|needed|necessary|mandatory|expected|looking\s+for)|(?:do|does|will|wo)(?:\s+not|n't)\s+(?:need|require|expect)|no\s+need)"
    rf"(?:\s+{HEAD_WORDS})*"
    r"|(?:以下|下列|下面|这些|上述|本|该|此|岗位|职位|我们|技能|经验|工具|技术|条件|内容|项目|能力|学历|均|都|并|也|的|是|\s)*"
    r"(?:不要求|不需要|无需|无须|不必|不作要求|不做要求|不作硬性要求|不做硬性要求|不是必须|不是必需|非必须|非必需|不强制要求|不强制)"
    r"(?:会|有|的|掌握|具备|技能|经验|条件|项目|\s)*", re.I)
BULLET = re.compile(r"\s*(?:[-•·‣–]\s*|\*\s+|\d+[.)、]\s*)(?=\S)")


def _denied_head(text: str) -> bool:
    text = re.sub(r"[(（][^)）]*[)）]", " ", text).replace("’", "'").strip(" \t-•*#_:：")
    return bool(DENIED_HEAD.fullmatch(text))


def _without_denied_lists(text: str) -> str:
    """Blanks what stands under "Not required:" up to the next heading, the end of the bullets, or a blank line when there are none.
    An entry that is called a plus stays."""
    from .matching import PREFERRED
    out, denied, bulleted = [], False, None
    for line in text.splitlines(keepends=True):
        body = line.strip()
        plain = body.strip(" \t-•*#_")
        head = body.startswith("#") or re.fullmatch(r"\*\*[^*]+\*\*:?", body) or plain.endswith((":", "：")) and len(plain) < 60
        bullet = bool(BULLET.match(line))
        blank = None
        if head:
            denied, bulleted = _denied_head(plain), None
        elif denied and not body:
            denied = bulleted is not False
        elif denied and (bulleted and not bullet or not bullet and len(body) > 80):
            denied = False
        elif denied:
            bulleted = bullet if bulleted is None else bulleted
            blank = 0
        if blank is None and not head and (m := re.match(r"[^:：]{2,60}[:：]", line)) and _denied_head(m.group()):
            blank = m.end()                                                      # "以下不要求：Python、Spark" on one line
        if blank is not None and not PREFERRED.search(line):
            rest = line[blank:]
            if blank:
                stop = re.search(r"(?<=[.!?;])\s|[。；！？]|\bbut\b|但", rest)
                rest = rest[:stop.start()] if stop else rest
            line = line[:blank] + re.sub(r"[^\r\n.;!?。；！？]", " ", rest) + line[blank + len(rest):]
        out.append(line)
    return "".join(out)


def _mentions(sentence: str, terms) -> list[tuple[int, int]]:
    """Where the sentence names a skill, overlapping names joined ("SQL Server" and "SQL"). Chinese characters end a word: "没用过Spark"."""
    from .matching import _pattern
    out: list[tuple[int, int]] = []
    latin = re.sub(r"[\u4e00-\u9fff]", "\u3000", sentence)
    spans = [m.span() for t in terms for m in (re.finditer(re.escape(t), sentence) if re.match(r"[\u4e00-\u9fff]", t) else _pattern(t).finditer(latin))]
    for a, b in sorted(spans):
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


def _turned_down(sentence: str, group, before: str):
    """The skills after "not" or "rather than": the whole list when "or" ends it, otherwise up to the first comma."""
    if not TURNED_DOWN.search(before):
        return []
    gaps = [sentence[a[1]:b[0]] for a, b in zip(group, group[1:])]
    if not gaps or re.search(r"\bn?or\b|或", gaps[-1], re.I):
        return group
    return group[:next((i + 1 for i, gap in enumerate(gaps) if gap.strip() in {",", "、"}), len(group))]


def _denied_own(before: str, after: str) -> bool:
    return bool(OWN_BEFORE.search(before) or OWN_NO.search(before) and OWN_NO_AFTER.match(after) or OWN_AFTER.match(after))


def _sentences(text: str) -> list[tuple[int, str]]:
    start, out = 0, []
    for end, following in [m.span() for m in SENTENCE.finditer(text)] + [(len(text), len(text))]:
        out.append((start, text[start:end]))
        start = following
    return out


@lru_cache(maxsize=8192)
def _asserted(text: str, side: str, names: tuple[str, ...]) -> str:
    from .matching import COMMON_SKILLS
    terms = tuple(dict.fromkeys([*COMMON_SKILLS, *(n.casefold() for n in names)]))
    if side == "job":
        text = _without_denied_lists(text)
    out = list(text)
    for offset, sentence in _sentences(text):
        if not QUICK.search(sentence):
            continue
        groups = _lists(sentence, _mentions(sentence, terms))
        if side == "job":
            groups += _lists(sentence, _mentions(sentence, DEGREES))
        for group in groups:
            before, after = sentence[:group[0][0]], sentence[group[-1][1]:]
            if side == "job":
                denied, rest = _denied_job(sentence, group, before, after, terms)
                if denied and _still_a_plus(rest, terms + DEGREES):
                    denied = []
            else:
                denied = group if _denied_own(before, after) else []
            denied = denied or _turned_down(sentence, group, before)
            for a, b in denied:
                out[offset + a:offset + b] = " " * (b - a)
    return "".join(out)


def asserted(text: str, side: str, names=()) -> str:
    """The text with denied skill names blanked out (same length). side: "job" for a posting, "own" for your materials.
    names: skills to know besides COMMON_SKILLS."""
    if not text or not QUICK.search(text):
        return text or ""
    return _asserted(text, side, tuple(names))


def _denied_clause(clause: str, side: str) -> bool:
    clause = clause.replace("’", "'")
    if side == "own":
        return bool(OWN_CLAUSE.search(clause))
    end = JOB_CLAUSE_END.search(clause)
    lead = JOB_CLAUSE.search(clause)
    return bool(lead and not ALSO_ASKED.search(clause[lead.end():]) or end and not ASKED.search(clause[:end.start()]))


@lru_cache(maxsize=8192)
def _affirmed(text: str, side: str, names: tuple[str, ...]) -> str:
    from .matching import PREFERRED
    clean = _asserted(text, side, names)
    out = list(clean)
    for offset, sentence in _sentences(text):
        if not QUICK.search(sentence):
            continue
        plus = side == "job" and PREFERRED.search(sentence)       # "not required, but a plus" is still wanted
        start = 0
        for end, following in [m.span() for m in CLAUSE.finditer(sentence)] + [(len(sentence), len(sentence))]:
            a, b = offset + start, offset + end
            if _denied_clause(sentence[start:end], side) and not (plus and clean[a:b] == text[a:b]):
                out[a:b] = " " * (b - a)
            start = following
    return "".join(out)


def affirmed(text: str, side: str, names=()) -> str:
    """The text without the clauses that only deny something (same length, blanks in their place). Arguments as for asserted()."""
    if not text or not QUICK.search(text):
        return text or ""
    return _affirmed(text, side, tuple(names))


def tidy(left: str) -> str:
    """Text with blanks in it, made readable; empty when under two words are left."""
    left = re.sub(r"\s+([,.;:!?，。；：！？])(?=\s|$)", r"\1", " ".join(left.split()))
    left = re.sub(r"^(?:[\s,.;:!?，。；：！？-]|(?:but|however|and|or)\b|但是?|不过)+", "", left, flags=re.I)
    return left if len(re.findall(r"[^\W\d_\u4e00-\u9fff]{2,}|[\u4e00-\u9fff]", left)) >= 2 else ""


def kept(text: str, side: str, names=()) -> str:
    """What affirmed() leaves as readable text: unchanged when nothing is denied, empty when no statement is left."""
    left = affirmed(text, side, names)
    if left == text:
        return text
    return tidy(left)
