"""What the AJ-207 review found in the readers of career sites, in reading several companies at once and in robots.txt. No network."""
import io
import json
import random
import threading
import time
from pathlib import Path
from urllib.error import HTTPError, URLError

import pytest
from test_career_sites import AV, FEED, PH, SF, Clock, Net, field, page, read, registry, results

from accuratejob import ats, cancel, directory
from accuratejob.bronze import BronzeRun
from accuratejob.career_sites import _country, _listed
from accuratejob.config import load_settings
from accuratejob.robots import RobotsRefused

PLACES = load_settings().get("ats.locations_any")
SEARCH = "data%20analyst"


def ld(place=None, text="You write SQL.", **more):
    where = {} if place is None else {"jobLocation": [{"address": dict(zip(("addressLocality", "addressRegion", "addressCountry"), p))} for p in place]}
    return f'<script type="application/ld+json">{json.dumps({"@type": "JobPosting", "title": "Data Analyst", "description": text, **where, **more})}</script>'


def saved(registry, fetcher, tmp_path, locations=PLACES, workers=1):
    """One crawl into a real batch: (counts, batches, raw rows, jobs)."""
    run = BronzeRun(tmp_path, "test")
    counts = ats.crawl(registry, fetcher, locations, run.capture, workers=workers)
    return counts, run.searches, len(run.raw), run.finish()


# ---------------------------------------------------------------- P0-1: a slow answer still counts
class Outage:
    """All boards fail at once, but for one that is slow."""

    def __init__(self, good=(), slow=0.12, delays=None):
        self.good, self.slow, self.delays, self.asked = good, slow, delays or {}, []

    def fetch(self, b):
        self.asked.append(b.key)
        time.sleep(self.slow if b.key in self.good else self.delays.get(b.key, 0.002))
        if b.key not in self.good:
            raise URLError("unreachable")
        return [{"title": "Data Analyst", "company": "Acme", "location": "Toronto", "job_url": "https://x.example/1", "description": "You write SQL."}]


def outage_boards(more=0):
    kinds = ["greenhouse", "lever", "ashby", *["bamboohr"] * (6 + more)]
    return ats.BoardRegistry([], [{"ats": k, "board": f"b{i}", "company": f"C{i}"} for i, k in enumerate(kinds)])


@pytest.mark.parametrize("workers", [1, 3, 12])
def test_a_company_that_answers_late_is_not_lost_to_a_false_alarm(tmp_path, workers):
    for turn in range(3):
        delays = {f"{k}:b{i}": random.Random(turn * 100 + i).uniform(0.001, 0.02) for i in range(9) for k in ("lever", "ashby", "bamboohr")}
        counts, batches, raw, jobs = saved(outage_boards(), Outage(["greenhouse:b0"], delays=delays), tmp_path / f"{turn}", workers=workers)
        assert len(jobs) == raw == 1 and [b["search"]["company"] for b in batches] == [f"C{i}" for i in range(9)]
        assert sorted(counts.values()) == [-1] * 8 + [1] and batches[0]["status"] == "ok"


@pytest.mark.parametrize("workers", [1, 12])
def test_a_real_outage_still_ends_early(tmp_path, workers):
    f, run = Outage(), BronzeRun(tmp_path, "test")
    with pytest.raises(ats.NoInternet):
        ats.crawl(outage_boards(more=200), f, [], run.capture, workers=workers)
    assert 8 <= len(f.asked) <= 8 + workers * 2 and len(run.searches) == len(f.asked)
    assert not [t for t in threading.enumerate() if t.name.startswith("boards")]


# ---------------------------------------------------------------- P0-2: Phenom
def phenom(listed, detail, places=PLACES, **kw):
    job = {"jobSeqNo": "ABC", "title": "Data Analyst", "location": listed, **kw}
    return read({"ats": "phenom", "url": PH, "company": "Acme"}, {f"{PH}/search-results?keywords={SEARCH}&from=0": results([job], 1), f"{PH}/job/ABC": detail}, locations_any=places)


