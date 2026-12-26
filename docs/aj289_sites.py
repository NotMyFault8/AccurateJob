"""Offline adjacent cases using the AJ-258 crawl, letter and import fixtures."""
import pytest
import aj258_sites as old
from test_aj207_sites import PLACES, ld, phenom

from accuratejob import ats, directory


@pytest.mark.parametrize("label,office,want", [
    *((s, "B", s) for s in ("Hybrid - toronto", "Hybrid – toronto, on", "Hybrid - toronto, canada",
                            "Hybrid - canada", "On-site - vancouver", "Hybrid / canada",
                            "Hybrid – Toronto", "hybrid - toronto", "Hybrid - remote")),
    *((s, "T", "") for s in ("Hybrid - boston", "Hybrid – new york", "Onsite - boston, ma",
                             "Hybrid – Boston", "hybrid - boston")),
    *((s, "T", "Toronto, ON, Canada") for s in (
        "Hybrid (Some Travel)", "Hybrid (some travel)", "Hybrid (3 Days Per Wk)",
        "Hybrid (Partially Onsite)", "Hybrid (Occasional Travel)", "Hybrid (No Travel)",
        "Hybrid (3 Days Per Week)", "Hybrid (Mon–Fri)")),
    ("Hybrid (Some Travel)", "B", ""),
])
def test_label(tmp_path, label, office, want):
    names = {"T": "Toronto, ON, Canada", "B": "Boston, MA"}
    job = dict(id=1, title="Data Analyst", absolute_url="https://boards.greenhouse.io/acme/jobs/1",
               content="You write SQL.", location={"name": label}, offices=[{"name": names[office]}])
    net = old.FakeHttp({"https://boards-api.greenhouse.io/v1/boards/acme/jobs?content=true": {"jobs": [job]}})
    reg = ats.BoardRegistry([], [{"ats": "greenhouse", "company": "Acme", "board": "acme"}])
    fetcher = ats.Fetcher(net, title_ok=lambda t: True, locations_any=PLACES)
    _, (batch,), raw, jobs = old.saved(reg, fetcher, tmp_path)
    print(label, office, batch["status"], raw, [j.location for j in jobs])
    assert (batch["status"], raw, [j.location for j in jobs]) == (
        ("ok", 1, [want]) if want else ("empty", 0, []))


@pytest.mark.parametrize("says,warn", [
    *((s, True) for s in (
        "Your employer will be WEBTOON. You will support Wattpad.",
        "Your employer will be WEBTOON. The project supports Wattpad.",
        "Your employer will be WEBTOON for this position.",
        "Your employer will be WEBTOON throughout the contract.",
        "Your employer: WEBTOON.", "You will be hired by WEBTOON to support Wattpad.",
        "You will be employed by WEBTOON on a full-time basis.",
        "WEBTOON will hire you. The project supports Wattpad.",
        "You will be working for WEBTOON from Toronto.",
        "Your legal employer is WEBTOON.", "WEBTOON will directly employ you.")),
    *((s, False) for s in (
        "You will join Slack as a member of the project team channel.",
        "You will join Slack as an administrator of the project channel.",
        "We need you to join Slack as the project channel administrator.",
        "Your employer will be Wattpad.", "You will join Slack channels as needed.")),
])
def test_letter(tmp_path, says, warn):
    (job,), net = old.lever(says + " You analyze data with SQL.")
    _, out = old.letter_for(tmp_path, job)
    assert len(net.calls) == 1
    print(says, job.get("employer_unsure"), out.text.splitlines()[:4], out.check.problems)
    if warn:
        assert "role at Wattpad" not in out.text or (
            out.needs_review and any("the employer may be WEBTOON" in s for s in out.check.problems))
    else:
        assert not job.get("employer_unsure")


@pytest.mark.parametrize("name,url,allowed", [
    *((n, old.SUPER, False) for n in ("Super.com+Canada", "Super.com&Canada", "Super.com+ Canada",
                                     "Super.com. (Canada)", "Super.com.", "Super.com Inc. (Canada)",
                                     "Super.com™ (Canada)", "Super.com +Canada")),
    *((n, old.SOLACE, False) for n in ("Solace. (Canadian software)", "Solace+Canadian software",
                                      "Solace&Canadian Software", "Solace (Canadian software)")),
    ("Solace (医疗导航)", old.SOLACE, True), ("Super Technologies", old.SUPER, True),
    ("Super.com+Canada", "https://jobs.ashbyhq.com/supercom", True),
])
def test_board(tmp_path, name, url, allowed):
    old.test_import(tmp_path, name, url, allowed)


@pytest.mark.parametrize("listed", ["Calgary", "Calgary, AB", "Calgary, Alberta"])
@pytest.mark.parametrize("places", [PLACES, ["canada"]])
def test_detail(listed, places):
    jobs, net = phenom(listed, ld([("Calgary", "AB", "Canada")]), places=places)
    assert len(net.asked) == 2 and [j["location"] for j in jobs] == ["Calgary, AB, Canada"]


def test_personal_board():
    assert ats.Board.from_cfg(dict(ats="smartrecruiters", board="Example")).ats == "smartrecruiters"
    assert not any(r["ats"] == "smartrecruiters" for r in directory.load())
