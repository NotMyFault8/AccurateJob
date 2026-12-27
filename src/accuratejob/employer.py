"""Whose job it is, when a board has the jobs of several companies.

Danaher's Workday board has the jobs of Beckman Coulter, Cytiva and others; the directory only knows whose board it is. A letter names the employer, so:

  the posting says who it is ("At Beckman Coulter Diagnostics, one of Danaher's operating companies"), and the employer its data names doesn't say otherwise
                                                                      → that company, with the board's owner kept beside it
  the data names another company, and the posting speaks as that company → that company
  the posting says it is one company and the data names another          → the owner's name stays, and you are asked
  the data names a legal entity nobody would write to ("Themis Solutions Inc." for Clio), and the posting speaks as the owner → the owner
                                                                        ("Danaher is an equal opportunity employer" stands under all its companies' jobs and says nothing)
  the posting speaks as a company that is neither ("At WEBTOON, you …" on Wattpad's board) → the owner's name stays, and you are asked
  anything else that points to another company                          → the owner's name stays, and you are asked

Nothing is fetched for this; it reads what the board already sent.
"""

from __future__ import annotations

import re
from typing import Any

from .identity import norm_company

_CODE = re.compile(r"^(?:(?:[A-Z]{0,4}\d[\w-]*|[A-Z]{4})(?:\s*-\s*|\s+))+")                     # "GB10 Pall Europe Limited", "ADUS-Adobe Inc."
_LEGAL = re.compile(r"[,\s]+(?:inc|incorporated|ltd|limited|ltda|llc|l\.l\.c|llp|lp|l\.p|corp|corporation|company|co|plc|gmbh|ag|s\.?a\.?|s\.?a\.?r\.?l|s\.?r\.?l|s\.?l|b\.?v|n\.?v|ulc|pty|pte|pvt|private|"
                    r"sp\.? z\.? ?o\.? ?o|sdn|bhd|k\.?k|s\.?p\.?a|s\.?a\.?s|legal entity)\b.*$", re.I)
# Shared by so many names that it doesn't make two companies one
_COMMON = set("""and of for the de services service solutions solution systems system international global business health healthcare medical life sciences science investments investment insurance financial
    finance bank management companies operations enterprise enterprises industries partners capital energy research development digital data software products north america american canadian europe india
    united states general national first centre center foods retail stores media networks labs laboratories diagnostics instruments pharmaceuticals pharma therapeutics""".split())
_NAME = r"[A-Z][\w&+.'’-]*(?:\s+(?:(?:of|and|&|de|for)\s+)?[A-Z][\w&+.'’-]*){0,5}"

_ROLE = re.compile(r"\b(?:analyst|engineer|scientist|developer|manager|director|specialist|consultant|coordinator|administrator|associate|assistant|lead|architect|officer|intern|team|department|role|position)s?\b", re.I)


# "join Slack as an administrator of the project channel" is an account there, and "as the project channel administrator" too
_ACCOUNT = (r"(?!(?i:(?:[\w/&-]+\s+){0,5}?(?:member|administrator|admin|moderator|owner|guest|participant)\s+(?:of|for|in|on)\s+(?:[\w&-]+\s+){0,5}?(?:channels?|workspaces?|chats?|forums?|servers?|mailing\s+lists?|groups?)\b(?!\s+(?:team|department|business|division))|"
            r"(?:[\w/&-]+\s+){0,5}?(?:channel|workspace|chat|forum|server|mailing\s+list|group)\s+(?:member|administrator|admin|moderator|owner|guest|participant)\b))")
_JOB = r"(?i:analyst|engineer|scientist|developer|manager|director|specialist|consultant|coordinator|administrator|associate|assistant|lead|architect|officer|intern|designer|advis[eo]r|student|member\s+of\s+(?:[\w&-]+\s+){0,4}?team)\b"          # not "a member of the project channel"


def _words(name: str) -> list[str]:
    return norm_company(name).split()


def same(a: str, b: str) -> bool:
    """Whether two names may be the same company: "Aviva Canada" and "Aviva Services Sp. z o.o.", "E.R. Squibb & Sons" and "Bristol Myers Squibb"."""
    x, y = _words(a), _words(b)
    if not x or not y:
        return False
    return x[0] in y and x[0] not in _COMMON or y[0] in x and y[0] not in _COMMON or bool({w for w in x if len(w) > 3} & {w for w in y if len(w) > 3} - _COMMON)