@pytest.mark.parametrize("listed", ["Multiple Locations", "3 Locations", "Various", "", "Austin, Texas, United States; Multiple Locations", "Several office locations"])
def test_a_list_that_names_no_place_leaves_it_to_the_job_page(listed):
    kw = {"multi_location": listed.split("; ")} if ";" in listed else {}
    rows, http = phenom(listed, ld([("Toronto", "ON", "Canada")]), **kw)
    assert len(http.asked) == 2 and len(rows) == 1 and "Toronto, ON, Canada" in rows[0]["location"] and "Multiple" not in rows[0]["location"]


def test_a_remote_job_listed_elsewhere_is_found():
    rows, _ = phenom("Austin, Texas, United States", ld(jobLocationType="TELECOMMUTE"))
    assert [(r["location"], r["is_remote"]) for r in rows] == [("Austin, Texas, United States", True)]
    assert phenom("Austin, Texas, United States", ld())[0] == []                                       # read, and not remote
    rows, http = phenom("Austin, Texas, United States", ld(jobLocationType="TELECOMMUTE"), places=["toronto"])
    assert rows == [] and len(http.asked) == 1                                                        # remote isn't wanted: not opened


def test_the_places_of_list_and_job_page_add_up():
    rows, _ = phenom("Toronto, Ontario, CAN", ld([("Toronto", "ON", "CA"), ("Austin", "TX", "US")]))
    assert rows[0]["location"] == "Toronto, Ontario, Canada; Austin, TX, United States"


def test_jobs_elsewhere_are_opened_last_and_only_so_many():
    jobs = [{"jobSeqNo": f"A{i}", "title": "Data Analyst", "location": "Austin, Texas"} for i in range(29)] + [{"jobSeqNo": "T", "title": "Data Analyst", "location": "Toronto, Ontario"}]
    pages = {f"{PH}/search-results?keywords={SEARCH}&from={n}": results(jobs[n:n + 10], 30) for n in (0, 10, 20)} | {f"{PH}/job/{j['jobSeqNo']}": ld() for j in jobs}
    rows, http = read({"ats": "phenom", "url": PH}, pages, locations_any=PLACES, max_jobs=5)
    assert [r["location"] for r in rows] == ["Toronto, Ontario"] and http.asked[3].endswith("/job/T") and len(http.asked) == 3 + 1 + 5


@pytest.mark.parametrize("text,vague", [("Multiple Locations", True), ("12 locations", True), ("Any", True), ("Various", True), ("Canada - Multiple Locations", True), ("100 Mile House, BC", False), ("Toronto, ON", False), ("Remote", False)])
def test_what_names_no_place(text, vague):
    got = _listed([text])
    assert (got is None or got["more"]) is vague


# ---------------------------------------------------------------- P0-3: Avature
def avature(detail, places=PLACES):
    return read({"ats": "avature", "url": AV}, {f"{AV}/SearchJobs/{SEARCH}": f'<a href="{AV}/JobDetail/7">Data Analyst</a>', f"{AV}/JobDetail/7": detail}, locations_any=places)[0]


@pytest.mark.parametrize("label", ["Location", "Location(s)", "Lieu"])
@pytest.mark.parametrize("order", [("Boston, MA", "Toronto, ON"), ("Toronto, ON", "Boston, MA")])
def test_every_place_of_an_avature_job_counts(label, order):
    (r,) = avature("".join(field(label, p) for p in order) + field("", "You write SQL."))
    assert r["location"] == "; ".join(order)


