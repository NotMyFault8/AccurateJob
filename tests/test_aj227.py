"""What the AJ-227 review of 9057a94 found: each case failed there, or guards what a repair must not break. No network, no model."""
import json
from urllib.error import HTTPError

import pytest
from test_aj200_app import letter_for, workday
from test_aj200_facts import delivered
from test_aj207_sites import FEED, GOOD, PH, PLACES, SEARCH, SF, Clock, Transport, eightfold, ld, phenom, read, results, saved
from test_aj212 import CHECKERS, NOW, P, W, checked_by, holds
from test_eligibility import look
from test_extensions import fetch
from test_invented_experience import BASE, JOB, OWN, TRUE, answer, letter

from accuratejob import ats, directory
from accuratejob.career_sites import Unreadable
from accuratejob.employer import settle
from accuratejob.models import ApplicationPackage, FilterResult, MatchReport
from accuratejob.report import write_package


# ---------------------------------------------------------------- years of experience: the 66 cases of the review, and more in the same words
@pytest.mark.parametrize("text,fine", [
    ('We require you to analyze 10 years of customer data and have two years of experience.', 'note'),
    ('You must analyze 10 years of customer data and demonstrate 2 years of experience.', 'note'),
    ('You must analyze 10 years of customer data and demonstrate two years of experience.', 'note'),
    ('We require you to reconcile 10 years of historical sales figures.', 'keep|note'),
    ('You must migrate 7 years of purchase orders into our ERP.', 'keep|note'),
    ('You must analyze 10 years of sales data and prepare forecasts.', 'keep|note'),
    ('We require you to analyze 10 years of customer data and have experience with SQL.', 'keep|note'),
    ('We require you to analyze 10 years of customer data and have 2 years of experience.', 'note'),
    ('5 years of experience qualifies you for a higher pay grade.', 'keep|note'),
    ('Candidates with 5 years of experience receive a higher starting salary.', 'keep|note'),
    ('Minimum 6 years of experience or 2 with a BSc.', 'note'),
    ('Minimum 6 years of experience or 2 if you hold a degree.', 'note'),
    ('Minimum 6 years of experience or 2 for university graduates.', 'note'),
    ('Minimum 6 years of experience or 2 for applicants who have completed a degree.', 'note'),
    ("Minimum 6 years of experience. This requirement is waived for applicants with a bachelor's degree.", 'note'),
    ('Minimum 6 years of experience. We waive this requirement for degree holders.', 'note'),
    ('Minimum 6 years of experience. We waive this requirement for candidates with a degree.', 'note'),
    ('Minimum 6 years of experience. Candidates with a degree are exempt from this requirement.', 'note'),
    ("Minimum 6 years of experience. No prior experience needed for applicants with a bachelor's degree.", 'note'),
    ('Minimum 6 years of experience\nOR\n- 2 with a degree.', 'note'),
    ('Minimum 6 years of experience\nOR\n- 2 years with a degree.', 'note'),
    ('Senior: 7+ years. Staff: 10+. Junior: 2+.', 'note'),
    ('7+ years of experience for Senior, 10+ for Staff, 2+ for Junior.', 'note'),
    ('7+ years of experience for Senior, 10+ for Staff, 2+ for Entry Level.', 'note'),
    ('Senior Analyst: 7+ years of experience\nJunior Analyst: 2+', 'note'),
    ('Senior Analyst: 7+ years of experience\nJunior Analyst: 2+ years', 'note'),
    ('Analyst I: 1–2 yrs. Analyst II: 6+ years of experience required.', 'note'),
    ('Analyst I: 1–2 years. Analyst II: 6+ years of experience required.', 'note'),
    ('Analyst I (1–2 years), Analyst II (5+ years), Analyst III (8+ years).', 'note'),
    ('Analyst I: 1+\nAnalyst II: 6+ years of experience required.', 'note'),
    ('Analyst I: 1+ years\nAnalyst II: 6+ years of experience required.', 'note'),
    ('5+ years of experience (preferred, but not required for consideration).', 'keep|note'),
    ('5+ years of experience (preferred, but not required to be considered).', 'keep|note'),
    ('5+ years of experience (preferred but not a deal breaker).', 'keep|note'),
    ('5+ years of experience (preferred, not essential for success in this role).', 'keep|note'),
    ('5+ yrs. SQL experience preferred but not required.', 'keep|note'),
    ('5+ yrs. Data Analytics experience preferred but not required.', 'keep|note'),
    ('Minimum 6 years of experience. We welcome new graduates to our internship program, which includes this posting.', 'note'),
    ('Minimum 6 years of experience. We welcome new graduates to our internship program, including this one.', 'note'),
    ('Minimum 6 years of experience. We welcome new graduates to our internship program, including this position.', 'note'),
    ('Minimum 6 years of experience. We welcome new graduates to our internship program. This role is part of that program.', 'note'),
    ('Minimum 6 years of experience. We welcome new graduates to our talent network.', 'drop'),
    ('Minimum 6 years of experience. We welcome new graduates to our mailing list.', 'drop'),
    ('Minimum 6 years of experience. We welcome new graduates to our recruiting newsletter.', 'drop'),
    ('Minimum 6 years of experience. We welcome new graduates to our internship program, excluding this opening.', 'drop'),
    ('Required: 5 years of experience and extra points for Excel.', 'drop'),
    ('Required: 5 years of experience, bonus points for Excel.', 'drop'),
    ('Required: 5 years of experience and familiarity with Excel is a plus.', 'drop'),
    ('Required: 5 years of experience and Excel skills are a bonus.', 'drop'),
    ('Required: 5 years of experience, Python is a bonus.', 'drop'),
    ('Required: 5 years of experience and, ideally, a degree.', 'drop'),
    ('Required: 5 years of experience and preferably a degree.', 'drop'),
    ('Required: 5 years of experience and an extra bonus for SQL.', 'drop'),
    ('5 years of experience with Python is a plus.', 'keep|note'),
    ('5+ years of experience with Excel is a bonus.', 'keep|note'),
    ('5 years of experience with SQL is preferred.', 'keep|note'),
    ('5 years of experience with SQL is optional.', 'keep|note'),
    ('5 years of experience with SQL is nice to have.', 'keep|note'),
    ('A minimum of 5 years of experience with SQL is preferred.', 'keep|note'),
    ('At least 5 years of experience with SQL is a plus.', 'keep|note'),
    ('5 years of experience with SQL is a plus, not a requirement.', 'keep|note'),
    ('At least 5 years of experience with SQL is preferred but not required.', 'keep|note'),
    ('A minimum of 5 years of experience with SQL is a plus, not a requirement.', 'keep|note'),
    ('At least 5 years of experience with SQL is not required.', 'keep|note'),
    ('At least 5 years of experience with SQL is required.', 'drop'),
    ('5 years of experience required and SQL is a plus.', 'drop'),
])
def test_the_cases_of_the_review(text, fine):
    assert look(text)[1] in fine.split("|")


