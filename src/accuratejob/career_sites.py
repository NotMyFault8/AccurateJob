"""Career sites that run on a company's own address: what ats.Fetcher reads there.

  successfactors   {site}/sitemap.xml, on many sites with every job and its text; else the job pages it lists
  phenom           {site}/search-results?keywords=… (the page carries its results as data) + one page per job
  avature          {site}/SearchJobs/… + one page per job
  eightfold        {site}/api/pcsx/search?domain={board} + one request per job

All four are pages or data the site itself shows to any visitor. Http looks at the site's robots.txt first and asks for nothing it shuts out;
a refusal (403) or a check for robots ends the reading of that company. Nothing here tries to get around one.

Each reader gets the Fetcher (http, search_terms, max_pages, _take) and the Board, and returns rows like the readers in ats.py.
"""
from __future__ import annotations

import html
import json
import re
import urllib.error
import xml.etree.ElementTree as ET
from datetime import datetime
from typing import Any, Callable, Iterator
from urllib.parse import quote, unquote, urljoin, urlsplit

from .ats import Board, _iso_ms, _join, _places, _row_from_ld, html_to_text, jobposting_ld, row

_G = "{http://base.google.com/ns/1.0}"


def _day(text: str) -> str:
    """"21-Dec-2026", "Wednesday, October 28, 2026", "Tue Dec 15 08:00:00 UTC 2026" → 2026-12-21. Anything else stays empty: no date is better than a wrong one."""
    for form in ("%d-%b-%Y", "%A, %B %d, %Y", "%B %d, %Y", "%b %d, %Y", "%a %b %d %H:%M:%S UTC %Y", "%Y-%m-%d"):
        try:
            return datetime.strptime(text.strip(), form).strftime("%Y-%m-%d")
        except ValueError:
            continue
    return ""


def _job_page(fetcher, url: str) -> str | None:
    """A job page, or None when the job is gone since the list was read. Any other refusal ends the board."""
    try:
        return fetcher.http.text(url)
    except urllib.error.HTTPError as exc:
        if exc.code in (404, 410):
            return None
        raise


def _country(place: str, codes: str = "CAN?|USA?") -> str:
    """These sites end a place with a code, "Regina, SK, CA, S4P 3Y2", and a search for Canada has to find it. Only where the country stands: CA is also California."""
    m = re.search(rf"(?:^|(?<=[, ]))({codes})(?=(?:, [^,]*\d[^,]*)?$)", place)
    return place[:m.start()] + ("Canada" if m[1].startswith("C") else "United States") + place[m.end():] if m else place


# ---------------------------------------------------------------- SAP SuccessFactors
def successfactors(fetcher, b: Board) -> list[dict]:
    root = ET.fromstring(fetcher.http.text(f"{b.url}/sitemap.xml").encode())
    host = urlsplit(b.url).netloc
    if root.tag == "rss":
        def said(item, name):
            return " ".join((item.findtext(name) or "").split())

        def title(item):
            text, place = said(item, "title"), said(item, f"{_G}location")
            return text.removesuffix(f"({place})").strip() if place else re.sub(r"\s*\([^()]*,[^()]*\)$", "", text)

        def feed(item):
            return row(site="successfactors", board=host, company=b.company or item.findtext(f"{_G}employer") or host, title=title(item),
                       location=_country(said(item, f"{_G}location")), url=item.findtext("link") or "",
                       description=html_to_text(html.unescape(item.findtext("description") or "")), ats_job_id=item.findtext(f"{_G}id") or "", employer_named=item.findtext(f"{_G}employer") or "")
        return fetcher._take(root.iterfind(".//item"), title, feed)

    links = [(u.text or "").strip() for u in root.iterfind(".//{*}loc")]
    links = [u for u in links if "/job/" in urlsplit(u).path and urlsplit(u).netloc == host]

    def words(url):                                       # /job/Toronto-Data-Analyst-ON-M5H/123/ → "Toronto Data Analyst ON M5H"
        return re.sub(r"[-\s]+", " ", unquote(urlsplit(url).path.partition("/job/")[2].split("/")[0]))

    def build(url):
        page = _job_page(fetcher, url)
        job = page and _microdata(page)
        if not job or not fetcher.title_ok(job["title"]):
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
        parts = [said(place.find(attrs={"itemprop": f"address{p}"})) for p in ("Locality", "Region", "Country")]
        places.append(_join(*parts) or said(place))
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
            jobs, total = _phenom_results(fetcher.http.text(f"{b.url}/search-results?keywords={quote(term)}&from={start}"))
            for j in jobs:
                if j.get("jobSeqNo"):
                    found.setdefault(j["jobSeqNo"], j)
            if not jobs or start + len(jobs) >= total:
                break

    def place(j):
        text = _places(*(_country(p, "CAN|USA") for p in j.get("multi_location") or [])) or _country(j.get("cityStateCountry") or j.get("location") or "", "CAN|USA")
        return {"location": text} if text else None

    def build(j):
        url = f"{b.url}/job/{quote(j['jobSeqNo'])}"
        page = _job_page(fetcher, url)
        posts = jobposting_ld(page or "")
        if not posts:
            return None
        r = _row_from_ld(posts[0], b, url)
        where = place(j)
        return row(site="phenom", board=urlsplit(b.url).netloc, company=b.company or r["company"], title=j.get("title") or r["title"],
                   location=where["location"] if where else r["location"], url=url, description=r["description"], date_posted=str(j.get("postedDate") or r["date_posted"])[:10],
                   is_remote=r["is_remote"] or None, job_type=j.get("type") or "", ats_job_id=j.get("jobId") or j["jobSeqNo"], requisition_id=j.get("reqId") or "")
    return fetcher._take(found.values(), lambda j: j.get("title"), build, place)


