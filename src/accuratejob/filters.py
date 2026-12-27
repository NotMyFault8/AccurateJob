"""2. Hard filters: rules only, no cost; removes clearly unsuitable jobs first.

A job is removed only for a clear statement. A statement that can be read both ways becomes a note for you, and the job stays."""

from __future__ import annotations

import re
from datetime import date
from typing import Any

from . import eligibility
from .config import PLACEHOLDERS, Settings
from .models import FilterResult, Job
from .negation import affirmed
from .profile_rules import can_relocate_to, is_canada, provinces_in

# "3+ years", "minimum of 5 years", "5-7 years of experience", "at least two years", "five (5) years", "至少3年工作经验"
WORDNUM = {"one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7, "eight": 8, "nine": 9, "ten": 10, "twelve": 12, "fifteen": 15,
           "一": 1, "二": 2, "两": 2, "三": 3, "四": 4, "五": 5, "六": 6, "七": 7, "八": 8, "九": 9, "十": 10}
_NUM = r"(?:\d{1,2}|" + "|".join(w for w in WORDNUM if w.isascii()) + r")"
_AGAIN = rf"(?:\s*\(\s*{_NUM}\s*\+?\s*\))?"             # "five (5)"
YEARS_RE = re.compile(
    rf"(?<![\w.])(?P<n>{_NUM}){_AGAIN}\s*(?:\+|plus)?\s*(?:(?:-|–|to)\s*{_NUM}{_AGAIN}\+?\s*)?(?:years?|yrs?)\b", re.I)
YEARS_CN = re.compile(r"(?<![\d.])(?P<n>\d{1,2}|[一二两三四五六七八九十])\s*(?:[-–—~～至到]\s*(?:\d{1,2}|[一二两三四五六七八九十])\s*)?年"
                      r"(?=[^,，。；;\n]{0,24}(?:经验|经历))")
# "7 years of address history", "lived in Canada for 5 years", "in the last 3 years": years of something else
NOT_EXPERIENCE = re.compile(r"\s*(?:of\s+)?(?:[\w'’-]+\s+){0,3}(?:history|residen\w+|address\w*|warranty|commitment|validity|driving|licen[cs]\w*|records?)\b", re.I)
NOT_EXPERIENCE_BEFORE = re.compile(r"\b(?:lived|living|resid\w+|commit\w*|valid|licen[cs]\w*|available|availability|address\w*|history|background check)\b[^.]{0,40}$"
                                   r"|\b(?:last|past|previous|next|within|every)\s+$", re.I)

# ---------------------------------------------------------------- the US. "US" in capitals only: "not only us" is about people
US = r"(?:united states(?: of america)?|(?-i:U\.?S\.?(?:A\.?)?)|usa)(?!\w)"
US_WORK = re.compile(
    rf"\b(?:must be|only) (?:legally )?authorized to work in (?:the )?{US}|"
    rf"\bauthorization to work in (?:the )?{US}\s+(?:is )?(?:required|mandatory)|\b{US} work authorization (?:is )?(?:required|mandatory)|"
    rf"\b(?:must have|requires?) (?:valid |a valid )?(?:{US} work authorization|authorization to work in (?:the )?{US})", re.I)
US_ONLY = re.compile(
    rf"\b{US}[- ](?:based (?:applicants|candidates|residents) |residents? |citizens? |applicants? )?only|\bonly (?:in |within )?(?:the )?{US}|"
    rf"\b(?:must|required to|need to) (?:be |currently )?(?:physically )?(?:located|based|reside|live|work) (?:in|within) (?:the )?{US}|"
    rf"\b(?:remote|residents?|candidates?) (?:in|within) (?:the )?{US}\s+only", re.I)
# "Only US ranges are shown for this role" is about the pay
US_PAY = re.compile(r"\b(?:ranges?|pay|salar(?:y|ies)|compensation)\b", re.I)
_US_PLACE = re.compile(rf"\b(?i:united states(?: of america)?|usa)\b|\b{US}|,\s*(?:WA|CA|TX|NY|FL|MA|IL|NJ|PA)\b")
_NOT_ONLY_US = re.compile(r"\b(?:uk|united kingdom|england|ireland|europe|eu|emea|apac|latam|global(?:ly)?|worldwide|anywhere|americas|mexico|brazil|india|germany|france|spain|"
                          r"portugal|italy|netherlands|poland|sweden|australia|singapore|japan|israel|london|paris|berlin|stockholm|dublin|amsterdam)\b", re.I)


def us_place(location: str) -> bool:
    """Whether a location names the US and nothing else: a "Remote" of its own, or a place in another country, leaves it open."""
    parts = [p.strip() for p in re.split(r"[;/|]", location or "") if p.strip()]
    return bool(_US_PLACE.search(location or "")) and not _NOT_ONLY_US.search(location) and not any(re.fullmatch(r"\W*remote\W*", p, re.I) for p in parts)


CANADA_TOO = re.compile(r"\bcanad(?:a|ian)\b|\bnorth america|\bworldwide\b|\banywhere in the world\b", re.I)
HIRES = re.compile(r"\b(?:candidates?|applicants?|hir(?:e|es|ing)|remotely|from anywhere|eligible|open to|authorized|welcome|resid\w+|based|located|remote)\b", re.I)
DENIES = re.compile(r"\b(?:not|cannot|unable|exclud\w+|except)\b|n['’]t\b", re.I)

# Names the US as the place or the people, without saying "only"
US_NAMED = re.compile(rf"\b(?:candidates|applicants|residents|people|anyone) (?:located |based |residing |living )?(?:in|of|within) (?:the )?{US}|"
                      rf"\b(?:position|role|job|opportunity) is (?:based|located|remote)[^.;]{{0,20}}\b(?:in|within) (?:the )?{US}|\bcontingent\b[^.;]{{0,60}}\b{US}", re.I)

# "Master's or PhD required" / "MS/PhD required" also accepts the lower degree
PHD = r"\b(?:ph\.?\s?d\b\.?|doctorate(?: degree)?|doctoral degree)(?![- ](?:level|students?|researchers?|candidates?|scientists?|colleagues))"
PHD_NEEDED = re.compile(rf"{PHD}[^,.;]{{0,60}}?\b(?:required|mandatory|a must|a requirement|necessary|essential)\b|"
                        rf"\b(?:requires?|required|must (?:have|hold|possess)|needs?|minimum)\s*:?\s+(?:of\s+)?(?:(?:a|an|completed|earned)\s+)*{PHD}", re.I)
PHD_LISTED = re.compile(rf"^\W*(?:an?\s+)?(?:completed\s+)?{PHD}", re.I)
_LOWER = r"(?:master\w*|bachelor\w*|m\.?\s?sc?\b|b\.?\s?sc?\b|m\.?eng|mba|graduate degree|advanced degree)"
OTHER_DEGREE = re.compile(rf"{_LOWER}[^.;]*(?:\bor\b|/)|(?:\bor\b|/)[^.;]*{_LOWER}|\bor\s+(?:an?\s+)?{PHD}|/\s*{PHD}|{PHD}\s*/|"
                          rf"{PHD}[^.;]*\bor\b[^.;]*\b(?:equivalent|comparable|years?|experience|industry)\b", re.I)
OPTIONAL = re.compile(r"\b(?:preferred|nice[- ]to[- ]have|optional|a plus|desirable|desired|an asset|a bonus|an advantage|advantageous|beneficial)\b|优先(?!级)|加分", re.I)
EXTRA_YEARS = re.compile(OPTIONAL.pattern + r"|\b(?:ideally|preferably|good to have|great to have|would be (?:nice|great|ideal)|stand out|not essential|even better|(?:bonus|extra) points?|bonus (?:if|for))\b|^\W*bonus\s*:", re.I)
REQUIRED = re.compile(r"\b(?:required|mandatory|must|minimum|at least|a requirement)\b|至少|必须", re.I)
# Headings of a list of extras, and headings that end one
EXTRAS = re.compile(r"(?:preferred|desired|optional|bonus|additional|nice[- ]to[- ]haves?|good[- ]to[- ]haves?|great[- ]to[- ]haves?|assets?|pluses|extra credit|"
                    r"加分项?|优先(?:条件|考虑)?)(?:\s+(?:points?|qualifications?|skills?|experience|requirements?|if|but not required|attributes?|credentials?))*\s*[:：]?|"
                    r"[\w ]{0,40}\((?:preferred|optional|nice to have|bonus|assets?)\)\s*:?|"
                    r"[\w ,'’]{0,30}\b(?:stand out|set you apart|even better if|(?:it['’]s|it is) a (?:plus|bonus) if|bonus (?:points )?if|not required but)\b[\w ,'’]{0,30}:?", re.I)
CORE = re.compile(r"(?:requirements|qualifications|minimum|required|what you(?:['’]ll| will)? (?:need|bring|have)|must[- ]haves?|basic|about you|who you are|you have|your (?:background|experience|skills)|"
                  r"responsibilities|what you(?:['’]ll| will) do|what we offer|benefits|about us|任职要求|岗位要求|职位要求|岗位职责|工作职责)(?!\w)", re.I)
CLEARANCE = r"(?:security clearance|secret clearance|top[- ]secret(?: clearance)?)"
CLEARANCE_NEEDED = re.compile(      # stated as required, whatever else the sentence calls optional
    rf"{CLEARANCE}[^,.;\n]{{0,30}}(?<!not )\b(?:required|mandatory|a must)\b|"
    rf"\b(?:must|required|requires?|need(?:s|ed)? to|mandatory)\b[^,.;\n]{{0,50}}{CLEARANCE}|"
    rf"(?<!if you )\b(?:have|hold|possess)\s+(?:an?\s+)?(?:active\s+|valid\s+|current\s+)*{CLEARANCE}", re.I)
CLEARANCE_BARE = re.compile(rf"\W*(?:an?\s+)?(?:(?:active|valid|current|existing|canadian|government|ts/sci)\s+)*{CLEARANCE}\W*", re.I)   # a list item
# A clearance you can still get is for you to judge
CLEARANCE_LATER = re.compile(rf"\b(?:able|ability|eligib\w+|willing\w*|obtain\w*|undergo|qualify|apply|application)\b[^.;\n]{{0,60}}{CLEARANCE}|"
                             rf"{CLEARANCE}[^.;\n]{{0,40}}\b(?:able|ability|eligib\w+|obtain\w*)\b", re.I)
_KINDS_OF_DEGREE = [re.compile(p, re.I) for p in (r"\bbachelor\w*|\bb\.?\s?(?:sc?|a|eng)\b|\bundergraduate", r"\bmaster\w*|\bm\.?\s?(?:sc?|a|eng)\b|\bmba\b")]
DEGREE_OR = re.compile(r"\b(?:degree|diploma|bachelor\w*|master\w*|[bm]\.?sc|[bm]\.?eng|bs|ms|ph\.?d)\b[^.;]{0,60}\bor\s+(?:at least\s+|a minimum of\s+|equivalent\s+)?$", re.I)
AGE = re.compile(r"\s*(?:of age\b|old\b|(?:or|and) (?:older|over|above)\b)", re.I)


def _clauses(text: str):
    """Each clause of a posting, lower case, with whether it is optional: worded that way or under a heading such as "Nice to have"."""
    for clause, optional in _with_headings(re.split(r"\n|;|(?<=[.!?])\s+|(?<=[。；！？])|…|,\s+(?=\d)", (text or "").lower())):
        yield clause, optional


def _with_headings(chunks):
    preferred = False
    for chunk in chunks:
        clause = chunk.strip(" #*-•\t")
        if EXTRAS.fullmatch(clause):
            preferred = True
            continue
        if CORE.match(clause):
            preferred = False
        yield clause, preferred or bool(OPTIONAL.search(clause))


def clearance(text: str) -> tuple[bool, str]:
    """Whether a security clearance you must already have is required, and otherwise the sentence that mentions one without saying so.
    One that is only an asset, preferred or not required is no mention."""
    text = re.sub(rf"\bno (?:active )?{CLEARANCE} (?:is )?(?:required|needed)\b|{CLEARANCE} (?:is )?not (?:required|needed)\b",
                  "", text or "", flags=re.I)
    unclear = ""
    for clause, optional in _clauses(affirmed(text, "job")):
        if not re.search(CLEARANCE, clause):
            continue
        if (CLEARANCE_NEEDED.search(clause) or not optional and CLEARANCE_BARE.fullmatch(clause)) and not CLEARANCE_LATER.search(clause):
            return True, ""
        if not optional or CLEARANCE_NEEDED.search(clause):
            unclear = unclear or clause
    return False, unclear


# "Up to 5 years", "5 years or less": the most they want, not the least. "No less than 5" is a minimum again
AT_MOST_BEFORE = re.compile(r"(?:\bup to|(?<!\bno )(?<!\bnot )\b(?:less|fewer) than|\bunder|\bbelow|\b(?:no|not) (?:more|greater|longer) than|\bnot (?:to )?exceed(?:ing)?|\bat (?:the )?most|"
                            r"\bmax(?:imum|\.)?(?: of)?:?|<\s*=?|≤|不超过|最多|(?<!不)少于|(?<!不)低于|(?<!不)小于)\s*(?:an?\s+|about\s+)?$", re.I)