@pytest.mark.parametrize("text,fine", [
    ('You must process ten years of sales records and show three years of experience.', 'note'),
    ('Applicants with 6+ years of experience get a higher base salary.', 'keep|note'),
    ('Must have 6 years of experience. We offer a higher base salary.', 'drop'),
    ("At least 6 years of experience. We can waive that requirement for applicants with a master's degree.", 'note'),
    ('At least 6 years of experience. We do not waive this requirement.', 'drop'),
    ('At least 6 years of experience. This requirement cannot be waived.', 'drop'),
    ("At least 6 years of experience, and this can't be waived.", 'drop'),
    ('At least 6 years of experience. Degree holders are not exempt from this requirement.', 'drop'),
    ('At least 6 years of experience. This position is exempt from overtime.', 'drop'),
    ('At least 6 years of experience. Citizens are exempt from the language test.', 'drop'),
    ('At least 6 years of experience. Nobody is exempt from this requirement.', 'drop'),
    ('At least 6 years of experience. FLSA status: exempt.', 'drop'),
    ('At least 6 years of experience. Graduates of our program are exempt from it.', 'note'),
    ('Data Analyst I: 0–1 yrs. Data Analyst II: 5+ yrs. of experience.', 'note'),
    ('Senior Analyst: 7+ yrs. Staff Analyst: 10+ years of experience.', 'drop'),
    ('Junior (1-2 yrs. experience). Senior: 6+ years of experience required.', 'note'),
    ('6+ years of experience (nice to have, but not needed to be hired).', 'keep|note'),
    ('6+ years of experience (preferred, not required for an interview).', 'keep|note'),
    ('6+ years of experience (not optional for this role).', 'drop'),
    ('6+ years of experience required (banking preferred, but not required for consideration).', 'drop'),
    ('At least 5 years of experience in banking is preferred.', 'keep|note'),
    ('A minimum of 5 years of experience using Tableau would be nice.', 'keep|note'),
    ('At least 5 years of experience with SQL and Python is preferred.', 'keep|note'),
    ('At least 5 years of experience with SQL and a degree in statistics is a plus is untrue; 5 years required.', 'drop'),
    ('At least 5 years of experience required with SQL, and Excel is a plus.', 'drop'),
    ('Minimum 5 years of experience required. SQL is preferred.', 'drop'),
    ('5 years of experience is required and preferably in banking.', 'drop'),
    ("Required: 5 years of experience and ideally a master's degree.", 'drop'),
    ('Preferably a degree and 5 years of experience.', 'keep|note'),
    ('Required: 5 years of experience and a bonus for French.', 'drop'),
    ('Minimum 6 years of experience. New graduates are welcome to subscribe to our newsletter.', 'drop'),
    ('Minimum 6 years of experience. New graduates are encouraged to join our talent community.', 'drop'),
    ('Minimum 6 years of experience. New graduates are welcome in our other roles, but not for this position.', 'drop'),
    ('Minimum 6 years of experience. We welcome new graduates, except for this role.', 'drop'),
    ('Minimum 6 years of experience. We welcome new graduates to our team.', 'note'),
    ('Minimum 6 years of experience. New graduates are welcome to apply.', 'note'),
    ('Minimum 6 years of experience. New graduates are encouraged to join our growing team.', 'note'),
    ('Minimum 6 years of experience. We welcome new graduates to our rotational program. This position is one of them.', 'note'),
    ('Minimum 6 years of experience. We welcome new graduates to our internship program. This role is not part of that program.', 'drop'),
    ('Minimum 6 years of experience. We welcome new graduates to our internship program. This role is based in Toronto.', 'drop'),
    ('Minimum 6 years of experience. We welcome new graduates to our program for this role.', 'note'),
    ('Minimum 6 years of experience. We welcome new graduates to follow our LinkedIn page.', 'drop'),
    ('Minimum 6 years of experience. New graduates are welcome besides experienced candidates for this role.', 'note'),
])
def test_the_same_in_other_words(text, fine):
    assert look(text)[1] in fine.split("|")


