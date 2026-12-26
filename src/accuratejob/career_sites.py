"""Career sites that run on a company's own address: what ats.Fetcher reads there.

  successfactors   {site}/sitemap.xml, on many sites with every job and its text; else the job pages it lists
  phenom           {site}/search-results?keywords=… (the page carries its results as data) + one page per job
  avature          {site}/SearchJobs/… + one page per job
  eightfold        {site}/api/pcsx/search?domain={board} + one request per job

All four are pages or data the site itself shows to any visitor. Http looks at the site's robots.txt first and asks for nothing it shuts out;
a refusal (403) or a check for robots ends the reading of that company. Nothing here tries to get around one.

Each reader gets the Fetcher (http, search_terms, max_pages, _take) and the Board, and returns rows like the readers in ats.py. A page that isn't
what the site usually shows is an error (Unreadable), never an empty list: only a site that says so has no jobs.
"""
from __future__ import annotations

import html
import json
import re
import xml.etree.ElementTree as ET
from datetime import datetime
from typing import Any, Callable, Iterator
from urllib.parse import quote, unquote, urljoin, urlsplit

from .ats import _COUNTRIES, _VAGUE, Board, _iso_ms, _join, _places, _refused, _row_from_ld, html_to_text, jobposting_ld, names_a_place, row
from .profile_rules import PROVINCES, detect_province

_G = "{http://base.google.com/ns/1.0}"


def _day(text: str) -> str:
    """"21-Dec-2026", "Wednesday, October 28, 2026", "Tue Dec 15 08:00:00 UTC 2026" → 2026-12-21. Anything else stays empty: no date is better than a wrong one."""
    for form in ("%d-%b-%Y", "%A, %B %d, %Y", "%B %d, %Y", "%b %d, %Y", "%a %b %d %H:%M:%S UTC %Y", "%Y-%m-%d"):
        try:
            return datetime.strptime(text.strip(), form).strftime("%Y-%m-%d")
        except ValueError:
            continue
    return ""


class Unreadable(ValueError):
    """A page in a form that this program doesn't know: another layout, a waiting page, an error in place of the jobs."""

    def __init__(self, what: str):
        super().__init__(f"{what} not in the form this program reads")


def _go_on(fetcher, found: dict, exc: Exception) -> None:
    """A page of the list can't be read. The jobs found before it are still opened, unless the site refuses or there are none."""
    if not found or _refused(exc):
        raise exc
    fetcher.missed(exc)


def _keep(fetcher, found: dict, jobs: list, key: str) -> None:
    """The jobs of one page of the list, by the ID that their own pages need. One without it can't be opened; the company is then read in part."""
    for j in jobs:
        if isinstance(j, dict) and isinstance(j.get(key), (str, int)) and not isinstance(j[key], bool) and j[key] not in ("", 0):
            found.setdefault(j[key], j)
        else:
            fetcher.missed(Unreadable("A job in the list of this career site is"))


def _country(place: str, codes: str = "CAN?|USA?") -> str:
    """These sites end a place with a code, "Regina, SK, CA, S4P 3Y2", and a search for Canada has to find it. Only where the country stands:
    CA is also California. "San Francisco, CA" can be read both ways and stays as it is."""
    m = re.search(rf"(?:^|(?<=[, ]))({codes})(?=(?:, ([^,]*\d[^,]*))?$)", place)
    if not m:
        return place
    if m[1] == "CA" and not re.fullmatch(r"(?i)[A-Z]\d[A-Z] ?\d[A-Z]\d", m[2] or ""):
        before = [p for p in re.split(r"\s*,\s*", place[:m.start()].strip(" ,")) if p]
        names = {full.casefold() for full, *_ in PROVINCES.values()} | {"québec"}
        zip_code, province = re.fullmatch(r"\d{5}(?:-\d{4})?", m[2] or ""), any(p.upper() in PROVINCES or i and p.casefold() in names for i, p in enumerate(before))
        if not province and (zip_code and [p.casefold() for p in before] == ["ontario"] or any(re.search(r"(?i)\w\s+County$", p) for p in before)):
            return place                                      # "Ontario, CA, 91761" and "Los Angeles, Los Angeles County, CA" are in California
        canadian = detect_province(", ".join([*before, "CA"])) or any(p.lower().replace("é", "e") == PROVINCES[c][0] for p in before for c in PROVINCES if c != "ON" or len(before) > 1)
        if not canadian and (re.fullmatch(r"\d{5}(?:-\d{4})?", m[2] or "") or len(before) == 1):
            return place
    return place[:m.start()] + _COUNTRIES[m[1]] + place[m.end():]


