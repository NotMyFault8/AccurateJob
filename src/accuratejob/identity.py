"""Job identity: recognize the same requisition when it appears on different sites or nights.

Principle: a wrong merge makes a real job vanish from the queue, a missed merge only shows it twice. So prefer not merging.

Evidence is checked from strongest to weakest; the first layer with an answer decides:

1. Strong IDs (any one in common → same job)
   ats   ATS job ID in the apply link: Greenhouse gh_jid, Lever / Ashby UUID, Workday requisition number,
         iCIMS / SmartRecruiters / Taleo / SuccessFactors / BambooHR / Workable / Jobvite ID
   req   requisition number in the JD (Job ID / Requisition ID / Req # / JR-12345), within the same company
   plat  the site's own post ID (the same LinkedIn / Indeed post seen again)
   url   normalized apply link (utm and other tracking parameters removed)

2. Conflicting evidence (any one → definitely different, even if the JDs are identical)
   - two different job IDs on the same ATS
   - same company, both state requisition numbers, none in common
   - different level (Senior / II / Intern ...) or employment type (contract / full-time ...)
   - both name a specific city and the cities differ (multi-location hiring is usually several requisitions)

3. Similar content (only without strong IDs and without conflicts)
   same company + same core title + JD overlap after removing boilerplate paragraphs (containment of 5-word shingles)
     ≥ 0.70 → same (probably the same post on another site, or reposted with a new link)
     0.40–0.70 → unsure
   different title but high word overlap (≥ 0.6) and JD overlap ≥ 0.90 → same (reposted with a new title)
   JD too short (< 40 shingles) to compare → unsure

4. When unsure, visit the apply link
   Follow redirects to the real ATS link, read the job ID from the page, and start again from layer 1.
   Still unsure → not merged; listed as a "possible duplicate" in the report for you to decide.
"""

from __future__ import annotations

import html as htmllib
import re
import unicodedata
from dataclasses import dataclass, field
from typing import Callable
from urllib.parse import parse_qsl, unquote, urlencode, urlsplit, urlunsplit

from . import cancel
from .models import Job

SAME, DIFFERENT, MAYBE = "same", "different", "maybe"

FUZZY_SAME = 0.70
FUZZY_MAYBE = 0.40
RETITLE_SAME = 0.90
TITLE_TOKEN_SIM = 0.60
MIN_SHINGLES = 40

# ---------------------------------------------------------------- normalizing
COMPANY_SUFFIX = re.compile(
    r"\b(inc|incorporated|ltd|limited|llc|llp|lp|corp|corporation|co|company|plc|gmbh|sa|ulc|"
    r"holdings|group|canada|technologies|technology)\b\.?")
CITY_ALIASES = {"gta": "toronto", "greater toronto": "toronto", "toronto metropolitan": "toronto",
                "north york": "toronto", "scarborough": "toronto", "etobicoke": "toronto",
                "montréal": "montreal", "québec": "quebec city", "quebec": "quebec city"}
UNSPECIFIC_PLACES = {"", "remote", "canada", "hybrid", "anywhere", "united states", "usa", "us",
                     "ontario", "on", "british columbia", "bc", "quebec province", "alberta", "worldwide"}
WORK_MODE = {"remote", "hybrid", "onsite", "on site", "on-site", "in office", "in-office"}
LEVEL_WORDS = {
    "intern": "intern", "internship": "intern", "co-op": "intern", "coop": "intern", "co op": "intern",
    "student": "intern", "new grad": "newgrad", "new graduate": "newgrad", "graduate": "newgrad",
    "entry level": "entry", "entry-level": "entry", "junior": "junior", "jr": "junior",
    "associate": "associate", "intermediate": "mid", "senior": "senior", "sr": "senior",
    "staff": "staff", "principal": "principal", "lead": "lead", "manager": "manager",
    "director": "director", "head": "head", "vp": "vp",
}
ROMAN = {"i": "1", "ii": "2", "iii": "3", "iv": "4", "v": "5"}
EMP_WORDS = {"contract": "contract", "contractor": "contract", "temporary": "temporary", "temp": "temporary",
             "term": "temporary", "part-time": "parttime", "part time": "parttime",
             "full-time": "fulltime", "full time": "fulltime", "permanent": "fulltime",
             "fixed-term": "temporary", "fixed term": "temporary", "seasonal": "temporary"}