# ---------------------------------------------------------------- P0-5: words of a true line put together into something else
FALSE = ["I wrote weekly KPI reports on 800K+ sensors.", "I joined 800K+ sensor readings weekly.", "I wrote SQL to join sensor reports with KPI tables.", "I wrote SQL to join weather tables with KPI reports.",
         "I joined sensor readings with weather tables and presented my findings to the product team."]


@pytest.mark.parametrize("checker", CHECKERS)
@pytest.mark.parametrize("sentence", FALSE)
def test_an_unsupported_change_reaches_no_letter(tmp_path, sentence, checker):
    out = letter(tmp_path, sentence, llm=checked_by(checker, sentence))
    assert sentence not in out.text and TRUE in out.text
    for text in delivered(tmp_path, out):
        assert sentence.rstrip(".") not in text and TRUE.rstrip(".") in text


@pytest.mark.parametrize("sentence", FALSE)
def test_an_unsupported_change_reaches_no_answer(tmp_path, sentence):
    out = answer(tmp_path, OWN.replace(OWN.split(". ")[0] + ".", sentence))
    folder = write_package(ApplicationPackage(JOB, FilterResult(True), MatchReport(4, .8, {}, [], []), answers=[out]), tmp_path / "out")
    assert sentence not in " ".join((folder / "answers.md").read_text(encoding="utf-8").split()) and out.text == BASE["answer"]