def test_places_under_other_labels_and_in_parts():
    (r,) = avature(field("Primary Location", "Boston, MA") + field("Additional Locations", "Toronto, ON") + field("", "You write SQL."))
    assert r["location"] == "Boston, MA; Toronto, ON"
    (r,) = avature(field("City", "Boston") + field("State", "MA") + field("City", "Toronto") + field("State", "ON") + field("", "You write SQL."))
    assert r["location"] == "Boston, MA; Toronto, ON"
    (r,) = avature(field("City", "Ottawa") + field("City", "Toronto") + field("Country", "Canada") + field("", "You write SQL."))
    assert r["location"] == "Ottawa, Canada; Toronto, Canada"


# ---------------------------------------------------------------- P0-4: the rules of every host
LIST = '<a href="https://jobs.listings.example/jobs/1">Data Analyst</a>'
SHUT = "User-agent: *\nDisallow: /jobs/"


def linked(own="", other=SHUT):
    http = Net({"https://acme.example/robots.txt": own, "https://jobs.listings.example/robots.txt": other, "https://acme.example/careers": LIST,
                "https://jobs.listings.example/jobs/1": ld([("Toronto", "ON", "Canada")])})
    return ats.Fetcher(http, title_ok=lambda t: True), ats.Board.from_cfg({"ats": "jsonld", "url": "https://acme.example/careers", "company": "Acme"}), http


def test_the_host_behind_a_link_is_asked_for_its_rules_first():
    f, b, http = linked()
    with pytest.raises(RobotsRefused, match="jobs.listings.example asks programs not to read /jobs/1"):
        f.fetch(b)
    assert http.asked == ["https://acme.example/robots.txt", "https://acme.example/careers", "https://jobs.listings.example/robots.txt"]
    f, b, http = linked(other="")
    assert len(f.fetch(b)) == 1 and http.asked.count("https://jobs.listings.example/robots.txt") == 1


def test_a_refusal_is_not_an_empty_board(tmp_path):
    f, b, _ = linked()
    reg = ats.BoardRegistry([{"ats": "jsonld", "url": b.url, "company": "Acme"}])
    counts, (batch,), raw, _ = saved(reg, f, tmp_path)
    assert list(counts.values()) == [-1] and raw == 0 and batch["status"] == "error" and "robots.txt of jobs.listings.example" in str(batch["errors"])


class Transport:
    """Answers in place of the network, with the redirects that urllib follows."""

    def __init__(self, monkeypatch, answers, clock=None):
        self.asked, self.answers, self.clock = [], answers, clock
        real, outer = ats.urllib.request.build_opener, self

        class Fake(ats._Pages):
            def https_open(self, req):
                outer.asked.append((outer.clock.now if outer.clock else 0, req.full_url))
                got = outer.answers(req.full_url, len(outer.asked)) if callable(outer.answers) else outer.answers.get(req.full_url, (404, {}, ""))
                code, headers, text = got if isinstance(got, tuple) else (200, {}, got)
                import email.message
                import urllib.response
                h = email.message.Message()
                for k, v in headers.items():
                    h[k] = v
                r = urllib.response.addinfourl(io.BytesIO(text.encode()), h, req.full_url, code)
                r.msg = ""
                return r
        monkeypatch.setattr(ats.urllib.request, "build_opener", lambda pages, *more: real(Fake(), *more))

    @property
    def urls(self):
        return [u for _, u in self.asked]


@pytest.mark.parametrize("rules,read_it", [(SHUT, False), ("", True)])
def test_a_redirect_is_not_followed_past_robots_txt(monkeypatch, rules, read_it):
    net = Transport(monkeypatch, {"https://acme.example/robots.txt": "", "https://acme.example/careers": '<a href="/jobs/1">Data Analyst</a>',
                                  "https://acme.example/jobs/1": (302, {"Location": "https://jobs.listings.example/jobs/1"}, ""),
                                  "https://jobs.listings.example/robots.txt": rules, "https://jobs.listings.example/jobs/1": ld([("Toronto", "ON", "Canada")])})
    f = ats.Fetcher(ats.Http(min_interval_s=0), title_ok=lambda t: True)
    b = ats.Board.from_cfg({"ats": "jsonld", "url": "https://acme.example/careers", "company": "Acme"})
    if read_it:
        assert len(f.fetch(b)) == 1
    else:
        with pytest.raises(RobotsRefused):
            f.fetch(b)
    assert "https://jobs.listings.example/robots.txt" in net.urls and ("https://jobs.listings.example/jobs/1" in net.urls) is read_it


