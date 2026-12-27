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


# "for students learning Python": they learn, not you
_LEARNERS = re.compile(r"\b(?:for|to|with|of|by|alongside)\s+(?:(?!(?:while|and|but|when|I)\b)[\w'’-]+\s+){1,4}?(?:who\s+)?(?:learn|study|explor)(?:ing|ed|s)?\b", re.I)


def _with_acts(text: str) -> list[tuple[str, set[str]]]:
    """Each clause with what was done in it; one without a verb of its own ("…and dashboards in SQL") goes on with the one before."""
    out, last = [], set()
    for c in clauses(text):
        last = acts(_LEARNERS.sub(" ", c)) or last
        out.append((c, last))
    return out


def _covered(done: set[str]) -> set[str]:
    return set().union({"assist"}, *(_COVERS[k] for k in done)) if done else {"assist", "use", "learn"}


def _by_others(text: str) -> tuple[set[str], set[str]]:
    others = {_stem(m[1].lower()) for m in _OTHERS.finditer(text)}
    return others, {_stem(m[1].lower()) for m in _MINE.finditer(text)}


def _without_others(text: str) -> str:
    """The text without what somebody else did meanwhile: "… while finance delivered KPI reports weekly", "… and the team sent the reports"."""
    return _OTHERS_CLAUSE.sub(" ", _DONE_BY.sub(" ", text))


def _content(text: str) -> set[str]:
    return {_stem(w) for w in tokens(text) if w not in STOP}


_ANY_GROUP = {"team", "group", "department", "people", "manager", "staff", "client", "customer", "user", "company"}


def _toward(text: str) -> dict[str, set[str]]:
    out: dict[str, set[str]] = {}
    for m in _TOWARD.finditer(text):
        first = m[2].split()[0]
        if m[1].lower() == "to" and (_purpose(first) or _WORK.fullmatch(first)):          # "to forecast demand" is for nobody
            continue
        out.setdefault(m[1].lower(), set()).update(_content(m[2]))
        if more := re.match(r"\s*(?:,|and|&|,\s*and)\s+(?:the\s+)?([\w'’-]+(?:\s+teams?)?)\s*(?=$|[.,;]|and\b)", text[m.end():], re.I):          # "for sales and marketing"
            out[m[1].lower()] |= _content(more[1]) if not _past(more[1]) else set()
    return {k: v - _ANY_GROUP or v for k, v in out.items() if v}


def _numbers_of(clause: str) -> set[str]:
    return {_norm_num(n) for n in NUM_RE.findall(words_to_digits(clause))}


# who may stand before a verb after "and"; after "while" it may be anybody
_DOERS = {_stem(w) for w in _ANY_GROUP} | {_stem(w) for w in ("finance", "marketing", "sales", "engineering", "operations", "managers", "colleagues", "colleague", "analysts", "vendors", "vendor", "others", "teams", "clients", "customers", "users", "accounting")}

_SOMEBODY = r"(?:leads?|heads?|owners?|reps?|interns?|students?|professors?|co-?workers?|teammates?|developers?|scientists?|designers?|accountants?|auditors?|agents?|contractors?|consultants?|researchers?|officers?|coordinators?|specialists?|founders?|president|ceo|cto|cfo|teams?|groups?|departments?|people|managers?|staff|clients?|customers?|users?|company|finance|marketing|sales|engineering|operations|accounting|colleagues?|analysts?|engineers?|vendors?|others|they|he|she|we|someone|supervisor|mentor|boss|director|partners?|board)"
_DID = r"(?:[a-z]{2,}ed|built|wrote|led|ran|made|won|cut|did|grew|drove|sold|set|sent|got|chose|began|took|gave|kept|held|brought|put)"
_OTHERS_CLAUSE = re.compile(rf"(?:,?\s*\b(?:while|whereas|whilst|as|before|after|because|since|until|once|when|so(?:\s+that)?)\s+(?!I\b)(?:(?:the|my|our|an?)\s+)?(?!{_DID}\b|[a-z]+ing\b)(?:[\w'’-]+\s+){{0,4}}?[\w'’-]+|(?:[.;]\s+|(?:,\s*|\s+)(?:and|but)\s+)(?!I\b)(?:(?:the|my|our|an?)\s+)?(?!{_DID}\b)(?:[\w'’-]+\s+){{0,2}}?{_SOMEBODY}(?:\s+(?:at|in|from|of)\s+(?:the\s+)?[\w'’-]+)?)"
                            rf"\s+(?:(?:then|also|later|already)\s+)?{_DID}\s+(?!(?:by|in|on|for|at|from|with|to|and|or|weekly|daily|monthly|quarterly|yearly)\b)[^.;,!?]*", re.I)

# "findings prepared by the platform team"
_DONE_BY = re.compile(rf"(?:,\s*|\s+)(?:(?:that|which)\s+)?(?:(?:is|are|was|were|had been|has been|have been)\s+)?{_DID}\s+by\s+(?:(?:the|my|our|an?|another)\s+)?(?:[\w'’-]+\s+){{0,3}}?{_SOMEBODY}\b", re.I)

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


_BREAKS = STOP | set(_ANY_GROUP) - {"company", "client", "customer", "user", "people", "staff"} | set("with to for in on at by from and or but so that which who while when as into across per every each using via through over under within than of about then after before because against between among toward towards onto upon alongside during prior amid amidst amongst beside besides despite inside outside since throughout until till unlike versus vs".split())
_WHOLE = _BREAKS - _ANY_GROUP             # "data team standups" in one piece
_OF = {"of", "on", "about", "from", "in", "between", "among", "across"}
_VERB_FORM = re.compile(r"(?:\w{2,}(?:ed|ing)|went|came|wrote|built|ran|led|made|read|taught|won|cut|sold|set|kept|found|took|gave|got|did|grew|drove|spoke|held|brought|sent|told|met|began|chose|saw|showed|put|paid|spent)", re.I)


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


# "to track sales figures" is about sales. "To track sales team expenses" is about expenses, not about sales
_MEASURED = {_stem(w) for w in ("rate", "rates", "figures", "numbers", "data", "trends", "trend", "performance", "metrics", "volume", "volumes", "totals", "levels", "statistics", "stats", "history", "patterns", "kpis", "results",
                                    "growth", "revenue", "revenues", "activity", "activities", "conversion", "conversions", "counts", "amounts", "value", "values", "margin", "margins", "profit", "profits", "progress", "targets", "goals",
                                    "quotas", "orders", "transactions", "increases", "decreases", "gains", "losses", "drops", "deals", "returns", "prices", "units", "opportunities", "demand", "averages", "shares", "changes", "decline", "seasonality", "velocity", "pipeline", "bookings", "leads", "forecast", "forecasts")}