_EMPLOYMENT = {"fulltime": "fulltime", "parttime": "parttime", "contract": "contract",
              "temporary": "temporary", "internship": "intern_type"}

BOILERPLATE = re.compile(
    r"equal opportunit|equal employment|accommodat|aoda|diversity|inclusi|disabilit|veteran|"
    r"background check|privacy|benefits|perks|what we offer|why join|about us|who we are|our values|"
    r"salary range|compensation|pay range|e-verify|recruitment fraud|land acknowledg", re.I)


def _fold(s: str) -> str:
    return unicodedata.normalize("NFKC", s or "").casefold().strip()


def norm_company(name: str) -> str:
    s = _fold(name).replace("&", " and ")
    s = re.sub(r"[^\w\s]", " ", s)
    s = COMPANY_SUFFIX.sub(" ", s)
    s = re.sub(r"\bthe\b", " ", s)
    return " ".join(s.split())


def norm_city(location: str) -> str:
    first = re.split(r"[,;]", _fold(location))[0]
    first = re.sub(r"\(.*?\)", " ", first)
    first = re.sub(r"^greater\s+|\s+(metropolitan\s+)?area$|\s+region$", "", first.strip())
    first = " ".join(first.split())
    first = CITY_ALIASES.get(first, first)
    return "" if first in UNSPECIFIC_PLACES else first


def _title_parts(title: str, city: str) -> tuple[str, frozenset[str], str]:
    """→ (core title, set of levels, employment type in the title)"""
    t = _fold(title)
    levels, emp = set(), ""
    for phrase, code in sorted(EMP_WORDS.items(), key=lambda kv: -len(kv[0])):
        pat = rf"(?<![\w-]){re.escape(phrase)}(?![\w-])"
        if re.search(pat, t):
            emp = emp or code
            t = re.sub(pat, " ", t)
    t = re.sub(r"\b\d{1,2}\s*-?\s*(month|mo)s?\b", " ", t)          # "12-month contract"
    for phrase, code in sorted(LEVEL_WORDS.items(), key=lambda kv: -len(kv[0])):
        pat = rf"(?<![\w-]){re.escape(phrase)}(?![\w-])"
        if re.search(pat, t):
            levels.add(code)
            t = re.sub(pat, " ", t)
    m = re.search(r"(?:\blevel\s*|\b)(i{1,3}|iv|v|[1-5])\s*$", t.split(" - ")[0].split("(")[0].strip())
    if m:
        levels.add("L" + ROMAN.get(m.group(1), m.group(1)))
    t = re.sub(r"\b(level\s*)?(i{1,3}|iv|[1-5])\b(?=\s*(?:$|[-–|,(]))", " ", t)
    # drop locations and work modes in brackets or after separators, such as "(Remote)", "- Toronto", "| Hybrid"
    def placey(seg: str) -> bool:
        seg = " ".join(re.sub(r"[^\w\s-]", " ", seg).split())
        return (not seg or seg in WORK_MODE or norm_city(seg) == "" or (city and norm_city(seg) == city)
                or any(w in seg for w in WORK_MODE))
    t = re.sub(r"\(([^)]*)\)|\[([^\]]*)\]", lambda m: " " if placey(m.group(1) or m.group(2) or "") else m.group(0), t)
    segs = re.split(r"\s+[-–—|/,]\s+|\s*\|\s*", t)
    segs = [s for i, s in enumerate(segs) if i == 0 or not placey(s)]
    core = " ".join(" ".join(segs).replace("&", " and ").split())
    core = re.sub(r"[^\w\s+#]", " ", core)
    return " ".join(core.split()), frozenset(levels), emp