@pytest.mark.parametrize("text", [
    "I joined 800K+ sensor readings every week.", "I joined 800K+ sensor readings per week.", "I joined sensor readings with weather tables. I presented my findings to the product team.", "I joined KPI readings with weather tables.",
    "I wrote sensor KPI reports.", "I joined weather readings with sensor tables.", "I combined KPI reports with weather tables.", "I joined weekly sensor readings with weather tables."])
def test_the_same_changes_in_other_words(text):
    assert not holds(text, [W, P])


@pytest.mark.parametrize("text,facts", [
    ("I joined 800K+ sensor readings with weather tables.", [W, P]), ("I joined 800K+ readings.", [W, P]), ("I wrote KPI reports weekly.", [W, P]), ("I joined weather tables with sensor readings.", [W, P]), ("I joined sensor and weather tables.", [W, P]),
    ("I used SQL to join weather tables with sensor readings for KPI reports.", [W, P]), ("I presented findings to the product team.", NOW), ("I built pricing dashboards.", ["Built dashboards for the pricing team."]),
    ("I built dashboards in Power BI.", ["Built Power BI dashboards for sales."]), ("I presented churn findings.", ["Presented findings on churn to the team."]), ("I merged survey data with sales data.", ["Cleaned and merged survey and sales data in Python."]),
    ("I trained the fraud detection model.", ["Trained a model for fraud detection on 2M transactions."]), ("I analyzed churn and presented my findings to the product team.", ["Analyzed churn and presented findings to the product team."]),
    ("I led weekly standups for the data team.", ["Led weekly data team standups."]), ("I automated the monthly sales report.", ["Automated the sales report that finance needs monthly."]), ("I reduced report run time by 40%.", ["Reduced run time of the report by 40%."])])
def test_the_same_fact_in_other_words_stays(text, facts):
    assert holds(text, facts)


# ---------------------------------------------------------------- places
def test_a_city_alone_in_the_list_takes_the_address_of_the_job_page():
    rows, http = phenom("Calgary", ld([("Calgary", "AB", "Canada")]))
    assert [r["location"] for r in rows] == ["Calgary, AB, Canada"] and len(http.asked) == 2
    assert phenom("Calgary", ld([("Calgary", "TX", "US")]))[0] == []


def greenhouse(place, offices):
    job = {"id": 1, "title": "Data Analyst", "absolute_url": "https://boards.greenhouse.io/acme/jobs/1", "content": "You write SQL.", "location": {"name": place}, "offices": offices}
    rows, _ = fetch("greenhouse", {"https://boards-api.greenhouse.io/v1/boards/acme/jobs?content=true": {"jobs": [job]}}, {"board": "acme"})
    return [r["location"] for r in rows if ats.location_ok(r, PLACES)]


@pytest.mark.parametrize("vague", ["Multiple Locations", "Hybrid", "", "Various", "3 Locations"])
def test_the_offices_say_where_when_the_place_does_not(vague):
    boston, toronto = {"name": "Boston, MA"}, {"name": "Toronto, ON, Canada"}
    assert greenhouse(vague, [boston, toronto]) == ["Boston, MA; Toronto, ON, Canada"] and greenhouse(vague, [toronto, boston]) == ["Toronto, ON, Canada; Boston, MA"]
    assert greenhouse(vague, [boston]) == [] and greenhouse(vague, [{"name": "HQ", "location": "Toronto, ON, Canada"}]) == ["HQ; Toronto, ON, Canada"]