AT_MOST_AFTER = re.compile(r"\s*(?:of\s+(?:[\w-]+\s+){0,4}?experience\s*)?,?\s*\(?(?:or|and)\s+(?:less|fewer|under|below)\b|\s*(?:of\s+(?:[\w-]+\s+){0,3})?\(?max(?:imum)?\b|\s*(?:及)?(?:以下|以内|之内)", re.I)
_DEGREE = (r"(?:degree|diploma|bachelor\w*|master\w*|[bm]\.?\s?sc|[bm]\.?\s?eng|bs|ms(?! (?:office|excel|word|sql|project|access|teams|azure|dynamics|power))|mba|ph\.?\s?d|doctorate|education|certification)")
# "5 years of experience or a degree", "… or equivalent": another way in, unless a degree is asked for on top
OR_ELSE = re.compile(rf"^(?:(?!\band\b|\bwith\b|\bplus\b|\bor\b|{_DEGREE}\b)[^.;])*?,?\s*\bor\s+(?:(?:an?|the|any|related|relevant|advanced|in lieu|equivalent|comparable|graduate|university|college|completed)\s+)*"
                     rf"(?:{_DEGREE}\b|equivalent\b)", re.I)
SPAN = re.compile(rf"\bbetween\s+(?P<n>{_NUM})\s+(?:years?\s+)?(?:and|to)\s+$", re.I)          # "between 1 and 5 years"
OTHERS_YEARS = re.compile(r"\b(?:report(?:s|ing)? to|mentor(?:ed|ship)? (?:by|from)|mentor\w* (?:who|with)|led by|learn(?:ing)? from|(?:work(?:ing)?|collaborat\w+) (?:closely )?(?:with|alongside)|alongside)\b[^.;:]*\b(?:with|who (?:has|have|brings?)|having)\s+(?:over\s+|more than\s+|at least\s+)?$", re.I)
_SHORTHAND = re.compile(r"['’]?\s+(?:of\s+)?(?:[\w-]+\s+){0,3}?exp\b(?!erience)", re.I)
LEVEL = re.compile(r"^\W*(?:(?:level|grade|tier|band|l)\s*(?:\d|i{1,3}v?|iv)\b|(?:(?:junior|intermediate|mid(?:dle|[- ]level)?|senior|entry[- ]level|lead|staff|principal|associate)\b[^:.;]{0,30}[:–—-])|"
                   r"(?:[a-z]+ ){0,3}(?:analyst|engineer|scientist|developer|programmer|architect|designer|specialist|consultant|coordinator|administrator|technician|advis[eo]r) (?:\d\s*:|(?:i{1,3}v?|iv)\s*[:–—-]))", re.I)               # "Data Analyst II: 5+ years"
# "7+ years for the senior level, 1+ for the intermediate level": the levels of one posting in one sentence
FOR_LEVEL = re.compile(r"\bfor (?:the |an? |our )?(junior|intermediate|mid|senior|entry|lead|staff|principal|associate)\b", re.I)
_GRADS = r"\b(?:new|recent|fresh) (?:university |college )?grad(?:uate)?s?\b"
GRADS_WELCOME = re.compile(rf"{_GRADS}(?:(?!\bnot\b|n['’]t\b)[^.;\n]){{0,40}}\b(?:welcome|encouraged|invited|considered|(?:may|can)\s+(?:(?:also|still)\s+)?apply|eligible\s+(?:to apply|for this (?:role|position|job|opportunity)))\b|"
                           rf"(?<!not )\b(?:welcome|encourage|invite|consider)\b(?:(?!\bnot\b)[^.;\n]){{0,30}}{_GRADS}", re.I)
_NOT_GRADS = re.compile(rf"(?:\bnot\b|n['’]t\b|\bcannot\b|\bnever\b|\brarely\b|\bseldom\b|\bno longer\b)(?:\s+\w+){{0,3}}\s+(?:consider|welcome|encourage|invite|accept)\w*\b[^.;\n]{{0,30}}{_GRADS}", re.I)
# "… to apply for our internship program", "… to our career fair": welcome, but not to this job
_KEEP_IN_TOUCH = r"(?:linkedin|facebook|instagram|social(?: media)?)(?:\s+(?:pages?|channels?|accounts?|groups?))?|(?:talent|alumni|career\w*|recruit\w*|mentor\w*|professional|graduate|student)\s+(?:networks?|groups?|circles?|channels?|pages?|databases?)|lists?|newsletters?|mailings?|alerts?|forums?|blogs?|podcasts?|courses?|academy|scholarships?|bursaries|mentorships?|databases?"
_WELCOME_ELSEWHERE = re.compile(r"\belsewhere\b|\b(?:only|but|solely|exclusively|strictly|apply(?:ing)?|join(?:ing)?|start(?:ing)?)\s+(?:(?:only|solely|exclusively|strictly)\s+)?as\s+(?:an?\s+)?(?:[\w-]+\s+){0,2}?(?:interns?|co-?ops?|trainees?|apprentices?|volunteers?|students?)\b|\b(?:to|for|at|in|into|through|via|attend|join|visit|follow)\s+(?:(?!(?:and|or|to|for|at|in|on|of|with|as|who|that)\b)[\w'’-]+\s+){0,6}?"
                                r"(?:internships?|co-?ops?|fairs?|events?|webinars?|workshops?|sessions?|open houses?|meet-?ups?|hackathons?|boot-?camps?|roles?|positions?|openings?|jobs?|teams?|program(?:me)?s?|pools?|community|" + _KEEP_IN_TOUCH + r")\b", re.I)
# "this role", "this opening", "the Data Analyst position", but not "the internship position"
_THIS_VERY_JOB = (r"(?<!not )(?<!not for )(?<!not to )(?<!not in )(?<!not including )(?<!except )(?<!except for )\b(?:this one\b|(?:this|the)\s+(?:(?!(?:other|separate|different|internships?|co-?op|summer|student|next|and|or|to|for|at|in|on|of|with)\b)[\w'’-]+\s+){0,4}?(?:role|position|job|opportunity|posting|opening|vacancy)\b(?!\s+(?:fair|event|board|market)))")
# "this internship": the posting itself is one
_THIS_JOB = re.compile(r"(?<!not for )(?<!not )(?<!except for )(?<!not to )\bthis\s+(?!(?:[\w'’-]+\s+){0,3}?(?:separate|other|different)\b)(?:[\w'’-]+\s+){0,2}?(?:internship|co-?op|apprenticeship|(?:student|summer|internship|co-?op|graduate|trainee|entry[- ]level)\s+(?:role|position|job|opportunity|posting|opening))\b(?!\s+(?:fairs?|events?|boards?|markets?))" + "|" + _THIS_VERY_JOB, re.I)
_OTHER_JOBS = re.compile(r"\b(?:other|separate|different|(?<!current and )(?<!current or )future)\b[^.;\n]*\b(?:roles?|positions?|openings?|jobs?|teams?)\b|\b(?:interns?|internships?|co-?ops?|trainees?|apprentices?|volunteers?|students?|fairs?|events?|webinars?|workshops?|sessions?|houses?|meet-?ups?|hackathons?|boot-?camps?|"
                         r"programs?|programmes?|community|pools?|elsewhere|" + _KEEP_IN_TOUCH + r")\b", re.I)
_BUT_NOT_THIS = re.compile(r"\b(?:this|the)\s+(?:[\w'’-]+\s+){0,2}?(?:role|position|job|opportunity|posting|opening|vacancy|one)\s+(?:is|falls|sits)\s+(?:(?:\w+ly|well|however)\s+)?(?:outside|not\s+(?:a\s+)?(?:part of|in|within|one of|included|covered)|separate from|unrelated to|independent of|distinct from|excluded|not\s+eligible)\b|"
                           r"\b(?:not|never|but not)\s+(?:(?:for|to|in)\s+)?this\s+(?:[\w'’-]+\s+){0,2}?(?:role|position|job|opportunity|posting|opening|vacancy)\b|\b(?:exclud(?:e[sd]?|ing)|except(?:ing)?(?: for| in)?|with the exception of|other than(?: for)?|apart from|aside from|besides|but not(?: for| to| in)?|not including)\s+(?:for\s+)?(?:this one\b|(?:this|the present|the current)\s+(?:[\w'’-]+\s+){0,3}?(?:role|position|job|opportunity|posting|opening|vacancy)\b)", re.I)
# said after an invitation to this very role: only this takes it back, not "This role is outside Toronto"
_TAKEN_BACK = re.compile(r"\b(?:this|the)\s+(?:[\w'’-]+\s+){0,2}?(?:role|position|job|opportunity|posting|opening|vacancy|one)\s+(?:is|does)\s+(?:(?:\w+ly|however)\s+)?(?:excluded|not\s+(?:eligible|included|covered|qualify|one of (?:them|those|these)|count))\b", re.I)
# "… to apply via our careers page", "… through our talent network": the way to apply, not what they apply to
_PAPERS = r"(?:applications?|resumes?|r[ée]sum[ée]s?|cvs?|cover(?:ing)? letters?|portfolios?|transcripts?|references|documents|materials)"
_HOW_TO_APPLY = re.compile(r"\b(?:apply(?:ing)?|(?:submit(?:ting)?|send(?:ing)?)\s+(?:in\s+)?(?:(?:an?|the|their|your)\s+)?(?:(?:online|completed|job)\s+)?" + _PAPERS + r"(?:\s*(?:,|and|or|&|with)\s+(?:(?:and|or)\s+)?(?:(?:an?|the|their|your)\s+)?" + _PAPERS + r"){0,3})\s+(?:(?:online|today|now|here|early|in person|\w{3,}ly)\s+){0,3}(?:via|through|on|at|using|by|with)\s+(?:(?!(?:and|or|to|for|at|in|on|of|with|as|who|that)\b)[\w'’-]+\s+){0,5}?"
                           r"(?:(?:web)?sites?|portals?|(?:web)?pages?|e-?mail|links?|forms?|" + _KEEP_IN_TOUCH + r")\b(?!\s+(?:program|event|position|role|job))", re.I)
# "This role is part of that program.", but not "… part of our finance department"
_KIND_OF_PROGRAM = r"(?:program(?:me)?s?|initiatives?|schemes?|intakes?|cohorts?|streams?|tracks?|pathways?|internships?|apprenticeships?|placements?|co-?ops?|rotations?)\b"
# "our program management team": the people who run a program. "That program run by our Toronto team" is the program
_RUNS_IT = (r"(?:\s+(?!(?:and|or|which|that|this|for|in|at|with|within|by|to|on|of|from|is|as|run|led|held|\w+ed|starting|beginning|running|launching|opening|taking|under|through|via|across|during|throughout|outside|until|after|before|since|over|near|alongside|without|here|where|next|every|each)\b)[\w'’-]+){0,3}?"
            r"\s+(?:teams?|offices?|groups?|departments?|units?|management|operations|delivery|administration|staff|committee|board|coordinat\w+|managers?|directors?|leads?)\b")
_PART_OF_IT = re.compile(r"^\W*(?:and\s+)?(?:this|the)\s+(?:[\w'’-]+\s+){0,3}?(?:role|position|job|opportunity|posting|opening|vacancy|one)\s+(?:is\s+(?:also\s+)?(?:a\s+)?(?:part of|one of|within|in|included in|covered by|offered (?:through|under|by|in))|belongs to|(?:falls|sits|comes|runs) (?:under|within|in)|forms (?:a\s+)?part of|counts as (?:part of)?)\s+"
                         r"(?:(?P<alone>it|that|this|them|those|these)\s*(?=$|[.,;:!)]|\b(?:and|too|as well|so|which)\b)|(?P<points>that|this|these|those|the|our)\s+(?P<what>(?:[\w'’-]+\s+){0,4}?)(?P<kind>" + _KIND_OF_PROGRAM + r")(?!" + _RUNS_IT + r"))(?P<rest>[^.;!?\n]*)", re.I)
