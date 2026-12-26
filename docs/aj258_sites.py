"""Run explicitly with pytest and PYTHONPATH=src:tests. All network responses are fixtures."""
import json
import subprocess
from collections import Counter
from pathlib import Path

import pytest
from test_aj200_app import letter_for
from test_aj207_sites import GOOD, PLACES, eightfold, saved
from test_aj227 import row
from test_aj235 import lever
from test_extensions import FakeHttp

from accuratejob import ats, directory, pipeline
from accuratejob.config import load_settings
from accuratejob.discovery import _unread


@pytest.mark.parametrize("label,offices,expected", [
    ("Canada - Multiple Locations", "H", True), ("Toronto, ON (Multiple Locations)", "B", True),
    ("Remote - Multiple Locations", "H", True), ("Multiple Locations", "BT", True),
    ("Multiple Locations", "TB", True), ("Multiple Locations", "B", False),
    ("Hybrid / On-site", "B", False), ("Boston, MA", "T", False),
    ("Boston, MA (Hybrid / On-site)", "T", False),
    *((s, "T", True) for s in (
        "Hybrid / On-site", "Hybrid or On-site", "Hybrid", "Hybrid (3 days per week)",
        "Hybrid / On-site only", "On-site only", "Hybrid / On‑site", "Hybrid or In‑person",
        "Hybrid (3 days in office required)", "Hybrid (3x/week)", "Hybrid work environment",
        "Hybrid / On-site (preferred)", "Hybrid (2 days onsite, 3 WFH)",
        "Hybrid (3 days per week in office, 2 from home)", "Hybrid (3 days per week on campus)", "In office only",
    )),
])
def test_location(tmp_path, label, offices, expected):
    names = dict(T="Toronto, ON, Canada", B="Boston, MA", H="HQ")
    job = dict(id=1, title="Data Analyst", absolute_url="https://boards.greenhouse.io/acme/jobs/1",
               content="You write SQL.", location={"name": label}, offices=[{"name": names[c]} for c in offices])
    net = FakeHttp({"https://boards-api.greenhouse.io/v1/boards/acme/jobs?content=true": {"jobs": [job]}})
    reg = ats.BoardRegistry([], [{"ats": "greenhouse", "company": "Acme", "board": "acme"}])
    _, (batch,), raw, jobs = saved(reg, ats.Fetcher(net, title_ok=lambda t: True, locations_any=PLACES), tmp_path)
    assert (batch["status"], raw, len(jobs)) == (("ok", 1, 1) if expected else ("empty", 0, 0))
    if expected:
        assert (label if "Multiple Locations" in label and label != "Multiple Locations" else names["T"]) in jobs[0].location


@pytest.mark.parametrize("change,ok", [
    (None, False), ({"id": True}, False), ({"locations": [None]}, False),
    ({"locations": [None, "Toronto, Canada"]}, True), ({"postedTs": 10**25}, True), ({"postedTs": 10**400}, True),
])
def test_position(tmp_path, change, ok):
    f, net, reg = eightfold({1: GOOD, 2: GOOD, 3: GOOD})
    url = next(iter(net.pages))
    page = json.loads(net.pages[url])
    pos = page["data"]["positions"][1]
    if change is None:
        pos.pop("id")
    else:
        pos.update(change)
    net.pages[url] = json.dumps(page)
    _, (batch,), raw, jobs = saved(reg, f, tmp_path)
    assert (batch["status"], raw, len(jobs), len(net.asked)) == (("ok", 3, 3, 4) if ok else ("partial", 2, 2, 3))
    assert {j.url.rsplit("/", 1)[1].split("?")[0] for j in jobs} == ({"1", "2", "3"} if ok else {"1", "3"})


