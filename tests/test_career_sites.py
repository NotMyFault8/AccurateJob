"""Career sites on a company's own address, robots.txt, and several companies read at the same time (AJ-201). No network."""
import json
import threading
import time
from urllib.error import HTTPError, URLError

import pytest

from accuratejob import ats, cancel, directory
from accuratejob.career_sites import READERS
from accuratejob.robots import Robots, RobotsRefused


class Site:
    """Pages by address. What isn't there is a 404, and the test fails for a page the reader has no reason to ask for."""

    def __init__(self, pages):
        self.pages, self.asked, self.obeyed = pages, [], []

    def obey(self, url):
        self.obeyed.append(url)

    def text(self, url):
        self.asked.append(url)
        if url not in self.pages:
            raise HTTPError(url, 404, "gone", {}, None)
        return self.pages[url]

    def json(self, url, body=None):
        return json.loads(self.text(url))


def read(spec, pages, title=lambda t: "Analyst" in t, **kw):
    http = Site(pages)
    return ats.Fetcher(http, title_ok=title, **{"search_terms": ["data analyst"], **kw}).fetch(ats.Board.from_cfg(spec)), http


# ---------------------------------------------------------------- SuccessFactors
FEED = """<?xml version="1.0"?><rss version="2.0" xmlns:g="http://base.google.com/ns/1.0"><channel>
<item><title>Data Analyst (12 months) (Toronto, ON, CA, M5H 0A9)</title><description>&amp;lt;p&amp;gt;You write &amp;lt;b&amp;gt;SQL&amp;lt;/b&amp;gt; &amp;amp;amp; Python.&amp;lt;/p&amp;gt;</description>
<link>https://jobs.acme.example/job/Toronto-Data-Analyst/77/</link><g:id>77</g:id><g:employer>ACMEPROD1</g:employer><g:location>Toronto,  ON, CA, M5H 0A9</g:location></item>
<item><title>Truck Driver (Calgary, AB, CA)</title><description>x</description><link>https://jobs.acme.example/job/2/</link><g:id>2</g:id><g:location>Calgary, AB, CA</g:location></item>
</channel></rss>"""
SF = {"ats": "successfactors", "url": "https://jobs.acme.example", "company": "Acme"}


def test_successfactors_feed_needs_one_request():
    rows, http = read(SF, {"https://jobs.acme.example/sitemap.xml": FEED})
    assert http.asked == ["https://jobs.acme.example/sitemap.xml"] and http.obeyed == ["https://jobs.acme.example/"]
    (r,) = rows
    assert (r["title"], r["location"], r["company"], r["ats_job_id"]) == ("Data Analyst (12 months)", "Toronto, ON, Canada, M5H 0A9", "Acme", "77")
    assert r["description"] == "You write SQL & Python." and r["job_url"].endswith("/77/")


def page(title, extra="", text="<p>You write SQL.</p>"):
    return f'<html><body><h1 itemprop="title">{title}</h1>{extra}<span itemprop="description">{text}<b itemprop="description">more</b></span></body></html>'


PLACES = {
    "address": ('<div itemprop="jobLocation"><meta itemprop="addressLocality" content="Toronto"><meta itemprop="addressRegion" content="ON"><meta itemprop="addressCountry" content="CA"></div>', "Toronto, ON, Canada"),
    "property": ('<span data-careersite-propertyid="location">Toronto, ON, CA</span>', "Toronto, ON, Canada"),
    "label": ('<div><span class="joblayouttoken-label">Location: </span><span>Toronto, ON, CAN, M5H 0A9<br/></span></div>', "Toronto, ON, Canada, M5H 0A9"),
    "only in the link": ("", "Toronto, ON M5H"),
}


@pytest.mark.parametrize("kind", PLACES)
def test_successfactors_list_of_links_opens_only_titles_that_match(kind):
    extra, place = PLACES[kind]
    link = "https://jobs.acme.example/job/Toronto-Data-Analyst%2C-RiskFraud-ON-M5H/77/"
    links = "".join(f"<url><loc>{u}</loc></url>" for u in (link, "https://jobs.acme.example/job/Toronto-Driver-ON/2/", "https://jobs.acme.example/go/Data-Analyst/3/",
                                                           "https://other.example/job/Data-Analyst/4/", "https://jobs.acme.example/job/Data-Analyst-gone/5/"))
    rows, http = read(SF, {"https://jobs.acme.example/sitemap.xml": f'<?xml version="1.0" encoding="UTF-8"?><urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">{links}</urlset>',
                           link: page("Data Analyst, Risk/Fraud", extra + '<meta itemprop="datePosted" content="Tue Dec 15 08:00:00 UTC 2026">')})
    assert len(http.asked) == 3 and [(r["title"], r["location"], r["date_posted"], r["ats_job_id"]) for r in rows] == [("Data Analyst, Risk/Fraud", place, "2026-12-15", "77")]
    assert rows[0]["description"].count("more") == 1