def _subject(stems: list[str]) -> set[str]:
    """What the words after "track" are about: the last of them, and what stands before a word that only says it is measured."""
    left = [x for x in stems if x not in _PERIOD_WORDS]
    found = {left[-1]} if left else set()
    while len(left) > 1 and left[-1] in _MEASURED:
        left.pop()
        found.add(left[-1])
    return found


_ING_NOUNS = {"marketing", "engineering", "accounting", "pricing", "billing", "banking", "training", "hiring", "shipping", "manufacturing", "staffing", "spending", "purchasing", "advertising"}


# in the names of skills ("Azure Data Factory", "time series", "stakeholder management"), but also the things that work is done on
_EVERYDAY = {_stem(w) for w in ("data", "model", "models", "demand", "test", "tests", "testing", "time", "series", "system", "systems", "features", "feature", "engineer", "engineering", "management", "server", "servers", "database", "databases",
                                    "statistics", "stakeholder", "stakeholders", "visualization", "planning", "action", "actions", "analytics", "inference", "vision", "face", "weights", "expectations", "power", "bias", "learning", "machine")}


def _recombined(claim: str, source: str, skills) -> bool:
    """Words of the source put together into something it doesn't have: "sensor reports" from "sensor readings … for KPI reports"."""
    known, groups = _content(source), _pieces(source, _WHOLE)
    often = {s[-1] for _, s, _ in groups} & _HOW_OFTEN          # "the report that finance needs monthly": said of the whole
    tools = {_stem(w) for s in skills for w in tokens(s)} - _HANDED_ON - _EVERYDAY

    def together(a: str, b: str) -> bool:
        for i, (_, stems, words) in enumerate(groups):
            if a in stems and b in stems:
                return True
            if i and b in groups[i - 1][1] and a in stems:           # "reports on pricing": pricing reports
                link = set(groups[i][0].split())
                if link & (_OF | {"by"}) and a in (stems[-1], _named(words)[-1]):          # not "for": weather data for sales isn't sales data
                    return True
                bare = [x for x, w in zip(groups[i - 1][1], groups[i - 1][2]) if not _VERB_FORM.fullmatch(w) and x not in _PERIOD_WORDS] == [b]
                if "for" in link and bare and (b in _HANDED_ON and a in stems[-2:] or b == _stem("model") and not re.fullmatch(_WHOM, words[-1], re.I)):          # "dashboards for the pricing team", "a model for fraud detection"
                    return True
            if i and a in _subject(stems[1:]) and _IS_ABOUT.fullmatch(groups[i][2][0]) and groups[i][0].split()[-1:] in (["to"], ["that"], ["which"]) and b == groups[i - 1][1][-1]:
                return True
            if i and a == groups[i - 1][1][-1] and b == stems[-1] and set(groups[i][0].split()) <= {"and", "or", "&", ",", "/"}:       # "sensor and weather readings"
                return True
        return False
    for link, stems, words in _pieces(claim):
        said = [(i, x) for i, x in enumerate(stems) if x not in tools | _PERIOD_WORDS]                       # "sensor SQL reports" are sensor reports, too
        for (i, a), (j, b) in zip(said, said[1:]):
            if a not in known or b not in known or {a, b} & often or a[0].isdigit() or b[0].isdigit():
                continue
            if _VERB_FORM.fullmatch(words[i]) and words[i].lower() not in _ING_NOUNS or _VERB_FORM.fullmatch(words[j]) and words[j].lower() not in _ING_NOUNS or i == 0 and link.split()[-1:] in (["to"], ["i"], ["we"]):
                continue
            head = said[-1][1]
            if not together(a, b) and not (b != head and together(a, head) and together(b, head)):          # "internal churn reports": two words for one thing
                return True
    return False


_JOINS = re.compile(r"\b(?:join|merg|combin|blend|match|link|integrat|reconcil)(?:e|es|s|ed|ing)?\b", re.I)
# What "to …" and a verb begin: something the work was done for. "To clean survey data" is the work itself
_WORK = re.compile(r"(?:quer(?:y|ies|ied|ying)|(?:join|merg|combin|blend|match|link|integrat|reconcil|clean|process|load|import|extract|pull|transform|aggregat|validat|filter|pars)(?:e|es|s|ed|ing)?)", re.I)
_DOES = re.compile(r"(?:accelerate|achieve|adjust|aid|align|allocate|allow|anticipate|answer|assemble|assign|assist|audit|author|automate|balance|boost|brief|bring|build|calculate|calibrate|catch|check|choose|circulate|collect|communicate|compile|"
                   r"complete|compose|compute|conduct|confirm|construct|convert|correct|coach|create|cut|decide|decrease|define|deliver|demonstrate|deploy|derive|design|determine|develop|diagnose|distribute|document|draft|draw|drive|edit|educate|"
                   r"eliminate|enable|enhance|enrich|ensure|establish|expand|feed|file|fill|finali[sz]e|find|finish|fix|form|formulate|fuel|gauge|generate|get|give|grow|guide|help|identify|illustrate|implement|improve|increase|inform|inspect|investigate|"
                   r"issue|keep|launch|lead|learn|let|lower|maintain|make|manage|map|meet|minimi[sz]e|model|offer|optimi[sz]e|organi[sz]e|outline|perform|pinpoint|populate|power|prepare|prevent|print|prioriti[sz]e|produce|project|propose|prove|provide|publish|put|"
                   r"raise|rank|reach|read|rebuild|recommend|record|reduce|refine|refresh|release|replace|reproduce|resolve|reveal|run|save|schedule|score|select|sell|send|serve|set|share|ship|shape|simplify|solve|speed|standardi[sz]e|start|streamline|submit|"
                   r"supply|support|surface|teach|tell|test|train|translate|understand|update|verify|win|write|uncover|target|segment|classify|label|quantify|simulate|benchmark|adapt|address|advise|attract|avoid|begin|craft|finance|fund|guarantee|hand|hold|host)s?", re.I)
_JOIN_ENDS = {"so", "which", "that", "then", "while", "whereas", "because", "when", "where", "who", "before", "after", ".", ";", ":", "?", "!"}
_MEANS = {"using", "via", "in", "by", "through"}
_BESIDE = {"on", "about", "at", "under", "within", "across", "over", "around", "per"}
# when or beside what it was done: never an input, a tool or a result of it
_MEANTIME = {"during", "prior", "amid", "amidst", "as", "alongside", "beside", "besides", "despite", "inside", "outside", "since", "throughout", "until", "till", "unlike"}
_NOT_WITH = {"during", "prior", "amid", "amidst", "despite", "outside", "unlike", "made in"}
_DETERMINERS = {"the", "a", "an", "my", "our", "their", "its", "these", "those", "this", "both", "all", "some"}
Role = tuple[str, str, list[str], set[str]]


def _past(word: str) -> bool:
    """ "delivered", "sent": what happened to the thing before it."""
    return bool(_VERB_FORM.fullmatch(word)) and not word.lower().endswith(("ing", "eed"))