# ---------------------------------------------------------------- URLs / ATS IDs
TRACKING = re.compile(r"^(utm_.*|gh_src|source|src|ref|refid|trk|trackingid|from|lever-.*|"
                      r"ccuid|codes|iis|iisn|p_uid|jobsource|_ga|fbclid|gclid|advn|campaign|mode)$", re.I)


def canonical_url(url: str) -> str:
    try:
        p = urlsplit((url or "").strip())
    except ValueError:
        return ""
    if p.scheme not in ("http", "https") or not p.hostname:
        return ""
    host = p.hostname.lower().removeprefix("www.")
    query = sorted((k, v) for k, v in parse_qsl(p.query, keep_blank_values=True) if not TRACKING.match(k))
    path = re.sub(r"/+$", "", p.path) or "/"
    return urlunsplit(("https", host, path, urlencode(query), ""))


def specific_url(c: str) -> bool:
    """General career pages (/careers, search pages) are shared by many jobs at a company and can't prove identity."""
    if not c:
        return False
    p = urlsplit(c)
    if is_aggregator(p.hostname or "") and not re.search(r"/jobs/view/\d+|[?&]jk=\w+", c):
        return False
    return bool(re.search(r"\d{4,}|[0-9a-f]{8}-[0-9a-f]{4}-", p.path + "?" + p.query, re.I))


# (system, regex, scope group or None, id group). scope=None means the ID is globally unique.
ATS_PATTERNS: list[tuple[str, re.Pattern, int | None, int]] = [
    ("greenhouse", re.compile(r"greenhouse\.io/(?:[\w-]+/)?(?:embed/job_app\?(?:[^#\s\"']*?&)?token=|[\w.-]+/jobs/)(\d+)", re.I), None, 1),
    ("greenhouse", re.compile(r"[?&]gh_jid=(\d+)", re.I), None, 1),
    ("lever", re.compile(r"jobs\.(?:eu\.)?lever\.co/[\w.%-]+/([0-9a-f]{8}-[0-9a-f-]{27})", re.I), None, 1),
    ("ashby", re.compile(r"jobs\.ashbyhq\.com/[\w.%-]+/([0-9a-f]{8}-[0-9a-f-]{27})", re.I), None, 1),
    ("workday", re.compile(r"([\w-]+)\.wd\d+\.myworkdayjobs\.com/[^\s\"'<>]*?_((?:[a-z]{1,5}[-_]?)?\d{3,}(?:[-_]\d+)?)(?=[/?#\"'<>\s]|$)", re.I), 1, 2),
    ("smartrecruiters", re.compile(r"(?:jobs|careers)\.smartrecruiters\.com/([\w-]+)/(\d{6,})", re.I), 1, 2),
    ("icims", re.compile(r"([\w-]+)\.icims\.com/jobs/(\d+)", re.I), 1, 2),
    ("taleo", re.compile(r"([\w-]+)\.taleo\.net/[^\s\"'<>]*?[?&]job=([\w-]+)", re.I), 1, 2),
    ("successfactors", re.compile(r"([\w.-]+)/[^\s\"'<>]*?[?&]career_job_req_id=(\d+)", re.I), 1, 2),
    ("bamboohr", re.compile(r"([\w-]+)\.bamboohr\.com/(?:careers|jobs)/(?:view\.php\?id=)?(\d+)", re.I), 1, 2),
    ("workable", re.compile(r"apply\.workable\.com/([\w-]+)/j/([0-9a-z]+)", re.I), 1, 2),
    ("jobvite", re.compile(r"jobs\.jobvite\.com/([\w-]+)/job/([0-9a-z]+)", re.I), 1, 2),
]
# on these ATSs the ID is the company's own requisition number, often repeated in the JD → also recorded as a req key
REQ_LIKE_ATS = {"workday", "icims", "taleo", "successfactors"}
AGGREGATORS = ("linkedin.com", "indeed.com", "indeed.ca", "glassdoor.com", "glassdoor.ca",
               "ziprecruiter.com", "ziprecruiter.ca", "simplyhired.com", "simplyhired.ca", "talent.com",
               "jooble.org", "monster.com", "monster.ca", "workopolis.com", "eluta.ca", "jobbank.gc.ca",
               "google.com")


