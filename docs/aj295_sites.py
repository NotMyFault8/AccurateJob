"""Adjacent offline collection and employer checks. Run with the pinned AJ-258/289 fixtures."""
import pytest
import aj258_sites as old
import aj289_sites as prior
from accuratejob import ats

TORONTO = "Toronto, ON, Canada"
MODES = [
    "Hybrid - ad hoc", "Hybrid - variable", "Hybrid (as agreed)", "hybrid (as agreed)",
    "Hybrid (As Agreed)", "Hybrid (No Commute)", "Hybrid (no commute)", "Hybrid (quarterly travel)",
    "Hybrid (Quarterly Travel)", "Hybrid - by arrangement", "Hybrid - twice weekly",
    "On-site - as needed", "Hybrid - flexible scheduling", "Hybrid - on request",
    "Hybrid - subject to approval", "On-site - by agreement",
]
ELSEWHERE = [
    "Hybrid (boston)", "Hybrid (Boston)", "hybrid (boston)", "Hybrid in boston", "Hybrid in Boston",
    "Hybrid - boston office", "Hybrid - boston only", "Hybrid – boston based", "Hybrid - boston (ma)",
    "Hybrid - boston, ma", "Hybrid - boston", "Hybrid (boston, ma)", "Hybrid - based in boston",
    "On-site (new york)", "On-site (New York)", "Hybrid: boston", "Hybrid - bOSTON",
]


@pytest.mark.parametrize("label", MODES + ELSEWHERE)
def test_toronto(tmp_path, label):
    job = dict(id=1, title="Data Analyst", absolute_url="https://boards.greenhouse.io/acme/jobs/1",
               content="You write SQL.", location={"name": label}, offices=[{"name": TORONTO}])
    net = old.FakeHttp({"https://boards-api.greenhouse.io/v1/boards/acme/jobs?content=true": {"jobs": [job]}})
    reg = ats.BoardRegistry([], [{"ats": "greenhouse", "company": "Acme", "board": "acme"}])
    fetcher = ats.Fetcher(net, title_ok=lambda t: True, locations_any=old.PLACES)
    _, (batch,), raw, jobs = old.saved(reg, fetcher, tmp_path)
    print(label, batch["status"], raw, [j.location for j in jobs])
    if label in MODES:
        assert (batch["status"], raw, len(jobs)) == ("ok", 1, 1) and TORONTO in jobs[0].location
    else:
        assert (batch["status"], raw, len(jobs)) == ("empty", 0, 0)


@pytest.mark.parametrize("says,warn", [
    *((s, True) for s in (
        "Your employer will be WEBTOON regardless of location.",
        "Your employer will be WEBTOON even if you support Wattpad.",
        "Your employer will be WEBTOON only.", "Your employer will be WEBTOON for this role.",
        "Your employer will be WEBTOON. You will support Wattpad.",
        "You will be employed by WEBTOON exclusively.", "You will be employed by WEBTOON remotely.",
        "You will be hired directly by WEBTOON. The project supports Wattpad.",
        "Your employer of record is WEBTOON.", "Your legal employer will be WEBTOON. You work with Wattpad.")),
    *((s, False) for s in (
        "You will join Slack as an administrator of the project channel.",
        "You will join Slack as a workspace administrator.",
        "You will join Slack as an administrator for our private project workspace.",
        "Your employer will be Wattpad. You will be paid through Stripe.",
        "Your employer will be Wattpad. You will be paid through PayPal.", "You will be paid through PayPal.")),
])
def test_letter(tmp_path, says, warn):
    prior.test_letter(tmp_path, says, warn)


@pytest.mark.parametrize("name,url,allowed", [
    *((n, old.SUPER, False) for n in (
        "Super.com+Canada", "Super.com+CA", "Super.com&CA", "Super.com.&Canada", "Super.com.+Canada",
        "Super.com+Ontario", "Super.com&Canadian", "Super.com+ Canada", "Super.com.(Canada)",
        "Super.com Inc.+Canada", "Super.com+Toronto", "Super.com+ Canada (Toronto)")),
    *((n, old.SOLACE, False) for n in (
        "Solace&CA", "Solace+CA", "Solace&Canadian Software", "Solace.&Canadian Software",
        "Solace+Toronto", "Solace+加拿大软件")),
    ("Solace（医疗导航）", old.SOLACE, True),
    ("Super Technologies", old.SUPER, True),
    ("Super.com+Ontario", "https://jobs.ashbyhq.com/supercom", True),
])
def test_name(tmp_path, name, url, allowed):
    result = old.directory.merge([old.row(name, url)], tmp_path / "none.json", dry_run=True)
    assert (result["added"], result["ready"]) == (int(allowed), allowed)