def _named(words: list[str]) -> list[str]:
    """The thing a word group names, without what is said of it afterwards: "KPI reports" in "KPI reports delivered weekly"."""
    left = list(words)
    while len(left) > 1 and (_stem(left[-1].lower()) in _HOW_OFTEN | _PERIOD_WORDS or _past(left[-1]) or re.fullmatch(r"\w{3,}ly", left[-1], re.I)):
        left.pop()
    return [_stem(w.lower()) for w in left]


# Whom work is done for. What follows them, "for finance using Python", is said of the work
_FOR_WHOM = {_stem(w) for w in ("team", "teams", "group", "groups", "department", "departments", "company", "finance", "marketing", "sales", "engineering", "operations", "accounting", "management", "leadership", "product", "legal", "logistics", "procurement", "compliance", "hr", "support")}


_WHOM = (rf"(?:{_SOMEBODY}|clinics?|hospitals?|boards?|payroll|schools?|universit(?:y|ies)|librar(?:y|ies)|city|province|ministr(?:y|ies)|government|agenc(?:y|ies)|bank|charit(?:y|ies)|council|committee|office|offices|nurses?|doctors?|physicians?|teachers?|"
         r"faculty|planners?|economists?|executives?|leaders?|editors?|lawyers?|radiologists?|(?!(?:news)?letters|papers|numbers|orders|folders|posters|flyers|chapters|answers|computers|trackers|servers|banners|registers)\w{3,}(?:ists|ians|ers))")


def _purpose(word: str) -> bool:
    """Whether "to" and this word say what something was for: "to compile", "to track". Not "to clean", which is the work, and not "to KPI reports"."""
    return bool(_DOES.fullmatch(word) or _IS_ABOUT.fullmatch(word))


_AND_ANOTHER = re.compile(r"^\s*(?:,|&|(?:,\s*)?(?:and|or|then)\b)\s*(?:(?:and|then|also|later)\s+)*(?=([\w-]+))")


def _shared_object(text: str) -> str:
    """The text after a verb without the other verbs that share its object: " survey data" after "cleaned" in "cleaned, checked and loaded survey data"."""
    while (m := _AND_ANOTHER.match(text)) and _VERB_FORM.fullmatch(m[1]):
        text = text[m.end() + len(m[1]):]
    return text


_USES = re.compile(r"(?:feeding|supporting|powering|driving|informing|covering|describing|underlying|needed|used|requested|required|behind|ahead|beneath)", re.I)


def _cut_at_uses(groups):
    """ "survey data feeding board reports" as two things: the data, and what they feed."""
    ahead = False
    for link, stems, words in groups:
        link, ahead = " for" if ahead and link == " of" else link, words[-1].lower() == "ahead"          # "survey data ahead of board reports"
        k = next((k for k, w in enumerate(words) if k and _USES.fullmatch(w) and k < len(words) - 1), 0)
        if k:
            yield link, stems[:k], words[:k]
            link, stems, words = " for", stems[k + 1:], words[k + 1:]
        yield link, stems, words


def _leads_on(small: list[str], words: list[str], stems: list[str], joins: bool, partner: bool) -> bool:
    """Whether "to" and these words say what came of the work. "joined A to B" joins two things; with "joined A with B to …" both are named already.
    "cleaned data to …" can't name another input, whatever verb follows."""
    if small[-1] != "to":
        return joins and (partner or bool(_purpose(words[0])))                     # "to the reports"
    if _purpose(words[0]) or joins and _WORK.fullmatch(words[0]):
        return True
    return (partner or len(words) > 1 and stems[1] in _PERIOD_WORDS) if joins else len(words) > 1


def _by_purpose(roles: list[Role]) -> list[list[Role]]:
    """"survey data for marketing | board reports for finance": what was done for each of them."""
    parts: list[list[Role]] = [[]]
    for r in roles:
        if r[0] == "in" and r[1] in {"and", "&", ",", "or"} and any(x[0] == "out" for x in parts[-1]):
            parts.append([])
        parts[-1].append(r)
    return parts


def _roles_of(text: str, start: int, end: int) -> list[Role]:
    """What stands where around the verb at start:end: (goes in | means | comes out | first, small word before it, stems of the thing, all stems of the group) for each word group.
    A comma, "and" and "of" go on with what came before; "to" and "with" bring another input, "for" and "to build" what it was done for."""
    out: list[Role] = []
    joins, role, partner = bool(_JOINS.fullmatch(text[start:end])), "in", False
    with_another = re.search(r"\bus(?:ed|ing)\s+[^.;:]*\bto\s+(?:\w+ly\s+)?$", text[:start], re.I)
    pieces: list[tuple[str, list[str], list[str]]] = []
    for link, stems, words in _cut_at_uses(_pieces(_shared_object(text[end:]))):
        if pieces and link.strip() in _ANY_GROUP and not _VERB_FORM.fullmatch(words[0]):          # "sales team attendance" is one thing
            pieces[-1] = pieces[-1][0], [*pieces[-1][1], _stem(link.strip()), *stems], [*pieces[-1][2], link.strip(), *words]
        else:
            pieces.append((link, stems, words))
    for i, (link, stems, words) in enumerate(pieces):
        small = link.split()
        if _JOIN_ENDS & set(small) or small and small[-1] in {"and", "but", ",", "i", "we"} and _VERB_FORM.fullmatch(words[0]) and not words[0].lower().endswith("ing"):
            break
        last = next((w for w in reversed(small) if w not in _DETERMINERS), "")
        if last == "and" and with_another and out and i + 1 < len(pieces) and "to" in pieces[i + 1][0].split():
            break                                     # "used SQL to clean records and Python to plot them"
        ahead = pieces[i + 1][0].split()[-1:] if i + 1 < len(pieces) else []
        if len(words) > 1 and words[-1] in {"run", "read", "cut", "set", "put", "led", "held"} and i + 1 < len(pieces) and "by" in pieces[i + 1][0].split():
            words, stems = words[:-1], stems[:-1]     # "an audit run by the province"
        if role == "out" and small and set(small) <= {"and", "or", "&", ","} | _DETERMINERS and set(small) - _DETERMINERS and ahead == ["for"]:
            role = "in"                               # "cleaned survey data for marketing and board reports for finance": two things, each with a purpose of its own
        elif last in {"for", "into"} or last == "to" and _leads_on(small, words, stems, joins, partner) or re.fullmatch(r"(?:build|creat|produc|generat|prepar|writ|feed|mak|compil|draft|publish|design|assembl)ing", words[0], re.I):
            role = "out"
        elif role != "out" and last in _MEANS and out and _past(pieces[i - 1][2][-1]):
            role, last = "beside", "made in"          # "using slides made in Excel": how the slides were made
        elif set(small) & _MEANTIME and out:
            role = "beside"
        elif role == "out" and last in _MEANS and "means" not in {r for r, *_ in out} and (out[-1][2][-1] in _FOR_WHOM or last in {"using", "via"} and out[-1][2][-1] in _HANDED_ON or out[-1][1] == "for whom" or out[-1][1] == "for" and re.fullmatch(_WHOM, pieces[i - 1][2][-1], re.I)):
            role = "means"                            # "for the finance team using Python"
        elif role in {"out", "beside"} and (last in _MEANS or last == "about" or partner and last in {"with", "from", "on", "at"}):
            pass                                      # "for training in Python", "for reports with charts": said of what it was for
        elif last in _MEANS:
            role = "means"
        elif last and last not in {"and", "or", "&", "/", ",", "of", "(", ")"}:
            role = "beside" if not joins and out and last in _BESIDE else "in"          # "audited survey data | behind board reports", but "worked | on reports"
        partner = partner or role == "in" and bool(out)
        if role == "out" and last == "for" and (_named(words)[-1] in _FOR_WHOM or re.search(re.escape(words[-1]) + rf"\s+(?:{'|'.join(sorted(_ANY_GROUP))})s?\b", text[end:])):
            last = "for whom"
        out.append((role, last, _named(words) + [x for x in stems if x in _PERIOD_WORDS], set(stems)))
    before = re.split(r"[.;:,]|\b(?:and|but)\b", text[:start])[-1]
    passive = re.search(r"\b(?:is|are|was|were|been|being|got|get)\s+(?:\w+ly\s+|then\s+|also\s+)?$", before, re.I)
    if passive:
        before = re.split(r"[.;:]", text[:start])[-1]
    if led := re.match(r"\s*(?:I\s+)?(?:using|with|via|through|in)\s+([^,]+),", re.split(r"[.;:!?]\s", text[:start])[-1], re.I):          # "Using Python, I joined …"
        out += [("means", "using", _named(words), set(stems)) for _, stems, words in _pieces(led[1])]
    out += [("in" if passive else "first", (link.split() or [""])[-1], _named(words), set(stems)) for link, stems, words in _pieces(before) if passive or re.search(r"\bto\s+(?:\w+ly\s+)?$", before)]
    return out