def _plain(name: str) -> str:
    """A legal entity's name as people say it: "GB10 Pall Europe Limited" → "Pall Europe"."""
    name = re.sub(r"\([^()]*\)", " ", _CODE.sub("", " ".join(str(name or "").split())))
    name = _LEGAL.sub("", " " + name).strip(" ,.-")
    return name if re.search(r"[^\W\d_]{2}", name) else ""


def _own_words(description: str, owner: str, title: str = "") -> tuple[str, bool]:
    """(the company the posting says it is, a part of the owner; whether it speaks as that company)."""
    text = " ".join(description.split())
    main = r"\s+".join(map(re.escape, owner.split()))
    part = rf"(?:[^.;:!?]{{0,60}}?\b(?:one|part|member|division|subsidiary|brand|company|business|unit|affiliate)\b\s+of\s+(?:the\s+)?{main}\b|an?\s+(?:the\s+)?{main}\s+(?:operating\s+)?(?:company|brand|business|subsidiary|division)\b)"
    # Without "At …" only the plain words for a company in a group count: "QNX, a division of BlackBerry", not "Austin is one of our hubs"
    owned = rf"(?:an?|the|our)\s+(?:[\w-]+\s+){{0,3}}?(?:division|subsidiary|brand|affiliate|operating company|business unit)\s+of\s+(?:the\s+)?{main}\b"
    for pattern, speaks in ((rf"\b(?:At|Join|Joining|About)\s+(?P<n>{_NAME})\s*(?:\([^()]{{1,20}}\))?\s*,\s*(?:which is\s+|is\s+)?{part}", True),
                            (rf"(?P<n>{_NAME})\s*(?:\([^()]{{1,20}}\))?\s*(?:,|\bis\b)\s*{owned}", False)):
        for m in re.finditer(pattern, text):
            name = re.sub(r"^(?:At|Join|Joining|About|The|Our|We|This|It)\s+", "", m["n"]).strip(" .,-")
            if name.lower() in title.lower() or not speaks and _ROLE.search(name):          # "The Data Engineer is a member of the Bayer team"
                continue
            if name and not same(name, owner) and name.lower() not in {"we", "it", "this", "our", "you", "they", "the"}:
                return name, speaks
    return "", False


def _speaks_as(name: str, description: str) -> bool:
    who = r"\s+".join(map(re.escape, name.split()))
    return bool(re.search(rf"\b(?:at|join(?:ing)?|about|why)\s+{who}\b|\b{who}\s+(?:is|are|has|offers|seeks|was|delivers|provides|develops|makes)\b|^\W*{who}\b", " ".join(description.split()), re.I))