@pytest.mark.parametrize("place,full", [
    ("Regina, SK, CA", "Regina, SK, Canada"), ("Regina, SK, CA, S4P 3Y2", "Regina, SK, Canada, S4P 3Y2"), ("San Diego, CA, US, 92101", "San Diego, CA, United States, 92101"), ("Aurora, NC, USA, 27806", "Aurora, NC, United States, 27806"),
    ("Hamden,  Connecticut, US", "Hamden,  Connecticut, United States"), ("London, GB", "London, GB"), ("Calgary, AB, T2P 5C5 CA", "Calgary, AB, T2P 5C5 Canada"), ("Toronto, Ontario, Canada", "Toronto, Ontario, Canada"), ("Belarus", "Belarus"), ("", "")])
def test_a_search_for_canada_finds_places_that_end_with_a_country_code(place, full):
    from accuratejob.career_sites import _country
    assert _country(place) == full


def test_a_canadian_postal_code_in_a_link_says_canada():
    from accuratejob.career_sites import _place_in
    assert _place_in("Rocanville Data Analyst Student SK S0A 3L0", "Data Analyst Student") == "Rocanville, SK S0A 3L0, Canada"
    assert _place_in("Aurora Co op Student, Mechanical NC 27806", "Co-op Student, Mechanical") == "Aurora, NC 27806" and _place_in("Something else 1", "Analyst") == ""


# ---------------------------------------------------------------- Phenom
PH = "https://careers.acme.example/ca/en"


def results(jobs, total):
    data = {"siteConfig": {"x": "};"}, "eagerLoadRefineSearch": {"totalHits": total, "data": {"jobs": jobs}}}
    return f"<script>var phApp = phApp || {{}}; phApp.ddo = {json.dumps(data)}; phApp.x = {{}};</script>"


def test_phenom_reads_the_results_in_the_page_and_opens_only_local_jobs():
    jobs = [{"jobSeqNo": f"ACME{i}", "title": "Data Analyst", "jobId": str(i), "reqId": str(i), "postedDate": "2026-12-01T10:00:00.000+0000",
             "multi_location": ["Toronto, Ontario, Canada"] if i == 11 else ["Austin, Texas, United States"]} for i in range(12)]
    ld = {"@type": "JobPosting", "title": "Data Analyst", "description": "&lt;p&gt;You write SQL.&lt;/p&gt;", "hiringOrganization": {"name": "Acme Corp"}}
    rows, http = read({"ats": "phenom", "url": f"{PH}/search-results?keywords=x"}, {
        f"{PH}/search-results?keywords=data%20analyst&from=0": results(jobs[:10], 12), f"{PH}/search-results?keywords=data%20analyst&from=10": results(jobs[10:], 12),
        f"{PH}/job/ACME11": f'<script type="application/ld+json">{json.dumps(ld)}</script>'}, locations_any=["toronto"])
    assert len(http.asked) == 3
    assert [(r["company"], r["location"], r["date_posted"], r["description"], r["ats_job_id"]) for r in rows] == [("Acme Corp", "Toronto, Ontario, Canada", "2026-12-01", "You write SQL.", "11")]


def test_a_phenom_page_in_another_form_is_an_error_not_an_empty_list():
    with pytest.raises(ValueError, match="in the form"):
        read({"ats": "phenom", "url": PH}, {f"{PH}/search-results?keywords=data%20analyst&from=0": "<html>Checking your browser</html>"})


# ---------------------------------------------------------------- Avature
AV = "https://jobs.acme.example/en_CA/careers"


def field(label, value):
    return ('<div class="article__content__view__field">' + (f'<div class="article__content__view__field__label">{label}</div>' if label else "")
            + f'<div class="article__content__view__field__value">{value}</div></div>')


