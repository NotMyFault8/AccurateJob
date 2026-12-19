"""职位身份判定：同一个招聘需求（requisition）在不同平台、不同夜晚出现时，认出它是同一个。

原则：合并错了会让一个真实职位从队列里消失；漏合并只是多看一次。所以宁可不合并。

判定按证据强弱依次进行，前一层有结论就不再看后面：

1. 强标识（任意一个相同 → 同一个职位）
   ats   申请链接里的 ATS 职位编号：Greenhouse gh_jid、Lever / Ashby UUID、Workday 需求号、
         iCIMS / SmartRecruiters / Taleo / SuccessFactors / BambooHR / Workable / Jobvite 编号
   req   JD 正文里写明的岗位编号（Job ID / Requisition ID / Req # / JR-12345），限同一家公司
   plat  平台自己的帖子 id（同一条 LinkedIn / Indeed 帖子再次出现）
   url   规范化后的申请链接（去掉 utm 等追踪参数）

2. 冲突证据（任意一条成立 → 一定不是同一个，哪怕 JD 一字不差）
   - 同一 ATS 上两个不同的职位编号
   - 同一家公司，两边都写了岗位编号，且没有交集
   - 级别不同（Senior / II / Intern …），雇佣类型不同（contract / full-time …）
   - 两边都写了具体城市，且城市不同（多地点招聘通常是多个 requisition）

3. 内容相似（只在没有强标识、也没有冲突时）
   同一家公司 + 标题核心相同 + 去掉模板段落后的 JD 重合度（5 词 shingle 包含率）
     ≥ 0.70 → 同一个（可能是同一帖子在不同平台，或换了链接重发）
     0.40–0.70 → 不确定
   标题不同但用词高度重合（≥ 0.6）且 JD 重合 ≥ 0.90 → 同一个（改标题重发）
   JD 太短（< 40 个 shingle）无法比较 → 不确定

4. 不确定时访问申请链接（"进到网页里看"）
   跟随跳转拿到真实 ATS 链接，并从页面里读出岗位编号，然后从第 1 层重新判定。
   仍不确定 → 不合并，报告里列为"疑似重复"，由你决定。
"""

from __future__ import annotations

import html as htmllib
import re
import unicodedata
from dataclasses import dataclass, field
from typing import Callable
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

from .models import Job

SAME, DIFFERENT, MAYBE = "same", "different", "maybe"

FUZZY_SAME = 0.70
FUZZY_MAYBE = 0.40
RETITLE_SAME = 0.90
TITLE_TOKEN_SIM = 0.60
MIN_SHINGLES = 40