# "At WEBTOON, you …", "At WEBTOON, the Data Analyst will …", "Join WEBTOON as a …", "WEBTOON is hiring …": who speaks in the text
_SPEAKER = re.compile(rf"\b(?:At|About)\s+(?P<n>{_NAME})\s*(?:\([^()]{{1,20}}\))?\s*,?\s+(?:we|you|our|you['’]ll|you['’]re|we['’]re|we['’]ve)\b")
# The same at the start of a sentence or line, where nothing else is meant ("¶" stands for the end of a line)
_BEGINS = r"(?:^|(?<=[.!?:•*¶-]\s))"
_SPEAKER_TOO = re.compile(rf"{_BEGINS}At\s+(?P<n>{_NAME})\s*(?:\([^()]{{1,20}}\))?\s*,\s+(?:the|this|your|an?|as|every|everyone|people|employees)\b|"
                          rf"\b(?:Join|Joining)\s+(?P<n2>{_NAME})\s*(?:\([^()]{{1,20}}\))?\s*(?:,?\s*(?:as|and|to|in|where|for|you|we)\b|[.!¶])|"
                          rf"{_BEGINS}(?P<n3>{_NAME})\s*(?:\([^()]{{1,20}}\))?\s+(?:is\s+(?:currently\s+|now\s+|actively\s+)?(?:hiring|recruiting|(?:seeking|looking\s+for|searching\s+for|in\s+(?:search|need)\s+of)\s+(?:an?|our|someone|talented|experienced|motivated)\b|"
                          r"(?:looking|seeking|hoping|planning|excited)\s+to\s+(?:hire|recruit|add|appoint|bring|fill|welcome|expand|grow)\b)|"
                          r"(?:seeks|needs|wants|requires)\s+(?:an?|our|talented|experienced|motivated|to\s+(?:hire|recruit|add|appoint|fill))\b|has\s+an?\s+(?:[\w-]+\s+){0,3}?(?:opening|opportunity|vacancy|position|role)\b|"
                          r"(?:will|would\s+like\s+to|plans\s+to|intends\s+to|wants\s+to|is\s+going\s+to|hopes\s+to)\s+(?:now\s+|soon\s+|directly\s+)?(?:hire|recruit|employ|appoint)\b(?:\s+you\b)?|(?:hires|recruits|employs)\s+(?:an?|our|you)\b)|"
                          # inside a sentence only with the job beside the name: "join WEBTOON as a Data Analyst", not "join Slack channels", "join Orders as a source"
                          rf"\bjoin(?:ing)?\s+(?P<n4>{_NAME})\s*(?:\([^()]{{1,20}}\))?\s*,?\s+(?:in\s+[A-Z]\w+,?\s+)?(?:(?:full|part)[- ]time\s+|permanently\s+|remotely\s+|(?:on|in)\s+(?:an?\s+)?[\w-]+\s+(?:basis|contract)\s+)?"
                          rf"(?:as|in\s+(?:the|an?)\s+(?:role|position|capacity)\s+(?:of|as))\s+{_ACCOUNT}(?:(?:an?|our|the|its|their)\s+)?(?:[\w/&-]+\s+){{0,5}}?{_JOB}|"
                          # "Your employer will be WEBTOON", "you will be employed by WEBTOON"
                          rf"\b(?i:(?:your|the)\s+(?:legal\s+|direct\s+|actual\s+|future\s+|hiring\s+)?(?:employer(?:\s+of\s+record)?|hiring\s+company)(?:\s+(?:for|in)\s+(?:this|the)\s+\w+)?(?:\s+(?:is|will\s+be|would\s+be)|\s*:)|(?:you(?:\s+will|['’]ll|\s+would)?\s+(?:be|are)|(?:role|position|job)\s+is)\s+(?:(?:employed|hired|engaged|on\s+the\s+payroll)\s+(?:directly\s+)?(?:by|of|through)|paid\s+(?:directly\s+)?by)|(?:you\s+will|you['’]ll)\s+(?:work\s+for|be\s+working\s+for))\s+(?P<n7>(?-i:{_NAME}))"
                          r"(?=\s*(?:[.,;:!(¶–—-]|(?:and|as|in|not|for|from|to|on|at|with|under|during|throughout|until|while|when|where|who|which|starting|based|full|part|regardless|even|only|if|because|since|after|before|unless|whether|no|or|\w{3,}ly)\b|$))|"
                          rf"\bjoin(?:ing)?\s+(?P<n5>{_NAME})['’]s?\s+(?:[\w&-]+\s+){{0,4}}?team\b|"
                          rf"\b[Aa]s\s+(?:an?|our|the)\s+(?:[\w/&-]+\s+){{0,5}}?{_JOB}\s+(?:at|with|for)\s+(?P<n6>{_NAME})\s*,\s*(?:you|your|we)\b")
# Who employs you is said in so many words: the board's owner named beside it, "The project supports Wattpad", takes nothing back
_PLAINLY = re.compile(r"(?i)\bemployer\b|\b(?:employed|hired|engaged|payroll)\b|\b(?:hires?|recruits?|employs?|appoints?)\s+you\b")
_NOBODY = {"our", "the", "some", "who", "this", "my", "your", "that", "it", "he", "she", "we", "you", "if", "each", "what", "everyone", "nobody", "someone", "client"}


def _initials(name: str) -> str:
    return "".join(w[0] for w in re.findall(r"[^\W_]+", name) if w.lower() not in {"of", "the", "and", "for", "de"}).casefold()