_PROGRAM_NAMED = re.compile(r"\b(?:to|for|in|into|of)\s+(?:(?:our|the|an?|this|that|these|any)\s+)?(?P<what>(?:(?!(?:to|for|in|into|of|and|or|our|the|with)\b)[\w'’-]+\s+){0,5}?)(?P<kind>" + _KIND_OF_PROGRAM + r")(?!\s+(?:program|" + _KIND_OF_PROGRAM + r"))", re.I)
# "a different program", not "that program in a different office"
_ANOTHER_ONE = re.compile(r"\b(?:(?:an?|the|our|this|that)\s+)?(?:separate|different|another|other|distinct|unrelated|independent|not (?:the|our|that|an?))\s+(?:(?:from|to)\s+(?:the|our|that)\s+)?(?:(?!(?:in|at|with|from|for|of|to|and|or)\b)[\w'’-]+\s+){0,4}?(?:" + _KIND_OF_PROGRAM + r"(?!" + _RUNS_IT + r"|\s+(?:budgets?|funding|plans?|schedules?|curricul(?:um|a)|names?|leads?|sponsors?))|ones?\b)|\b(?:but|though|yet)\s+(?:separate|different|distinct|unrelated|independent)\b", re.I)
# says nothing about which program it is
_ANY_PROGRAM = {"same", "very", "new", "own", "our", "the", "that", "this", "program", "programme", "paid", "unpaid", "annual", "yearly", "current", "exciting", "great", "popular", "existing", "official", "full-time", "part-time", "graduate", "grad", "year", "month", "week", "long", "said", "above"}


def _which_program(m: re.Match) -> set[str]:
    return {w for w in (x.rstrip("s") for x in re.findall(r"[a-z'’-]+", f"{m['what'] or ''} {m['kind'] or ''}".lower())) if w not in _ANY_PROGRAM and not re.match(r"(?:one|two|three|four|six|eight|ten|twelve)-", w) and not w.startswith("-")}


def _part_of_it(said: str, then: str) -> bool:
    """Whether the next sentence puts this job into the program that the graduates were invited to, not into another one: "our summer leadership program" isn't the summer internship program,
    whatever words they share. One name may say more than the other ("our paid summer internship program"), but not something else."""
    m = _PART_OF_IT.search(then)
    if not m or _ANOTHER_ONE.search(re.sub(r"\b(?:alongside|beside|next to|together with|in addition to)\b.*", " ", f"{m['what'] or ''} {m['kind'] or ''} {m['rest']}", flags=re.I)):
        return False
    if re.search(r"\bsame\b", m["what"] or "", re.I) and (m["points"] or "").lower() != "our":
        return True                                           # "that same training program" says itself which one
    here = _which_program(m) if m["kind"] else set()
    if (m["points"] or "").lower() in {"that", "this", "these", "those"} and not (m["what"] or "").strip():
        return True                                           # "this initiative": what the sentence before was about
    there = [_which_program(x) for x in _PROGRAM_NAMED.finditer(said)]
    if not here:                                              # "that same program", "our program", "our graduate program"
        return m["points"] is None or not re.search(r"\bgrad", m["what"] or "", re.I) or any(not x for x in there)
    return any(here <= x or x <= here and (x or not re.search(r"\bgrad", said_of.group(), re.I)) for x, said_of in zip(there, _PROGRAM_NAMED.finditer(said)))


_STUDENTS_MAY = re.compile(r"\bstudents?\b(?:(?!\bnot\b|n['’]t\b)[^.;\n]){0,40}\b(?:welcome|encouraged|invited|(?:may|can)\s+(?:(?:also|still)\s+)?apply)\b|(?<!not )\b(?:welcome|encourage|invite)\b(?:(?!\bnot\b)[^.;\n]){0,30}\bstudents?\b", re.I)


def _graduates_may_apply(text: str) -> bool:
    """Whether new graduates are welcome to this job, not to an internship, a fair or another opening."""
    said = [s for s in re.split(r"(?<=[.!?。])\s+|\n|;", text) if s.strip()]
    for s, then in zip(said, [*said[1:], ""]):
        if GRADS_WELCOME.search(s) and re.search(_THIS_VERY_JOB, s, re.I) and not _TAKEN_BACK.search(then):
            then = ""                                         # invited to this very role: where or when it is changes nothing
        if _STUDENTS_MAY.search(s) and not _BUT_NOT_THIS.search(s) and not _BUT_NOT_THIS.search(then) and _part_of_it(_HOW_TO_APPLY.sub("apply", s), then):
            return True                                       # "Students may apply to our program. This role is part of that program."
        if not GRADS_WELCOME.search(s) or _NOT_GRADS.search(s) or _BUT_NOT_THIS.search(s) or _BUT_NOT_THIS.search(then):
            continue
        s = _HOW_TO_APPLY.sub("apply", s)
        if _part_of_it(s, then):                          # "… to our internship program. This role is part of that program."
            return True
        if _THIS_JOB.search(s) or not any(_OTHER_JOBS.search(away[0]) for away in _WELCOME_ELSEWHERE.finditer(s)):
            return True
    return False


# "10 years of customer data", "7 years' worth of archived logs": how far the data goes back. Not "of data analysis", "of working with data"
_RECORDS = (r"(?:data|data ?sets?|records?|logs?|files?|prices?|transactions?|statements?|reports?|filings?|documents?|archives?|invoices?|claims?|orders?|images?|e-?mails?|tickets?|"
            r"measurements?|readings?|observations?|returns|receipts?)")
# The word "experience" a little further on is about these years, unless another number of years or another thing to do comes first
_SO_FAR = r"(?:(?!\d|\b(?:an?|half an?|a few|several|some|many|multiple|a couple of)\s+(?:(?:full|whole|single|solid|good)\s+)?years?\b|\b(?:one|two|three|four|five|six|seven|eight|nine|ten|twelve|fifteen|twenty)\s*(?:\(\d+\)\s*)?(?:\+|or more|plus)?\s*(?:years?|yrs?)\b|\b(?:and|with|who)\s+(?:also\s+)?(?:have|has|bring|possess|hold|demonstrate|show|prove|offer|must|should|will|at least|a minimum)\b|,\s*(?:with|and|plus)\b)[^.;\n]){0,60}"
_KIND = (r"(?:(?!(?:experience|exp|big|with|in|on|using|and|or|of|for|to|as)\b)(?!\w+ing\b(?<!\btrading)(?<!\bbilling)(?<!\baccounting)(?<!\boperating)(?<!\bmarketing)(?<!\bbanking)(?<!\bpricing)"
         r"(?<!\bmanufacturing)(?<!\bhousing)(?<!\bshipping)(?<!\bexisting)(?<!\btraining)(?<!\bmonitoring))[\w-]+\s+)")
OF_RECORDS = re.compile(rf"['’]?\s+(?:worth\s+)?of\s+(?:{_KIND}{{0,4}}?{_RECORDS}(?=\s*(?:$|[.:;!?)\]]|(?:using|with|in|from|to|for|that|which|across|into|by|on|per|stored|kept)\b))|"
                        rf"{_KIND}{{1,4}}?{_RECORDS}(?=\s*(?:,|(?:and|or)\b)))(?!{_SO_FAR}\bexp(?:erience)?\b)", re.I)
# "analyze 10 years of …", "access to 5 years of …": something is done with those years
_DONE_WITH = re.compile(r"\b(?:analy[sz]\w*|quer(?:y|ies|ying)|process(?:ing)?|access(?:ing)?(?: to)?|maintain(?:ing)?|retain(?:ing)?|stor(?:e|ing)|keep(?:ing)?|review(?:ing)?|migrat(?:e|ing)|clean(?:ing)?|"
                        r"explor(?:e|ing)|ingest(?:ing)?|load(?:ing)?|reconcil(?:e|ing)|audit(?:ing)?|archiv(?:e|ing)|summari[sz](?:e|ing))\s+(?:(?:over|more than|at least|up to|about|the|last|past|roughly|nearly)\s+)*$", re.I)
_PAY = r"\b(?:pay|salar(?:y|ies)|compensation|wages?|rates?|remuneration)\b"
_PAY_DEPENDS = re.compile(rf"{_PAY}[^.;\n]*\b(?:depend\w*|var(?:y|ies)|based|determined|commensurate|scale[sd]?)\b[^.;\n]*$", re.I)
_PAID_MORE = re.compile(rf"[^.;\n]*\b(?:earns?\s+(?:more|the (?:top|upper|higher)|up to|an? (?:higher|additional)|\$)|top of (?:the|our) (?:\w+ )?(?:range|band|scale)|(?:is|are) paid|(?:higher|upper|top) end|\b(?:higher|upper|top|better)\s+(?:position|place|spot|step|point|placement)\s+(?:on|in|of)\s+(?:the|our)\s+(?:[\w-]+\s+)?(?:scale|range|band|grid)|higher (?:[a-z-]+ ){{0,2}}?{_PAY[2:]}|"
                        rf"\b(?:qualif\w+ (?:(?:you|them|candidates|applicants|employees) )?for|placed (?:in|at|on)|start (?:in|at|on)|move (?:in|up )?to|fall (?:in|into)|eligible for)\s+(?:the\s+|an?\s+|our\s+)?(?:higher|upper|top|better|premium|additional|highest)\s+(?:(?:pay|salary|compensation|wage)\s+)?(?:bands?|ranges?|tiers?|brackets?|steps?|{_PAY[2:]}))", re.I)
_EXTRA_PAY = (r"(?:(?:an?|the|our|additional|extra|more)\s+)*(?:[\w-]+\s+){0,2}?(?:bonus(?:es)?|(?:pension|salary|pay)\s+top[- ]?ups?|allowances?|stipends?|equity|stock(?: options)?|premiums?|incentives?|raises?|"
              r"(?:(?:weeks?|days?|hours?)\s+(?:of\s+)?)?(?:(?:paid|annual|personal|flexible)\s+)*(?:vacation|holidays?|leave|time off|days? off|pto)|sabbaticals?|perks?|benefits?)\b")
_PAID_EXTRA = re.compile(rf"[^.;\n]*\b(?:qualif\w+ (?:(?:you|them|candidates|applicants|employees) )?for|eligible for|entitled to|receives?|gets?|earns?|enjoys?|starts? with|(?:is|are) (?:offered|given|paid))\s+{_EXTRA_PAY}", re.I)
# "Candidates with at least 5 years of experience receive …", "5 years of experience to qualify for a bonus": who is paid more, not who may apply
_THOSE_WITH = re.compile(r"(?<!\bonly )\b(?:candidates?|applicants?|employees?|hires?|those|people|anyone|individuals?|colleagues?|staff|analysts?|engineers?|team members?)\s+(?:with|having|(?:who|that) (?:have|has|bring)|bringing)\s+(?:(?:at least|a minimum of|minimum|over|more than|about)\s+)*$", re.I)
_PAYS = re.compile(r"\s*(?:of\s+)?(?:[\w-]+\s+){0,4}?experience\s+(?:(?:in|with)\s+(?:[\w-]+\s+){1,4}?)?(?:(?:will|can|may|also|usually|typically)\s+)*(?:qualif\w+|(?:is|are|be)\s+(?:paid|offered|given|eligible|entitled|placed)|receives?|gets?|earns?|starts?)\b", re.I)
_TO_BE_PAID = re.compile(r"\s*(?:of\s+)?(?:[\w-]+\s+){0,4}?experience\s+(?:(?:is|are)\s+(?:needed|required|necessary)\s+)?(?:in order\s+)?to\s+(?:qualify|be\s+(?:eligible|paid|placed|entitled)|receive|get|earn)\b", re.I)
# "… to qualify for this role and receive a bonus": the years are for the job, whatever comes with it
_THE_JOB = (r"(?:(?:(?:this|the|our|any|an?|these|those|either|both|each|every|all|one of (?:the|these|those|our))\s+(?:(?!(?:higher|better|bigger|larger|extra|additional|top|premium)\b)[\w-]+\s+){0,3}?)?(?:roles?|positions?|jobs?|openings?|opportunit(?:y|ies)|vacanc(?:y|ies)|postings?|posts?)|"
            r"(?:(?:this|the|our|any|full-time|part-time|permanent|regular|continued|direct|paid)\s+)*employment|consideration|(?:(?:being|direct)\s+)?hir(?:e|ing)|selection|(?:this|the|our|any|an?)\s+(?:[\w-]+\s+)?(?:contract|assignment|team)|an?\s+(?:(?:job|employment|formal|written)\s+)?(?:interview|offer)|(?:an?\s+)?job offers?)\b(?!['’]s|\s+(?:bonus|pay|salary|premium|band|allowance|benefit|perk))")