def _texts(*fields: Any, first: bool = False) -> list[str]:
    """The places in these fields of a list, or only in the first one that has any. An odd entry beside a good one says nothing;
    when all there is is odd, the job can't be placed."""
    out, odd = [], False
    for v in fields:
        for p in v if isinstance(v, list) else [v] if v else []:
            if isinstance(p, str):
                out += [p] if p.strip() else []
            else:
                odd = True
        if out and first:
            break
    if odd and not out:
        raise Unreadable("The place of a job in the list of this career site is")
    return out


def _listed(places: list[str], *, more: bool = False, **said: Any) -> dict | None:
    """What a list says about the place of a job, as ats._take wants it. "Multiple Locations" names none: the job page has to.
    more: the job page is needed for another reason."""
    named = _places(*(p for p in places if not _VAGUE.search(p) or names_a_place(p)))
    vague = any(_VAGUE.search(p) for p in places)
    return {"location": named, "more": vague or more, **said} if named or said.get("is_remote") else None


_REGIONS = {name.casefold(): code for code, (name, *_) in PROVINCES.items()} | {"québec": "QC"}
_LANDS = {"canada": "canada", "can": "canada", "united states": "us", "united states of america": "us", "usa": "us", "us": "us", "u.s.": "us", "united kingdom": "uk", "uk": "uk", "gb": "uk"}


def _parts(place: str) -> tuple[str, str, str]:
    """(city, province or state, country) of an address, "" for what it doesn't say. "CA" at the end can be a state or a country and says neither."""
    city, *rest = [p.strip().casefold() for p in re.split(r"\s*,\s*|\s-\s", place.strip()) if p.strip()] or [""]
    region = country = ""
    for p in rest:
        if p in _LANDS:
            country = _LANDS[p]
        elif p != "ca" and not region and not re.search(r"\d", p):
            region = _REGIONS.get(p, p.upper() if len(p) == 2 else p)
    return city, region, country


def _fuller(p: str, q: str) -> str:
    """One place out of two spellings of it, "Calgary, AB" and "Calgary, Alberta, Canada", with all that either says; "" when they contradict each other."""
    (a, r, c), (b, s, d) = _parts(p), _parts(q)
    lands = [land or ("canada" if region in PROVINCES else "") for region, land in ((r, c), (s, d))]          # "London, ON" isn't in the UK
    if a != b or r and s and r != s or all(lands) and len(set(lands)) > 1:
        return ""
    if s and (not r and (d or not c) or d and not c):
        return q
    return p + ", " + q.rpartition(",")[2].strip() if d and not c else p


def _both(listed: str, detail: str) -> str:
    """The places of the list and those of the job page. One city in two spellings, "Toronto, ON" and "Toronto, Ontario, Canada", is one place, by its fuller name."""
    out = [p for p in listed.split("; ") if p]
    for q in detail.split("; "):
        if _VAGUE.search(q) and not names_a_place(q):
            continue
        same = [i for i, p in enumerate(out) if _parts(p)[0] == _parts(q)[0]]
        one = next(((i, whole) for i in same if (whole := _fuller(out[i], q))), None)
        if one:
            out[one[0]] = one[1]
        else:
            out.append(q)
    return _places(*out)