_IRREGULAR = {form: base for base, forms in {"write": "wrote written", "build": "built", "run": "ran", "lead": "led", "make": "made", "teach": "taught", "win": "won", "sell": "sold", "keep": "kept", "find": "found",
              "take": "took taken", "give": "gave given", "draw": "drew drawn", "drive": "drove driven", "choose": "chose chosen", "begin": "began begun", "send": "sent", "grow": "grew grown", "bring": "brought",
              "hold": "held", "do": "did done", "go": "went gone", "show": "shown", "speak": "spoke spoken", "rebuild": "rebuilt", "rewrite": "rewrote rewritten", "think": "thought", "buy": "bought", "spend": "spent", "meet": "met"}.items() for form in forms.split()}


def _root(word: str) -> str:
    """One spelling for the forms of a verb: queried, query → query; mapped, map → map; written, wrote → writ."""
    word = _IRREGULAR.get(word.lower(), word)
    w = re.sub(r"(?:ies|ied)$", "y", word.lower())
    w = re.sub(r"(?:ing|ed|es|s|e)$", "", w) if len(w) > 4 else w
    return re.sub(r"([bdgklmnprt])\1$", r"\1", w)


# where a verb of its own may stand
_VERB_PLACE = re.compile(r"(?:^|[.;:!?,]\s*|\b(?:I|we|and|but|then|to|also|later|first|while|that|which|by|\w{3,}ly)\s+)$", re.I)


# "a dataset that the vendor used to train a model": the vendor trained it
_THEIR_USE = re.compile(rf"\bfor\s+(?!\d)(?:(?:the|our|my|an?|other)\s+)?(?:(?!(?:and|but|to|using|with|in|on|years?|months?|weeks?|days?|hours?)\b)[\w'’-]+\s+){{1,4}}?to\s+(?=\w+\s+[^.;:!?,\s])(?!(?:the|our|my|an?)\b)[^.;:!?,]*|"          # "data for radiologists to train a model"
                        rf"\b{_SOMEBODY}\s+(?:that|who)\s+{_DID}\b[^.;:!?,]*|"          # "teams that won an award"
                        rf"\b(?:that|which|where|so\s+that|so)\s+(?!(?:I|we|the\s+(?:same|following))\b)(?:(?:the|our|my|an?|its|their|other|another|some)\s+)?(?:(?!(?:and|but|I)\b)[\w-]+\s+){{1,3}}?(?:{_DID}|uses?|needs?|could|can|will|would|might|may)\s+(?:to\s+)?[^.;:!?,]*", re.I)


def _verbs(text: str) -> list[tuple[str, int, int]]:
    """The verbs of a text and where they stand: "Audited" and "sent" in "Audited survey data and sent board reports", "clean" in "used SQL to clean it"."""
    out = []
    text = _THEIR_USE.sub(lambda m: "." * len(m[0]), text)
    for m in re.finditer(r"[A-Za-z][\w-]*", text):
        before = text[max(m.start() - 30, 0):m.start()]
        if _VERB_PLACE.search(before) and (_VERB_FORM.fullmatch(m[0]) or re.search(r"(?:^|[.;:!?]\s+|\bto\s+)$", before, re.I) and (_purpose(m[0]) or _WORK.fullmatch(m[0]))):
            out.append((_root(m[0]), m.start(), m.end()))
    return out


def _begins(text: str, at: int) -> str:
    """What stands before a verb in its own action: "Used Python to" before "clean", nothing before "cleaned" in "wrote Python scripts and cleaned data"."""
    before = re.split(r"[.;!?]\s", text[:at])[-1]
    if re.match(r"\s*(?:using|with|in|via|through)\b", before, re.I):
        return before
    if _VERB_FORM.match(text, at) and re.search(r"(?:,|\b(?:and|but|then))\s+(?:(?:also|then|later|\w{3,}ly)\s+)*$", before, re.I):
        return ""
    cuts = [m.start(1) for m in re.finditer(r"(?:,|\b(?:and|but|then))\s+(\w+)", before) if _past(m[1])]
    return before[cuts[-1]:] if cuts else before


# "wrote SQL using KPI reports", "queried KPI reports": what the work was done with. Without a "join" of its own a claim shows it only this way
_DONE_WITH = re.compile(r"\b(?:us(?:ed|ing)|via|through|from|with|against|quer(?:ied|ying)|analy[sz](?:ed|ing)|process(?:ed|ing)|clean(?:ed|ing)|read(?:ing)?|load(?:ed|ing)|import(?:ed|ing)|extract(?:ed|ing)|pull(?:ed|ing)|transform(?:ed|ing))\b", re.I)