_FOR_THE_JOB = re.compile(r"\b(?:eligible|qualif\w+|considered|required|needed|necessary)\s+(?:to (?:apply|be (?:considered|hired|interviewed|shortlisted))\b|(?:for|in)\s+" + _THE_JOB + r")|\bto\s+(?:apply|be\s+(?:considered|hired|interviewed|shortlisted)|(?:get|land|obtain|secure|win|join)\s+(?:(?:this|the|our)\s+(?:[\w-]+\s+)?(?:job|role|position|team|company)|us))\b", re.I)
# "… receive an extra week of vacation if hired": when they get it, not who is let in
_ONCE_HIRED = re.compile(r",?\s*\b(?:(?:only|just|but only)\s+)?(?:if|when|once|after|upon|as soon as)\s+(?:(?:they|you|and when|being|are|is|get|have been|\w{3,}ly)\s+)*(?:hired|selected|accepted|chosen|successful|employed|(?:hire|hiring|selection|joining|employment)\b|(?:offered|given)\s+(?:the|a|this)\s+(?:role|position|job)|(?:join|start)\b|qualif\w+\s+(?:for|in)\s+" + _THE_JOB + r"|sign(?:ing)?\s+(?:(?:their|your|the|an?)\s+)?(?:employment\s+)?(?:contract|offer)\b|(?:complet\w+|pass\w*|finish\w*|the end of)?\s*(?:(?:their|your|the|an?)\s+)?(?:[\w-]+\s+)?probation(?:ary)?\b(?:\s+period)?(?:\s+(?:ends?|is (?:over|completed?)))?|we\s+(?:hire|select|employ)\s+(?:them|you)\b)", re.I)
# "to qualify for a place on our team and receive a bonus": first the job, then what comes with it
_QUALIFY_FIRST = re.compile(r"\b(?:eligible|qualif\w+|considered)\s+(?:for|to join)\s+(?P<what>[^.;,]*?),?\s+and\s+(?:to\s+|then\s+|also\s+)?(?:receive|get|earn|collect|claim|be\s+(?:paid|given|offered|awarded|eligible|entitled)|enjoy|start)\b", re.I)
# what somebody is hired into. A dental plan or a parking pass isn't, whatever else they receive
_A_PLACE = re.compile(r"\b(?:(?<!parking )(?:place|spot|seat)s?|teams?|employment|appointments?|openings?|positions?|roles?|jobs?|posts?|vacanc(?:y|ies)|contracts?|assignments?|hir(?:e|ing)|company|firm|staff|workforce|payroll|programs?|interviews?|offers?)\b(?!\s+(?:pass|plan|bonus|event|discount|car)\b)", re.I)
_LET_IN = re.compile(r"\b(?:considered|shortlisted|hired|interviewed|invited|selected|accepted|only)\b|\b(?:eligible|qualif\w+)\s+(?:to apply|for (?:this|the) (?:[\w-]+\s+)?(?:role|position|job))\b", re.I)


def _about_pay(sentence: str, before: str, after: str) -> bool:
    """Whether these years only decide what somebody is paid."""
    if _THOSE_WITH.search(before) or _PAYS.match(after):
        sentence, after = _ONCE_HIRED.sub(" ", sentence), _ONCE_HIRED.sub(" ", after)
    if _PAY_DEPENDS.search(before) and not REQUIRED.search(re.split(_PAY, before, flags=re.I)[-1] + after):
        return True
    if not (_PAID_MORE.match(after) or _PAID_EXTRA.match(after)):
        return False
    if _FOR_THE_JOB.search(after) or (m := _QUALIFY_FIRST.search(after)) and _A_PLACE.search(m["what"]) and not re.search(rf"{_EXTRA_PAY}|{_PAY}|\b(?:higher|upper|top|better|premium|additional|highest)\b", m["what"], re.I):
        return False
    if _TO_BE_PAID.match(after):
        return True
    if not _LET_IN.search(sentence) and (_THOSE_WITH.search(before) or _PAYS.match(after)):
        sentence = _AT_LEAST.sub(" ", sentence)          # how many years, not that they are asked for
    return not REQUIRED.search(sentence)


_PAY_HEADING = re.compile(rf"^\W*(?:(?:base|annual|expected|hourly|total|starting)\s+)*{_PAY}(?:\s+(?:range|band|scale|details|information))?\s*[:–—-]", re.I)
# "10+ years of historical data": how old the data is
OLD_DATA = re.compile(r"\s+(?:worth\s+)?of\s+(?:[\w-]+\s+)?(?:historical|archived)\s+(?:[\w-]+\s+){0,2}?(?:data|records?|files|results|prices)\b(?!\s+(?:analysis|experience|research))", re.I)


def _own_years(before: str, after: str) -> bool:
    """Whether the years between these two texts are experience the applicant must have."""
    from .matching import COMMON_SKILLS, _mentions
    if AGE.match(after) or OLD_DATA.match(after) or OF_RECORDS.match(after):                     # "at least 18 years of age", "a 25 years old firm"
        return False
    if _DONE_WITH.search(before) and re.match(rf"['’]?\s+(?:worth\s+)?of\b(?!{_SO_FAR}\bexp(?:erience)?\b)", after):
        return False
    if re.match(r"\s+(?:of\s+)?(?:combined|collective)\b", after) or not re.search(r"\bexperience\b", after[:60]) and (NOT_EXPERIENCE.match(after) or NOT_EXPERIENCE_BEFORE.search(before)):
        return False
    if OTHERS_YEARS.search(before):          # the years of your manager or colleagues
        return False
    explicit = re.search(r"\b(you have|you bring|candidate|minimum|at least|required?|requires|must|need|seeking|looking for)\b", before)
    if not explicit and re.search(r"\b(we|our|company|firm|team|combined|founded|serving|has|brings)\b", before):
        return False
    if not explicit and re.match(r"\s+of industry experience", after) and not re.search(r"required", after):
        return False
    return bool(explicit or not (before.strip() or after.strip(" .:")) or re.match(r"['’]?\s*(?:of\s+)?(?:[\w-]+\s+){0,4}exp(?:erience)?\b", after)
                or not before.strip(" -•*:") and re.match(r"\s+(?:in|as|working|using|doing|with)\s+(?!(?:the\s+)?(?:business|industry|market)\b)", after)
                or any(_mentions(after[:55], skill) for skill in COMMON_SKILLS) or re.search(r"\bexperience\b", before))


_NOT_NEEDED = re.compile(r"\b(?:is |are |it['’]s |it is )?(?:not|never) (?:(?:strictly|absolutely|always|necessarily|an?|at all|strict|hard|firm|absolute|formal|by any means) )*(?:required|requirements?|mandatory|necessary|necessity|essential|needed|"
                         r"compulsory|prerequisites?|pre-requisites?|obligatory|imperative|critical|condition|deal[- ]?breakers?|must(?:[- ]haves?)?)\b", re.I)
_FOR_THIS = r"\b(?:for|in|to)\s+(?:(?:this|the|our|any)\s+(?:[\w-]+\s+)?(?:role|position|job|opportunity|opening|posting|team|candidates?|applicants?)|apply(?:ing)?|(?:be |become )?(?:considered|successful|hired|selected|shortlisted|interviewed)|(?:consideration|success|hire|hiring|selection|employment|an? interview)(?:\s+(?:in|for|to|on|at|with)\s+(?:this|the|our|us|any)(?:\s+(?:role|position|job|team|company|opportunity|opening))?)?|you|us)\b"
_GETS_A_BONUS = re.compile(r"\b(?:earn|receive|get|qualify for|eligible for|entitled to|offer(?:ed)?|given|paid)\s+a bonus\b", re.I)          # money, not "SQL is a bonus"
_IS_NEEDED = re.compile(r"\bnot (?:(?:just|only|merely|simply|an?) )*(?:optional|preferred|desirable|desired|nice|bonus|beneficial)\b", re.I)


def only_a_wish(words: str) -> bool:
    """Whether these words say nothing but that something is wished for: "preferred but not necessary", "a nice-to-have, not a requirement". Not "banking preferred"."""
    if _IS_NEEDED.search(words) or not (EXTRA_YEARS.search(words) or _NOT_NEEDED.search(words)):
        return False
    left = re.sub(_FOR_THIS, " ", EXTRA_YEARS.sub(" ", _NOT_NEEDED.sub(" ", words)), flags=re.I)
    return not re.sub(r"\b(?:strongly|highly|very|much|definitely|considered|although|though|but|and|or|is|are|it|it['’]s|an?|big|huge|only|just|this|that|here|qualification)\b|[^\w]", " ", left, flags=re.I).strip()


# How many years, which "is preferred" may still be said of
_AT_LEAST = re.compile(r"\b(?:at least|(?:an? )?minimum(?: of)?|min\.?)(?!\w)", re.I)
_CONJUNCTION = re.compile(r"\s*[,–—]?\s*\b(?:and|but|while|plus|with|although|though)\s+", re.I)
_ITS_OWN_WISH = re.compile(rf"^(?:an?\s+)?(?:(?:extra|bonus|additional|brownie)\s+(?:points?|credits?|marks?)\b|(?:(?:extra|added|additional|big|nice|small)\s+)?(?:bonus|plus)\s+(?:for|if|when)\b|(?P<rather>preferably|ideally)\b|(?!(?:it|this|that|which|these|those)\b)(?:(?!\d)[\w+#./'’&-]+\s+){{1,8}}?(?P<verb>is|are|(?:would|will) (?:(?:both|all|each|also) )?be|gives?|earns?|counts?|gets?)\b[^,;]*(?:{EXTRA_YEARS.pattern}|\b(?:plus|bonus|extra|helpful|useful|welcome)\b))", re.I)

# what is said of the years and of the wish after them together
_SAID_OF_BOTH = re.compile(rf"[^,;:()]*?\b(?:is|are|(?:would|will) (?:(?:both|all|each|also) )?be|counts?|gives?|earns?|gets?)\b[^,;]*?(?:{EXTRA_YEARS.pattern}|{_NOT_NEEDED.pattern}|\b(?:plus|bonus|great|nice|ideal|good|helpful|useful|welcome)\b)", re.I)


def _wish_beside(clause: str, start: int, end: int) -> bool | None:
    """Whether these years stand beside a wish for something else, "5 years of experience required and Excel is a plus": True; None when it may be for both,
    "experience and Python is a plus"; False when there is no such wish."""
    for c in _CONJUNCTION.finditer(clause):
        first, second = clause[:c.start()], clause[c.end():]
        if c.start() >= end:                                  # the years, then the wish
            mine, wish = first, second
        elif c.end() <= start:
            mine, wish = second, first
        else:
            continue
        own = _ITS_OWN_WISH.match(wish.strip(" -•*:"))
        if own and own["rather"] and wish is first:           # "preferably a degree and 5 years": perhaps both
            continue
        firm = REQUIRED.search(_AT_LEAST.sub(" ", mine))
        if own and own["verb"] and wish is second and not firm and (every := re.search(r"\b(both|all|each)\b", own["verb"], re.I)):
            if re.search(r"\bwith\b", c[0]):                  # the "and" in "with SQL and knowledge of Python" comes next
                continue
            subject = wish.strip(" -•*:")[:own.start("verb")]
            if every[1].lower() == "both" and re.search(r"\band\b", subject) and not re.match(r"\W*(?:(?!and\b)[\w'’-]+\s+){1,5}?(?:of|in|with|for|on)\s", subject):          # "a background in research and development" is one thing
                return True if REQUIRED.search(mine) else None
            return None                                   # "5 years with SQL and knowledge of Python would both be a plus". Not "…, and Python and Excel would both be"
        if own and own["rather"] and not firm and (both := _SAID_OF_BOTH.match(wish.strip(" -•*:"), own.end())):
            if re.search(r"\b(?:are|both)\b", both[0]):       # "5 years and ideally a degree are preferred": both are
                return False
            return None                                       # "… and preferably Python would be a plus": all of it, or only Python
        if own and own["verb"] and wish is second and not firm:
            what = clause[end:c.start()]
            if re.search(r"\bwith\b", c[0]):                  # "at least 5 years of experience with SQL is preferred": SQL is what the experience is with
                continue
            if REQUIRED.search(mine) and re.search(r"\bexperience\s+(?:with|in|using)\s+[\w+#./-]+(?:,?\s+[\w+#./-]+){0,2}$", what) and len(wish.strip(" -•*:")[:own.start("verb")].split()) < (3 if re.match(r"\W*(?:an?|familiarity|knowledge)\b", wish) else 5):
                return None                                   # "… with SQL and Python is preferred": the experience, or only Python
        if own and not EXTRA_YEARS.search(mine) and not YEARS_RE.search(wish) and not re.search(r"\bexperience\b", wish[:own.end()]):
            if own["verb"] == "are" and not re.search(r"\w\ws\b|\band\b", wish[:own.start("verb")]):
                return False                                  # "5 years of experience and a degree are preferred": both are
            return True if REQUIRED.search(mine) or own["verb"] is None else None
    return False