# ---------------------------------------------------------------- SAP SuccessFactors
def successfactors(fetcher, b: Board) -> list[dict]:
    try:
        root = ET.fromstring(fetcher.http.text(f"{b.url}/sitemap.xml").encode())
    except ET.ParseError:
        raise Unreadable("The list of jobs of this career site is") from None
    host = urlsplit(b.url).netloc
    if root.tag.rpartition("}")[2] != "urlset" and (root.tag != "rss" or root.find("channel") is None):
        raise Unreadable("The list of jobs of this career site is")
    if root.tag == "rss":
        def said(item, name):
            return " ".join((item.findtext(name) or "").split())

        def title(item):
            text, place = said(item, "title"), said(item, f"{_G}location")
            return text.removesuffix(f"({place})").strip() if place else re.sub(r"\s*\([^()]*,[^()]*\)$", "", text)

        def feed(item):
            if not said(item, "description"):
                return fetcher.missed(Unreadable("A job of this career site has no text, so it is"))
            return row(site="successfactors", board=host, company=b.company or item.findtext(f"{_G}employer") or host, title=title(item),
                       location=_country(said(item, f"{_G}location")), url=item.findtext("link") or "",
                       description=html_to_text(html.unescape(item.findtext("description") or "")), ats_job_id=item.findtext(f"{_G}id") or "", employer_named=item.findtext(f"{_G}employer") or "")
        return fetcher._take(root.iterfind(".//item"), title, feed)

    links = [(u.text or "").strip() for u in root.iterfind(".//{*}loc")]
    links = [u for u in links if "/job/" in urlsplit(u).path and urlsplit(u).netloc == host]

    def words(url):                                       # /job/Toronto-Data-Analyst-ON-M5H/123/ → "Toronto Data Analyst ON M5H"
        return re.sub(r"[-\s]+", " ", unquote(urlsplit(url).path.partition("/job/")[2].split("/")[0]))

    def build(url):
        page = fetcher.http.text(url)
        job = _microdata(page)
        if not job:
            posts = [p for p in jobposting_ld(page) if p.get("title") and p.get("description")]
            if not posts:
                raise Unreadable("A job page of this career site is")
            if not fetcher.title_ok(posts[0]["title"]):
                return None
            r = _row_from_ld(posts[0], b, url)
            return {**r, "site": "successfactors", "ats": "successfactors", "ats_board": host, "job_url": url, "job_url_direct": url, "employer_named": r["company"], "company": b.company or r["company"],
                    "location": r["location"] or _place_in(words(url), r["title"]), "ats_job_id": urlsplit(url).path.rstrip("/").rsplit("/", 1)[-1]}
        if not fetcher.title_ok(job["title"]):
            return None
        return row(site="successfactors", board=host, company=b.company or job["company"] or host, title=job["title"], location=job["location"] or _place_in(words(url), job["title"]),
                   url=url, description=job["description"], date_posted=_day(job["date"]), ats_job_id=urlsplit(url).path.rstrip("/").rsplit("/", 1)[-1], employer_named=job["company"] or "")
    return fetcher._take(links, words, build)


def _place_in(words: str, title: str) -> str:
    """Some job pages don't say where the job is. Their links have it around the title:
    "Aurora Co op Student, Mechanical Engineering NC 27806" → "Aurora, NC 27806"."""
    def plain(text: str) -> str:
        return "".join(re.findall(r"\w+", text.casefold()))
    name, parts = plain(title), words.split(" ")
    for start in range(1, len(parts)):                    # the place comes first, so the title never starts the link
        for end in range(len(parts), start, -1):
            if plain(" ".join(parts[start:end])) == name:
                place = _join(" ".join(parts[:start]), " ".join(parts[end:]))
                return place + ", Canada" if re.search(r"\b[A-Z]\d[A-Z] ?\d[A-Z]\d$", place) else place
    return ""


def _microdata(page: str) -> dict[str, str] | None:
    """Title, place and text of a job page with schema.org attributes. The place is in tags of its own, one for each part of the address."""
    from bs4 import BeautifulSoup
    soup = BeautifulSoup(page, "html.parser")

    def said(tag) -> str:
        return (tag.get("content") or tag.get_text(" ", strip=True)).strip() if tag else ""
    title = said(soup.find(attrs={"itemprop": "title"}))
    text = [d for d in soup.find_all(attrs={"itemprop": "description"}) if not d.find_parent(attrs={"itemprop": "description"})]
    if not title or not text:
        return None
    places = []
    for place in soup.find_all(attrs={"itemprop": "jobLocation"}):
        city, region, country = [said(place.find(attrs={"itemprop": f"address{p}"})) for p in ("Locality", "Region", "Country")]
        places.append(_join(city, region, _COUNTRIES.get(country, country)) or said(place))
    if not any(places):                                   # newer sites
        places = [said(p) for p in soup.select('[data-careersite-propertyid="location"], .jobGeoLocation')]
    if not any(places):
        places = [said(label.find_next_sibling()) for label in soup.select(".joblayouttoken-label") if re.fullmatch(r"(?i)locations?\s*:?", said(label))]
    return {"title": title, "location": _places(*map(_country, places)), "company": said(soup.find(attrs={"itemprop": "hiringOrganization"})),
            "date": said(soup.find(attrs={"itemprop": "datePosted"})), "description": "\n\n".join(t for d in text if (t := html_to_text(str(d))))}