def test_published_job_apis_are_still_read_whatever_a_page_there_says():
    api = "https://boards-api.greenhouse.io/v1/boards/acme/jobs?content=true"
    http = Net({"https://boards-api.greenhouse.io/robots.txt": "User-agent: *\nDisallow: /", api: '{"jobs": []}'})
    with pytest.raises(RobotsRefused):
        http.obey(api)
    assert ats.Fetcher(http, title_ok=lambda t: True).fetch(ats.Board("greenhouse", board="acme")) == [] and http.asked[-1] == api


# ---------------------------------------------------------------- P1-1: one page less, not the whole company
API = "https://careers.acme.example/api/pcsx"


def eightfold(details, max_jobs=40, n=None):
    jobs = [{"id": i, "name": "Data Analyst", "locations": ["Toronto, Canada"]} for i in details]
    pages = {f"{API}/search?domain=acme.example&query={SEARCH}&location=&start=0": json.dumps({"data": {"count": len(jobs), "positions": jobs}})}
    pages |= {f"{API}/position_details?position_id={i}&domain=acme.example&hl=en": d if isinstance(d, Exception) else json.dumps(d) for i, d in details.items() if d is not None}
    http = Raising(pages)
    f = ats.Fetcher(http, title_ok=lambda t: "Analyst" in t, search_terms=["data analyst"], locations_any=PLACES, max_jobs=max_jobs)
    return f, http, ats.BoardRegistry([{"ats": "eightfold", "url": "https://careers.acme.example", "company": "Acme"}])


class Raising:
    def __init__(self, pages):
        self.pages, self.asked = pages, []

    def obey(self, url):
        pass

    def text(self, url):
        self.asked.append(url)
        got = self.pages.get(url, HTTPError(url, 404, "gone", {}, None))
        if isinstance(got, Exception):
            raise got
        return got

    def json(self, url, body=None):
        return json.loads(self.text(url))


GOOD = {"data": {"jobDescription": "<p>You write SQL.</p>"}}


def test_a_job_that_was_taken_down_does_not_take_the_others_with_it(tmp_path):
    f, http, reg = eightfold({1: GOOD, 2: None, 3: GOOD})
    counts, (batch,), raw, jobs = saved(reg, f, tmp_path)
    assert (list(counts.values()), batch["status"], raw, len(jobs), len(http.asked)) == ([2], "ok", 2, 2, 4)


def test_a_job_without_text_does_not_use_up_the_limit(tmp_path):
    f, _, reg = eightfold({1: {"data": {}}, 2: GOOD}, max_jobs=1)
    counts, (batch,), raw, jobs = saved(reg, f, tmp_path)
    assert (list(counts.values()), batch["status"], raw, len(jobs)) == ([1], "partial", 1, 1) and "form this program reads" in batch["errors"]["incomplete"][0]


@pytest.mark.parametrize("code,asked", [(500, 4), (403, 3), (429, 3)])
def test_an_error_on_one_page_keeps_the_others_and_a_refusal_ends_the_reading(tmp_path, code, asked):
    f, http, reg = eightfold({1: GOOD, 2: HTTPError("https://x.example", code, "", {}, None), 3: GOOD})
    counts, (batch,), raw, _ = saved(reg, f, tmp_path)
    assert len(http.asked) == asked and raw == asked - 2 and batch["status"] == "partial" and str(code) in str(batch["errors"])


def test_when_no_page_can_be_read_that_is_an_error(tmp_path):
    for i, details in enumerate(({n: None for n in range(3)}, {n: {"data": {}} for n in range(9)}, {1: HTTPError("https://x.example", 403, "", {}, None)})):
        f, http, reg = eightfold(details)
        counts, (batch,), *_ = saved(reg, f, tmp_path / str(i))
        assert list(counts.values()) == [-1] and batch["status"] == "error" and len(http.asked) <= 4