def _optional_here(clause: str, start: int, end: int) -> bool | None:
    """Whether an optional word in this clause is about these years: True, False, or None when the clause can be read both ways."""
    clause = _IS_NEEDED.sub(lambda m: "x" * len(m[0]), clause)          # "is not optional" is no wish
    clause = _GETS_A_BONUS.sub(lambda m: "x" * len(m[0]), clause)
    clause = re.sub(r"\band,\s+(ideally|preferably),", lambda m: f"and {m[1]}".ljust(len(m[0])), clause)          # "and, ideally, a degree"; everything keeps its place
    if not EXTRA_YEARS.search(clause):
        return False
    if (beside := _wish_beside(clause, start, end)) is not False:
        return False if beside else None
    cut = [0, *(m.end() for m in re.finditer(r",|[()（），]|\s[–—-]\s|\bbut\b|\b(?=(?:and|plus|with)\s+(?:even better|(?:an? )?(?:big |huge )?(?:extra|bonus|additional|plus|would be (?:great|nice)|stand out)\b(?: points?)?\s*(?:for|if|when)\b))", clause)), len(clause)]
    left, right = max(c for c in cut if c <= start), min(c for c in cut if c >= end)
    part = clause[left:right]
    if EXTRA_YEARS.search(part):
        return True
    said = re.match(r"\W*[(（\[]([^()（）\[\]]*)[)）\]]|\s*[,–—-]?\s*([^.;()]*)", clause[max(right - 1, 0):])
    if said and _IS_NEEDED.search(said[0]):
        return False
    if said and only_a_wish(said[1] or said[2] or ""):
        return True
    if said and (some := re.sub(rf"\s+(?:{_IF_DEGREE}[^()]*|if\s+you\s+(?:have|hold)\s+{_ANY_DEGREE}[^()]*)$", "", said[1] or said[2] or "", count=1, flags=re.I)) != (said[1] or said[2]) and only_a_wish(some) and _NOT_NEEDED.search(some):
        return None                          # "(preferred but not required for applicants with a degree)": not for everybody
    if re.match(r"\W*(?:(?:strongly|highly|an?|considered|but|and|is|not|required|mandatory|very much)\s+)*(?:" + OPTIONAL.pattern + r")(?:\W*(?:but\s+)?not\s+(?:required|mandatory))?\s*[)）\]]", clause[max(right - 1, 0):], re.I):
        return True                          # "(nice to have)", "(preferred, not required)": about the years themselves
    detail = re.match(r"[,(（]?\s*(?:(?:ideally|preferably)\b|[^()]*\))", clause[max(right - 1, 0):], re.I)      # ", ideally in banking", "(banking preferred)"
    return False if REQUIRED.search(part) or detail else None


def _of_a_degree(before: str, after: str) -> bool:
    """ "Master's with 3 years", "6+ years with a Bachelor's": the years that go with one degree, also where only the last of them says "experience"."""
    return bool(re.search(rf"(?:{_DEGREE}|b\.?\s?sc?|[bm]\.?\s?a|m\.?s)(?:['’]?s)?(?:\s+degree)?\s*(?:,\s*)?(?:\bwith\b|\band\b|\bplus\b|\+|&)\s*(?:(?:at least|a minimum of|minimum)\s+)?$", before, re.I)
                or re.match(rf"(?:['’]?\s*(?:of\s+)?(?:[\w-]+\s+){{0,3}}exp(?:erience)?)?\s+with\s+(?:an?\s+)?(?:{_DEGREE}|b\.?\s?sc?|[bm]\.?\s?a|m\.?s)\b", after, re.I))


_BULLET = r"(?:[-*•·]\s+)?"
_GOES_ON = r"(?:of|experience|exp|with|in|and|or|as|using|relevant|related|work|working|professional|industry|hands-on|practical|required|preferred experience)\b"
_ABBREVIATED = [(re.compile(rf"\b{a}\.?(?=\s+(?:with|and|or|in|degree|plus|of|from|required|preferred)\b|\s+[a-z(+\d]|[^\w\s]|\s*$)", re.I | re.M), full)      # "M.S. with": no end of a sentence
                for a, full in ((r"b\.\s?sc", "BSc"), (r"m\.\s?sc", "MSc"), (r"b\.\s?s", "BS"), (r"m\.\s?s", "MS"), (r"b\.\s?a", "BA"), (r"m\.\s?a", "MA"), (r"b\.\s?eng", "BEng"),
                                (r"m\.\s?eng", "MEng"), (r"ph\.\s?d", "PhD"))]


_DOT = "\u2060"                          # stands for a dot after "yrs" that may end the sentence; it can't be seen and is no part of a word
# Words that begin a sentence of their own, also a degree ("5 yrs. Bachelor's degree preferred")
_STARTS = (r"(?i:we|our|you|your|this|that|these|the|they|it|if|please|apply|who|what|why|how|when|must|no|not|some|any|all|join|about|work|"
           r"(?:a |an )?(?:bachelor\w*|master\w*|degree|diploma|university|college|[bm]\.?\s?sc|[bm]\.?\s?eng|mba|ph\.?\s?d|doctorate|education|certifications?))")


_ANY_DEGREE = rf"(?:(?:an?|the|any|your|related|relevant|advanced|graduate|university|college|completed)\s+)*{_DEGREE}\b"
_FEW = rf"{_NUM}\s*\+?(?:\s*(?:-|–|to)\s*{_NUM}\s*\+?)?"
_LEVELS = r"(?:entry[- ]level|entry|junior|intermediate|mid(?:dle|[- ]level)?|senior|lead|staff|principal|associate)"
_ROLE = r"(?:analyst|engineer|scientist|developer|programmer|architect|designer|specialist|consultant|coordinator|administrator|technician|manager|advis[eo]r|accountant)s?"
_LEVEL_NOUN = rf"(?:\s+(?:[a-z]+\s+){{0,3}}?(?:roles?|levels?|positions?|jobs?|candidates?|applicants?|hires?|{_ROLE}))"
_PEOPLE = r"(?:those|candidates?|applicants?|people|anyone|someone|individuals?)\s+(?:with|holding|having|who\s+(?:have|has|hold|holds|completed))"
_GRADUATES = rf"(?:{_PEOPLE}\s+{_ANY_DEGREE}|{_DEGREE}\s+holders?|(?:university|college)\s+graduates?)"
_IF_DEGREE = rf"(?:(?:with|for|and|having|holding)\s+{_ANY_DEGREE}|(?:for|from)\s+{_GRADUATES}|(?:if|when|where)\s+(?:you|the candidate)\b)"
_A_LEVEL = rf"(?:{_LEVELS}{_LEVEL_NOUN}?|(?:[a-z]+\s+){{0,3}}{_ROLE}\s+(?:\d|i{{1,3}}v?|iv)|(?:level|grade|tier|band)\s+(?:\d|i{{1,3}}v?|iv))"
# "Analyst II | also requires", "… employees need", "… may ask for"
_LEVEL_ASKS = (r"(?:(?:candidates?|applicants?|hires?|roles?|positions?|employees?|staff|colleagues|jobs?|levels?|openings?)\s+)?(?:(?:[a-z]{3,}ly|also|always|often|sometimes|still|then|now|even|in turn|may|might|can|could|must|should|will|would|does|do)\s+){0,3}"
               r"(?:requires?|needs?|demands?|asks?|calls?|expects?|wants?|seeks?|looks?|involves?|takes?|starts?|begins?|comes?|must|should|will|would|is|are|have|has|with|at least|minimum)\b")
_FOR_A_LEVEL = rf"\s+(?:for|at)\s+(?:(?:the|an?|our|those|applicants|candidates|to|at)\s+)*{_A_LEVEL}\b"
# "10+ for Staff", "Junior: 1+", "2+ (Junior)": a number that says "years" only elsewhere in the same lines
_BARE_BEFORE = re.compile(rf"(?<![\w.$/-])({_FEW})(?={_FOR_A_LEVEL}|\s*\((?:for\s+)?{_A_LEVEL}\))", re.I)
_BARE_AFTER = re.compile(rf"(?<![\w-])((?:{_A_LEVEL}\s*[:–—-]|(?:[a-z]+\s+){{0,2}}{_ROLE}\s*:)\s*(?:at least\s+|minimum\s+)?{_FEW})(?=\s*(?:[.;,)]|$|\b(?:and|or|but)\b))", re.I)
_LISTED = re.compile(rf"(?<![\w-])({_A_LEVEL}\s*\(\s*{_FEW})(?=\s*\))", re.I)
_NOTHING_FOR = re.compile(rf"\b(?:none|nil|nothing)(?={_FOR_A_LEVEL})", re.I)


def _units_of_levels(text: str) -> str:
    """Puts "years" where the levels of one posting share it, in whatever order they stand."""
    lines = text.split("\n")
    has = [bool(YEARS_RE.search(line)) for line in lines]
    for i, line in enumerate(lines):
        if any(has[max(i - 3, 0):i + 4]):
            line = _BARE_BEFORE.sub(r"\1 years", _NOTHING_FOR.sub("0 years", line))
            lines[i] = _LISTED.sub(r"\1 years", _BARE_AFTER.sub(r"\1 years", line))
    return "\n".join(lines)


def _name_the_unit(text: str) -> str:
    """ "6 years of experience, or 2 with a Master's": those are 2 years. Also "1+ for junior roles", "(2 with a degree)", "Junior: 1+" near a line with years."""
    text = re.sub(rf"(?i)(\b(?:years?|yrs?)\b[^.;\n]{{0,120}}?)(?:\s*[,;]\s*(?:or|but)\s+|\s+(?:or|but)\s+|\s*[,;]\s*)((?:just |only |at least )?{_FEW})(?=\s+{_IF_DEGREE})", r"\1, or \2 years", text)
    text = re.sub(rf"(?i)(\b(?:years?|yrs?)\b[^.;\n]{{0,120}}?)\s*\((?:or )?({_FEW})(?=\s+{_IF_DEGREE}[^()\n]*\))", r"\1, or \2 years (", text)
    text = re.sub(rf"(?i)(\bor\s+{_ANY_DEGREE}(?:['’]?s)?(?:\s+degree)?\s+(?:with|and|plus)\s+{_FEW})(?=\s*(?:[.;,)\n]|$))", r"\1 years", text)
    text = re.sub(rf"(?i)(?<![\w.$])({_FEW})(?=\s+with\s+{_ANY_DEGREE}[^.;\n]{{0,60}}\bor\s+(?:at least\s+)?{_FEW}\s*(?:years?|yrs?)\b)", r"\1 years", text)
    return _units_of_levels(text)


# "automatically", "entirely", "in full": how something is waived, not what
_HOW = (r"(?:(?!(?:fami|assemb|supp|rep|week|month|dai|year|hour|quarter|friend|ear|elder|on)ly\b)[a-z]{3,}ly|in (?:full|part|whole|its entirety|general|practice|principle|(?:most|some|many|all|certain|special|exceptional|rare|individual) (?:cases|circumstances|situations))|(?:on|upon) request|"
        r"altogether|outright|always|often|sometimes|also|too|both|however|as well|as a rule|across the board|at our discretion|by default|for good)")
_REPLACES = r"(?:waives?|replaces?|satisf(?:y|ies)|fulfil(?:l|ls|s)?|meets?|removes?|(?:substitutes?|stands? in|makes? up) for)"          # said of a degree
_NEED_NOT = rf"(?:(?:{_HOW}\s+)?(?:need\s+not|needn['’]t|(?:do|does)(?:\s+not|n['’]t)\s+(?:{_HOW}\s+)?(?:need|have)\s+to|(?:is|are)(?:\s+not|n['’]t)\s+(?:{_HOW}\s+)?(?:required|expected|obliged)\s+to)\s+(?:meet|have|satisfy|fulfil+|show|possess|bring)|(?:do|does)(?:\s+not|n['’]t)\s+(?:need|require))"
# "This requirement is waived for degree holders.": about the sentence before it
_ABOUT_BEFORE = re.compile(r"(?<=[\w)])\.\s+((?:(?:for|if|when|where|in|with|as|on|upon)\b[^.,;:\n]{2,70},\s+|(?:in|under) (?:certain|some|many|most|special|exceptional|rare|individual) (?:cases|circumstances|situations)\s+)?(?:this|that|these|the|it|they|certain|some)\b\s*(?:(?:above|stated|listed|usual|same|experience|years?|minimum)\s+)*(?:requirements?|experience|minimum|years?|rule)?\s*(?:is|are|may|can|could|will|would|has|have|does not|do not|doesn['’]t|don['’]t),?\s+"
                           rf"(?:(?:be|been|being|{_HOW}),?\s+){{0,3}}(?:waived?|reduced|apply|relaxed|lifted)\b[^.\n]{{0,80}}|"
                           rf"(?:(?:for|if|when|where|in|with|as|on|upon)\b[^.,;:\n]{{2,70}},\s+|(?:in|under) (?:certain|some|many|most|special|exceptional|rare|individual) (?:cases|circumstances|situations)\s+)?we\s+(?:(?:can|may|will|could|do|have|{_HOW}),?\s+){{0,3}}(?:waived?|drop(?:ped)?|relax(?:ed)?|lift(?:ed)?)\s+(?:{_HOW}\s+)?(?:this|that|these|the|it)\b[^.\n]{{0,100}}|"
                           rf"(?!(?:no|not|nobody|none)\b)[^.\n]{{3,80}}?\s(?:is|are|will be|may be|can be)\s+(?:{_HOW}\s+){{0,2}}(?:exempt(?:ed)?|excused)\s+(?:{_HOW}\s+)?from\s+(?:this|that|these|the|it)\b[^.\n]{{0,80}}|"
                           rf"(?!(?:no|not|nobody|none)\b)[^.\n]{{2,80}}?\s(?:(?:is|are)(?:\s+not|n['’]t)\s+(?:{_HOW}\s+)?(?:bound|covered)\s+by\s+(?:this|that|these|the|it)\b|(?:have|has|get)\s+(?:this|that|these|the)\s+(?:[a-z]+\s+){{0,3}}?waived\b)[^.\n]{{0,80}}|"
                           rf"(?!(?:no|not|nobody|none)\b)[^.\n]{{2,80}}?\s(?:{_REPLACES}|{_NEED_NOT})\s+(?:this|that|these|those|the|it)\b[^.\n]{{0,80}})", re.I)