# ---------------------------------------------------------------- Phenom
def phenom(fetcher, b: Board) -> list[dict]:
    found: dict[str, dict] = {}
    for term in fetcher.search_terms or [""]:
        for start in _starts(fetcher, 10):
            try:
                jobs, total = _phenom_results(fetcher.http.text(f"{b.url}/search-results?keywords={quote(term)}&from={start}"))
            except (OSError, ValueError) as exc:
                _go_on(fetcher, found, exc)
                break
            _keep(fetcher, found, jobs, "jobSeqNo")
            if not jobs or start + len(jobs) >= total:
                break

    def place(j):
        places = [_country(p, "CAN|USA") for p in _texts(j.get("multi_location"), j.get("cityStateCountry"), j.get("location"), first=True)]
        # "Calgary, AB": the job page names the country. The list doesn't say whether a job is remote
        return _listed(places, is_remote=None, more=any(not _parts(p)[2] and detect_province(p) for p in places))

    def build(j):
        url = f"{b.url}/job/{quote(j['jobSeqNo'])}"
        posts = [p for p in jobposting_ld(fetcher.http.text(url)) if p.get("description")]
        if not posts:
            raise Unreadable("A job page of this career site is")
        r = _row_from_ld(posts[0], b, url)
        where = _both((place(j) or {}).get("location", ""), r["location"])
        return row(site="phenom", board=urlsplit(b.url).netloc, company=b.company or r["company"], title=j.get("title") or r["title"],
                   location=where, url=url, description=r["description"], date_posted=str(j.get("postedDate") or r["date_posted"])[:10],
                   is_remote=r["is_remote"] or None, job_type=j.get("type") or "", ats_job_id=j.get("jobId") or j["jobSeqNo"], requisition_id=j.get("reqId") or "")
    return fetcher._take(found.values(), lambda j: j.get("title"), build, place)


def _phenom_results(page: str) -> tuple[list[dict], int]:
    at = page.find("{", page.find("phApp.ddo"))
    if "phApp.ddo" not in page or at < 0:
        raise Unreadable("The search page of this career site is")
    data = json.JSONDecoder().raw_decode(page[at:])[0].get("eagerLoadRefineSearch") or {}
    jobs, total = (data.get("data") or {}).get("jobs") or [], data.get("totalHits")
    if not jobs and total != 0:                           # a site without jobs says 0
        raise Unreadable("The search page of this career site is")
    return jobs, int(total or 0)


# ---------------------------------------------------------------- Avature
_LABEL, _VALUE = ".article__content__view__field__label", ".article__content__view__field__value"
_NO_JOBS = re.compile(r"(?i)\b(?:no|0|aucun[e]?|keine?|ning[uú]n|sin)\s(?:\w+\s){0,2}(?:results?|jobs?|openings?|positions?|vacancies|r[ée]sultats?|offres?|postes?|emplois?|ergebnisse|treffer|stellen|resultados?|empleos?)\b")


def avature(fetcher, b: Board) -> list[dict]:
    from bs4 import BeautifulSoup
    host, found = urlsplit(b.url).netloc, {}
    for term in fetcher.search_terms or [""]:
        url, seen = f"{b.url}/SearchJobs/{quote(term, safe='')}", set()
        for _ in range(fetcher.max_pages):
            try:
                soup = BeautifulSoup(fetcher.http.text(url), "html.parser")
                if not soup.select('a[href*="/JobDetail/"], a[href*="Offset="]') and not _NO_JOBS.search(soup.get_text(" ")):
                    raise Unreadable("The search page of this career site is")
            except (OSError, ValueError) as exc:
                _go_on(fetcher, found, exc)
                break
            for a in soup.select('a[href*="/JobDetail/"]'):
                link, name = urljoin(url, a["href"]).split("?")[0], a.get_text(" ", strip=True)
                if name and urlsplit(link).netloc == host and link not in seen and name.lower() not in ("apply", "view job", "postuler"):
                    seen.add(link)
                    found.setdefault(link, name)
            later = _later_page(soup, url)
            if not later:
                break
            url = later

    def build(item):
        link, name = item
        job = _avature_job(fetcher.http.text(link))
        if not job["description"]:
            raise Unreadable("A job page of this career site is")
        return row(site="avature", board=host, company=b.company or host, title=job["title"] or name, location=job["location"], url=link,
                   description=job["description"], date_posted=job["date"], job_type=job["type"], ats_job_id=link.rstrip("/").rsplit("/", 1)[-1])
    return fetcher._take(found.items(), lambda item: item[1], build)


def _later_page(soup, url: str) -> str:
    """The next page of the list: the smallest offset after the one of this page. The parameter has another name on each site."""
    def offset(link: str) -> int:
        m = re.search(r"[?&]\w*Offset=(\d+)", link)
        return int(m[1]) if m else 0
    links = [urljoin(url, a["href"]) for a in soup.select('a[href*="Offset="]')]
    path = urlsplit(url).path.rstrip("/")
    links = [u for u in links if urlsplit(u).netloc == urlsplit(url).netloc and unquote(urlsplit(u).path.rstrip("/")) == unquote(path) and offset(u) > offset(url)]
    return min(links, key=offset, default="")