# ---------------------------------------------------------------- P1-2: California
@pytest.mark.parametrize("place", ["San Diego, CA, 92101", "San Diego, CA, 92101-1234", "San Francisco, CA", "Ontario, CA", "Ontario, CA, 91761", "Richmond, CA", "Victoria, CA"])
def test_california_is_not_canada(place):
    assert _country(place) == place


@pytest.mark.parametrize("place,full", [
    ("San Diego, CA, US, 92101", "San Diego, CA, United States, 92101"), ("Regina, SK, CA", "Regina, SK, Canada"), ("Toronto, CA", "Toronto, Canada"), ("Québec, CA", "Québec, Canada"), ("Alberta, CA", "Alberta, Canada"),
    ("Montréal, Québec, CA", "Montréal, Québec, Canada"), ("Whitehorse, YT, CA", "Whitehorse, YT, Canada"), ("Banff, CA, T1L 1A1", "Banff, Canada, T1L 1A1"), ("Iqaluit, NU, CAN", "Iqaluit, NU, Canada"), ("CA", "Canada")])
def test_canada_still_is(place, full):
    assert _country(place) == full


@pytest.mark.parametrize("place,kept", [("San Diego, CA, 92101", False), ("San Francisco, CA", False), ("San Diego, CA, US, 92101", False), ("Regina, SK, CA", True)])
def test_a_search_for_canada_leaves_california_out(place, kept):
    feed = FEED.replace("Toronto, ON, CA, M5H 0A9", place).replace("Toronto,  ON, CA, M5H 0A9", place)
    rows, _ = read(SF, {"https://jobs.acme.example/sitemap.xml": feed}, locations_any=PLACES)
    assert bool(rows) is kept


def test_a_country_of_its_own_field_is_a_country():
    link = "https://jobs.acme.example/job/Data-Analyst/77/"
    for city, region, country, said in (("Fernie", "", "CA", "Fernie, Canada"), ("San Diego", "CA", "US", "San Diego, CA, United States"), ("San Diego", "CA", "", "San Diego, CA")):
        tags = "".join(f'<meta itemprop="address{k}" content="{v}">' for k, v in (("Locality", city), ("Region", region), ("Country", country)) if v)
        rows, _ = read(SF, {"https://jobs.acme.example/sitemap.xml": f"<urlset><url><loc>{link}</loc></url></urlset>", link: page("Data Analyst", f'<div itemprop="jobLocation">{tags}</div>')})
        assert rows[0]["location"] == said


# ---------------------------------------------------------------- P1-3: not understood is not empty
WAIT = "<html><head><title>One moment</title></head><body><p>Please wait while we check your connection.</p></body></html>"
EIGHT = {"ats": "eightfold", "url": "https://careers.acme.example"}
FIRST = f"{API}/search?domain=acme.example&query={SEARCH}&location=&start=0"


@pytest.mark.parametrize("spec,pages", [
    (SF, {"https://jobs.acme.example/sitemap.xml": WAIT}), (SF, {"https://jobs.acme.example/sitemap.xml": "<p>Wait"}), (SF, {"https://jobs.acme.example/sitemap.xml": "<sitemapindex></sitemapindex>"}),
    ({"ats": "avature", "url": AV}, {f"{AV}/SearchJobs/{SEARCH}": WAIT}),
    ({"ats": "phenom", "url": PH}, {f"{PH}/search-results?keywords={SEARCH}&from=0": '<script>phApp.ddo = {"siteConfig": {}};</script>'}), ({"ats": "phenom", "url": PH}, {f"{PH}/search-results?keywords={SEARCH}&from=0": results([], 5)}),
    (EIGHT, {FIRST: '{"error": {"message": "try later"}}'}), (EIGHT, {FIRST: '{"data": {}}'}), (EIGHT, {FIRST: "[]"}), (EIGHT, {FIRST: '{"data": {"positions": [], "count": 4}}'}),
])
def test_a_page_in_another_form_is_an_error(spec, pages):
    with pytest.raises(ValueError, match="in the form this program reads"):
        read(spec, pages)