def test_a_place_that_is_named_stays_as_it_is():
    assert greenhouse("Toronto", [{"name": "Boston, MA"}]) == ["Toronto"] and greenhouse("Boston, MA", [{"name": "Toronto, ON, Canada"}]) == []


@pytest.mark.parametrize("place,kept", [("Ontario, CA, 91761", False), ("Ontario, CA, US, 91761", False), ("Ontario, California", False), ("Los Angeles, Los Angeles County, CA", False), ("Ontario, San Bernardino County, CA", False),
                                        ("London, Middlesex County, Ontario, CA", True), ("Halifax, Halifax County, Nova Scotia, CA", True), ("Regina, SK, CA", True), ("Ottawa, Ontario, CA", True)])
def test_the_ontario_of_california_is_not_the_province(place, kept):
    feed = FEED.replace("Toronto, ON, CA, M5H 0A9", place).replace("Toronto,  ON, CA, M5H 0A9", place)
    assert bool(read(SF, {"https://jobs.acme.example/sitemap.xml": feed}, locations_any=PLACES)[0]) is kept


# ---------------------------------------------------------------- lists with something unreadable in them
@pytest.mark.parametrize("odd", [{}, None, "x", {"id": None}, {"id": []}])
def test_one_odd_entry_of_a_list_leaves_the_others(tmp_path, odd):
    f, http, reg = eightfold({1: GOOD, 2: GOOD, 3: GOOD})
    url = next(iter(http.pages))
    page = json.loads(http.pages[url])
    page["data"]["positions"][1] = odd
    http.pages[url] = json.dumps(page)
    counts, (batch,), raw, jobs = saved(reg, f, tmp_path)
    assert (list(counts.values()), batch["status"], raw, len(jobs)) == ([2], "partial", 2, 2)


def test_a_list_without_usable_ids_is_not_empty(tmp_path):
    job = {"title": "Data Analyst", "location": "Toronto", "jobId": "XYZ"}
    with pytest.raises(Unreadable):
        read({"ats": "phenom", "url": PH}, {f"{PH}/search-results?keywords={SEARCH}&from=0": results([job], 1)}, locations_any=PLACES)


# ---------------------------------------------------------------- waiting, and answers that are too large
@pytest.mark.parametrize("asked,times", [(600, [0, 600]), (3600, [0])])
def test_a_long_wait_is_kept_or_the_company_is_left_for_later(monkeypatch, asked, times):
    c = Clock()
    net = Transport(monkeypatch, lambda url, n: (429, {"Retry-After": str(asked)}, "") if n == 1 else "{}", c)
    http = ats.Http(sleep=c.sleep, clock=lambda: c.now)
    if len(times) == 2:
        assert http.json("https://boards-api.greenhouse.io/x") == {}
    else:
        for _ in range(2):                                    # the next company there isn't asked for either, and nobody waits an hour
            with pytest.raises(ats.NotNow, match="60 minutes"):
                http.json("https://boards-api.greenhouse.io/x")
        assert c.now < 5
    assert [round(t) for t, _ in net.asked] == times


def test_a_date_in_retry_after_counts():
    from datetime import datetime, timedelta, timezone
    from email.utils import format_datetime
    assert 290 <= ats._seconds_asked({"Retry-After": format_datetime(datetime.now(timezone.utc) + timedelta(seconds=300), usegmt=True)}) <= 300
    assert [ats._seconds_asked({"Retry-After": x}) for x in ("", "soon", "0", "20")] == [0, 0, 0, 20] and ats._seconds_asked(None) == 0


def test_an_answer_that_is_too_large_says_so(monkeypatch):
    c = Clock()
    Transport(monkeypatch, lambda url, n: '"' + "x" * 200 + '"', c)
    http = ats.Http(sleep=c.sleep, clock=lambda: c.now)
    with pytest.raises(ValueError, match="larger than the 0 MB"):
        http.open("https://a.example/x", max_bytes=100, whole=True)
    assert len(http.open("https://a.example/x", max_bytes=100)[1]) == 100                     # a web page is only looked into


