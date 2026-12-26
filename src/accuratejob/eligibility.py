"""Citizenship and work permits: what a posting requires against what you entered in your profile.

Three outcomes: your status meets it (silence), it clearly doesn't (a reason to drop the job), or nobody can tell from what is written
(a note for you). A status you haven't filled in, or wrote in words this program doesn't know, always ends in a note."""
from __future__ import annotations

import re
from typing import Any

CITIZEN, PERMANENT, PERMIT, EMPLOYER, NO, UNKNOWN = "citizen", "permanent", "permit", "employer", "none", ""
_STATUS = {"citizen": CITIZEN, "citizenship": CITIZEN, "permanent resident": PERMANENT, "lawful permanent resident": PERMANENT, "permanent residence": PERMANENT,
           "pr": PERMANENT, "green card": PERMANENT, "green card holder": PERMANENT, "open work permit": PERMIT, "pgwp": PERMIT,
           "employer specific": EMPLOYER, "closed work permit": EMPLOYER, "none": NO, "no": NO, "not authorized": NO}
_OWN = {"us": r"(?:u\.?s\.?a?\.?|united states|american)", "canada": r"canadian"}

US = r"(?:united states(?: of america)?|(?-i:U\.?S\.?(?:A\.?)?)|usa|us)(?!\w)"
_CITIZENS = {"us": rf"(?:\b{US}|\bamerican)[- ]citizen(?:s|ship)?\b|\bcitizens?(?:hip)? (?:of|in) (?:the )?{US}",
             "canada": r"\bcanadian[- ]citizen(?:s|ship)?\b|\bcitizens?(?:hip)? (?:of|in) canada\b"}
_BOTH = re.compile(rf"\b(?:{US}\s*(?:or|and|/|,)\s*canadian|canadian\s*(?:or|and|/|,)\s*(?:{US}|american))\s+citizen", re.I)
_ANY_CITIZEN = r"\bcitizen(?:s|ship)?\b"
_RESIDENT = r"\bpermanent residen\w+|\bgreen[- ]card|\blanded immigrant|(?-i:\bPRs?\b)"
_NOT_RESIDENT = re.compile(rf"(?:{_RESIDENT})(?:\s+(?:status|cards?|holders?))*\s+(?:(?:is|are|do|does|will)\s*(?:not|n['’]t)|cannot|can['’]t)\s+(?:be\s+)?"
                           r"(?:sufficient|enough|eligible|accepted|considered|qualify|suffice|apply)\b", re.I)        # "(PR is not sufficient)"
_US_PERSON = rf"\b{US}\s+persons?\b"
_WORKER = re.compile(r"\bor\b[^.;]{0,40}\b(?:(?:authori[sz]ed|entitled|eligible|permitted|allowed)\s+to\s+work|work (?:permit|visa|authori[sz]ation)|valid (?:permit|visa))\b", re.I)
NEEDED = r"(?:required|mandatory|a must|a requirement|necessary|essential)"
MAYBE = re.compile(r"\b(?:may|might|could|if|whether|regardless|preference|priority|encourag\w+|welcome)\b", re.I)


# "a good corporate citizen", "experience serving Canadian citizens": not about your status
_NOT_YOU = re.compile(r"\b(?:good|corporate|model|responsible|global|digital)\s+(?:\w+\s+)?citizen|\b(?:serv|help|support|assist|work|deal|engag|provid|deliver)\w*\b[^.;]{0,50}\bcitizens\b(?! only)", re.I)


def _needed(what: str) -> re.Pattern:
    return re.compile(rf"\b(?:must|need to|have to) (?:be|have|hold|possess|provide)\b[^.;]{{0,60}}?(?:{what})|(?:{what})[^.;]{{0,60}}\b(?:is |are )?{NEEDED}\b|"
                      rf"\b(?:requires?|required):?\s+(?:proof of\s+)?(?:an?\s+)?(?:{what})|(?:{what})[^.;,]{{0,30}}\s+only\b|"
                      rf"\bonly\s+(?:open to\s+|for\s+)?(?:{what})|\b(?:open|limited|restricted) (?:only )?to\s+(?:{what})", re.I)


_CITIZEN_NEEDED = _needed(_ANY_CITIZEN.join(("(?:" + "|".join(_CITIZENS.values()) + "|", ")")))
_PERSON_NEEDED, _RESIDENT_NEEDED = _needed(_US_PERSON), _needed(_RESIDENT)
_WORK_IN_CANADA = re.compile(r"\b(?:authori[sz]\w+|entitled|eligib\w+|right|permitted|allowed)\s+to\s+work\b[^.;]{0,30}\bcanada\b", re.I)
_NO_SPONSOR = re.compile(r"\bwithout\b[^.;]{0,30}\bsponsor\w*|\b(?:not|no|unable|cannot|can't|don't|won't)\b[^.;]{0,40}\bsponsor\w*", re.I)
_CANADA = re.compile(r"\bcanad(?:a|ian)\b", re.I)
_US = re.compile(rf"\b{US.replace('|us)', ')')}", re.I)                     # "us" in lower case is about people here