@pytest.mark.parametrize("says,warn", [
    ("Join WEBTOON as a Data Analyst.", True), ("At WEBTOON, the Data Analyst writes SQL.", True),
    ("You will join WEBTOON as a Data Analyst.", True), ("WEBTOON is looking to hire a Data Analyst.", True),
    ("You will join WEBTOON as Data Analyst.", True), ("You will join WEBTOON in the role of Data Analyst.", True),
    ("You will join WEBTOON full-time as a Data Analyst.", True), ("Your employer will be WEBTOON.", True),
    ("WEBTOON will hire a Data Analyst.", True), ("WEBTOON is looking to hire a Data Analyst for its Wattpad integration.", True),
    ("We need you to join Slack as a member of the project channel.", False), ("You will join Slack channels as needed.", False),
])
def test_employer(tmp_path, says, warn):
    (found,), net = lever(says + " You analyze data with SQL.")
    _, out = letter_for(tmp_path, found)
    assert len(net.calls) == 1
    if warn:
        assert "role at Wattpad" not in out.text or (
            out.needs_review and any("the employer may be WEBTOON" in s for s in out.check.problems)
        )
    else:
        assert not found.get("employer_unsure")


SUPER = "https://boards.greenhouse.io/super"
SOLACE = "https://jobs.ashbyhq.com/solace"


@pytest.mark.parametrize("name,url,allowed", [
    *((n, SUPER, False) for n in ("Super.com—Canada", "Super.com/Canada", "Super.com – Canada", "Super.com (Canada) (Canada)",
                                 "Super.com @ Canada", "Super.com ‧ Canada", "Super.com ∙ Canada", "Super.com » Canada")),
    *((n, SOLACE, False) for n in ("Solace/Canadian software", "Solace（加拿大软件）（加拿大）", "Solace ‧ Canadian software", "Solace〈加拿大软件〉")),
    ("Solace（医疗导航）", SOLACE, True), ("Ritual（加密 AI）", "https://boards.greenhouse.io/ritual", True),
    ("Example", "https://jobs.smartrecruiters.com/Example", False),
])
def test_import(tmp_path, name, url, allowed):
    res = directory.merge([row(name, url)], tmp_path / "none.json", dry_run=True)
    assert (res["added"], res["ready"]) == (int(allowed), allowed)


def test_directory(tmp_path):
    raw = tmp_path / "input.csv"
    raw.write_bytes(subprocess.check_output(["git", "show", "0b4c90a:company-directory.csv"]))
    first = directory.read_rows(raw)
    extra = directory.read_rows(Path("docs/directory-sites.csv"))
    path = tmp_path / "rebuilt.json"
    result = directory.merge(first + extra, path, approved=directory.load())
    assert (len(first), len(extra), len(result["problems"])) == (1710, 26, 234)
    assert result["ready"] and not result["differences"] and path.read_bytes() == directory.FILE.read_bytes()
    assert result["sizes"] == dict(large=186, medium=489, small=827)
    reg = ats.BoardRegistry([], directory.load())
    assert not reg.problems and len(reg.boards) == 1502
    for n in range(1503):
        out = _unread(reg, {k: -1 if i < n else 0 for i, k in enumerate(reg.boards)})
        if n == 0:
            assert not out
        else:
            assert len(out) == 1 and f"{n} of the 1502 companies" in out[0] and out[0].startswith("Many") == (n > 150)


def test_summary(tmp_path, monkeypatch):
    seen = []

    def read(self, b):
        seen.append(b.company)
        if len(seen) <= 84:
            raise ValueError("no answer")
        found = ats.Found()
        if len(seen) == 85:
            found.append(ats.row(site=b.ats, board=b.board, company=b.company, title="Data Analyst",
                                 location="Toronto, ON", url="https://acme.example/1", description="You write SQL."))
            found.missed = [ValueError("one page")]
        return found

    monkeypatch.setattr(ats.Fetcher, "fetch", read)
    settings = load_settings(Path("samples/demo_settings.yaml"))
    settings.raw["paths"].update(output_dir=str(tmp_path), db_path=str(tmp_path / "jobs.sqlite"))
    settings.raw.update(ats=dict(enabled=True, directory=True, companies_at_once=1), queue=dict(check_open=False))
    summary = pipeline.run(settings, offline=True, tailor=False)
    manifest = json.loads((Path(summary["bronze_run"]) / "manifest.json").read_text())
    assert Counter(s for b in manifest["coverage"].values() for s in b["search_statuses"]) == dict(error=84, partial=1, empty=1417)
    for msg in (" ".join(manifest["notices"]), summary["discovery_notice"]):
        assert "84 of the 1502 companies" in msg and seen[84] in msg.split("only in part")[1]