@pytest.mark.parametrize("spec,pages", [
    (SF, {"https://jobs.acme.example/sitemap.xml": '<rss version="2.0"><channel></channel></rss>'}), (SF, {"https://jobs.acme.example/sitemap.xml": '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9"></urlset>'}),
    *(({"ats": "avature", "url": AV}, {f"{AV}/SearchJobs/{SEARCH}": f"<div class='article'>\n {said} \n</div>"}) for said in ("No jobs found", "No results found", "No results match your search.", "Aucun résultat", "0 results")),
    ({"ats": "phenom", "url": PH}, {f"{PH}/search-results?keywords={SEARCH}&from=0": results([], 0)}), (EIGHT, {FIRST: '{"data": {"positions": [], "count": 0}}'}),
])
def test_a_site_that_says_it_has_none_is_empty(spec, pages):
    assert read(spec, pages)[0] == []


def test_successfactors_reads_a_job_page_with_json_ld():
    link = "https://jobs.acme.example/job/Toronto-Data-Analyst-ON/77/"
    links = {"https://jobs.acme.example/sitemap.xml": f"<urlset><url><loc>{link}</loc></url></urlset>"}
    (r,), _ = read(SF, links | {link: ld([("Toronto", "ON", "CA")], hiringOrganization={"name": "Acme"})}, locations_any=PLACES)
    assert (r["site"], r["ats_board"], r["title"], r["location"], r["company"], r["ats_job_id"], r["job_url"], r["description"]) == (
        "successfactors", "jobs.acme.example", "Data Analyst", "Toronto, ON, Canada", "Acme", "77", link, "You write SQL.")
    with pytest.raises(ValueError, match="job page"):
        read(SF, links | {link: WAIT})


def test_a_later_page_of_the_list_that_fails_keeps_the_jobs_before_it(tmp_path):
    job = {"jobSeqNo": "T", "title": "Data Analyst", "location": "Toronto, Ontario"}
    http = Raising({f"{PH}/search-results?keywords={SEARCH}&from=0": results([job], 12), f"{PH}/search-results?keywords={SEARCH}&from=10": WAIT, f"{PH}/job/T": ld()})
    f = ats.Fetcher(http, title_ok=lambda t: True, search_terms=["data analyst"])
    _, (batch,), raw, _ = saved(ats.BoardRegistry([{"ats": "phenom", "url": PH}]), f, tmp_path)
    assert raw == 1 and batch["status"] == "partial"


# ---------------------------------------------------------------- P1-4: a request to stop
@pytest.mark.parametrize("workers", [1, 12])
def test_a_run_that_was_stopped_before_it_begins_sends_nothing(monkeypatch, workers):
    net, event = Transport(monkeypatch, lambda url, n: '{"jobs": []}'), threading.Event()
    event.set()
    cancel.bind(event)
    try:
        with pytest.raises(cancel.Cancelled):
            ats.crawl(registry("greenhouse", "lever", each=1), ats.Fetcher(ats.Http(min_interval_s=0), title_ok=lambda t: True), [], lambda *a, **k: None, workers=workers)
    finally:
        cancel.unbind()
    assert net.asked == []