# ---------------------------------------------------------------- whose job it is
def test_a_text_that_speaks_as_a_third_company_is_asked_about(tmp_path):
    (row,), http = workday([("Cytiva Sweden AB", "At Beckman Coulter Diagnostics we analyze data. We are part of Danaher.")])
    assert row["company"] == "Danaher" and row["employer_unsure"] == "Beckman Coulter Diagnostics / Cytiva Sweden AB" and len(http.calls) == 2
    job = {"id": "1", "text": "Data Analyst", "hostedUrl": "https://jobs.lever.co/wattpad/1", "categories": {"location": "Toronto"}, "descriptionPlain": "At WEBTOON, you analyze data with SQL."}
    (row,), http = fetch("lever", {"https://api.lever.co/v0/postings/wattpad?mode=json": [job]}, {"board": "wattpad", "company": "Wattpad"})
    _, out = letter_for(tmp_path, row)
    assert out.needs_review and any("the employer may be WEBTOON" in p for p in out.check.problems) and row["board_owner"] == "Wattpad"


@pytest.mark.parametrize("owner,text", [
    ("Wattpad", "At Wattpad, you analyze data."), ("Wattpad", "At WEBTOON, we love stories. Wattpad is where they begin."), ("University of British Columbia", "At UBC, we teach."), ("Pure Storage", "At PureStorage, you build."),
    ("Acme", "At Head Office, you analyze data."), ("Acme", "About You: you know SQL. About The Role: you write SQL."), ("Acme", "About Data Analysts we say much."), ("1Password", "At AgileBits, we are 1Password.")])
def test_the_owner_under_another_name_is_not_asked_about(owner, text):
    assert "employer_unsure" not in settle({"title": "Data Analyst", "description": text, "company": owner}, owner)


# ---------------------------------------------------------------- the directory
def row(company, url):
    return {"company": company, "careers_url": url, "size": "small", "confidence": "verified"}


@pytest.mark.parametrize("company,url,ok", [
    ("Super.com", "https://boards.greenhouse.io/super", False), ("Super.com（加拿大）", "https://boards.greenhouse.io/super", False), ("Solace（加拿大软件）", "https://jobs.ashbyhq.com/solace", False), ("Solace（医疗导航）", "https://jobs.ashbyhq.com/solace", True),
    ("Ritual（加密 AI）", "https://boards.greenhouse.io/ritual", True), ("Ritual（维生素）", "https://boards.greenhouse.io/ritual", False), ("Example", "https://jobs.smartrecruiters.com/Example", False)])
def test_what_the_list_says_behind_a_name_does_not_open_every_board(tmp_path, company, url, ok):
    got = directory.merge([row(company, url)], tmp_path / "none.json", dry_run=True)
    assert (got["added"], got["ready"]) == ((1, True) if ok else (0, False))


def test_no_board_that_shuts_programs_out_is_shipped():
    assert not [e for e in directory.load() if e["ats"] == "smartrecruiters"]
    assert ats.BoardRegistry([{"ats": "smartrecruiters", "board": "Example"}]).boards            # one of your own is still read


# ---------------------------------------------------------------- what the summary of a run says
@pytest.mark.parametrize("n", [1, 75, 84, 150, 151, 1502])
def test_every_company_that_was_not_read_is_counted(n):
    from accuratejob.discovery import _unread
    reg = ats.BoardRegistry([], directory.load())
    (said,) = _unread(reg, {k: -1 if i < n else 0 for i, k in enumerate(reg.boards)})
    assert f"{n} of the 1502 companies" in said and said.startswith("Many companies are missing") is (n > 150)


def test_a_company_read_in_part_is_named():
    from accuratejob.discovery import _unread
    reg = ats.BoardRegistry([], directory.load())
    assert _unread(reg, dict.fromkeys(reg.boards, 0)) == []
    (said,) = _unread(reg, dict.fromkeys(reg.boards, 0), ["Acme", "Globex"])
    assert said.startswith("2 companies could be read only in part") and said.endswith("Acme, Globex")