# Sites this program never asks for anything, in every country: their terms forbid it or restrict it
_JOB_SITE = re.compile(r"(?:^|\.)(?:(?:linkedin|indeed|glassdoor|ziprecruiter|monster)\.[a-z]{2,3}(?:\.[a-z]{2})?|lnkd\.in)$")


def host_of(url: str) -> str:
    """The host a link opens, however it is written: "linkedin。com" is linkedin.com, "%31%32%37.0.0.1" is this computer."""
    host = unicodedata.normalize("NFKC", unquote(urlsplit(str(url or "").strip()).hostname or ""))
    return re.sub("[\u3002\uff61]", ".", host).lower().rstrip(".")


def is_job_site(url: str) -> bool:
    return bool(_JOB_SITE.search(host_of(url)))


def is_aggregator(host: str) -> bool:
    host = (host or "").lower()
    return any(host == d or host.endswith("." + d) for d in AGGREGATORS) or bool(_JOB_SITE.search(host))


def ats_ids(text: str) -> set[tuple[str, str, str]]:
    out = set()
    for system, pat, scope_g, id_g in ATS_PATTERNS:
        for m in pat.finditer(text or ""):
            scope = m.group(scope_g).lower() if scope_g else ""
            out.add((system, scope, norm_req(m.group(id_g))))
    return out


# ---------------------------------------------------------------- requisition numbers in the JD
_LABEL = r"(?:job|req|requisition|posting|position|vacancy|reference|ref|competition|opening)"
_SEP = r"(?:\s*(?:id|no|number|num|code)\.?\s*[:#]?|\s*#\s*:?|\s*:)"
_ID = r"((?:[a-z]{1,5}[-_]?)?\d[\da-z-]{2,19})"
REQ_LABELED = re.compile(rf"\b{_LABEL}{_SEP}\s*#?\s*{_ID}\b", re.I)
REQ_BARE = re.compile(r"\b((?:JR|REQ)[-_]?\d{4,}|R[-_]\d{5,})\b")


def norm_req(raw: str) -> str:
    return re.sub(r"[^A-Z0-9]", "", (raw or "").upper())


def req_variants(raw: str) -> set[str]:
    """R-0012345 / R0012345 / 0012345 / 12345 count as the same number."""
    n = norm_req(raw)
    if not n or not re.search(r"\d", n):
        return set()
    out = {n}
    digits = re.sub(r"\D", "", n).lstrip("0")
    if len(digits) >= 5:
        out.add("#" + digits)
    return out


def req_ids(text: str) -> set[str]:
    out: set[str] = set()
    for m in REQ_LABELED.finditer(text or ""):
        val = m.group(1)
        if re.fullmatch(r"(19|20)\d\d", val) or re.search(r"(years?|yrs?|months?|hours?)$", val, re.I):
            continue
        out |= req_variants(val)
    for m in REQ_BARE.finditer(text or ""):
        out |= req_variants(m.group(1))
    return out


# ---------------------------------------------------------------- JD content similarity
def strip_markup(text: str) -> str:
    t = re.sub(r"(?is)<(script|style)[^>]*>.*?</\1>", " ", text or "")
    t = re.sub(r"(?i)<br\s*/?>|</(p|div|li|h\d|tr)>", "\n", t)
    t = htmllib.unescape(re.sub(r"<[^>]+>", " ", t))
    return re.sub(r"[*_#`>\\]|\[|\]\([^)]*\)", " ", t)