def test_stopping_reaches_every_thread_and_keeps_what_is_complete():
    event, asked, kept = threading.Event(), [], []

    class Two:
        def fetch(self, b):
            asked.append(b.key)
            if b.ats == "greenhouse":                         # its last request is under way when the stop comes
                time.sleep(0.05)
                event.set()
                return [{"location": "Toronto"}]
            for _ in range(100):
                cancel.sleep(0.05)
                asked.append("again")
    cancel.bind(event)
    try:
        start = time.monotonic()
        with pytest.raises(cancel.Cancelled):
            ats.crawl(registry("lever", "greenhouse", each=3), Two(), [], lambda kind, params, rows, **k: kept.append((params["company"], k["status"])), workers=2)
    finally:
        cancel.unbind()
    assert ("greenhouse0", "ok") in kept and all(s == "ok" for _, s in kept) and asked.count("again") < 5 and time.monotonic() - start < 1
    assert not [t for t in threading.enumerate() if t.name.startswith("boards")]


# ---------------------------------------------------------------- P1-5: waiting
def test_too_many_requests_never_shortens_the_delay_a_site_asked_for(monkeypatch):
    c = Clock()
    net = Transport(monkeypatch, lambda url, n: (429, {"Retry-After": "20"}, "") if n == 2 else "User-agent: *\nCrawl-delay: 45" if url.endswith("robots.txt") else "x", c)
    http = ats.Http(sleep=c.sleep, clock=lambda: c.now)
    http.obey("https://acme.example/a")
    http.text("https://acme.example/a")
    http.text("https://acme.example/b")
    times = [t for t, _ in net.asked]
    assert http.apart["acme.example"] == 45 and all(b - a >= 45 for a, b in zip(times, times[1:]))


@pytest.mark.parametrize("wait,then", [("120", 360), ("5", 0)])
def test_the_last_retry_after_holds_for_the_companies_next_door(monkeypatch, wait, then):
    c = Clock()
    net = Transport(monkeypatch, lambda url, n: (429, {"Retry-After": wait}, "") if n <= 3 else "{}", c)
    http = ats.Http(retries=2, backoff_s=20, sleep=c.sleep, clock=lambda: c.now)
    with pytest.raises(HTTPError):
        http.json("https://a.wd1.myworkdayjobs.com/x")
    http.json("https://b.wd1.myworkdayjobs.com/x")
    times = [t for t, _ in net.asked]
    assert times[-1] >= then and times[-1] - times[-2] >= 20 and (wait != "120" or times[:3] == [0, 120, 240])


@pytest.mark.parametrize("answer", ["", HTTPError("https://a.example", 404, "", {}, None), HTTPError("https://a.example", 500, "", {}, None)])
def test_two_threads_never_ask_for_the_same_rules_at_once(answer):
    now, most, asked = [0], [0], []

    class Http(ats.Http):
        def open(self, url, **kw):
            now[0] += 1
            most[0] = max(most[0], now[0])
            asked.append(url)
            time.sleep(0.03)
            now[0] -= 1
            if isinstance(answer, Exception):
                raise answer
            return url, answer
    http = Http()

    def go():
        try:
            http.obey("https://careers.acme.example/us/en/")
        except HTTPError:
            pass
    threads = [threading.Thread(target=go) for _ in range(4)]
    [t.start() for t in threads]
    [t.join() for t in threads]
    failed = isinstance(answer, HTTPError) and answer.code == 500
    assert most == [1] and len(asked) == (4 if failed else 1)


def test_a_thread_that_is_stopped_while_it_reads_the_rules_leaves_them_free():
    class Http(ats.Http):
        stopped = True

        def open(self, url, **kw):
            if self.stopped:
                raise cancel.Cancelled
            return url, "User-agent: *\nDisallow: /x"
    http = Http()
    with pytest.raises(cancel.Cancelled):
        http.obey("https://acme.example/")
    http.stopped = False
    with pytest.raises(RobotsRefused):
        http.obey("https://acme.example/x")