def one_requirement(text: str) -> str:
    """The posting's text with each requirement in one sentence: abbreviations lose their dot, a line that was only wrapped is joined again, and
    "or" belongs to what stands before it, wherever the line breaks. Needs the capitals of the original."""
    for pattern, full in _ABBREVIATED:
        text = pattern.sub(full, text)
    text = re.sub(
        rf"\b([Yy][Rr][Ss]?)\.(?=[\s,;)]*{_BULLET}(?:[a-z(]|(?i:{_GOES_ON})|$))", r"\1", text)
    text = re.sub(rf"\b([Yy][Rr][Ss]?)\.[ \t]+(?=[A-Z])(?=(?i:{_A_LEVEL})\s*(?:[:–—(]|-\s|(?:(?!\d)[\w'’-]+\s+){{0,7}}?(?i:{_LEVEL_ASKS})))", "\\1\n", text)        # "1–2 yrs. Analyst II: 6+ years": two levels
    text = re.sub(rf"\b([Yy][Rr][Ss]?)\.(?=[ \t]+(?!{_STARTS}\b)[A-Z])", rf"\1{_DOT}", text)            # "5 yrs. Python preferred": may be one sentence or two
    text = re.sub(r"(?i)\bjr\b\.?", "junior", re.sub(r"(?i)\bsr\b\.?(?=\s*[a-z:(])", "senior", text))
    text = re.sub(r"(?i)\b(\d{1,2}\s*\+?)\s*yoe\b", r"\1 years exp", text)
    text = re.sub(r"(?i)(\b(?:years?|yrs?)['’]?\s+(?:of\s+)?(?:[\w-]+\s+){0,3}?exp)\.(?=\s*(?:[a-z(,;]|(?:required|preferred|or|and|with|in)\b))", r"\1", text)
    text = re.sub(rf"(?i)(\d\s*\+?)[ \t]*\n[ \t]*(?=(?:years?|yrs?)\b)|(\b(?:years?|yrs?)['’]?)[ \t]*\n[ \t]*(?={_GOES_ON}|{_DEGREE}(?:['’]?s)?(?:\s+degree)?\s*(?:with|and|plus|\+|&)\s*{_NUM}\b)",
                  lambda m: (m[1] or m[2]) + " ", text)          # the last also: "BSc and 5 yrs", next line "MSc and 2 yrs experience"
    text = re.sub(r"(\b(?:of|with|and|an?))[ \t]*\n[ \t]*(?=[a-z])", r"\1 ", text)
    text = re.sub(rf"(?i)[ \t,;.]*\n\s*{_BULLET}or\b[ \t:,]*\n?\s*{_BULLET}", ", or ", text)                   # "or" at the start of a line, or alone on it
    text = re.sub(rf"(?i)[ \t,;]*\bor[ \t:]*\n\s*{_BULLET}", ", or ", text)                                    # at the end of one
    text = re.sub(rf"(?i)[ \t,;.]*[.;\n]\s*{_BULLET}(?:or\s+)?alternatively\b[ \t:,]*\n?\s*{_BULLET}", ", or ", text)
    # "5 years of experience. Preferred, not required.": the second sentence is about the first
    text = re.sub(r"(?<=[\w)])\.[ \t]+([^.\n:;]{4,70})(?=\.|\s*$)", lambda m: f" ({m[1]})" if only_a_wish(m[1]) else m[0], text)
    return _name_the_unit(_ABOUT_BEFORE.sub(r", \1", text))


# Another way in that isn't worded as "or": "unless you have a degree", "waived for …", "from candidates without a degree"
_ANOTHER_WAY = re.compile(rf"\bunless\b(?!\s+(?:otherwise|stated|noted|specified|agreed))|\bwaiv(?:e[sd]?|ing)\b|\b(?:exempt(?:ed)?|excused)\s+(?:{_HOW}\s+)?from\b|\b(?:does|do)(?: not|n['’]t) (?:{_HOW} )?apply\b|(?P<less>\b(?:is|are|be|been)\s+(?:{_HOW}\s+)?(?:reduced|relaxed|lifted)\b)|(?P<unbound>\b(?:not|n['’]t)\s+(?:{_HOW}\s+)?(?:bound|covered)\s+by\b)|(?P<degree>\b{_ANY_DEGREE}\s+(?:(?:can|may|will|{_HOW})\s+)*{_REPLACES}\b)|(?P<free>\b{_NEED_NOT}\b)|"
                          rf"\b(?:without|lack\w*|(?:no|not|n['’]t) (?:have|hold)|(?:have|with) no)\s+{_ANY_DEGREE}", re.I)
_YEARS_OR_EXPERIENCE = re.compile(r"\b(?:years?|yrs?|exp(?:erience)?)\b", re.I)
_OTHER_DEMAND = re.compile(rf"\b(?:{_DEGREE}|diploma|citizenship|clearance|licen[cs]e|test|exam|assessments?|fees?|age|gpa|grades?|typing|speed|height|credits?|scores?|marks?|salary|notice|language|french|travel|relocation|residency|vaccin\w+|visa|sponsorship|interview|on-?site|office)\b", re.I)
# "this requirement", "it", "some of the qualifications": may be the years. "The dress code" and "the degree requirement" are something else
_THE_YEARS = re.compile(r"\W*(?:(?:this|that|these|those|the|it|they|which|both|some|any|certain|all|one|or|more|of|our|above|listed|following|stated|usual|same|minimum|basic|job|hiring)\b\W*)*(?:(?:requirements?|minimums?|qualifications?|criteri(?:a|on)|rules?|conditions?|prerequisites?|thresholds?)\b\W*)?", re.I)


def _means_the_years(what: str) -> bool:
    what = re.sub(rf"\b{_HOW}\b", " ", what)          # "this requirement entirely"
    return bool(_YEARS_OR_EXPERIENCE.search(what) and not _OTHER_DEMAND.search(what) or _THE_YEARS.fullmatch(what))


def _object_of(after: str) -> str:
    """ "this requirement" of "this requirement for applicants with a degree"."""
    return re.split(r"[,;:()]|\b(?:for|if|when|with|without|where|who|to|and|but|only|upon|on|in|at|by|under|unless|except|as|from|whenever|depending|subject|per)\b", after)[0]


_SOMEBODY = re.compile(rf"\W*(?:(?:all|any|some|most|many|our|the|certain|new|recent|other|strong|exceptional|qualified|internal|external|suitable|outstanding)\s+)*(?:{_GRADUATES}|graduates?|grads?|those|anyone|anybody|everyone|everybody|someone|people|persons?|"
                       r"candidates?|applicants?|individuals?|veterans?|employees?|students?|holders?|you|whoever|hires?|professionals?)\b", re.I)


# "for high GPA applicants", "for top graduates with a high GPA", but not "for applicants' typing speed"
_PEOPLE_THERE = re.compile(r"(?:(?!\b(?:of|by|from)\b)[^,;:()])*?\b(?:graduates?|grads?|people|persons?|candidates?|applicants?|individuals?|veterans?|employees?|students?|holders?|hires?|professionals?|interns?|scorers?|achievers?)\b(?!['’])(?=\s*(?:$|[.,;!?)]|(?:with|who|having|holding|whose|from|in|at|of|that|and|or|only|under|over|aged|below|above)\b))", re.I)


def _of_something_else(after: str) -> bool:
    """ "this minimum | for typing speed", "this requirement | for GPA": not the years. "For applicants with a degree" says for whom."""
    m = re.match(r"[^,;:()]*?\b(?:for|of|in|on|regarding|concerning|about)\s+(?P<what>(?:(?!\b(?:for|if|when|who|that)\b)[^,;:()]){1,50})", after, re.I)
    return bool(m and not (_PEOPLE_THERE.match(m["what"]) or _SOMEBODY.match(m["what"]) and not re.match(r"\W*(?:[\w-]+\s+){0,3}?\w+(?:['’]s|s['’])\s", m["what"])) and _OTHER_DEMAND.search(m["what"]) and not _YEARS_OR_EXPERIENCE.search(m["what"]))


# "waived for no one", "under no circumstances". "For no one but graduates" is a waiver
_FOR_NOBODY = re.compile(r"\bfor\s+(?:(?:\w{3,}ly|just|quite)\s+)*(?:no[- ]?one|nobody|none|(?:no|zero|0)\s+(?:(?!(?:one|but|except|other)\b)[\w-]+\s+){0,2}?(?:applicants?|candidates?|persons?|people|employees?|staff|hires?|students?|grads?|individuals?|reasons?|graduates?|exceptions?|interns?|veterans?|professionals?|groups?))\b(?!\s+(?:but|except|other than|besides|apart from))|\b(?:under|in)\s+no\s+(?:circumstances?|cases?|event|way)\b|\bat no time\b", re.I)


def _another_way(sentence: str) -> bool:
    """Whether the sentence lets some people in without these years. "The degree requirement can be waived" and "exempt from the dress code" let nobody in without them."""
    for m in _ANOTHER_WAY.finditer(sentence):
        word, before = m[0].lower(), sentence[:m.start()]
        if word != "unless" and (_FOR_NOBODY.search(re.split(r"[;(]|\bbut\b(?! graduates| for)", sentence[m.end():])[0]) or _of_something_else(sentence[m.end():])):
            continue
        waived = word.startswith("waiv")
        if (waived or m["degree"] or word.startswith(("exempt", "excused"))) and re.search(rf"(?:\b(?:not|never|cannot|no longer|nobody is|no one is)|n['’]t)(?:\s+(?:be|been|ever|{_HOW}))*\s+$|^\W*(?:nobody|no one|no)\b[^,;]*$", re.split(r"[,;:(]|\bbut\b", before)[-1]):
            continue                         # "this can't be waived"
        start = max((c.end() for c in re.finditer(r"[,;:(]|\b(?:and|but)\b", before)), default=0)
        what = re.sub(r"\b(?:can|may|might|will|could|is|are|be|been|being|we|also|often|sometimes)\b", " ", sentence[start:m.start()])
        of = _object_of(sentence[m.end():])                  # what follows: "waive | this requirement", "exempt from | the dress code"
        if waived:
            if had := re.search(r"\b(?:have|has|get)\s+((?:this|that|these|the)\b.*)$", what):          # "may have this requirement waived"
                what = had[1]
            elif word != "waived" or re.search(r"\b(?:have|has)\s+$", before):
                what = of
            if _means_the_years(what):
                return True
        elif m["degree"] or m["unbound"] or word.startswith(("exempt", "excused")):
            if _means_the_years(of):
                return True
        elif m["free"]:                      # "need not meet this minimum"; "you don't need to have experience with SQL" is about something else
            if re.match(r"\s*(?:this|that|these|those|the|it)\b", of) and _means_the_years(of):
                return True
        elif m["less"]:                      # "the requirement is relaxed for …", not "where latency is reduced"
            if what.strip() and _THE_YEARS.fullmatch(re.sub(rf"\b{_HOW}\b", " ", what)):
                return True
        elif "apply" in word:
            if _means_the_years(what):
                return True
        elif word != "unless":
            return True
        elif _YEARS_OR_EXPERIENCE.search(what) or not _OTHER_DEMAND.search(what):
            return True
    return False


_NONE_NEEDED = r"(?:\bno (?:(?:prior|previous|work|professional|relevant)\s+)*experience\b(?:\s+(?:is\s+)?(?:required|needed|necessary))?|\bexperience (?:is )?not (?:required|needed|necessary)\b|\b(?:0|zero) years?\b)"
_NONE_WITH_DEGREE = re.compile(rf"{_NONE_NEEDED}\s+(?:(?:(?:if|when)\s+you\s+(?:have|hold)|with)\s+{_ANY_DEGREE}|(?:for|from)\s+{_GRADUATES})|"
                               rf"\b{_GRADUATES}\s+(?:(?:do|does)(?: not|n['’]t)\s+(?:need|require)|(?:are|is)(?: not|n['’]t)\s+required\s+to\s+have|(?:need|needs|require|requires)\s+no|(?:can|may)\s+(?:apply|join)\s+(?:with no|without))\s+(?:any\s+)?(?:(?:prior|previous|work|professional|relevant)\s+)*experience\b|"
                               rf"\b(?:with\s+{_ANY_DEGREE}|if\s+you\s+(?:have|hold)\s+{_ANY_DEGREE})\s*,?\s*{_NONE_NEEDED}", re.I)