@pytest.mark.parametrize("fields,place", [
    (field("Location(s)", "<ul><li>Toronto - Ontario - Canada</li><li>Austin - Texas</li></ul>"), "Toronto - Ontario - Canada; Austin - Texas"),
    (field("Country/Region:", "Canada") + field("State:", "Ontario") + field("City:", "Toronto"), "Toronto, Ontario, Canada"),
    (field("", "Location(s): Toronto"), "Toronto"),
])
def test_avature_follows_the_pages_and_reads_the_fields_of_each_company(fields, place):
    first = f"{AV}/SearchJobs/data%20analyst"
    later = f"{AV}/SearchJobs/data%20analyst/?folderRecordsPerPage=1&folderOffset="
    rows, http = read({"ats": "avature", "url": f"{AV}/SearchJobs"}, {
        first: f'<a href="{AV}/JobDetail/Data-Analyst/7">Data Analyst</a><a href="{AV}/JobDetail/Data-Analyst/7">Apply</a><a href="{later}1">2</a><a href="{later}2">3</a><a href="https://x.example/_share?u=/JobDetail/Data-Analyst/7">Analyst</a>',
        f"{later}1": f'<a href="{AV}/JobDetail/8">Driver</a><a href="{first}?folderOffset=0">1</a><a href="{later}2">3</a>', f"{later}2": f'<a href="{later}1">2</a>',
        f"{AV}/JobDetail/Data-Analyst/7": f'<meta property="og:title" content="Data Analyst, R&amp;amp;D">{fields}{field("Posted since", "21-Dec-2026")}{field("", "<p>You write SQL.</p>")}{field("", "<p>You write SQL.</p>")}'})
    assert len(http.asked) == 4 and [(r["title"], r["location"], r["date_posted"], r["ats_job_id"]) for r in rows] == [("Data Analyst, R&D", place, "2026-12-21", "7")]
    assert rows[0]["description"].count("SQL") == 1


# ---------------------------------------------------------------- Eightfold
def test_eightfold_search_and_details():
    api = "https://careers.acme.example/api/pcsx"
    job = {"id": 5, "name": "Data Analyst", "locations": ["Toronto, Canada"], "standardizedLocations": ["Toronto, ON, CA"], "postedTs": 1797552000, "atsJobId": "JR5", "workLocationOption": "remote"}
    rows, http = read({"ats": "eightfold", "url": "https://careers.acme.example/careers"}, {
        f"{api}/search?domain=acme.example&query=data%20analyst&location=&start=0": json.dumps({"data": {"count": 1, "positions": [job]}}),
        f"{api}/position_details?position_id=5&domain=acme.example&hl=en": json.dumps({"data": {"jobDescription": "<p>You write SQL.</p>", "publicUrl": "https://careers.acme.example/careers/job/5"}})}, locations_any=[", on"])
    assert len(http.asked) == 2 and [(r["location"], r["is_remote"], r["date_posted"], r["ats_job_id"], r["description"]) for r in rows] == [
        ("Toronto, Canada; Toronto, ON, CA", True, "2026-12-18", "JR5", "You write SQL.")]


# ---------------------------------------------------------------- addresses
@pytest.mark.parametrize("kind,link,site", [
    ("successfactors", "https://Jobs.acme.example/search/?q=x", "https://jobs.acme.example"), ("phenom", "https://careers.acme.example/us/en/search-results?x=1", "https://careers.acme.example/us/en"),
    ("avature", "https://jobs.acme.example/en_US/careers/JobDetail/X/1", "https://jobs.acme.example/en_US/careers"), ("avature", "https://acme.avature.net/careers/SearchJobs", "https://acme.avature.net/careers")])
def test_every_link_to_a_career_site_names_the_same_board(kind, link, site):
    a, b = ats.Board.from_cfg({"ats": kind, "url": link}), ats.Board.from_cfg({"ats": kind, "url": site + "/"})
    assert a.url == b.url == site and a.key == b.key
    e = directory.entry({"company": "Acme", "ats": kind, "url": link, "confidence": "确信"})
    assert e["url"] == site and directory.entry(e) == e


