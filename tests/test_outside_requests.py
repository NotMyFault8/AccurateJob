"""Where the program may connect to, and its version number (AJ-075)."""
import re
import tomllib
import urllib.request
from pathlib import Path

import pytest

from accuratejob import __version__, ats
from accuratejob.identity import PageVisitor

ROOT = Path(__file__).resolve().parents[1]
INSIDE = ["file:///etc/passwd", "FILE:///etc/passwd", "ftp://example.com/x", "data:text/html,x", "http://localhost:11434/api/tags", "http://127.0.0.1/", "http://127.1/",
          "http://0x7f.0.0.1/", "http://2130706433/", "http://[::1]/", "http://[::ffff:127.0.0.1]/", "http://10.0.0.5/jobs/1", "http://192.168.1.1/", "http://169.254.169.254/latest/meta-data", "http://0.0.0.0/",
          "http://printer.local/", "http://router/", "http://app.localhost./", "https:///jobs/1"]


@pytest.fixture
def opened(monkeypatch):
    seen = []
    monkeypatch.setattr(urllib.request.OpenerDirector, "open", lambda self, req, *a, **k: seen.append(req.full_url))
    return seen


@pytest.mark.parametrize("url", INSIDE)
def test_links_on_a_page_never_open_files_or_this_network(url, opened):
    with pytest.raises(ValueError, match="Only public"):
        ats.Http(min_interval_s=0).open(url)
    with pytest.raises(ValueError, match="Only public"):
        ats._Redirects().redirect_request(urllib.request.Request("https://acme.example.com/jobs/1"), None, 302, "Found", {}, url)
    assert PageVisitor()(url) is None and opened == []


@pytest.mark.parametrize("url", ["https://boards-api.greenhouse.io/v1/boards/acme/jobs", "http://careers.acme.com:8080/jobs", "https://8.8.8.8/jobs", "https://jobs.3m.com/x", "https://acme.wd3.myworkdayjobs.com/Careers"])
def test_public_pages_are_read(url):
    ats.refuse_private(url)


def test_a_company_page_cannot_make_it_read_a_file(tmp_path):
    secret = tmp_path / "jobs" / "secret.html"
    secret.parent.mkdir()
    secret.write_text('<script type="application/ld+json">{"@type": "JobPosting", "title": "Data Analyst", "description": "private"}</script>', encoding="utf-8")

    class Page(ats.Http):
        def open(self, url, **options):
            return (url, f'<a href="{secret.as_uri()}">Data Analyst</a>') if url == "https://acme.example.com/careers" else super().open(url, **options)
    assert ats.Fetcher(Page(min_interval_s=0), title_ok=lambda t: True).jsonld(ats.Board("jsonld", url="https://acme.example.com/careers")) == []


def test_one_version_number_everywhere():
    assert tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))["project"]["version"] == __version__
    locked = next(p for p in tomllib.loads((ROOT / "uv.lock").read_text(encoding="utf-8"))["package"] if p["name"] == "accuratejob")
    assert locked["version"] == __version__ and f"/{__version__} " in ats.USER_AGENT
    for name in ("CHANGELOG.md", "CHANGELOG.zh-CN.md"):
        assert re.search(r"^## ([\d.]+)", (ROOT / name).read_text(encoding="utf-8"), re.M)[1] == __version__
