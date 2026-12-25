"""Jobs come from confirmed company career pages only. LinkedIn, Indeed and other job sites are never asked, whatever leads there."""
import json
import re
import socket
import threading
import tomllib
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import pytest
import yaml

from accuratejob import ats as A
from accuratejob import discovery
from accuratejob.config import Settings
from accuratejob.identity import PageVisitor, WebResolver, is_job_site
from accuratejob.postings import UNKNOWN, check_posting

ROOT = Path(__file__).resolve().parents[1]
JOB_SITE_LINKS = ["https://www.linkedin.com/jobs/view/1", "https://ca.linkedin.com/jobs/view/1", "https://lnkd.in/abc", "https://linkedin.cn/x",
                  "https://ca.indeed.com/viewjob?jk=1", "https://indeed.co.uk/viewjob?jk=1", "HTTPS://WWW.INDEED.COM./rc/clk?jk=1",
                  "https://%6cinkedin.com/jobs/view/1", "https://user@www.indeed.com:443/viewjob?jk=1", "https://www.glassdoor.ca/job/1"]


class Fake:
    """Answers everything, so that only the code under test can refuse."""

    def __init__(self, page="<html></html>"):
        self.asked, self.html = [], page

    def text(self, url, **_):
        self.asked.append(url)
        return self.html

    def obey(self, url):
        pass

    def page(self, url):
        return url, self.text(url)

    def json(self, url, body=None, **_):
        self.asked.append(url)
        return {}


@pytest.fixture
def network(monkeypatch):
    """Every host a real connection is opened to; only this computer answers."""
    asked, real = [], socket.getaddrinfo
    for name in ("http_proxy", "https_proxy", "all_proxy", "HTTP_PROXY", "HTTPS_PROXY", "ALL_PROXY"):
        monkeypatch.delenv(name, raising=False)

    def look(host, *a, **k):
        asked.append(host)
        if host != "127.0.0.1":
            raise OSError("offline")
        return real(host, *a, **k)
    monkeypatch.setattr(socket, "getaddrinfo", look)
    return asked


@pytest.fixture
def redirects():
    """GET /?to=URL on this computer → 302 to URL; /hop?to=URL needs one more step on this computer."""
    class H(BaseHTTPRequestHandler):
        def do_GET(self):
            to = self.path.split("to=", 1)[-1]
            self.send_response(302 if "to=" in self.path else 200)
            self.send_header("Location", f"/?to={to}" if self.path.startswith("/hop") else to)
            self.send_header("Content-Length", "2")
            self.end_headers()
            self.wfile.write(b"ok")

        def log_message(self, *_):
            pass
    server = ThreadingHTTPServer(("127.0.0.1", 0), H)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{server.server_port}"
    server.shutdown()
    server.server_close()


def test_which_links_are_job_sites():
    assert all(is_job_site(u) for u in JOB_SITE_LINKS)
    for fine in ("https://boards.greenhouse.io/indeed/jobs/1", "https://indeed.wd5.myworkdayjobs.com/Careers", "https://careers.monsterenergy.com/jobs",
                 "https://acme.example/jobs?source=linkedin.com", "https://notlinkedin.com/x", "https://indeed.jobs.personio.de/job/1", "", "x"):
        assert not is_job_site(fine), fine


@pytest.mark.parametrize("url", JOB_SITE_LINKS)
def test_no_request_is_ever_sent_to_a_job_site(url, network):
    http = A.Http(min_interval_s=0, retries=2, sleep=lambda s: pytest.fail("no retry"))
    for ask in (http.open, http.text, http.page, http.json, http.request):
        with pytest.raises(A.JobSiteRefused):
            ask(url)
    assert network == [] and http.requests == 0


@pytest.mark.parametrize("start", ["/?to=", "/hop?to="])
@pytest.mark.parametrize("url", ["http://www.linkedin.com/jobs/view/1", "https://ca.indeed.com/viewjob?jk=1", "//www.linkedin.com/jobs/view/1"])
def test_a_redirect_to_a_job_site_is_not_followed(start, url, network, redirects, monkeypatch):
    monkeypatch.setattr(A, "refuse_private", lambda u: None)            # the test site is on this computer
    monkeypatch.setattr(A, "_is_public", lambda address: True)
    http = A.Http(min_interval_s=0, sleep=lambda s: None)
    with pytest.raises(A.JobSiteRefused):
        http.page(redirects + start + url)
    assert set(network) == {"127.0.0.1"}
    assert PageVisitor(http)(redirects + start + url) is None and set(network) == {"127.0.0.1"}
    assert http.page(redirects + "/hop?to=/fine") == (redirects + "/fine", "ok")                # other redirects still work


@pytest.mark.parametrize("url", JOB_SITE_LINKS)
def test_a_pasted_job_site_link_is_refused_before_any_visit(url):
    http = Fake()
    rows, errors = A.fetch_job_urls([url], http)
    assert rows == [] and http.asked == [] and "employer" in errors[0]["error"]