def content_shingles(description: str, n: int = 5) -> frozenset[str]:
    paras = re.split(r"\n\s*\n|\n(?=\s*(?:#+|\*\*|[A-Z][A-Za-z ]{2,40}:\s*$))", strip_markup(description))
    kept = [p for p in paras if not BOILERPLATE.search(p)] or paras
    w = re.findall(r"[a-z0-9+#]+", _fold(" ".join(kept)))
    return frozenset(" ".join(w[i:i + n]) for i in range(max(0, len(w) - n + 1)))


def containment(a: frozenset[str], b: frozenset[str]) -> float:
    if not a or not b:
        return 0.0
    return len(a & b) / min(len(a), len(b))


def _jaccard(a: frozenset[str], b: frozenset[str]) -> float:
    return len(a & b) / len(a | b) if a and b else 0.0


# ---------------------------------------------------------------- all identity evidence of one job
@dataclass
class Identity:
    company: str
    title_core: str
    title_tokens: frozenset[str]
    levels: frozenset[str]
    emp_type: str
    city: str
    ats: set[tuple[str, str, str]] = field(default_factory=set)
    reqs: set[str] = field(default_factory=set)
    plats: set[str] = field(default_factory=set)
    urls: set[str] = field(default_factory=set)
    fetch_urls: list[str] = field(default_factory=list)   # original links that can be visited (apply links first)
    shingles: frozenset[str] = frozenset()
    resolved: bool = False

    def strong_keys(self) -> set[str]:
        keys = {f"ats:{s}:{sc}:{i}" for s, sc, i in self.ats}
        keys |= {f"req:{self.company}:{r}" for r in self.reqs if self.company}
        keys |= {f"plat:{p}" for p in self.plats}
        keys |= {f"url:{u}" for u in self.urls}
        return keys

    def absorb_keys(self, keys: list[str]) -> None:
        """Add back the strong IDs stored in the database (including those of sources merged earlier)."""
        for k in keys:
            kind, _, rest = k.partition(":")
            if kind == "ats":
                s, sc, i = (rest.split(":", 2) + ["", ""])[:3]
                self.ats.add((s, sc, i))
            elif kind == "req":
                co, _, r = rest.rpartition(":")
                if co == self.company:
                    self.reqs.add(r)
            elif kind == "plat":
                self.plats.add(rest)
            elif kind == "url":
                self.urls.add(rest)


def identity_of(job: Job) -> Identity:
    extra = job.extra or {}
    company = norm_company(job.company)
    city = "" if job.is_remote and not job.location else norm_city(job.location)
    core, levels, emp = _title_parts(job.title, city)
    jt = _fold(str(extra.get("job_type") or ""))
    jt_matches = {v for k, v in _EMPLOYMENT.items() if k in jt.replace("_", "").replace("-", "")}
    if not emp and len(jt_matches) == 1:
        emp = jt_matches.pop()
    if emp == "intern_type":
        levels, emp = levels | {"intern"}, ""
    apply_url = str(extra.get("apply_url") or "")
    listing_url = str(extra.get("listing_url") or "")
    raw_urls = [u for u in dict.fromkeys([apply_url, job.url, listing_url]) if u]
    ident = Identity(company=company, title_core=core, title_tokens=frozenset(core.split()),
                     levels=levels, emp_type=emp, city=city,
                     fetch_urls=raw_urls, shingles=content_shingles(job.description))
    for u in raw_urls:
        c = canonical_url(u)
        if specific_url(c):
            ident.urls.add(c)
        ident.ats |= ats_ids(u)
    sk = str(extra.get("source_key") or "")
    if re.match(r"(linkedin|indeed|glassdoor|ziprecruiter|google):[\w-]+$", sk):
        ident.plats.add(sk)
    ident.reqs |= req_ids(strip_markup(job.description))
    for s, sc, i in ident.ats:
        if s in REQ_LIKE_ATS:
            ident.reqs |= req_variants(i)
    return ident


# ---------------------------------------------------------------- decision
@dataclass
class Decision:
    verdict: str
    reason: str
    score: float = 0.0