@pytest.mark.parametrize("spec", [{"ats": "phenom", "url": "https://careers.acme.example"}, {"ats": "avature", "url": "https://acme.example/en_US"}, {"ats": "successfactors"},
                                  {"ats": "successfactors", "url": "http://jobs.acme.example"}, {"ats": "eightfold", "url": "https://acme.eightfold.ai/careers"}, {"ats": "phenom", "url": "https://www.linkedin.com/us/en"}])
def test_a_link_that_does_not_name_the_site_is_refused(spec):
    with pytest.raises(ValueError):
        ats.Board.from_cfg(spec)


def test_every_kind_has_a_reader():
    assert set(READERS) == set(ats.SITES) < set(ats.SUPPORTED) and all(hasattr(ats.Fetcher, k) for k in set(ats.SUPPORTED) - set(ats.SITES))


# ---------------------------------------------------------------- robots.txt
@pytest.mark.parametrize("text,path,allowed", [
    ("User-agent: *\nDisallow: /Careers/", "/Careers/", False), ("User-agent: *\nDisallow: /Careers/", "/Careers", True), ("User-agent: *\nDisallow:", "/x", True), ("", "/x", True),
    ("User-agent: *\nDisallow: /\nAllow: /careers\nAllow: /api/pcsx", "/api/pcsx/search?domain=a", True), ("User-agent: *\nDisallow: /\nAllow: /careers", "/api/x", False),
    ("User-agent: *\nAllow: /careers\nDisallow: /careers/*qtvc=", "/careers/SearchJobs?qtvc=1", False), ("User-agent: *\nDisallow: /en/$", "/en/jobs", True), ("User-agent: *\nDisallow: /en/$", "/en/", False),
    ("User-agent: LinkedInBot\nAllow: /\nUser-agent: *\nDisallow: /", "/v1/companies", False), ("User-agent: badbot\nDisallow: /\n\nUser-agent: *\nAllow: /", "/x", True),
    ("User-agent: *\nDisallow: /\nUser-agent: AccurateJob\nDisallow: /private/", "/jobs", True), ("User-agent: a\nUser-agent: *\nDisallow: /x # not here", "/x/1", False),
    ("\ufeffUser-agent: *\nDisallow: /x", "/x", False), ("<html><body>Disallow: /</body></html>", "/x", True), ("User-agent: *\nAllow: /a\nDisallow: /a", "/a", True)])
def test_robots_rules(text, path, allowed):
    assert Robots(text).allows(f"https://acme.example{path}") is allowed


def test_a_delay_is_kept_within_reason():
    assert Robots("User-agent: *\nCrawl-delay: 10").delay == 10 and Robots("User-agent: *\nCrawl-delay: 86400").delay == 60 and Robots("User-agent: x\nCrawl-delay: 9").delay == 0


class Net(ats.Http):
    """The real Http, without a network: answers by address."""

    def __init__(self, answers, **kw):
        super().__init__(sleep=lambda s: None, **kw)
        self.answers, self.asked = answers, []

    def open(self, url, **kw):
        ats.refuse_job_site(url)
        self._allowed(url)
        self._pace(url)
        self.asked.append(url)
        got = self.answers.get(url, "")
        if isinstance(got, Exception):
            raise got
        return url, got


def test_a_board_that_robots_txt_shuts_out_is_not_asked_for_jobs():
    robots = "https://zoom.wd5.myworkdayjobs.com/robots.txt"
    http = Net({robots: "User-agent: *\nDisallow: /Zoom/"})
    f = ats.Fetcher(http, title_ok=lambda t: True)
    for _ in range(2):
        with pytest.raises(RobotsRefused, match="zoom.wd5"):
            f.fetch(ats.Board("workday", url="https://zoom.wd5.myworkdayjobs.com/en-US/Zoom"))
    assert http.asked == [robots]
    http.answers["https://zoom.wd5.myworkdayjobs.com/wday/cxs/zoom/Other/jobs"] = "{}"
    assert f.fetch(ats.Board("workday", url="https://zoom.wd5.myworkdayjobs.com/Other")) == []          # its other site is open


@pytest.mark.parametrize("code,kind", [(404, None), (403, RobotsRefused), (401, RobotsRefused), (500, HTTPError), (429, HTTPError)])
def test_what_a_missing_or_refused_robots_txt_means(code, kind):
    http = Net({"https://a.example/robots.txt": HTTPError("https://a.example/robots.txt", code, "", {}, None)})
    if kind is None:
        http.obey("https://a.example/careers/")
    else:
        with pytest.raises(kind):
            http.obey("https://a.example/careers/")