def _speaker(description: str, owner: str, title: str = "") -> str:
    """The company in whose name the text speaks when that isn't the owner of the board, or ""."""
    text, found, hires = " ".join(description.split()), [], ""
    lines = " ¶ ".join(" ".join(line.split()) for line in description.splitlines() if line.strip())
    for m in [*_SPEAKER.finditer(text), *_SPEAKER_TOO.finditer(lines)]:
        name = next(n for n in m.groupdict().values() if n).strip(" .,-'’")
        short, long = sorted((re.sub(r"\W", "", name).casefold(), re.sub(r"\W", "", owner).casefold()), key=len)
        if same(name, owner) or short in long or short in (_initials(name), _initials(owner)):
            return ""                                         # it speaks as the owner, too
        if name.lower() not in title.lower() and name.split()[0].lower() not in _NOBODY and not _ROLE.search(name) and _words(name) and not set(name.lower().split()) <= _COMMON | {"the", "our", "this", "its", "work", "home", "us", "you", "head", "office", "headquarters", "hq", "level", "scale", "last", "least", "first", "present", "times", "today", "now", "in", "on", "as", "a", "one", "every", "each", "any", "all", "forces", "me", "them", "canada", "usa", "toronto", "vancouver", "montreal", "ottawa", "calgary", "new", "york", "london", "boston", "san", "francisco"}:
            found.append(name)
            if m.groupdict().get("n7") or m.groupdict().get("n3") and re.search(r"\b(?:hir|recruit|employ)", m[0], re.I):
                start = max((x.end() for x in re.finditer(r"[.!?¶]\s", lines[:m.start()])), default=0)
                hires = hires or (_PLAINLY.search(m[0]) or not _names(owner, _BOILERPLATE.sub(" ", lines[:start] + " " + re.split(r"[.!?¶]\s", lines[m.end():] + " . ", maxsplit=1)[1]))) and name
    if hires:                                                 # "WEBTOON is looking to hire a Data Analyst for its Wattpad integration": who hires is plain
        return hires
    return found[0] if found and not _names(owner, _BOILERPLATE.sub(" ", re.sub(_OWNED_BY, " ", text))) else ""


# "We are part of Danaher.": the owner is named as the owner
_OWNED_BY = r"[^.;!?]*\b(?:part|member|division|subsidiary|brand|affiliate|company|companies|unit)\s+(?:of|within|in)\b[^.;!?]*[.;!?]?"


# The group's own standard sentences stand under the jobs of all its companies
_BOILERPLATE = re.compile(r"[^.!?\n]*\b(?:equal[- ](?:employment )?opportunit\w+|affirmative action|accommodations?|discriminat\w+|privacy (?:policy|notice|statement)|recruitment (?:agenc\w+|fraud|scams?)|regardless of|without regard to)\b[^.!?\n]*[.!?]?", re.I)


def _names(company: str, description: str) -> bool:
    """Whether the text names this company, if only by the part people use ("Couche-Tard" for Alimentation Couche-Tard)."""
    words = [w for w in company.split() if w.lower() not in _COMMON] or company.split()
    return any(re.search(rf"(?<!\w){re.escape(w)}(?!\w)", description, re.I) for w in words if len(w) > 1)


def settle(row: dict[str, Any], owner: str, named: str = "") -> dict[str, Any]:
    """The row with the company whose job it is. owner: whose board it is. named: the employer in the posting's own data."""
    if not owner:
        return row
    description = row.get("description") or ""
    several = [n for n in named.split(" / ") if _plain(n)]
    if len(several) > 1 and not all(same(_plain(n), owner) for n in several):
        return {**row, "board_owner": owner, "employer_unsure": " / ".join(map(_plain, several))}
    entity = _plain(several[0] if several else "")
    other = entity and not same(entity, owner)
    said, speaks = _own_words(description, owner, str(row.get("title") or ""))
    if said and other and not same(said, entity):            # the data says one company and the text another
        return {**row, "board_owner": owner, "employer_unsure": f"{said} / {entity}"}
    if said and (same(said, entity) or speaks and not entity):
        return {**row, "company": said, "board_owner": owner}
    if other and _speaks_as(entity, description):
        return {**row, "company": entity, "board_owner": owner}
    if (speaker := _speaker(description, owner, str(row.get("title") or ""))) and not (entity and same(entity, owner) and not other):
        return {**row, "board_owner": owner, "employer_unsure": " / ".join(dict.fromkeys(n for n in (speaker, entity if other else "") if n))}
    if said or other and not _names(owner, _BOILERPLATE.sub(" ", description)) or other and re.search(rf"\b{re.escape(entity)}\b", description, re.I):
        return {**row, "board_owner": owner, "employer_unsure": said or entity}
    return row