def conflict(a: Identity, b: Identity) -> str:
    for s1, sc1, i1 in a.ats:
        for s2, sc2, i2 in b.ats:
            if s1 == s2 and sc1 == sc2 and i1 != i2 and (sc1 or a.company == b.company):
                return f"Different job IDs on the same {s1} ({i1} ≠ {i2})"
    if a.company == b.company and a.reqs and b.reqs and not (a.reqs & b.reqs):
        return f"Different requisition numbers ({min(a.reqs)} ≠ {min(b.reqs)})"
    if a.levels != b.levels:
        return f"Different levels ({'/'.join(sorted(a.levels)) or "None"} ≠ {'/'.join(sorted(b.levels)) or "None"})"
    if a.emp_type and b.emp_type and a.emp_type != b.emp_type:
        return f"Different employment types ({a.emp_type} ≠ {b.emp_type})"
    if a.city and b.city and a.city != b.city:
        return f"Different cities ({a.city} ≠ {b.city})"
    return ""


def compare(a: Identity, b: Identity) -> Decision:
    shared = a.strong_keys() & b.strong_keys()
    if shared:
        return Decision(SAME, f"Same identifier {sorted(shared)[0]}", 1.0)
    why = conflict(a, b)
    if why:
        return Decision(DIFFERENT, why, 1.0)
    if not a.company or a.company != b.company:
        return Decision(DIFFERENT, "Different company", 1.0)
    c = containment(a.shingles, b.shingles)
    enough = min(len(a.shingles), len(b.shingles)) >= MIN_SHINGLES
    if a.title_core == b.title_core:
        if not enough:
            return Decision(MAYBE, "Same title, but the JD is too short to compare", c)
        if c >= FUZZY_SAME:
            return Decision(SAME, f"Same title, JD overlap {c:.2f}", c)
        if c >= FUZZY_MAYBE:
            return Decision(MAYBE, f"Same title, JD overlap {c:.2f} (between {FUZZY_MAYBE}–{FUZZY_SAME})", c)
        return Decision(DIFFERENT, f"Same title but JD overlap only {c:.2f}", c)
    if _jaccard(a.title_tokens, b.title_tokens) >= TITLE_TOKEN_SIM and enough:
        if c >= RETITLE_SAME:
            return Decision(SAME, f"Similar title and JD overlap {c:.2f} (reposted with a new title)", c)
        if c >= FUZZY_SAME:
            return Decision(MAYBE, f"Similar title, JD overlap {c:.2f}", c)
    return Decision(DIFFERENT, "Different title", c)


# ---------------------------------------------------------------- visiting the page
Fetcher = Callable[[str], "tuple[str, str] | None"]


class PageVisitor:
    """Visits apply links as what it is: the same program name as for career pages, a pause between two requests to one site,
    and no further request in this run to a site that refused one. Job sites are never visited, not through a redirect either."""

    def __init__(self, http=None):
        from .ats import Http
        self.http = http or Http(min_interval_s=2.0, timeout=8.0, retries=0)
        self.refused: set[str] = set()

    def __call__(self, url: str) -> tuple[str, str] | None:
        host = (urlsplit(url).hostname or "").lower()
        if urlsplit(url).scheme not in {"http", "https"} or host in self.refused or is_job_site(url):
            return None
        try:
            return self.http.page(url)
        except Exception as exc:              # a stop request is not an Exception and passes through
            if getattr(exc, "code", None) in {401, 403, 429, 503}:
                self.refused.add(host)
            return None