_NEED_NOT_MEET = re.compile(rf"\b{_GRADUATES}(?:['’]?s)?(?:\s+degree)?\s+{_NEED_NOT}\s+(?P<what>(?:this|that|these|those|the|it)\b[^.;!\n]*)", re.I)


def _none_with_degree(text: str) -> bool:
    """Whether the years are only for people without a degree: "need not meet this minimum", but not "… the minimum age"."""
    return bool(_NONE_WITH_DEGREE.search(text)) or any(_means_the_years(_object_of(m["what"])) and not _of_something_else(m["what"]) for m in _NEED_NOT_MEET.finditer(text))


# ---------------------------------------------------------------- the level some years belong to
_RANK = r"(?:\d|i{1,3}v?|iv)"
_THEN = rf"(?=\s*(?:[:,–—(-]|$)|\s+(?:{_LEVEL_ASKS}|(?:typically|usually|generally|normally|you|no|0|experience)\b))"
_LEVEL_FIRST = re.compile(rf"^\W*(?:(?:and|or|while|but)\s+)?(?:(?:for|at)\s+)?(?:(?:the|an?|our)\s+)?(?:(?P<word>{_LEVELS})(?P<noun>{_LEVEL_NOUN})?|(?:level|grade|tier|band)\s*(?P<rank>{_RANK})\b|"
                          rf"(?:[a-z]+\s+){{0,3}}{_ROLE}\s*(?:[,(–-]\s*)?(?:(?P<after>{_LEVELS})\b\)?|(?P<number>{_RANK})\b(?:\s+(?!(?:and|or|but|to|years?|yrs?)\b)[a-z][\w'’-]*){{0,7}}?)|(?P<base>(?:[a-z]+\s+){{0,3}}{_ROLE})(?=\s*[:–—]))\s*{_THEN}", re.I)
_LEVEL_AFTER = re.compile(rf"^[^.;,\n]{{0,60}}?(?:\bfor\s+(?:(?:the|an?|our|candidates|applicants|applying|to|at|more)\s+)*(?P<word>{_LEVELS})(?P<noun>{_LEVEL_NOUN})?(?=\s*(?:[.,;:)]|$|only\b|and\b|or\b|but\b|required\b|while\b))|"
                          rf"\((?:the\s+|for\s+)?(?P<word2>{_LEVELS}){_LEVEL_NOUN}?\))", re.I)


def _level(before: str, after: str) -> str:
    """The level of the posting these years belong to ("senior", "2", "base" for the plain title), or ""."""
    m = _LEVEL_AFTER.match(YEARS_RE.split(after, maxsplit=1)[0])
    word = m and (m["word"] or m["word2"])
    if not m:
        part = re.split(r"[.;\n]", before)[-1]
        if last := [*YEARS_RE.finditer(part)]:
            part = re.sub(r"^[^,;]*(?:,|\band\b|$)", "", part[last[-1].end():], count=1)
        m = _LEVEL_FIRST.match(part)
        if not m or len(part) > m.end() + 60:
            return ""
        word = m["word"] or m["after"]
        if m["word"] and m["word"].lower() in {"lead", "staff", "principal", "associate"} and not m["noun"] and not part[m.end():].lstrip().startswith(":"):
            return ""
        if not word:
            rank = (m["rank"] or m["number"] or "").lower()
            return {"i": "1", "ii": "2", "iii": "3", "iv": "4"}.get(rank, rank) or "base"
    return {"entry-level": "entry", "entry level": "entry", "middle": "mid", "mid-level": "mid", "mid level": "mid"}.get(word.lower(), word.lower())


def _open_levels(text: str) -> set[str]:
    """Levels that need no experience: "Data Analyst I: no experience required", "none is needed for junior roles". Read before denials are left out."""
    found = set()
    for s in re.split(r"\n|;|(?<=[.!?])\s+", one_requirement(text).lower()):
        for m in re.finditer(_NONE_NEEDED, s):
            found.add(_level(s[:m.start()], s[m.end():]))
    return found - {""}


def _ways_in(text: str) -> str:
    """ "MSc and 2 years; BSc and 5 years of experience" is one sentence too: a semicolon must not cut the ways in apart."""
    lines = []
    for line in one_requirement(text).lower().split("\n"):
        parts = re.split(r";\s*", line)
        whole = parts[0]
        for before, part in zip(parts, parts[1:]):
            joined = not EXTRA_YEARS.search(part) and (re.match(r"or\b", part) or all(any(_of_a_degree(p[:m.start()], p[m.end():]) for m in YEARS_RE.finditer(p)) for p in (before, part)))
            whole += (", " if joined else "; ") + part
        lines.append(whole)
    return "\n".join(lines)


def experience(text: str) -> tuple[int | None, int | None]:
    """(years the posting requires, years it names where the requirement isn't clear).

    Among several requirements the largest minimum counts. Upper limits ("up to 5 years"), extras and other people's years don't.
    Alternatives ("a degree and 2 years, or 5 years", one line per level) need only the smallest, and the largest is reported as unclear."""
    if not text:
        return None, None
    text = re.sub(r"\([^()\n]*\)", lambda m: m[0].replace(";", ","), text)            # no end of a sentence in "(preferred; not needed)"
    if not re.search(r"\d\s*\+?\s*yoe\b", text, re.I) and not YEARS_RE.search(text) and not YEARS_CN.search(text):
        return None, None
    open_levels = dict.fromkeys(_open_levels(text), 0)
    by_level = dict(open_levels)
    plain = _read_years(text, by_level)
    # Two levels with different years are one posting for both; anything less is read as before
    if len(by_level) > 1 and len(set(by_level.values())) > 1:
        return _read_years(text, open_levels, apart=True)
    return plain


def _read_years(text: str, by_name: dict[str, int], apart: bool = False) -> tuple[int | None, int | None]:
    """by_name: filled with the years of each level the posting names. apart: these are for several levels, of which the lowest counts."""
    sure, unclear, levels = [], [], []
    short: list[bool] = []
    group: list[list] = []                  # [years, has another way in, goes with a degree] of the sentence being read
    def close():
        if not group:
            return
        low, high = min(n for n, *_ in group), max(n for n, *_ in group)
        if all(short):
            unclear.append(high)
        elif alternatives:
            sure.append(low)
            unclear.append(high)
        elif any(other for _, other, _ in group):           # a degree or "equivalent" will do instead
            unclear.append(high)
        elif all(degree for *_, degree in group):        # a line for each degree reads like a line for each level
            levels.append(high)
        else:
            sure.append(high)
        group.clear()
        short.clear()
    alternatives = False
    for sentence, extra in _with_headings(re.split(r"\n|;|(?<=[.!?])\s+|(?<=[。；！？])|…", _ways_in(affirmed(text, "job")) if text else "")):
        close()
        alternatives, last, heading, degree = False, None, extra and not OPTIONAL.search(sentence), False
        by_level = len({m[1].lower() for m in FOR_LEVEL.finditer(sentence)}) > 1
        for m in sorted([*YEARS_CN.finditer(sentence), *YEARS_RE.finditer(sentence)], key=lambda m: m.start()):
            before, after = sentence[:m.start()], sentence[m.end():]
            two = after.startswith(_DOT)             # perhaps two sentences
            after = after.removeprefix(_DOT)
            n = WORDNUM.get(m["n"]) or int(m["n"])
            by_degree = m.re is YEARS_RE and re.search(r"\bexp(?:erience)?\b", sentence) and _of_a_degree(before, after)
            if m.re is YEARS_CN:
                if not (re.search(r"至少|最少|不少于|要求|需要|具有|具备", before) or not re.search(r"公司|我们|团队|本店|集团|拥有", before)):
                    continue
            elif not by_degree and not (own := _own_years(re.split(r",\s+(?=\d)", before)[-1] if not re.search(r",\s+$", before) else "", after)) and not (re.match(r"\W*(?:$|[,.;()]|(?:for|of|exp|experience|required|minimum)\b)", after)
                                          and not OF_RECORDS.match(after) and _level(before, after)):
                continue
            if _about_pay(sentence, before, after):
                continue                     # "5+ years of experience earns the top of the range"
            if span := SPAN.search(before):
                n = WORDNUM.get(span["n"]) or int(span["n"])
            if AT_MOST_BEFORE.search(before) or AT_MOST_AFTER.match(after):
                continue
            optional = True if heading else _optional_here(sentence, m.start(), m.end())
            if optional is False and _PAY_HEADING.match(sentence) and not REQUIRED.search(sentence):
                optional = None              # "Salary: $90k with 5+ years of experience": what is paid, or what is asked for
            if two and optional and not heading:     # "Minimum 5 yrs. Python preferred" is yours to read; "5 yrs. Python experience preferred" is a wish
                optional = None if REQUIRED.search(before) or not re.match(r"[^,.;]*\bexp(?:erience)?\b", after) else True
            if optional:
                continue
            if name := _level(before, after):
                by_name[name] = max(n, by_name.get(name, 0))
                if apart:
                    continue
            if m.re is YEARS_RE and not by_degree and not own:          # "Junior: 1+ years" says something only next to another level
                continue
            if last is not None and (re.search(r"\bor\b|/|或", sentence[last:m.start()]) or degree and by_degree):
                alternatives = True
            last, degree = m.end(), by_degree
            shorthand = bool(_SHORTHAND.match(after)) and not REQUIRED.search(sentence)         # "5 yr exp" may be anything: asked for, wished for or a heading
            if optional is None or by_level or shorthand and LEVEL.match(sentence):
                unclear.append(n)
            elif LEVEL.match(sentence):
                levels.append(n)
            else:
                short.append(shorthand)
                group.append([n, bool(DEGREE_OR.search(before) or OR_ELSE.search(after) or _another_way(sentence)), by_degree])
    close()
    if apart:
        levels += by_name.values()
    if len(set(levels)) > 1:                 # one posting for several levels
        sure.append(min(levels))
        unclear.append(max(levels))
    else:
        sure += levels
    if sure and (_graduates_may_apply(text) or _none_with_degree(text)):   # new graduates, or anyone with a degree, may apply, so the years are for somebody else
        unclear += sure
        sure = []
    need, seen = max(sure, default=None), max(unclear, default=None)
    return need, seen if seen is not None and seen > (need or 0) else None


def only_upper_limit(text: str) -> bool:
    """Whether every number of years here is the most they want ("up to 5 years")."""
    found = [*YEARS_RE.finditer(text or ""), *YEARS_CN.finditer(text or "")]
    return bool(found) and all(AT_MOST_BEFORE.search(text[:m.start()]) or AT_MOST_AFTER.match(text[m.end():]) for m in found)


def required_years(text: str) -> int | None:
    """The years of experience a posting clearly requires."""
    return experience(text)[0]


# Jobs only for current students (co-op / internship / summer student). Only explicit enrolment requirements count;
# a sentence that also accepts graduates (completed, recent graduate, or equivalent...) does not.
STUDENT_ONLY = re.compile(
    r"currently (?:enrolled|attending|studying)\b|"
    r"currently registered (?:as|in|at)\b[^.\n]{0,50}\b(?:student|universit\w+|college|school|program(?:me)?|degree|course)|"
    r"currently pursuing (?:[\w'’/-]+ ){0,6}?(?:degree|diploma|bachelor\w*|master\w*|ph\.?d|undergraduate|graduate|studies|education|program(?:me)?|certificate)\b|"
    r"\b(?:must|need to|required to|should) be (?:a |an )?(?:current(?:ly)?|full[- ]time|part[- ]time|registered|enrolled)\b"
    r"[^.\n]{0,30}?\b(?:student|enrolled|in (?:a|an) [^.\n]{0,40}?program)|"
    r"\breturning (?:back )?to (?:school|studies|university|college|full[- ]time studies)\b|"
    r"\bworking towards? (?:a |an |your )?(?:bachelor|master|undergraduate|graduate|post-secondary|college|university|"
    r"degree|diploma)|"
    r"\beligible for (?:these|this) (?:student|co-?op|internship) positions?\b|"
    r"\bstudent\s*/\s*co-?op\b|"
    r"\b(?:co-?op|internship) (?:work term|placement)s? (?:through|with|from) (?:your|an? (?:accredited )?)"
    r"(?:school|university|college|institution|post-secondary)", re.I)
# Enrolled in or registered with something that isn't a school: a professional body, a licence, a benefits plan
NOT_SCHOOL = re.compile(r"\b(?:enrolled|registered|registration)\b[^.\n]{0,40}\b(?:cfa|cpa|cga|cma|frm|pmp|p\.?\s?eng|professional engineers|chartered|in good standing|licen[cs]\w+|regulat\w+|"
                        r"association|benefits?|plan|fintrac|osc|ciro|iiroc|insurance)\b|\bregistered with\b", re.I)
GRADS_OK = re.compile(r"\b(?:completed|recent(?:ly)? graduat|new grad|graduated|or equivalent|"
                      r"have (?:a|an) (?:bachelor|degree))", re.I)