def test_every_later_page_is_checked_too():
    http = Net({"https://a.example/robots.txt": "User-agent: *\nDisallow: /services/\nCrawl-delay: 7"})
    http.obey("https://a.example/")
    http.text("https://a.example/sitemap.xml")
    with pytest.raises(RobotsRefused):
        http.text("https://a.example/services/rss/job/")
    assert http.asked[-1].endswith("sitemap.xml") and http.apart["a.example"] == 7


def test_public_job_apis_are_read_without_asking_for_robots_txt():
    assert not ats.OBEYS & {"greenhouse", "lever", "ashby", "workable", "smartrecruiters", "recruitee", "personio"}


# ---------------------------------------------------------------- pace and "too many requests"
class Clock:
    """Time that only moves when somebody sleeps, for one thread."""

    def __init__(self):
        self.now, self.waits = 0.0, []

    def sleep(self, s):
        self.waits.append(round(s, 3))
        self.now += s


def test_too_many_requests_slows_down_all_companies_on_the_same_servers():
    c = Clock()
    http = ats.Http(min_interval_s=1.5, sleep=c.sleep, clock=lambda: c.now)
    a, b, other, shop = (f"https://{h}/x" for h in ("a.wd5.myworkdayjobs.com", "b.wd5.myworkdayjobs.com", "c.wd3.myworkdayjobs.com", "jobs.example.com"))
    http._pace(a)
    http._hold(a, 20)
    http._pace(other)
    http._pace(shop)
    assert c.waits == []
    http._pace(b)
    assert c.waits == [20]
    http._pace(a)
    http._pace(a)
    assert c.waits == [20, 3] and http.apart["a.wd5.myworkdayjobs.com"] == 3         # and this address is asked half as often from now on


def test_after_giving_up_on_one_board_the_next_one_there_waits_too(monkeypatch):
    import io
    c, asked = Clock(), []

    class Opener:
        def open(self, req, timeout=None):
            asked.append(c.now)
            if len(asked) <= 3:
                raise HTTPError(req.full_url, 429, "Too Many Requests", {"Retry-After": "0"}, None)
            reply = io.BytesIO(b"{}")
            reply.headers = type("H", (), {"get_content_charset": lambda self: "utf-8"})()
            reply.geturl = lambda: req.full_url
            return reply
    monkeypatch.setattr("accuratejob.ats.urllib.request.build_opener", lambda *a: Opener())
    http = ats.Http(retries=2, backoff_s=20, sleep=c.sleep, clock=lambda: c.now)
    with pytest.raises(HTTPError):
        http.json("https://apply.workable.com/api/v1/widget/accounts/a")
    assert http.json("https://apply.workable.com/api/v1/widget/accounts/b") == {}
    assert asked == [0, 20, 60, 90]                            # 20 s, then 40 s, then the next board after 30 s


def test_threads_share_the_pace_of_a_host():
    http, went = ats.Http(min_interval_s=0.05), []

    def ask():
        for _ in range(3):
            http._pace("https://boards-api.greenhouse.io/x")
            went.append(time.monotonic())
    threads = [threading.Thread(target=ask) for _ in range(4)]
    [t.start() for t in threads]
    [t.join() for t in threads]
    went.sort()
    assert len(went) == 12 and went[-1] - went[0] >= 0.05 * 11 * 0.95


# ---------------------------------------------------------------- several companies at the same time
def registry(*kinds, each=6):
    urls = {"workday": "https://t{i}.wd{p}.myworkdayjobs.com/X", "successfactors": "https://jobs{i}.example.com"}
    return ats.BoardRegistry([], [{"ats": k, "company": f"{k}{i}", **({"url": urls[k].format(i=i, p=1 + i % 2)} if k in urls else {"board": f"b{i}"})} for i in range(each) for k in kinds])


class Slow:
    """Counts how many are read at the same time on each set of servers."""

    def __init__(self, fail=lambda b: None, seconds=0.02):
        self.fail, self.seconds, self.lock, self.now, self.most, self.order = fail, seconds, threading.Lock(), {}, {}, []

    def fetch(self, b):
        lane = ats._lane(b)[0]
        with self.lock:
            self.order.append(b.key)
            for k in (lane, "all"):
                self.now[k] = self.now.get(k, 0) + 1
                self.most[k] = max(self.most.get(k, 0), self.now[k])
        try:
            cancel.sleep(self.seconds)
            if exc := self.fail(b):
                raise exc
            return [{"location": "Toronto", "title": b.key}]
        finally:
            with self.lock:
                self.now[lane] -= 1
                self.now["all"] -= 1


