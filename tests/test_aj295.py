"""What the AJ-295 review of 0966537 found: each case failed there, or guards what a repair must not break. No network, no model."""
import errno
import json
from pathlib import Path

import pytest
import test_aj258 as before
from test_aj200_app import letter_for
from test_aj207_sites import Clock, Transport
from test_aj212 import CHECKERS, P, holds
from test_aj227 import greenhouse, row
from test_aj249 import BOSTON, TORONTO, lever
from test_aj258 import GH, LEVER, SOLACE, SUPER, in_an_answer, one_run, table
from test_eligibility import experience, look

from accuratejob import ats, directory

# ---------------------------------------------------------------- years of experience: the 119 replays of the review
REPLAYS = [(r["id"], r["text"], r["acceptable"].split("|"), tuple(int(r[k]) if r[k] else None for k in ("required", "uncertain"))) for r in table("aj295_filters.csv")]


@pytest.mark.parametrize("n,text,fine,years", REPLAYS, ids=[r[0] for r in REPLAYS])
def test_the_replays_of_the_review(n, text, fine, years):
    assert len(REPLAYS) == 119 and look(text)[1] in fine and experience(text) == years


# ---------------------------------------------------------------- the 96 file cases of the review, in the letter (Markdown, Word, PDF) and in an answer
FILES = [(r["id"], r["source"], r["sentence"], r["target"]) for r in table("aj295_files.csv")]


@pytest.mark.parametrize("mode", CHECKERS)
@pytest.mark.parametrize("n,source,sentence,target", FILES, ids=[r[0] for r in FILES])
def test_what_reaches_the_files(tmp_path, monkeypatch, n, source, sentence, target, mode):
    assert len(FILES) == 96
    monkeypatch.setattr(before, "FILES", range(80))           # the count the shared test expects of its own table
    before.test_what_reaches_the_files(tmp_path, monkeypatch, n, source, sentence, target, mode)


# ---------------------------------------------------------------- the misses that the handoff of AJ-291 still named, and what must stay beside them
TWISTED = [
    ("Built dashboards modeled on those for finance.", ["I built dashboards for finance."]),
    ("Wrote a report on a workshop on fraud.", ["I wrote a report on fraud."]),
    ("Analyzed churn using a course dataset from a bank.", ["I analyzed churn at a bank."]),
]
SAME = [
    ("Managed a team of two interns.", ["I managed two interns.", "I managed a team of two interns."]),
    ("Cleaned thousands of survey records.", ["I cleaned survey records."]),
    ("Reviewed SQL queries written by interns.", ["I reviewed SQL queries."]),
    ("Built dashboards for the pricing team.", ["I built pricing dashboards.", "I built dashboards."]),
    ("Trained a model for fraud detection.", ["I trained the fraud detection model.", "I trained a model for fraud detection."]),
    ("Built a dashboard to track sales team attendance.", ["I built a sales team attendance dashboard."]),
    ("Wrote a report on a workshop on fraud.", ["I wrote a report.", "I wrote a report on a workshop."]),
]


@pytest.mark.parametrize("claim,source", [(c, s) for s, claims in TWISTED for c in claims])
def test_it_is_not_what_the_source_says(claim, source):
    assert not holds(claim, [source, P]) and not in_an_answer(claim, source)


@pytest.mark.parametrize("claim,source", [(c, s) for s, claims in SAME for c in claims])
def test_it_is_what_the_source_says(claim, source):
    assert holds(claim, [source, P]) and in_an_answer(claim, source)


# ---------------------------------------------------------------- places
@pytest.mark.parametrize("label", ["Hybrid - ad hoc", "Hybrid - variable", "Hybrid (as agreed)", "hybrid (as agreed)", "Hybrid (As Agreed)", "Hybrid (No Commute)", "Hybrid (no commute)", "Hybrid (quarterly travel)", "Hybrid (Quarterly Travel)", "Hybrid - by arrangement",
                                   "Hybrid - twice weekly", "On-site - as needed", "Hybrid - flexible scheduling", "Hybrid - on request", "Hybrid - subject to approval", "On-site - by agreement"])
def test_a_label_about_how_you_work_leaves_the_place_to_the_offices(label):
    assert greenhouse(label, [TORONTO]) == ["Toronto, ON, Canada"] and greenhouse(label, [BOSTON]) == []


@pytest.mark.parametrize("label", ["Hybrid (boston)", "Hybrid (Boston)", "hybrid (boston)", "Hybrid in boston", "Hybrid in Boston", "Hybrid - boston office", "Hybrid - boston only", "Hybrid \u2013 boston based", "Hybrid - boston (ma)", "Hybrid - boston, ma", "Hybrid - boston",
                                   "Hybrid (boston, ma)", "Hybrid - based in boston", "On-site (new york)", "On-site (New York)", "Hybrid: boston", "Hybrid - bOSTON"])