def _avature_job(page: str) -> dict[str, str]:
    """Each company names and orders the fields of its job page itself. What has a label is a fact of the job, the rest is its text."""
    from bs4 import BeautifulSoup
    soup = BeautifulSoup(page, "html.parser")
    facts: dict[str, list[str]] = {}
    lines, text = [], []
    for f in soup.select(".article__content__view__field"):
        label, value = f.select_one(_LABEL), f.select_one(_VALUE)
        if not value or not (said := html_to_text(str(value))):
            continue
        name = label.get_text(" ", strip=True).rstrip(": ") if label else ""
        if not name and (m := re.fullmatch(r"([^:\n]{3,40}):\s*(\S[^\n]*)", said)):          # "Location(s): Montreal" as one text
            name, said = m[1], m[2]
        if name:
            facts.setdefault(name.lower(), []).append(said)
            lines.append(f"{name}: {said}")
        elif said not in text:
            text.append(said)

    def every(*names: str) -> list[str]:
        return [v for k, values in facts.items() if any(re.fullmatch(n, k) for n in names) for v in values]

    def fact(*names: str) -> str:
        return next(iter(every(*names)), "")
    title = soup.select_one('meta[property="og:title"]')
    whole = every(r"(?:(?:job|primary|work|other|additional|secondary|alternate) )?locations?(?:\(s\))?", r"lieux?(?:\(x\))?")
    parts = [every("city"), every(r"state(?:/province)?", "province"), every(r"country(?:/region)?")]
    several = max(map(len, parts))                        # each place has its own fields, in the same order; a country can stand once for all
    addresses = [_join(*(p[i] if len(p) == several else p[0] if len(p) == 1 else "" for p in parts)) for i in range(several)]
    places = _places(*(p.strip(" -*") for w in whole for p in w.splitlines())) or _places(*addresses)
    return {"title": html.unescape(title.get("content") or "").strip() if title else "", "location": places, "description": "\n\n".join([*text, "\n".join(lines)]).strip(),
            "date": _day(fact("date", r"post(?:ed|ing)(?: since| date| on)?", "date posted")), "type": fact(r"(?:job|employment) type", r"working time", r"full time.*")}


# ---------------------------------------------------------------- Eightfold
def eightfold(fetcher, b: Board) -> list[dict]:
    api, found = f"{b.url}/api/pcsx", {}
    for term in fetcher.search_terms or [""]:
        for start in _starts(fetcher, 10):
            try:
                data = fetcher.http.json(f"{api}/search?domain={quote(b.board)}&query={quote(term)}&location=&start={start}")
                data = data.get("data") if isinstance(data, dict) else None
                if not isinstance(data, dict) or not isinstance(data.get("positions"), list) or not data["positions"] and start < int(data.get("count") or 0):
                    raise Unreadable("The search of this career site is")
            except (OSError, ValueError) as exc:
                _go_on(fetcher, found, exc)
                break
            jobs = data["positions"]
            _keep(fetcher, found, jobs, "id")
            if not jobs or start + len(jobs) >= int(data.get("count") or 0):
                break

    def place(j):
        return _listed(_texts(j.get("locations"), j.get("standardizedLocations")), is_remote=j.get("workLocationOption") == "remote")

    def build(j):
        d = fetcher.http.json(f"{api}/position_details?position_id={j['id']}&domain={quote(b.board)}&hl=en").get("data") or {}
        if not d.get("jobDescription"):
            raise Unreadable("A job of this career site has no text, so it is")
        where = place(j) or {}
        return row(site="eightfold", board=b.board, company=b.company or b.board, title=j.get("name", ""), location=where.get("location", ""),
                   url=d.get("publicUrl") or f"{b.url}/careers/job/{j['id']}", description=html_to_text(d.get("jobDescription")),
                   date_posted=_iso_ms((j.get("postedTs") or 0) * 1000) if j.get("postedTs") else "", is_remote=where.get("is_remote") or None,
                   ats_job_id=j.get("atsJobId") or j["id"], requisition_id=j.get("displayJobId") or "")
    return fetcher._take(found.values(), lambda j: j.get("name"), build, place)


def _starts(fetcher, size: int) -> Iterator[int]:
    return iter(range(0, fetcher.max_pages * size, size))


READERS: dict[str, Callable[[Any, Board], list[dict]]] = {
    "successfactors": successfactors, "phenom": phenom, "avature": avature, "eightfold": eightfold}