def work_status(profile: dict[str, Any], country: str) -> str:
    """What your profile says about working there. Only the choices of the form and their plain names count: "non-citizen" is no citizen."""
    said = str((profile.get("work_authorization") or {}).get(country) or "").casefold()
    said = " ".join(re.sub(r"[_\-]+", " ", said).split())
    return _STATUS.get(re.sub(rf"^{_OWN[country]}\s+", "", said), UNKNOWN)


def _judge(sentence: str, countries: list[str], accepted: set[str], profile: dict[str, Any]) -> str:
    """"ok", "no" or "ask" for one requirement that any of the countries' status may meet."""
    mine = [work_status(profile, c) for c in countries]
    if any(m in accepted for m in mine):
        return "ok"
    if any(m == UNKNOWN or m == EMPLOYER and PERMIT in accepted for m in mine):
        return "ask"
    return "no"


def check(sentences: list[tuple[str, bool]], raw: str, in_canada: bool, profile: dict[str, Any]) -> tuple[list[str], list[str]]:
    """(reasons, notes). sentences: the posting's sentences with whether each is optional; raw: the whole text, denials included."""
    reasons, notes = [], []
    for sentence, optional in sentences:
        if optional or _NOT_YOU.search(sentence):
            continue
        citizen, person = re.search(_ANY_CITIZEN, sentence, re.I), re.search(_US_PERSON, sentence, re.I)
        resident = re.search(_RESIDENT, _NOT_RESIDENT.sub("", sentence) if citizen else sentence, re.I)       # "or PR (expired cards are not accepted)" still takes one
        if citizen or resident:
            named = ["us", "canada"] if _BOTH.search(sentence) else [c for c, p in _CITIZENS.items() if re.search(p, sentence, re.I)]
            named = named or [c for c, p in (("us", _US), ("canada", _CANADA)) if p.search(sentence)] or (["canada"] if in_canada else [])
            sure = (_CITIZEN_NEEDED if citizen else _RESIDENT_NEEDED).search(sentence)
            if not named or not sure:
                continue
            worker = _WORKER.search(sentence)
            accepted = {CITIZEN} | ({PERMANENT} if resident else set()) | ({PERMANENT, PERMIT} if worker else set())
            verdict = _judge(sentence, named, accepted, profile)
            what = "US" if named == ["us"] else "Canadian" if named == ["canada"] else "US or Canadian"
            if MAYBE.search(sentence) and verdict == "no":
                verdict = "ask"
            if verdict == "no":
                reasons.append(f"Requires {what} citizenship" + (" or permanent residence" if PERMANENT in accepted else ""))
            elif verdict == "ask":
                notes.append(f"JD mentions {what} citizenship; please confirm whether it is required: {sentence[:160]}")
        elif person and _PERSON_NEEDED.search(sentence):
            verdict = _judge(sentence, ["us"], {CITIZEN, PERMANENT}, profile)
            if verdict != "ok":                              # the term also covers refugees and others, so only you can tell
                notes.append(f"JD asks for a US person (citizen, permanent resident and a few others); please confirm: {sentence[:160]}")
        elif _WORK_IN_CANADA.search(sentence) and not _US.search(sentence):
            if (mine := work_status(profile, "canada")) == NO and not MAYBE.search(sentence):
                reasons.append("Requires a permit to work in Canada")
            elif mine == NO:                                 # "If you are not authorized to work in Canada, we sponsor"
                notes.append(f"You have no permit to work in Canada; please confirm this job is open to you: {sentence[:160]}")
            elif mine == EMPLOYER:
                notes.append(f"Your work permit is for one employer; please confirm you can take this job: {sentence[:160]}")
            elif mine == UNKNOWN:
                notes.append(f"Your profile doesn't say whether you may work in Canada; please confirm: {sentence[:160]}")
    if in_canada and (profile.get("work_authorization") or {}).get("canada_requires_sponsorship") is True:
        for sentence in re.split(r"[\n;]|(?<=[.!?])\s+", raw or ""):
            if _NO_SPONSOR.search(sentence) and (_CANADA.search(sentence) or not _US.search(sentence)) and not re.search(r"\bevents?\b|\bsponsored\b", sentence, re.I):
                reasons.append("The employer doesn't sponsor work permits, and you need that")
                break
    return list(dict.fromkeys(reasons)), list(dict.fromkeys(notes))