def test_a_city_counts_more_than_the_offices_however_it_is_written(label):
    assert greenhouse(label, [TORONTO]) == []


# ---------------------------------------------------------------- whose job it is
@pytest.mark.parametrize("says", ["Your employer will be WEBTOON regardless of location.", "Your employer will be WEBTOON even if you support Wattpad.", "Your employer will be WEBTOON only.", "You will be employed by WEBTOON exclusively.", "You will be employed by WEBTOON remotely.",
                                  "You will be hired directly by WEBTOON. The project supports Wattpad.", "Your employer of record is WEBTOON.", "Your legal employer will be WEBTOON. You work with Wattpad.", "You will be paid by WEBTOON."])
def test_another_company_that_hires_is_asked_about(tmp_path, says):
    found = lever(says + " You analyze data with SQL.")
    _, out = letter_for(tmp_path, found)
    assert found["employer_unsure"] == "WEBTOON" and out.needs_review and any("the employer may be WEBTOON" in p for p in out.check.problems)


@pytest.mark.parametrize("says", ["You will be paid through PayPal.", "Your employer will be Wattpad. You will be paid through Stripe.", "You will join Slack as a workspace administrator."])
def test_how_the_pay_arrives_names_no_employer(says):
    assert "employer_unsure" not in lever(says + " You analyze data with SQL.")


# ---------------------------------------------------------------- companies of the same name
@pytest.mark.parametrize("company,url,ok", [
    *((n, SUPER, False) for n in ("Super.com+CA", "Super.com&CA", "Super.com.&Canada", "Super.com.+Canada", "Super.com+Ontario", "Super.com Inc.+Canada", "Super.com+Toronto", "Super.com+ Canada (Toronto)")),
    *((n, SOLACE, False) for n in ("Solace&CA", "Solace+CA", "Solace.&Canadian Software", "Solace+Toronto", "Solace+加拿大软件")),
    ("Solace（医疗导航）", SOLACE, True), ("Super Technologies", SUPER, True), ("Super.com+Ontario", "https://jobs.ashbyhq.com/supercom", True)])
def test_a_place_behind_a_sign_opens_no_board(tmp_path, company, url, ok):
    got = directory.merge([row(company, url)], tmp_path / "none.json", dry_run=True)
    assert (got["added"], got["ready"]) == ((1, True) if ok else (0, False))


# ---------------------------------------------------------------- "come back later"
@pytest.fixture(autouse=True)
def nothing_asked():
    ats._ASKED.clear()
    yield
    ats._ASKED.clear()


@pytest.mark.parametrize("beside", [False, True], ids=["in the file", "in a note"])
def test_half_a_second_more_is_more(tmp_path, monkeypatch, beside):
    """Another run was told the same hour half a second later. That is the time that counts, and an answer before it must not take it away."""
    file, c = tmp_path / "waits.json", Clock()
    monkeypatch.setattr(ats.time, "time", lambda: c.now + .75)
    net = Transport(monkeypatch, lambda url, n: (429, {"Retry-After": "3600"}, "") if n == 1 else "{}", c)
    http = ats.Http(sleep=c.sleep, clock=lambda: c.now, waits=file)
    with pytest.raises(ats.NotNow):
        http.json(GH)
    later = json.dumps({"boards-api.greenhouse.io": 3601.25})
    (tmp_path / ".waits.json.other.note" if beside else file).write_text(later)
    c.now = 3600
    with pytest.raises(ats.NotNow):
        http.json(GH)
    assert len(net.asked) == 1 and any(json.loads(p.read_text()) == json.loads(later) for p in (file, *tmp_path.glob(".waits.json.*.note")))
    c.now = 3600.5
    assert http.json(GH) == {} and len(net.asked) == 2


@pytest.mark.parametrize("times", [1, 99], ids=["once", "for good"])
def test_a_file_that_cant_be_read_now_isnt_replaced(tmp_path, monkeypatch, times):
    file = tmp_path / "waits.json"
    assert one_run(file, GH, 3600) == 1
    ats._ASKED.clear()
    read, failed = Path.read_text, []

    def fails(path, *args, **kwargs):
        if path == file and len(failed) < times:
            failed.append(path)
            raise OSError(errno.EIO, "a read error")
        return read(path, *args, **kwargs)
    with monkeypatch.context() as patch:
        patch.setattr(Path, "read_text", fails)
        assert one_run(file, LEVER, 900, 1) == 1
    assert failed and json.loads(file.read_text())["boards-api.greenhouse.io"] == 3600.75
    for url in (GH, LEVER):
        ats._ASKED.clear()
        assert one_run(file, url, None, 2) == 0