def page_evidence(page: str, final: str):
    """Extract explicitly labelled application anchors and JobPosting JSON-LD."""
    import json
    from html.parser import HTMLParser
    from urllib.parse import urljoin

    class Parser(HTMLParser):
        def __init__(self):
            super().__init__()
            self.anchor = None
            self.script = None
            self.links, self.documents = [], []
        def handle_starttag(self, tag, attrs):
            attrs = dict(attrs)
            if tag == "a":
                self.anchor = [attrs.get("href", ""), attrs.get("aria-label", "")]
            if tag == "script" and attrs.get("type", "").lower() == "application/ld+json":
                self.script = ""
        def handle_data(self, data):
            if self.anchor is not None:
                self.anchor[1] += data
            if self.script is not None:
                self.script += data
        def handle_endtag(self, tag):
            if tag == "a" and self.anchor is not None:
                href, label = self.anchor
                if re.fullmatch(r"\s*(apply(?: now| for (?:this )?(?:job|position))?|submit application|postuler)\s*", label, re.I):
                    self.links.append(urljoin(final, href))
                self.anchor = None
            if tag == "script" and self.script is not None:
                try:
                    self.documents.append(json.loads(self.script))
                except ValueError:
                    pass
                self.script = None
    parser = Parser()
    parser.feed(page)
    postings = []
    def walk(value):
        if isinstance(value, list):
            for item in value:
                walk(item)
        elif isinstance(value, dict):
            kind = value.get("@type", [])
            if kind == "JobPosting" or isinstance(kind, list) and "JobPosting" in kind:
                postings.append(value)
            if "@graph" in value:
                walk(value["@graph"])
    for document in parser.documents:
        walk(document)
    # Multiple distinct application destinations are ambiguous (e.g. recommendation cards).
    links = list(dict.fromkeys(parser.links))
    return (links if len(links) == 1 else []), postings


class NeedsVisit(Exception):
    """A decision needs a page that hasn't been fetched yet (WebResolver.deferred)."""

    def __init__(self, url: str):
        super().__init__(url)
        self.url = url


class WebResolver:
    """Visit apply links only for unsure pairs, with a cap per run and results cached by URL.
    With deferred set, a page that isn't cached raises NeedsVisit, so the caller can visit it without holding the database lock."""

    def __init__(self, max_fetches: int = 40, fetch: Fetcher | None = None):
        self.left = max_fetches
        self.fetch = fetch or PageVisitor()
        self.cache: dict[str, tuple[str, str] | None] = {}
        self.fetched = 0
        self.deferred = False

    def visit(self, url: str) -> None:
        cancel.check()
        page = self.cache[url] = self.fetch(url)
        if page is not None or not is_job_site(url):          # a job site wasn't asked, so it costs nothing
            self.left -= 1
            self.fetched += 1

    def enrich(self, ident: Identity) -> bool:
        """Returns whether a new strong ID was found."""
        if ident.resolved:
            return False
        ident.resolved = True
        before = ident.strong_keys()
        for url in ident.fetch_urls:
            if url not in self.cache:
                if self.left <= 0:
                    break
                if self.deferred:
                    raise NeedsVisit(url)
                self.visit(url)
            res = self.cache[url]
            if not res:
                continue
            final, page = res
            c = canonical_url(final)
            if specific_url(c):
                ident.urls.add(c)
            ident.ats |= ats_ids(final)
            links, postings = page_evidence(page, final)
            for link in links:
                ident.ats |= ats_ids(link)
            for posting in postings:
                # Require explicit correspondence to this page, not a related JobPosting.
                if canonical_url(str(posting.get("url", ""))) != c:
                    continue
                ident.ats |= ats_ids(str(posting.get("url", "")))
                identifier = posting.get("identifier")
                if isinstance(identifier, dict) and identifier.get("value"):
                    ident.reqs |= req_variants(str(identifier["value"]))
            for s, sc, i in ident.ats:
                if s in REQ_LIKE_ATS:
                    ident.reqs |= req_variants(i)
        return ident.strong_keys() != before


def decide(a: Identity, b: Identity, resolver: WebResolver | None = None) -> Decision:
    d = compare(a, b)
    if d.verdict == MAYBE and resolver is not None:
        changed = resolver.enrich(a) | resolver.enrich(b)
        if changed:
            d2 = compare(a, b)
            if d2.verdict != MAYBE:
                d2.reason += "(confirmed by visiting the apply link)"
            return d2
    return d