def test_a_company_page_does_not_lead_to_a_job_site():
    http = Fake('<a href="https://www.linkedin.com/jobs/view/1">x</a><a href="https://acme.example/jobs/1">y</a><a href="//ca.indeed.com/jobs/2">z</a>')
    A.Fetcher(http, title_ok=lambda t: True).fetch(A.Board("jsonld", url="https://acme.example/careers"))
    assert http.asked == ["https://acme.example/careers", "https://acme.example/jobs/1"]
    for spec in ({"url": "https://www.linkedin.com/company/acme/jobs"}, {"urls": ["https://acme.example/jobs/1", "https://ca.indeed.com/viewjob?jk=1"]}):
        with pytest.raises(ValueError, match="Job sites"):
            A.Board.from_cfg({"ats": "jsonld", **spec})


def test_old_jobs_from_job_sites_are_compared_without_visiting_them():
    http = Fake()
    visit = PageVisitor(http)
    assert all(visit(u) is None for u in JOB_SITE_LINKS) and http.asked == []
    assert check_posting(JOB_SITE_LINKS, http) == (UNKNOWN, "") and http.asked == []
    resolver = WebResolver(max_fetches=1, fetch=visit)
    resolver.visit(JOB_SITE_LINKS[0])
    assert resolver.left == 1                                                                   # and they don't use up the visits


def old_settings(tmp_path, **ats):
    raw = {"discovery": {"sites": ["indeed", "linkedin"], "searches": [{"term": "data analyst", "location": "Canada"}], "hours_old": 24,
                         "proxies_env": "JOBSPY_PROXIES", "rate_limit": {"linkedin": {"max_searches": 2}}},
           "ats": {"enabled": True, "directory": False, "auto_discover": True, "boards": [{"ats": "lever", "board": "acme"}], **ats},
           "paths": {"output_dir": "out"}}
    return Settings(raw, root=tmp_path)


def test_a_run_with_old_settings_reads_company_pages_and_says_so(tmp_path, monkeypatch):
    asked = []

    def answer(self, url, **_):
        asked.append(url)
        return url, json.dumps([{"id": "1", "text": "Data Analyst", "hostedUrl": "https://jobs.lever.co/acme/1", "descriptionPlain": "SQL " * 60}])
    monkeypatch.setattr(A.Http, "open", answer)
    state = tmp_path / "output/state/ats_boards.json"
    state.parent.mkdir(parents=True)
    state.write_text(json.dumps({"boards": [{"ats": "ashby", "board": "found"}, {"ats": "lever", "board": "ACME"},
                                            {"ats": "jsonld", "url": "https://www.linkedin.com/jobs"}]}))
    jobs, path = discovery.collect(old_settings(tmp_path))
    manifest = json.loads((path / "manifest.json").read_text())
    assert asked == ["https://api.lever.co/v0/postings/acme?mode=json"] and len(jobs) == 1
    assert "indeed, linkedin" in manifest["notices"][0] and "1 companies found earlier" in manifest["notices"][1]
    with pytest.raises(ValueError, match="turned off"):
        discovery.collect(old_settings(tmp_path, enabled=False))
    with pytest.raises(ValueError, match="No companies"):
        discovery.collect(old_settings(tmp_path, boards=[]))


def test_history_from_job_sites_can_still_be_replayed(tmp_path):
    rows = [{"site": "indeed", "title": "Data Analyst", "company": "Acme", "description": "SQL " * 60, "job_url": "https://ca.indeed.com/viewjob?jk=1"}]
    (tmp_path / "old.json").write_text(json.dumps(rows))
    jobs, _ = discovery.collect(old_settings(tmp_path), sample=tmp_path / "old.json")
    assert [j.site for j in jobs] == ["indeed"]


def test_no_scraper_is_left_in_the_project():
    project = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))["project"]
    everything = json.dumps([project["dependencies"], project["optional-dependencies"]]).lower()
    assert "jobspy" not in everything and {"beautifulsoup4", "certifi"} <= {re.split(r"[<>=]", d)[0] for d in project["dependencies"]}
    lock = (ROOT / "uv.lock").read_text(encoding="utf-8").lower()
    assert "jobspy" not in lock and "tls-client" not in lock
    for f in [*(ROOT / "src").rglob("*.py"), *(ROOT / "scripts").rglob("*.py"), ROOT / ".github/workflows/ci.yml"]:
        assert not re.search(r"\bjobspy\b|\btls_client\b|--extra scrape", f.read_text(encoding="utf-8")), f
    shipped = yaml.safe_load((ROOT / "config/settings.yaml").read_text(encoding="utf-8"))
    assert "discovery" not in shipped and "auto_discover" not in shipped["ats"] and shipped["ats"]["enabled"] and shipped["ats"]["directory"]