# What the company itself is doing: "We are currently registered in Ontario"
COMPANY_DOES = re.compile(r"\b(?:we|our(?: [\w-]+){1,2}|the (?:company|firm|team|bank|organization)|they)\s*(?:are|is|['’]re)\s+(?:also\s+|all\s+)?currently\b", re.I)
# "If you are currently enrolled…", "… are welcome to apply": students may apply, others perhaps too
STUDENTS_TOO = re.compile(r"\bif\b|\bwhether\b|\bwelcome\b|\bencouraged\b|\b(?:mentor|support|teach|help|supervise|advise)\b|\bor (?:have )?(?:completed|graduated)\b", re.I)


# Internship / co-op jobs: stated in the title, or the JD only takes students (Student/Coop, enrolment required).
INTERN_TITLE = re.compile(
    r"\b(?:interns?|internships?|co-?op(?!\s+(?:bank|housing|federation|store))|coop|summer students?|work term)\b(?!\s+programs?\s+\w)|"
    r"\b(?:work|student|summer|industrial|co-?op|\d+[- ]months?) placement\b|\bplacement\s*(?:$|[-–,(:]|(?:student|year)\b)|"
    r"\bstudents?\s*(?:$|[-–,():/|]|(?:positions?|jobs?|roles?|workers?|employment|opportunit\w+|(?:\w+ )?(?:analyst|assistant|developer|engineer|researcher|technician)$))", re.I)
# Work about students, not work for students
ABOUT_STUDENTS = re.compile(r"\bstudents?\s+(?:success|affairs|services?|life|experience|engagement|recruitment|records?|enrol\w+|information|support|loans?|housing|"
                            r"outcomes?|learning|retention|systems?|financ\w+|aid|accounts?|centre|center|union|health|wellness|development|relations)\b", re.I)
MAYBE_INTERN = re.compile(r"\b(?:students?|placements?|interns?|internships?)\b", re.I)


def internship(job: Job) -> str:
    """Returns the evidence if it is an internship / co-op job, otherwise an empty string."""
    title = ABOUT_STUDENTS.sub(" ", job.title or "")
    if (m := INTERN_TITLE.search(title)) and not re.search(r"\bstudent data\b", m.group(0), re.I):
        return f"title contains {m.group(0).strip(' -–,():/|')}"
    if only := student_only(job.description):
        return only
    return ""


def _yyyymm(value: Any) -> str | None:
    m = re.match(r"(\d{4})(?:-(\d{1,2}))?", str(value or "").strip())
    return f"{m.group(1)}-{int(m.group(2) or 12):02d}" if m else None


def enrolled(profile: dict[str, Any], today: date | None = None) -> tuple[bool | None, str]:
    """Whether you are currently a student. Uses target.currently_student if set, otherwise the (expected) graduation date under education.
    Returns (True / False / None, evidence); None = no date in the profile, can't tell."""
    explicit = (profile.get("target") or {}).get("currently_student")
    if isinstance(explicit, bool):
        return explicit, "target.currently_student"
    now = (today or date.today()).strftime("%Y-%m")
    ends = [d for e in profile.get("education") or []
            if (d := _yyyymm(e.get("graduated") or e.get("expected") or e.get("end")))]
    if not ends:
        return None, ""
    last = max(ends)
    return (last > now), last


def _student_sentence(description: str, unclear: bool) -> str:
    for sentence in re.split(r"(?<=[.!?])\s+|\n+", description or ""):
        if STUDENT_ONLY.search(sentence) and not GRADS_OK.search(sentence) and not NOT_SCHOOL.search(sentence) and not COMPANY_DOES.search(sentence) and not OPTIONAL.search(sentence) \
                and bool(STUDENTS_TOO.search(sentence)) is unclear:
            return sentence.strip(" *-•\t")[:160]
    return ""


def student_only(description: str) -> str:
    """Returns the sentence if the JD explicitly takes only current students, otherwise an empty string."""
    return _student_sentence(description, False)


def _split(text: str) -> list[str]:
    """Sentences as written; the dot of "Ph.D." never ends one, and the dot of "U.S." only before a capital letter."""
    return re.split(r"\n+|;|(?<=[.!?])(?<!U\.S\.)(?<!Ph\.D\.)\s+|(?<=U\.S\.)\s+(?=[A-Z])"
                    r"(?!(?:Citizen|Work|Gov|Person|Resident|Based|Only|Permanent|Department|Security))", text)


def us_only(job: Job) -> tuple[str, str, str, bool]:
    """The sentence that says you must be in the US, the one that says you must be allowed to work there, the first one that only names
    the US, and whether another speaks for Canada."""
    lines = [s.strip(" *-•\t") for s in _split(affirmed(f"{job.title}\n{job.description}", "job"))]
    lines_us = [s for s in lines if not CANADA_TOO.search(s) or DENIES.search(s)]
    found = next((s for s in lines_us if US_ONLY.search(s) and not US_PAY.search(s)), "")
    work = next((s for s in lines_us if US_WORK.search(s)), "")
    named = next((s for s in lines_us if US_NAMED.search(s)), "")
    canada = any(CANADA_TOO.search(s) and HIRES.search(s) and not DENIES.search(s) for s in lines)
    return found[:160], work[:160], named[:160], canada


def _stated(text: str, mention, needed, *, fine=None) -> tuple[bool, str]:
    """Whether the posting states a requirement, and otherwise the sentence that only mentions it. Optional ones are no mention."""
    unclear = ""
    for sentence, optional in _with_headings(_split(affirmed(text, "job"))):
        if optional or not mention.search(sentence) or fine and fine(sentence):
            continue
        if needed.search(sentence) and not re.search(r"\b(?:may|might|could|if)\b", sentence, re.I):
            return True, ""
        if needed.search(sentence) or mention is PHD_LISTED:
            unclear = unclear or sentence[:160]
    return False, unclear


def _instead_of_a_phd(text: str, degrees: list[str]) -> str:
    """The sentence that requires a PhD or something else, unless that is simply a degree you have."""
    for sentence, optional in _with_headings(_split(affirmed(text, "job"))):
        if optional or not PHD_NEEDED.search(sentence) or not OTHER_DEGREE.search(sentence):
            continue
        yours = [kind for kind in _KINDS_OF_DEGREE if kind.search(sentence) and any(kind.search(d) for d in degrees)]
        if not yours or YEARS_RE.search(sentence):
            return sentence[:160]
    return ""


def blockers(job: Job, profile: dict[str, Any]) -> tuple[list[str], list[str]]:
    """Citizenship, a work permit, a PhD or a security clearance that the posting requires and your profile doesn't show: (reasons, notes)."""
    reasons, notes = [], []
    text = job.description or ""
    sentences = list(_with_headings(_split(affirmed(text, "job"))))
    found, unclear = eligibility.check(sentences, text, is_canada(job.location), profile)
    reasons += found
    notes += unclear
    degrees = [d for e in profile.get("education") or [] if isinstance(e, dict) and (d := str(e.get("degree") or "").strip()) and d not in PLACEHOLDERS]
    if not any(re.search(PHD, d, re.I) for d in degrees):
        whole = one_requirement(text)
        needed, _ = _stated(whole, re.compile(PHD, re.I), PHD_NEEDED, fine=OTHER_DEGREE.search)
        _, unclear = _stated(whole, PHD_LISTED, PHD_NEEDED, fine=OTHER_DEGREE.search)
        if needed and degrees:
            reasons.append("Requires a PhD")
        elif needed:
            notes.append("The posting requires a PhD, and your profile names no degree; please add yours or confirm that you have one")
        elif unclear:
            notes.append(f"JD mentions a PhD; please confirm whether it is required: {unclear}")
        elif other := _instead_of_a_phd(whole, degrees):
            notes.append(f"JD asks for a PhD or something instead; please confirm that you meet it: {other}")
    needed, unclear = clearance(text)
    if needed:
        reasons.append("Needs security clearance")
    elif unclear:
        notes.append(f"JD mentions a security clearance; please confirm you have it or can get it: {unclear[:160]}")
    return reasons, notes


def title_has(title: str, word: str) -> bool:
    """Whole-word match; a trailing dot is optional ("sr." also catches "Sr Analyst" and "Sr. Analyst")."""
    w = word.lower().strip()
    core = re.escape(w.rstrip(".")) + (r"\.?" if w.endswith(".") else "")
    return re.search(rf"(?<!\w){core}(?!\w)", title.lower()) is not None


def apply_filters(job: Job, settings: Settings, profile: dict[str, Any]) -> FilterResult:
    cfg = settings.get("filters", {}) or {}
    reasons, notes = [], []
    title = job.title.lower()

    for bad in cfg.get("title_exclude", []):
        if title_has(title, bad):
            reasons.append(f"Title has an excluded word: {bad}")
            break
    inc = cfg.get("title_include_any") or []
    if inc and not any(title_has(title, w) if len(w.strip()) <= 3 else w.lower() in title for w in inc):       # "ai" isn't in "maintenance"
        reasons.append("Title has none of the target keywords")
    if {job.company.lower(), str(job.extra.get("board_owner") or "").lower()} & {c.lower() for c in cfg.get("company_blocklist", []) if c.strip()}:
        reasons.append("Company is blocklisted")
    if unsure := job.extra.get("employer_unsure"):
        notes.append(f"This is on the job board of {job.company}, but the employer may be {unsure}; please confirm it before a letter names one")
    elif owner := job.extra.get("board_owner"):
        notes.append(f"The employer is {job.company}; the job is on the board of {owner}")

    stale_days = settings.get("filters.stale_posting_days", 45)
    try:
        posted = date.fromisoformat(str(job.date_posted)[:10])
    except ValueError:
        posted = None
    if posted and (date.today() - posted).days > stale_days:
        notes.append(f"Posted over {stale_days} days ago; may be filled")
    yrs, maybe_yrs = experience(job.description)
    max_yrs = cfg.get("max_years_required", 3)
    if yrs is not None and yrs > max_yrs:
        reasons.append(f"Requires {yrs}+ years (limit {max_yrs})")
    elif yrs:
        notes.append(f"JD asks for about {yrs} years")
    if maybe_yrs and maybe_yrs > max_yrs and not (yrs or 0) > max_yrs:
        notes.append(f"JD also names {maybe_yrs} years of experience, perhaps as one of several ways in; please confirm")

    stated, unclear = blockers(job, profile)
    reasons += stated
    notes += unclear

    remote = job.is_remote or bool(re.search(r"\bremote\b", job.location+" "+job.title, re.I))
    restricted, work, named, canada_too = us_only(job)
    us_status = eligibility.work_status(profile, "us")
    if remote and (profile.get("relocation") or {}).get("remote_ok") is False:
        reasons.append("Your settings don't accept remote jobs")
    elif (profile.get("basics") or {}).get("country", "Canada").casefold() in {"canada", "ca"}:
        unsure = re.fullmatch(r"\W*(?:remote\W*)?ca\W*", job.location, re.I)          # Canada or California
        us_location = remote and not is_canada(job.location) and us_place(job.location)
        if (restricted or us_location) and not canada_too and not unsure and (remote or not is_canada(job.location)):
            reasons.append("Remote role limited to the US")
        elif work and remote and not canada_too and us_status == eligibility.NO:
            reasons.append("Requires a permit to work in the US")
        elif restricted or us_location or unsure and remote or (named or work and us_status not in {eligibility.CITIZEN, eligibility.PERMANENT}) and not canada_too:
            notes.append(f"The posting names the US; please confirm it takes applicants in Canada: {restricted or work or named or job.location}")
    rule = profile.get("relocation") or {}
    places = provinces_in(job.location)
    if remote and rule.get("rule") == "provinces" and places and not places & set(rule.get("provinces") or []):
        reasons.append("Remote role outside your chosen provinces")
    intern = "" if cfg.get("include_internships", False) else internship(job)
    is_student, when = enrolled(profile)
    if intern and is_student is None and not intern.startswith("title contains"):
        intern = ""                          # only the text asks for students, and your profile doesn't say whether you are one
    if intern:
        reasons.append(f"Internship / co-op jobs are off: {intern}")
    elif MAYBE_INTERN.search(ABOUT_STUDENTS.sub(" ", job.title)) and not internship(job):
        notes.append(f"The title mentions students or placements; please confirm what kind of job it is: {job.title}")
    only = "" if intern else student_only(job.description)
    if only:
        if is_student is False:
            reasons.append(f"Students only; you graduated in {when}: {only}")
        elif is_student is None:
            notes.append(f"Students only; no graduation date in your profile, please confirm: {only}")
    elif not intern and (maybe := _student_sentence(job.description, True)):
        notes.append(f"The posting mentions current students; please confirm it takes others too: {maybe}")
    reloc = can_relocate_to(profile, job.location, remote)
    if reloc is False:
        reasons.append(f"Location outside your relocation range: {job.location}")
    elif reloc is None:
        notes.append(f"Rules can't judge location {job.location!r}; please confirm")

    return FilterResult(passed=not reasons, reasons=reasons, notes=notes)