# ---------------------------------------------------------------- 规范化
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
JOBSPY_EMP = {"fulltime": "fulltime", "parttime": "parttime", "contract": "contract",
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
    first = _fold(location).split(",")[0]
    first = re.sub(r"\(.*?\)", " ", first)
    first = re.sub(r"^greater\s+|\s+(metropolitan\s+)?area$|\s+region$", "", first.strip())
    first = " ".join(first.split())
    first = CITY_ALIASES.get(first, first)
    return "" if first in UNSPECIFIC_PLACES else first


def _title_parts(title: str, city: str) -> tuple[str, frozenset[str], str]:
    """→ (标题核心, 级别集合, 标题里的雇佣类型)"""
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
    # 去掉 "(Remote)"、"- Toronto"、"| Hybrid" 这类括号/分隔段里的地点和工作方式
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


# ---------------------------------------------------------------- URL / ATS 编号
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
    """通用的招聘首页（/careers、搜索页）会被同一家公司的很多职位共用，不能当身份证据。"""
    if not c:
        return False
    p = urlsplit(c)
    if is_aggregator(p.hostname or "") and not re.search(r"/jobs/view/\d+|[?&]jk=\w+", c):
        return False
    return bool(re.search(r"\d{4,}|[0-9a-f]{8}-[0-9a-f]{4}-", p.path + "?" + p.query, re.I))


# (系统, 正则, scope 组号或 None, id 组号)。scope=None 表示编号全局唯一。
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
# 这些 ATS 的编号就是公司内部的 requisition 号，JD 里常会再写一遍 → 同时记为 req 键
REQ_LIKE_ATS = {"workday", "icims", "taleo", "successfactors"}
AGGREGATORS = ("linkedin.com", "indeed.com", "indeed.ca", "glassdoor.com", "glassdoor.ca",
               "ziprecruiter.com", "ziprecruiter.ca", "simplyhired.com", "simplyhired.ca", "talent.com",
               "jooble.org", "monster.com", "monster.ca", "workopolis.com", "eluta.ca", "jobbank.gc.ca",
               "google.com")


def is_aggregator(host: str) -> bool:
    host = (host or "").lower()
    return any(host == d or host.endswith("." + d) for d in AGGREGATORS)


def ats_ids(text: str) -> set[tuple[str, str, str]]:
    out = set()
    for system, pat, scope_g, id_g in ATS_PATTERNS:
        for m in pat.finditer(text or ""):
            scope = m.group(scope_g).lower() if scope_g else ""
            out.add((system, scope, norm_req(m.group(id_g))))
    return out


# ---------------------------------------------------------------- JD 里的岗位编号
_LABEL = r"(?:job|req|requisition|posting|position|vacancy|reference|ref|competition|opening)"
_SEP = r"(?:\s*(?:id|no|number|num|code)\.?\s*[:#]?|\s*#\s*:?|\s*:)"
_ID = r"((?:[a-z]{1,5}[-_]?)?\d[\da-z-]{2,19})"
REQ_LABELED = re.compile(rf"\b{_LABEL}{_SEP}\s*#?\s*{_ID}\b", re.I)
REQ_BARE = re.compile(r"\b((?:JR|REQ)[-_]?\d{4,}|R[-_]\d{5,})\b")


def norm_req(raw: str) -> str:
    return re.sub(r"[^A-Z0-9]", "", (raw or "").upper())


def req_variants(raw: str) -> set[str]:
    """R-0012345 / R0012345 / 0012345 / 12345 视为同一个编号。"""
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


# ---------------------------------------------------------------- JD 内容相似度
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


# ---------------------------------------------------------------- 一个职位的全部身份证据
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
    fetch_urls: list[str] = field(default_factory=list)   # 可访问的原始链接（申请链接优先）
    shingles: frozenset[str] = frozenset()
    resolved: bool = False

    def strong_keys(self) -> set[str]:
        keys = {f"ats:{s}:{sc}:{i}" for s, sc, i in self.ats}
        keys |= {f"req:{self.company}:{r}" for r in self.reqs if self.company}
        keys |= {f"plat:{p}" for p in self.plats}
        keys |= {f"url:{u}" for u in self.urls}
        return keys

    def absorb_keys(self, keys: list[str]) -> None:
        """把数据库里存的强标识（含之前合并进来的其他来源的）并回来。"""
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
    jt_matches = {v for k, v in JOBSPY_EMP.items() if k in jt.replace("_", "").replace("-", "")}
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


# ---------------------------------------------------------------- 判定
@dataclass
class Decision:
    verdict: str
    reason: str
    score: float = 0.0


def conflict(a: Identity, b: Identity) -> str:
    for s1, sc1, i1 in a.ats:
        for s2, sc2, i2 in b.ats:
            if s1 == s2 and sc1 == sc2 and i1 != i2 and (sc1 or a.company == b.company):
                return f"同一 {s1} 上职位编号不同（{i1} ≠ {i2}）"
    if a.company == b.company and a.reqs and b.reqs and not (a.reqs & b.reqs):
        return f"岗位编号不同（{min(a.reqs)} ≠ {min(b.reqs)}）"
    if a.levels != b.levels:
        return f"级别不同（{'/'.join(sorted(a.levels)) or '无'} ≠ {'/'.join(sorted(b.levels)) or '无'}）"
    if a.emp_type and b.emp_type and a.emp_type != b.emp_type:
        return f"雇佣类型不同（{a.emp_type} ≠ {b.emp_type}）"
    if a.city and b.city and a.city != b.city:
        return f"城市不同（{a.city} ≠ {b.city}）"
    return ""


def compare(a: Identity, b: Identity) -> Decision:
    shared = a.strong_keys() & b.strong_keys()
    if shared:
        return Decision(SAME, f"相同标识 {sorted(shared)[0]}", 1.0)
    why = conflict(a, b)
    if why:
        return Decision(DIFFERENT, why, 1.0)
    if not a.company or a.company != b.company:
        return Decision(DIFFERENT, "公司不同", 1.0)
    c = containment(a.shingles, b.shingles)
    enough = min(len(a.shingles), len(b.shingles)) >= MIN_SHINGLES
    if a.title_core == b.title_core:
        if not enough:
            return Decision(MAYBE, "标题相同，但 JD 太短无法比较", c)
        if c >= FUZZY_SAME:
            return Decision(SAME, f"标题相同，JD 重合 {c:.2f}", c)
        if c >= FUZZY_MAYBE:
            return Decision(MAYBE, f"标题相同，JD 重合 {c:.2f}（介于 {FUZZY_MAYBE}–{FUZZY_SAME}）", c)
        return Decision(DIFFERENT, f"标题相同但 JD 重合只有 {c:.2f}", c)
    if _jaccard(a.title_tokens, b.title_tokens) >= TITLE_TOKEN_SIM and enough:
        if c >= RETITLE_SAME:
            return Decision(SAME, f"标题相近且 JD 重合 {c:.2f}（改标题重发）", c)
        if c >= FUZZY_SAME:
            return Decision(MAYBE, f"标题相近，JD 重合 {c:.2f}", c)
    return Decision(DIFFERENT, "标题不同", c)


# ---------------------------------------------------------------- "进到网页里看"
Fetcher = Callable[[str], "tuple[str, str] | None"]


def http_fetch(url: str, timeout: float = 8.0, max_bytes: int = 600_000) -> tuple[str, str] | None:
    from urllib.request import Request, urlopen

    try:
        req = Request(url, headers={"User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 14_0) "
                                                  "AppleWebKit/605.1.15 (KHTML, like Gecko) Safari/605.1.15",
                                    "Accept-Language": "en-CA,en;q=0.8"})
        with urlopen(req, timeout=timeout) as r:
            return r.geturl(), r.read(max_bytes).decode("utf-8", "ignore")
    except Exception:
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


class WebResolver:
    """只对"不确定"的配对访问申请链接，每次运行有上限，结果按 URL 缓存。"""

    def __init__(self, max_fetches: int = 40, fetch: Fetcher | None = None):
        self.left = max_fetches
        self.fetch = fetch or http_fetch
        self.cache: dict[str, tuple[str, str] | None] = {}
        self.fetched = 0

    def enrich(self, ident: Identity) -> bool:
        """返回是否拿到了新的强标识。"""
        if ident.resolved:
            return False
        ident.resolved = True
        before = ident.strong_keys()
        for url in ident.fetch_urls:
            if url not in self.cache:
                if self.left <= 0:
                    break
                self.left -= 1
                self.fetched += 1
                self.cache[url] = self.fetch(url)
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
                d2.reason += "（访问申请链接后确认）"
            return d2
    return d