# ---------------------------------------------------------------- P1-6: the directory from its sources
def test_the_career_sites_of_the_directory_have_a_source_of_their_own(tmp_path):
    """The collected list calls these 26 "other"; docs/directory-sites.csv says which site is read, and how. It also has the right name for one board."""
    source = Path(__file__).parents[1] / "docs" / "directory-sites.csv"
    want = [e for e in directory.load() if e["ats"] in ats.SITES or e["company"] == "Nomic Bio"]
    out = directory.merge(directory.read_rows(source), tmp_path / "c.json", approved=want)
    assert out["ready"] and not out["differences"] and not out["problems"] and directory.load(tmp_path / "c.json") == want and len(want) == 27
    again = directory.merge(directory.read_rows(source), tmp_path / "c.json", approved=want, dry_run=True)
    assert again["ready"] and again["added"] == 0
    assert directory.merge(directory.read_rows(source)[1:], tmp_path / "d.json", approved=want)["ready"] is False          # still strict


def test_merge_takes_several_files(tmp_path, capsys, monkeypatch):
    from accuratejob import cli
    monkeypatch.setattr(directory, "FILE", tmp_path / "companies.json")
    for n in "ab":
        (tmp_path / f"{n}.csv").write_text(f"company,careers_url,size,confidence\n{n},https://jobs.lever.co/{n}{n}{n},small,verified\n", encoding="utf-8")
    cli.main(["ats", "merge", str(tmp_path / "a.csv"), str(tmp_path / "b.csv")])
    assert "2 added" in capsys.readouterr().out and len(directory.load(tmp_path / "companies.json")) == 2


# ---------------------------------------------------------------- P1-7: Eightfold domains
@pytest.mark.parametrize("host", ["careers.alpha.co.uk", "careers.alpha.com.au", "jobs.alpha.on.ca", "acme.eightfold.ai"])
def test_a_domain_that_cannot_be_read_from_the_address_has_to_be_given(host):
    with pytest.raises(ValueError, match="needs board"):
        ats.Board.from_cfg({"ats": "eightfold", "url": f"https://{host}"})
    assert ats.Board.from_cfg({"ats": "eightfold", "url": f"https://{host}", "board": "alpha.co.uk"}).key == "eightfold:alpha.co.uk"


@pytest.mark.parametrize("host,board", [("careers.acme.com", "acme.com"), ("careers.acme.ca", "acme.ca"), ("careers.hp.com", "hp.com")])
def test_the_usual_domain_is_read_from_the_address(host, board):
    assert ats.Board.from_cfg({"ats": "eightfold", "url": f"https://{host}"}).board == board


def test_two_companies_on_one_board_never_become_one_silently():
    sites = [{"ats": "eightfold", "url": f"https://careers.{n}.co.uk", "company": n} for n in ("alpha", "beta")]
    assert [p["name"] for p in ats.BoardRegistry(sites).problems] == ["alpha", "beta"]
    assert len(ats.BoardRegistry([{**s, "board": f"{s['company']}.co.uk"} for s in sites]).boards) == 2
    reg = ats.BoardRegistry([{"ats": "lever", "board": "x", "company": "Alpha"}, {"ats": "lever", "board": "x", "company": "Beta"}])
    assert len(reg.boards) == 1 and [(p["name"], p["error"]) for p in reg.problems] == [("Beta", "This is the job board of Alpha, which is in the list too")]
    assert not ats.BoardRegistry([{"ats": "lever", "board": "x"}], [{"ats": "lever", "board": "x", "company": "Beta"}]).problems          # your own entry wins, as before


# ---------------------------------------------------------------- P2-1: the address that has to be open
def test_a_site_that_shuts_out_its_first_page_is_left_alone_and_says_which():
    http = Net({"https://jobs.acme.example/robots.txt": "User-agent: *\nDisallow: /\nAllow: /sitemap.xml\nAllow: /job/", "https://jobs.acme.example/sitemap.xml": FEED})
    with pytest.raises(RobotsRefused, match="jobs.acme.example asks programs not to read /[.]"):
        ats.Fetcher(http, title_ok=lambda t: True).fetch(ats.Board.from_cfg(SF))
    assert http.asked == ["https://jobs.acme.example/robots.txt"]