def _split_head(stems: list[str]) -> tuple[str, set[str]]:
    """("report", {"monthly", "sales"}) of "monthly sales reports"."""
    nouns = [x for x in stems if x not in _PERIOD_WORDS | _HOW_OFTEN]
    return (nouns[-1], set(stems) - {nouns[-1]}) if nouns else (stems[-1], set())


def _done_with(claim: str) -> list[Role]:
    out: list[Role] = []
    for m in _DONE_WITH.finditer(claim):
        for i, (link, stems, words) in enumerate(_pieces(claim[m.end():])):
            small = set(link.split()) - _DETERMINERS
            if small - {"and", "or", "&", ",", "/", "with"} or i and _VERB_FORM.fullmatch(words[0]):
                break
            out.append(("means", "using", _named(words), set(stems)))
    return out


# writing these for something is making it: "wrote SQL for KPI reports"
_MADE_OF = {_stem(w) for w in "code query queries script scripts function functions macro macros formula formulas".split()}


_MAKING = {_stem(w) for w in "produce generate create build write make compile prepare draft design develop render output".split()}


def _only_handled(roles: list[Role], said: set[str]) -> set[str]:
    """What a purpose names without making it: "service" in "a script to test a service", not in "a script to produce summaries"."""
    out, verb = set(), ""
    for role, link, stems, _ in roles:
        verb = stems[0] if role == "out" and link == "to" else verb if link not in {"for", "into"} else ""
        if role == "out" and verb and _purpose(verb) and verb not in _MAKING | said:
            out.add(_split_head(stems)[0])
    return out


def _other_roles(mine: list[Role], theirs: list[Role], source: str, tools: set[str], first: set[str], making=False, joins=False) -> bool:
    """Whether a thing of the claim has another part in the work than in this one action of the source.
    making: "wrote SQL for KPI reports" is also writing the reports, "built a page for an app" isn't building the app. joins: two things are put together, so what it was for is neither of them."""
    everything = _content(source)
    things = [(role, *_split_head(stems)) for role, _, stems, _ in theirs]
    inside = {w for role, _, stems, _ in theirs if role in {"in", "means"} for w in stems}
    around = first | set().union(*(group for *_, group in theirs))
    results = {head for role, head, _ in things if role == "out"}
    apart = [role == "out" or role == "beside" and (stems[-1] not in tools or link in _NOT_WITH) for role, link, stems, _ in theirs]          # "for Python training", "during Python training", "unlike the Python team"
    only_for = set().union(*(r[3] for r, away in zip(theirs, apart) if away)) - set().union(first, *(r[3] for r, away in zip(theirs, apart) if not away))
    for role, link, stems, _ in mine:
        head, more = _split_head(stems)
        if head not in everything or head[0].isdigit() or head in _HOW_OFTEN:
            continue
        same = [(r, words) for r, h, words in things if h == head]
        told = more & set().union(*(words for _, words in same))
        told |= (more & everything) - around - tools - _PERIOD_WORDS     # "revenue reports": the word belongs to something outside this action
        fits = {r for r, words in same if told <= words}                 # what the thing with these words was in the source
        if role == "beside":
            if link == "about" and head not in around:
                return True                                               # "interviewed users about the form" from "interviewed users before redesigning the form"
            continue
        if role == "in" and not link and not joins and same and theirs[0][1] != "from" and all(where == "from" for (_, where, group, _) in theirs if _split_head(group)[0] == head):
            return True                                                   # "estimated meter readings" from "estimated water use from meter readings"
        if link in {"into", "to"} and same and all(where == "from" for (_, where, group, _) in theirs if _split_head(group)[0] == head):
            return True                                                   # "loaded files into Excel" from "loaded files from Excel into Snowflake"
        a_tool = set(stems) <= tools | _HOW_OFTEN | {"used"}            # "used Python to join"
        if role != "out" and a_tool and set(stems) & tools and head not in around:
            return True                                                   # a tool of another action: "cleaned data in SQL; the Python training …"
        if role != "out" and (a_tool or role == "means") and head in only_for and not fits & {"in", "means", "first"}:
            return True                                                   # "using Python" from "… for Python training"
        if role == "in" and making and {r for r, _ in same} & {"out", "beside"} and "in" not in fits and not ({h for r, h, _ in things if r == "in"} & (tools | _MADE_OF) and head not in _only_handled(theirs, set(stems))):
            return True                                                   # "built a model" from "wrote documentation for a model"
        if role == "in" and not making and not fits & ({"in", "means"} if joins or link in _MEANS | _BESIDE | {"from"} else {"in"}) and (same or head not in inside) and not (a_tool and head not in results):
            return True
        if (role == "means" or role == "first" and not link.startswith("for")) and head in results and not fits & {"in", "means", "first"} and not (role == "first" and head in first):
            return True
        if role == "out" and link == "for whom" and head not in around:
            return True
        if role == "out" and link == "for" and (head not in around or same and "out" not in fits):
            return True
    return False


_USED_TO = re.compile(r"\s*I\s+(?:also\s+|then\s+)?used\s+([\w+#.& -]{1,40}?)\s+to\s+(?=(\w+))", re.I)


def done_with_it(claim: str, source: str, skills) -> bool:
    """ "I used Python to forecast demand" from "Forecasted demand with Python": the source names the tool as what this very thing was done with."""
    m = _USED_TO.match(claim)
    tool = {_stem(w) for w in tokens(m[1])} - {"and"} if m else set()
    if not tool or not tool <= {_stem(w) for x in skills for w in tokens(x)}:
        return False
    return any(verb == _root(m[2]) and tool <= {w for _, link, stems, _ in _roles_of(source, start, end) if link in _MEANS | {"with"} and stems[-1] in tool for w in stems} for verb, start, end in _verbs(source))