def _phenom_results(page: str) -> tuple[list[dict], int]:
    at = page.find("{", page.find("phApp.ddo"))
    if "phApp.ddo" not in page or at < 0:
        raise ValueError("The search page of this career site has no results in the form this program reads")
    data = json.JSONDecoder().raw_decode(page[at:])[0].get("eagerLoadRefineSearch") or {}
    return (data.get("data") or {}).get("jobs") or [], int(data.get("totalHits") or 0)


# ---------------------------------------------------------------- Avature
_LABEL, _VALUE = ".article__content__view__field__label", ".article__content__view__field__value"


def avature(fetcher, b: Board) -> list[dict]:
    from bs4 import BeautifulSoup
    host, found = urlsplit(b.url).netloc, {}
    for term in fetcher.search_terms or [""]:
        url, seen = f"{b.url}/SearchJobs/{quote(term, safe='')}", set()
        for _ in range(fetcher.max_pages):
            soup = BeautifulSoup(fetcher.http.text(url), "html.parser")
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
        page = _job_page(fetcher, link)
        if page is None:
            return None
        job = _avature_job(page)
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
    facts, lines, text = {}, [], []
    for f in soup.select(".article__content__view__field"):
        label, value = f.select_one(_LABEL), f.select_one(_VALUE)
        if not value or not (said := html_to_text(str(value))):
            continue
        name = label.get_text(" ", strip=True).rstrip(": ") if label else ""
        if not name and (m := re.fullmatch(r"([^:\n]{3,40}):\s*(\S[^\n]*)", said)):          # "Location(s): Montreal" as one text
            name, said = m[1], m[2]
        if name:
            facts.setdefault(name.lower(), said)
            lines.append(f"{name}: {said}")
        elif said not in text:
            text.append(said)

    def fact(*names: str) -> str:
        return next((v for n in names for k, v in facts.items() if re.fullmatch(n, k)), "")
    title = soup.select_one('meta[property="og:title"]')
    whole = fact(r"(?:job |primary |work )?locations?(?:\(s\))?", r"lieux?(?:\(x\))?")
    places = "; ".join(p.strip(" -*") for p in whole.splitlines() if p.strip(" -*")) if whole else _join(
        fact("city"), fact(r"state(?:/province)?", "province"), fact(r"country(?:/region)?"))
    return {"title": html.unescape(title.get("content") or "").strip() if title else "", "location": places, "description": "\n\n".join([*text, "\n".join(lines)]).strip(),
            "date": _day(fact("date", r"post(?:ed|ing)(?: since| date| on)?", "date posted")), "type": fact(r"(?:job|employment) type", r"working time", r"full time.*")}


# ---------------------------------------------------------------- Eightfold
def eightfold(fetcher, b: Board) -> list[dict]:
    api, found = f"{b.url}/api/pcsx", {}
    for term in fetcher.search_terms or [""]:
        for start in _starts(fetcher, 10):
            data = fetcher.http.json(f"{api}/search?domain={quote(b.board)}&query={quote(term)}&location=&start={start}").get("data") or {}
            jobs = data.get("positions") or []
            for j in jobs:
                found.setdefault(j["id"], j)
            if not jobs or start + len(jobs) >= int(data.get("count") or 0):
                break

    def place(j):
        return {"location": _places(*(j.get("locations") or []), *(j.get("standardizedLocations") or [])), "is_remote": j.get("workLocationOption") == "remote"}

    def build(j):
        d = fetcher.http.json(f"{api}/position_details?position_id={j['id']}&domain={quote(b.board)}&hl=en").get("data") or {}
        return row(site="eightfold", board=b.board, company=b.company or b.board, title=j.get("name", ""), location=place(j)["location"],
                   url=d.get("publicUrl") or f"{b.url}/careers/job/{j['id']}", description=html_to_text(d.get("jobDescription")),
                   date_posted=_iso_ms((j.get("postedTs") or 0) * 1000) if j.get("postedTs") else "", is_remote=place(j)["is_remote"] or None,
                   ats_job_id=j.get("atsJobId") or j["id"], requisition_id=j.get("displayJobId") or "")
    return fetcher._take(found.values(), lambda j: j.get("name"), build, place)


def _starts(fetcher, size: int) -> Iterator[int]:
    return iter(range(0, fetcher.max_pages * size, size))


READERS: dict[str, Callable[[Any, Board], list[dict]]] = {
    "successfactors": successfactors, "phenom": phenom, "avature": avature, "eightfold": eightfold}