def test_servers_that_many_companies_share_are_read_with_care():
    reg, f = registry("greenhouse", "lever", "workday", "successfactors", each=12), Slow()
    seen, thread = [], threading.get_ident()

    def capture(kind, params, rows, **k):
        assert threading.get_ident() == thread
        seen.append((params["company"], k["status"]))
    counts = ats.crawl(reg, f, [], capture, workers=12)
    assert f.most["greenhouse"] == f.most["lever"] == 1 and 1 < f.most["all"] <= 12
    assert all(f.most[k] <= 3 for k in ("wd1.myworkdayjobs.com", "wd2.myworkdayjobs.com", "successfactors"))
    assert list(counts) == list(reg.boards) and [c for c, _ in seen] == [b.company for b in reg.boards.values()]          # saved in the same order every time


def test_one_or_twelve_at_a_time_save_the_same():
    def fail(b):
        return RuntimeError("HTTP 500") if b.company in ("lever2", "workday3") else None

    def run(workers):
        saved = []
        counts = ats.crawl(registry("greenhouse", "lever", "workday"), Slow(fail, 0.005), ["toronto"], lambda *a, **k: saved.append((a, k)), workers=workers)
        return counts, saved
    one, many = run(1), run(12)
    assert one == many and sorted(one[0].values())[:3] == [-1, -1, 1]


def test_progress_is_still_reported(caplog):
    with caplog.at_level("INFO"):
        ats.crawl(registry("greenhouse", "workday", each=25), Slow(seconds=0.001), [], lambda *a, **k: None, workers=12)
    said = [r.getMessage() for r in caplog.records]
    assert said[0].startswith("Reading the career pages of 50 companies, about ") and said[1:] == ["Read 20 of 50 companies", "Read 40 of 50 companies"]


def test_no_internet_stops_all_threads():
    f = Slow(lambda b: URLError("unreachable"), 0.005)
    with pytest.raises(ats.NoInternet):
        ats.crawl(registry("greenhouse", "lever", "workday", "ashby", each=50), f, [], lambda *a, **k: None, workers=12)
    asked = len(f.order)
    time.sleep(0.05)
    assert len(f.order) == asked < 40 and not [t for t in threading.enumerate() if t.name.startswith("boards")]


def test_stopping_a_run_stops_the_threads_and_keeps_what_came_in():
    f, event, saved = Slow(seconds=0.02), threading.Event(), []

    def capture(kind, params, rows, **k):
        saved.append(params["company"])
        if len(saved) == 5:
            event.set()
    cancel.bind(event)
    try:
        start = time.monotonic()
        with pytest.raises(cancel.Cancelled):
            ats.crawl(registry("greenhouse", "lever", "workday", "successfactors", each=60), f, [], capture, workers=8)
    finally:
        cancel.unbind()
    assert 5 <= len(saved) < 60 and len(set(saved)) == len(saved) and time.monotonic() - start < 3
    assert not [t for t in threading.enumerate() if t.name.startswith("boards")]


def test_the_whole_directory_takes_minutes_not_hours():
    """The estimate a run starts with."""
    listed = [ats.Board.from_cfg(e) for e in directory.load()]
    assert len(listed) > 1000 and ats._minutes(listed, 1) >= 60 and ats._minutes(listed, 12) <= 30


def test_one_warning_slows_down_once():
    """Three requests under way at the same time all get "too many requests": Greenhouse went from 1.5 to 12 seconds apart in a run of 1,502 companies."""
    now = [100.0]
    http = ats.Http(min_interval_s=1.5, clock=lambda: now[0], sleep=lambda s: None)
    url = "https://boards-api.greenhouse.io/v1/boards/a/jobs"
    for _ in range(3):
        http._hold(url, 20)
    assert http.apart["boards-api.greenhouse.io"] == 3
    now[0] += 60
    http._hold(url, 20)                                        # still too many at the new pace
    assert http.apart["boards-api.greenhouse.io"] == 6