def _joins_another(claim: str, source: str, skills=()) -> bool:
    """What goes in and what comes out of each action: "joined weather tables with KPI reports", "… to KPI reports", "weather tables, KPI reports and readings", "wrote SQL using KPI reports"
    from "joined readings with weather tables for KPI reports"; "audited board reports" from "audited survey data for board reports"; "using Python" from "… for Python training".
    Two things with the same last word are told apart by the words before it: "sales reports", "revenue reports". Each action of the claim is held against the same action of the source."""
    claim, source, tools = words_to_digits(claim), words_to_digits(source), {_stem(w) for x in skills for w in tokens(x)}
    said, known = _verbs(claim), _verbs(source)

    def joins(text: str) -> list[tuple[int, int]]:
        return [(m.start(), m.end()) for m in _JOINS.finditer(text) if not re.search(r"\b(?:the|these|those|all|my|our|an?|of)\s+$", text[:m.start()], re.I)]          # "checked the joins" joins nothing
    joined = joins(source)

    def differs(mine: list[Role], places: list[tuple[int, int]], making=False) -> bool:
        there = [(roles, _content(_begins(source, at))) for at, end in places if (roles := _roles_of(source, at, end))]
        if any(role == "out" for role, *_ in mine):
            there = [(part, first) for roles, first in there for part in _by_purpose(roles)]
        if making:                                            # "wrote a script to test a service. Wrote SQL …": the second says nothing about the service
            made = {_split_head(stems)[0] for role, link, stems, _ in mine if role == "in" and not set(link.split()) - _DETERMINERS}
            there = [x for x in there if made & set().union(*(group for *_, group in x[0]))] or there
        return bool(mine and there) and all(_other_roles(mine, roles, source, tools, first, making, places is joined) for roles, first in there)
    if any(differs(_roles_of(claim, *at), joined) for at in joins(claim)):
        return True
    for verb, start, end in said:
        makes = bool(_ACTS["build"].fullmatch(claim[start:end]))
        places, roles = [(a, b) for v, a, b in known if v == verb], _roles_of(claim, start, end)
        if makes and not places:                              # "built a model" from "wrote documentation for a model": only what was made is compared
            places, roles = [(a, b) for _, a, b in known if _ACTS["build"].fullmatch(source[a:b])], roles[:1]
        if not _JOINS.fullmatch(claim[start:end]) and differs(roles, places, makes):
            return True
    return not joins(claim) and differs(_done_with(claim), joined or [(a, b) for _, a, b in known])


# "a team of two interns", "thousands of records": the same things, only counted
_COUNTED_BY = {_stem(w) for w in ("set sets range variety number lot lots series pair pairs couple dozen dozens hundred hundreds thousand thousands million millions billion billions team teams group groups class classes batch batches crew cohort staff kind kinds type types "
                                  "majority bunch collection collections volume volumes amount amounts gb tb mb row rows record records line lines piece pieces copy copies year years month months week weeks day days hour hours all most many some each both none one total behalf").split()}
# "the assistant to the CEO"
_SERVES = {_stem(w) for w in "assistant assistants adviser advisers advisor advisors aide aides deputy deputies secretary secretaries counsel consultant consultants successor liaison delegate right-hand".split()}


def _belongs_to(source: str, tools: set[str]) -> tuple[set[str], set[str], dict[str, str]]:
    """(things named for themselves, things named only to say what another thing is of, noun of an action → the thing): "files" and "interns" of "managed the files of two interns".
    Also "the assistant to the CEO", and "app" of "customer app complaints"."""
    own: set[str] = set()
    beneath: set[str] = set()
    of: dict[str, str] = {}
    groups = _pieces(re.sub(r"\s(?=(?:where|whose|run by|led by|held by|based on)\b)", ", ", source, flags=re.I), _WHOLE)
    for i, (link, stems, words) in enumerate(groups):
        small = [w for w in link.split() if w not in _DETERMINERS]
        named = _named(words)
        before = _named(groups[i - 1][2]) if i else []
        under = bool(before) and (small == ["of"] and not set(before) & _COUNTED_BY and not before[-1][0].isdigit()
                                  or small == ["to"] and not _purpose(words[0]) and not _WORK.fullmatch(words[0]) and (before[-1] in _SERVES or groups[i - 1][0].split()[-1:] == ["to"] or "to" in groups[i - 1][0].split())
                                  or small[-1:] in (["on"], ["about"]) and groups[i - 1][0].split()[:1] in (["on"], ["about"])          # "a report on a workshop on fraud"
                                  ) or link.split()[:-1][-1:] in (["those"], ["that"], ["ones"]) and link.split()[-1] in {"for", "from", "in", "at", "of"}          # "modeled on those for finance"
        if under:
            of[named[-1]] = before[-1]
        elif small and set(small) <= {"and", "or", "&", ","} and i and groups[i - 1][2] and before[-1] in beneath and before[-1] not in own and not _VERB_FORM.fullmatch(words[0]):
            under = True                                          # "the files of two interns and three analysts"
        (beneath if under else own).add(named[-1])
        while len(named) > 1 and named[-1] in _MEASURED:          # "sales figures" are sales, too
            named = named[:-1]
            (beneath if under else own).add(named[-1])
        # "queries written by interns", "a dashboard tracking churn": the thing before what is said of it
        said = {stems[k - 1] for k, w in enumerate(words) if k and (_VERB_FORM.fullmatch(w) or w.lower() in _IRREGULAR) and w.lower() not in _ING_NOUNS and not _VERB_FORM.fullmatch(words[k - 1])}
        (beneath if under else own).update(said)
        beneath |= set(stems) - {named[-1]} - own
        own |= set(stems) & tools - ({named[-1]} if under else set())
    return own, beneath - own, of


def _part_for_the_whole(claim: str, source: str, tools: set[str]) -> bool:
    """ "I managed two interns" from "managed the files of two interns", "presented to the CEO" from "to the assistant to the CEO", "built a customer app" from "a page listing customer app complaints"."""
    own, beneath, of = _belongs_to(source, tools)
    acted = {verb for verb, *_ in _verbs(claim)}
    mine, groups = set(), _pieces(claim, _WHOLE)
    from_there = [({w for w in link.split() if w not in _DETERMINERS}, set(stems)) for link, stems, _ in _pieces(source, _WHOLE)]
    for (link, stems, words), then in zip(groups, [*groups[1:], ("", [], [])]):
        small, head = link.split(), _named(words)[-1]
        if all(_VERB_FORM.fullmatch(w) for w in words) or "for" in small and stems[-1] in _ANY_GROUP or "of" in small:
            continue
        if "at" in small and (there := [where for where, named in from_there if head in named]) and all(where & {"from", "about"} for where in there):
            return True                                           # "churn at a bank" from "a course dataset from a bank"
        if then[0].split() in (["and"], ["or"], ["&"]) and len(then[1]) > 1 and head not in of:          # "sensor and weather tables"
            continue
        mine.add(head)
    return any(x in beneath and _root(of.get(x, "")) not in acted for x in mine if not x[0].isdigit() and x not in _PERIOD_WORDS | _HOW_OFTEN)


# "with 95% accuracy", "whose accuracy was 95%", "rated at 95%", "with 1,000 users"
_RATED = re.compile(r"\b(?:with|at|whose|having|that|which|of|rated|scoring|reaching|achieving)\s+(?:(?!(?:and|but|to|for|in|from|the|a|an)\b)[\w'’-]+\s+){0,5}?(?P<n>\d[\d,.]*)\s*(?:%|percent\b|\+|[a-z]+)", re.I)
_ONE_THING = re.compile(r"\b(?:an?|the|my|our|this|that|another|each|two|three|four|five|six|several|\d+)\s+((?:(?!(?:and|or|of|for|to|with|in|on|at|by|from|using|that|which|whose|who)\b)[\w'’-]+\s*){1,5})", re.I)


def _measures_another(claim: str, source: str) -> bool:
    """ "a model with 95% accuracy" from "a model to check a tool with 95% accuracy": the number says something about the thing named last before it."""
    def owners(text: str) -> dict[str, set[str]]:
        out: dict[str, set[str]] = {}
        for m in _RATED.finditer(text):
            before = [_named(x[1].split()) for x in _ONE_THING.finditer(re.split(r"[.;]\s", text[:m.start()])[-1]) if x[1].strip()]
            if before:
                out.setdefault(_norm_num(m["n"]), set()).add(before[-1][-1])
        return out
    known = owners(source)
    return any(n in known and not whose & known[n] for n, whose in owners(claim).items())


def _each_tool_apart(text: str, skills) -> str:
    """ "Used SQL to validate invoices and Python to validate claims" as two sentences."""
    def cut(m: re.Match) -> str:
        return f"{m[1]}. Used {m[2]} to " if any(_mentions(m[2], s) for s in skills) and not _VERB_FORM.search(m[2]) else m[0]
    return re.sub(r"(\bused\s+[^.;:]*?\s+to\s+[^.;:]*?),?\s+(?:and|then|and then)\s+((?:(?!(?:to|and)\b)[\w+#.&-]+\s+){0,3}?(?!(?:to|and)\b)[\w+#.&-]+)\s+to\s+(?=[a-z])", cut, text, flags=re.I)


_PERIODS = {"day": "daily", "week": "weekly", "month": "monthly", "quarter": "quarterly", "year": "yearly"}
_PERIOD_WORDS = {_stem(w) for w in (*_PERIODS.values(), "annual", "annually", "hourly", "nightly")}
_EVERY = re.compile(r"\b(?:on\s+an?\s+(?P<basis>daily|weekly|monthly|quarterly|yearly)\s+basis|(?:once\s+)?(?:every|each|per)\s+(?:single\s+)?(?P<unit>day|week|month|quarter|year)|"
                    r"(?<!\bin )(?<!\bwithin )(?<!\bfor )(?<!\bafter )(?<!\bof )(?<!\bover )(?<!\babout )(?:once\s+)?an?\s+(?P<unit2>day|week|month|quarter|year)(?!\s+(?:ago|later|earlier|of|long|before|after|end)\b))\b(?!['’-])", re.I)
# What is made to be handed on: "for reports weekly" is said of the reports, "for the finance team weekly" of the work
_HANDED_ON = {_stem(w) for w in ("report", "reports", "reporting", "dashboards", "dashboard", "summary", "summaries", "updates", "newsletters", "newsletter", "statements", "presentations", "decks", "briefs", "briefings", "emails", "forecasts", "kpis", "reviews", "meetings")}


def _periods_as_words(text: str) -> str:
    """ "every week" and "on a weekly basis" as "weekly"."""
    return _EVERY.sub(lambda m: m["basis"] or _PERIODS[(m["unit"] or m["unit2"]).lower()], text)


def _said_how_often(text: str) -> list[tuple[str, bool, set[str], str, list[str]]]:
    """For each word such as "weekly": (it, whether it stands behind what it is said of, all words it may be said of, what was done, the things in order).
    "KPI reports delivered weekly": the reports, not the join that they were for."""
    out = []
    for sentence in re.split(r"[.;]", _periods_as_words(text)):
        groups = _pieces(sentence, _WHOLE)
        for i, (_, stems, words) in enumerate(groups):
            for at, p in enumerate(stems):
                if p not in _PERIOD_WORDS:
                    continue
                rest = [x for x in stems if x not in _PERIOD_WORDS]
                if rest and at < len(stems) - 1:                    # "weekly KPI reports", but also "delivered weekly" + "Snowflake reports"
                    out.append((p, False, set(rest), "", [_split_head(_named(words))[0]]))
                    continue
                if not rest and i + 1 < len(groups) and (i == 0 or not groups[i + 1][0].strip()):        # "Every week I wrote …": all of it
                    out.append((p, True, {x for _, g, _ in groups for x in g} - _PERIOD_WORDS, _verb(groups), [_split_head(_named(w))[0] for _, g, w in groups if set(g) - _PERIOD_WORDS]))
                    continue
                start = _where_said(groups, i)
                part = groups[start:i + 1]
                out.append((p, True, {x for _, g, _ in part for x in g} - _PERIOD_WORDS, _verb(part), [_split_head(_named(w))[0] for _, g, w in part if set(g) - _PERIOD_WORDS]))
    return out


def _verb(groups: list[tuple[str, list[str], list[str]]]) -> str:
    """What was done in these word groups: their first word if it is a verb."""
    if not groups:
        return ""
    link, stems, words = groups[0]
    return stems[0] if _VERB_FORM.fullmatch(words[0]) or link.split()[-1:] == ["to"] and _JOINS.fullmatch(words[0]) else ""


_HAPPENS = re.compile(r"\w{2,}ing|run|held|met|meets?|given|taught|done|written|shown|taken|driven|led|made|sent|put", re.I)          # "a class meeting weekly", "a workshop run weekly"
_MEANWHILE = {"while", "whereas", "whilst", "because", "when", "whenever", "although", "though", "since", "until", "if", "so", "before", "after"}


def _does_something(groups: list[tuple[str, list[str], list[str]]], j: int) -> bool:
    """Whether this word group has a doer, a verb and its object: "team delivered KPI reports", "finance sent | the reports". Not "KPI reports delivered weekly"."""
    words = groups[j][2]
    for k, w in enumerate(words):
        if not k or not (_past(w) or _stem(words[0].lower()) in _DOERS and re.fullmatch(r"[a-z]{3,}s", w)):
            continue
        rest = [x for x in words[k + 1:] if _stem(x.lower()) not in _PERIOD_WORDS and not re.fullmatch(r"\w{3,}ly", x, re.I)]
        if rest or k == len(words) - 1 and j + 1 < len(groups) and groups[j + 1][0].split() and set(groups[j + 1][0].split()) <= _DETERMINERS:
            return True
    return False


def _where_said(groups: list[tuple[str, list[str], list[str]]], i: int) -> int:
    """The first word group that a "weekly" at the end of group i is said of."""
    clause = False                                      # whether somebody else does something from here on: "… while the team delivered KPI reports weekly"
    for j in range(i, -1, -1):
        link, stems, words = groups[j]
        small = link.split()
        nouns = [w for w in words if _stem(w.lower()) not in _PERIOD_WORDS]
        clause = clause or _does_something(groups, j)
        if j and (set(small) & _MEANWHILE or clause and set(small) & {"as", "and", "but", "or", ",", "–", "—", "-", "("}):
            return j
        if j and set(small) & {"that", "which", "who", "where"}:                                     # "the report that finance needs monthly"
            return j - 1
        if len(nouns) > 1 and (_past(nouns[-1]) or _HAPPENS.fullmatch(nouns[-1]) and nouns[-1].lower() not in _ING_NOUNS) or any(_past(w) for w in nouns[1:]) and _named(nouns) != [_stem(w.lower()) for w in nouns]:       # "KPI reports delivered weekly", "… sent to the team weekly"
            return j
        if j and nouns and _past(nouns[0]) and (not small or small[-1] in {",", "(", "–", "—", "-", "are", "is", "were", "was", "be", "been", "being", "get", "got"}):
            return j - 1                                                                              # "KPI reports, delivered weekly"
        if j and nouns and small[-1:] and small[-1] in {"and", "but", "then", "while"} and _VERB_FORM.fullmatch(nouns[0]):
            return j                                                                                  # "joined the readings and sent reports weekly"
        if j and small[-1:] == ["to"] and (_WORK.fullmatch(words[0]) or _purpose(words[0])):
            return j
        if j and small and "for" in small and set(stems) & _HANDED_ON:
            return j
    return 0


def _another_rhythm(claim: str, source: str) -> bool:
    """ "joined the readings every week", "wrote weekly SQL" from "SQL to join readings for weekly KPI reports" or "for KPI reports delivered weekly": the week belongs to the reports."""
    known = _said_how_often(source)
    text = words_to_digits(source)
    inputs = {_split_head(stems)[0] for m in _JOINS.finditer(text) for role, _, stems, _ in _roles_of(text, m.start(), m.end()) if role == "in"}
    for p, behind, _, verb, things in _said_how_often(claim):
        there = [k for k in known if k[0] == p]
        if not there or not things:
            continue
        def fits(k) -> bool:
            _, after, of, done, _ = k
            if not behind:                       # "weekly sensor readings" from "joined sensor readings weekly": the join was weekly
                return things[-1] in of and not (after and things[-1] in inputs)
            return set(things) & of and all(x in of for x in things if x in _content(source)) and (not verb or not after or verb in of or verb == done)
        if not any(fits(k) for k in there):
            return True
    return False


def did(source: str) -> set[str]:
    """The roots of what the source says you did: "Automated the report" has "to automate" in it."""
    return {verb for verb, start, end in _verbs(source) if _past(source[start:end])}


def _your_verbs(text: str) -> set[str]:
    """What you did, as roots of verbs: at the start of a sentence, after "I", "and" or "to", "for cleaning data", "data was cleaned"."""
    out = {verb for verb, *_ in _verbs(text)}
    for s in re.split(r"(?<=[.;!?])\s+", text):
        first = re.match(r"(?:I\s+)?([a-z]+)", s, re.I)
        if first and not _VERB_FORM.fullmatch(first[1]):                          # "Build dashboards and present findings"
            out |= {_root(first[1]), *(_root(w) for w in re.findall(r"(?:,|\band|\bthen)\s+(?:\w+ly\s+)?([a-z]+)", s))}
    for m in re.finditer(r"[A-Za-z][\w-]*", text):
        before, after = text[max(m.start() - 30, 0):m.start()], text[m.end():m.end() + 4]
        if m[0].lower().endswith("ing") and re.search(r"\b(?:for|by|charge\s+of|in|with|from|(?:work\w*|focus\w*|collaborat\w*|time|hours|weeks|months)\s+on|at|before|after|while|when|was|were|been|am|is|are|started|began|kept|including|involved|required)\s+(?:\w+ly\s+)?$", before, re.I) or \
                _VERB_FORM.fullmatch(m[0]) and re.search(r"\b(?:was|were|been|be|is|are|got|have|had|has|helped|assisted|not|never|who|you|i['’]ve|i['’]d)\s+(?:\w+ly\s+)?$", before, re.I) \
                and not re.match(r"\s+by\b", after, re.I) and not re.search(r"\b(?:that|which)\s+(?:was|were|been|is|are|got|have|has|had)\s+(?:been\s+)?(?:\w+ly\s+)?$", before, re.I):
            out.add(_root(m[0]))
    return out


def _not_your_verb(claim: str, source: str) -> bool:
    """ "I tested the API" from "drafted test cases for the API", "I published reports" from "the agency published reports", "I prepared findings" from "findings prepared by Alex":
    the word is there, but you didn't do it."""
    there = {_root(w) for w in re.findall(r"[A-Za-z][\w-]*", source)} - _your_verbs(source)
    return any(verb in there for verb, *_ in _verbs(claim))


def _negative(text: str) -> bool:
    return any(w in {"never", "not", "no", "without", "neither", "nor", "nobody", "none"} or w.endswith(("n't", "n’t")) for w in tokens(text))


def without_turned_down(source: str, claim: str, vocabulary) -> str:
    """The source without skills it turns down in passing and the claim doesn't mention: "Used SQL but not Kubernetes" still says "used SQL"."""
    shown = asserted(source, "own", vocabulary)
    for s in vocabulary:
        if _mentions(source, s) and not _mentions(shown, s) and not _mentions(claim, s):
            source = re.sub(rf"(?:,\s*(?:but\s+|and\s+)?|\s+but\s+)(?:not|never)\s+{re.escape(s)}(?!\w),?", "", source, flags=re.I)
    return source


def _same_words(claim: str, source: str) -> bool:
    """Whether the claim is the source with nothing but "I" in front."""
    def plain(text: str) -> str:
        return re.sub(r"^i ", "", " ".join(text.lower().split()).rstrip(" .;"))
    return plain(claim) == plain(source)


def mismatch(claim: str, source: str, skills=()) -> str:
    """polarity | action | actor | number | object | recipient, or "" when nothing speaks against the source."""
    if _same_words(claim, source):
        return ""
    vocabulary = sorted(set(COMMON_SKILLS).union(skills))
    claim, source = _each_tool_apart(claim, vocabulary), _each_tool_apart(source, vocabulary)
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
    if (own_part := _without_others(source)) != source and _without_others(claim) == claim:          # what somebody else did, and with which tool
        if any(_mentions(source, s) and not _mentions(own_part, s) for s in named) or {v for v, *_ in _verbs(claim)} & {_root(w) for w in re.findall(r"[A-Za-z]+", source)} - {_root(w) for w in re.findall(r"[A-Za-z]+", own_part)}:
            return "actor"
    if _not_your_verb(claim, source):
        return "action"
    known = _amounts(source)
    if any(n in known and how != known[n] and (how, known[n]) != ("", "more") for n, how in _amounts(claim).items()):
        return "number"
    if _counts_another(claim, source) or _measures_another(claim, source) or _another_rhythm(claim, source):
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
    return "object" if _part_for_the_whole(claim, source, {_stem(w) for x in vocabulary for w in tokens(x)} - _HANDED_ON - _EVERYDAY) or _joins_another(claim, source, vocabulary) or _recombined(claim, source, vocabulary) else ""
