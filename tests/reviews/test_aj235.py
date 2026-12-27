"""What the AJ-235 review of 71de2e4 found: each case failed there, or guards what a repair must not break. No network, no model."""
import csv
import json
from copy import deepcopy
from pathlib import Path

import pytest
from test_aj200_app import letter_for, workday
from test_aj200_facts import delivered
from test_aj207_sites import GOOD, PLACES, Clock, Transport, eightfold, ld, phenom, saved
from test_aj212 import CHECKERS, P, W, checked_by, holds
from test_aj227 import greenhouse, row
from test_eligibility import experience, look
from test_extensions import fetch
from test_invented_experience import BASE, JOB, OWN, PROFILE, TRUE, answer, letter, model

from accuratejob import ats, directory, discovery
from accuratejob.career_sites import _both
from accuratejob.config import Settings
from accuratejob.employer import settle
from accuratejob.models import ApplicationPackage, FilterResult, MatchReport
from accuratejob.report import write_package

# ---------------------------------------------------------------- years of experience: the 94 replays of the review, with the years that are read
with (Path(__file__).parents[1] / "frozen_benchmark/aj235_filters.csv").open(encoding="utf-8", newline="") as f:
    REPLAYS = [(r["id"], r["text"].replace("\\n", "\n"), r["acceptable"].split("|"), tuple(int(r[k]) if r[k] else None for k in ("required", "uncertain"))) for r in csv.DictReader(f)]


def test_all_of_the_replays_are_here():
    assert len(REPLAYS) == 94


@pytest.mark.parametrize("n,text,fine,years", REPLAYS, ids=[r[0] for r in REPLAYS])
def test_the_replays_of_the_review(n, text, fine, years):
    assert look(text)[1] in fine and experience(text) == years


M6 = "Minimum 6 years of experience. "


@pytest.mark.parametrize("fine,text", [
    ('keep/note', '5 years of experience and, ideally, a degree are preferred.'),
    ('keep/note', 'At least 5 years of experience and ideally a degree would be great.'),
    ('keep/note', 'A minimum of 5 years of experience and preferably a certification is nice to have.'),
    ('keep/note', '5+ years of experience plus ideally a degree are desirable.'),
    ('keep/note', '5+ years of experience and preferably a degree are not required.'),
    ('keep/note', 'At least 5 years of experience with SQL and Python will be a plus.'),
    ('keep/note', 'At least 5 years of experience with SQL and Python are a plus.'),
    ('keep/note', 'At least 5 years of experience in SQL, Python and R would be a bonus.'),
    ('drop', 'Required: 5 years of experience and ideally a degree is preferred.'),
    ('drop', 'You must have 5 years of experience and preferably a degree, SQL is a plus.'),
    ('drop', '5 years of experience required and preferably a degree would be a plus.'),
    ('drop', 'At least 5 years of experience and ideally a degree.'),
    ('drop', '5+ years of experience and preferably a degree in statistics.'),
    ('drop', 'At least 5 years of experience and preferably knowledge of SQL. Python is a plus.'),
    ('drop', 'At least 5 years of experience with SQL is required and Python would be a plus.'),
    ('drop', 'You must have at least 5 years of experience with SQL and Python would be a plus.'),
    ('note', M6 + 'We welcome new graduates to apply online through our website.'),
    ('note', M6 + 'New graduates are welcome to apply using our careers portal.'),
    ('note', M6 + 'We encourage new graduates to apply on LinkedIn.'),
    ('note', M6 + 'New graduates are encouraged to apply directly via our recruiting page.'),
    ('note', M6 + 'New graduates are welcome to apply by e-mail.'),
    ('drop', M6 + 'We welcome new graduates to apply via our careers page to our summer internships.'),
    ('drop', M6 + 'We welcome new graduates to join our talent network via our careers page.'),
    ('drop', M6 + 'We welcome new graduates to apply through our website for future openings.'),
    ('drop', M6 + 'We welcome new graduates to apply through our website, but not for this role.'),
    ('drop', M6 + 'We welcome new graduates to visit our careers page.'),
    ('drop', M6 + 'We welcome new graduates to our internship program. This role is part of our sales program.'),
    ('drop', M6 + 'We welcome new graduates to our internship program. This position is within our data team.'),
    ('drop', M6 + 'We welcome new graduates to our internship program. This role is in the Toronto office.'),
    ('drop', M6 + 'We welcome new graduates to our internship program. This position belongs to the analytics group.'),
    ('drop', M6 + 'We welcome new graduates to our internship program. This role is part of it all; the team is large.'),
    ('note', M6 + 'We welcome new graduates to our internship program. This role is part of it.'),
    ('note', M6 + 'We welcome new graduates to our internship program. This position is part of our internship program.'),
    ('note', M6 + 'We welcome new graduates to our rotational program. This opening is part of the same program.'),
    ('note', M6 + 'We welcome new graduates to our leadership program. This role is part of this initiative.'),
    ('note', M6 + 'We welcome new graduates to our Launch program. This role falls under that program and is based in Toronto.'),
    ('drop', M6 + 'Contractors are exempt from the timesheet rule.'),
    ('drop', M6 + 'Interns are exempt from this policy.'),
    ('drop', M6 + 'This policy does not apply to contractors.'),
    ('drop', M6 + 'We waive the dress code on Fridays.'),
    ('drop', M6 + 'Managers may waive the probation period.'),
    ('drop', M6 + 'The probation period is waived for internal hires.'),
    ('drop', M6 + 'The application fee was waived.'),
    ('drop', 'Minimum 6 years of experience, and the credit check is waived for employees.'),
    ('drop', M6 + 'A degree does not waive this requirement.'),
    ('drop', M6 + 'A degree waives the application fee.'),
    ('drop', M6 + 'A degree waives the certification requirement.'),
    ('drop', M6 + 'No degree waives this requirement.'),
    ('drop', M6 + 'Candidates must meet this requirement.'),
    ('drop', M6 + 'Applicants with a degree need not meet the language requirement.'),
    ('drop', M6 + 'Applicants need not submit a cover letter.'),
    ('drop', '6 years of experience required, but you do not need to have banking experience.'),
    ('drop', M6 + 'You do not need to have experience with SQL.'),
    ('note', M6 + "Applicants with a degree don't need to meet this requirement."),
    ('note', M6 + "Applicants holding a master's degree are not required to meet this minimum."),
    ('note', M6 + "Degree holders needn't meet it."),
    ('note', M6 + "A bachelor's degree can waive this requirement."),
    ('note', M6 + "A master's degree replaces this requirement."),
    ('note', M6 + 'A degree satisfies this requirement.'),
    ('note', M6 + 'This minimum may be waived for exceptional candidates.'),
    ('note', M6 + 'Certain requirements may be waived for strong applicants.'),
    ('note', M6 + 'Holding a degree waives this minimum.'),
    ('note', M6 + 'The experience requirement is waived for graduates.'),
    ('note', M6 + 'Exceptional candidates are exempt from the experience requirement.'),
    ('note', "6+ years of experience (waived with a master's degree)."),
    ('note', '6+ years of experience required, waived for degree holders.'),
    ('note', '6+ years of experience required, but this can be waived with a degree.'),
    ('note', M6 + 'We have waived this requirement for graduates.'),
    ('note', 'Analyst I: 1–2 yrs. Analyst II candidates must have 6+ years of experience.'),
    ('note', 'Analyst I: 1–2 years. Analyst II must have 6+ years of experience.'),
    ('note', 'Analyst I: 1–2 yrs. Analyst II should have 6+ years of experience.'),
    ('note', 'Analyst I: 1-2 yrs. Analyst II has 6+ years of experience.'),
    ('note', 'Junior Analyst: 1–2 yrs. Senior Analyst must have 6+ years of experience.'),
    ('note', 'Level 1: 1–2 yrs. Level 2 must have 6+ years of experience.'),
    ('drop', 'Analyst II: 6+ yrs. Analyst III must have 9+ years of experience.'),
    ('drop', 'You need 6+ yrs. Lead with data and must have 6 years of experience.'),
    ('keep/note', 'You must analyze 10 years of customer data and demonstrate several years of experience.'),
    ('keep/note', 'You must analyze 10 years of customer data and show at least a year of experience.'),
    ('keep/note', 'You must analyze 10 years of customer data and demonstrate experience with SQL.'),
    ('keep/note', 'You will review 12 years of claims records and prove a full year of experience.'),
    ('drop', 'You must analyze 10 years of customer data and demonstrate six years of experience.'),
    ('drop', 'You must demonstrate 10 years of data analysis experience.'),
    ('drop', 'You must have 10 years of data and reporting experience.'),
    ('keep/note', 'Employees with at least 5 years of experience earn a higher salary.'),
    ('keep/note', 'Those with a minimum of 5 years of experience receive a retention bonus.'),
    ('keep/note', 'At least 5 years of experience qualifies you for a signing bonus.'),
    ('keep/note', 'You must have 5 years of experience to qualify for a signing bonus.'),
    ('keep/note', 'Candidates with 5+ years of experience are eligible for a relocation allowance.'),
    ('keep/note', 'Applicants who have at least 6 years of experience are paid more, at the top end.'),
    ('drop', 'At least 5 years of experience, higher base salary than the market.'),
    ('drop', 'You must have 5 years of experience. Employees receive a signing bonus.'),
    ('drop', 'You must have at least 5 years of experience and will receive a signing bonus.'),
    ('drop', 'Only candidates with at least 5 years of experience will be considered and receive a higher salary.'),
    ('drop', 'Candidates with at least 5 years of experience qualify for this role.'),
    ('drop', 'Candidates must have at least 5 years of experience and receive a higher starting salary.'),
    ('drop', 'Minimum 5 years of experience required; a signing bonus is paid.'),
    ('keep/note', '5 years of experience (not required for candidates with a degree).'),
    ('keep/note', '5 years of experience, preferred but not required for applicants with a degree.'),
    ('keep/note', '5 years of experience (preferred but not required if you have a degree).'),
    ('keep/note', '5 years of experience is not required for applicants with a degree.'),
    ('drop', '5 years of experience (required for applicants with a degree).'),
    ('drop', '5 years of experience (SQL preferred but not required for applicants with a degree).'),
    ('drop', M6 + 'Applicants with a degree are not required to submit the test.'),
    ('drop', M6 + 'Certain fees may be waived.'),
    ('drop', M6 + 'Some benefits are waived for contractors.'),
    ('note', M6 + "This does not apply to applicants with a master's degree."),
    ('drop', M6 + 'We have waived the application fee.'),
])
def test_the_same_in_other_words(fine, text):
    assert look(text)[1] in fine.split("/"), experience(text)


# ---------------------------------------------------------------- what reaches the files you send
CLAIMS = [
    "I wrote weekly KPI reports on 800K+ sensors.", "I joined 800K+ sensor readings weekly.", "I wrote SQL to join sensor reports with KPI tables.", "I wrote SQL to join weather tables with KPI reports.",
    "I joined sensor readings with weather tables and presented my findings to the product team.", "I joined sensor readings with weather tables and presented the findings to the product team.",
    "I joined weather tables, KPI reports and sensor readings.", "I joined sensor readings, weather tables and KPI reports.", "I wrote SQL to join sensor readings, weather tables and KPI reports.",
    "I wrote SQL to join sensor readings to KPI reports.", "I joined sensor readings using KPI reports.", "I wrote weekly SQL to join sensor readings with weather tables."]


def with_bullet(text):
    profile = deepcopy(PROFILE)
    profile["experience"][0]["bullets"][1] = text
    return profile


@pytest.fixture(params=["as it is", "my churn findings"])
def facts(request, monkeypatch):
    """The profile of the review and its answer; in the second form your own words say "my churn findings"."""
    if request.param == "as it is":
        return PROFILE, OWN
    profile = with_bullet("Presented my churn findings to the product team.")
    monkeypatch.setattr("test_invented_experience.PROFILE", profile)
    return profile, OWN.replace("the churn", "my churn")


@pytest.mark.parametrize("checker", CHECKERS)
@pytest.mark.parametrize("sentence", CLAIMS)
def test_an_unsupported_sentence_reaches_no_file(tmp_path, monkeypatch, facts, sentence, checker):
    profile, own = facts
    texts = delivered(tmp_path, letter(tmp_path, sentence, llm=checked_by(checker, sentence)))
    assert len(texts) == 3 and all(TRUE in t and sentence.rstrip(".") not in t for t in texts)
    draft = own.replace(own.split(". ")[0] + ".", sentence, 1)
    llm = model(draft)
    if CHECKERS[checker]:
        llm.complete_json.side_effect = CHECKERS[checker]
    monkeypatch.setattr("test_invented_experience.model", lambda *replies: llm)
    out = answer(tmp_path, draft, base={**BASE, "answer": own}, profile=profile)
    folder = write_package(ApplicationPackage(JOB, FilterResult(True), MatchReport(4, .8, {}, [], []), answers=[out]), tmp_path / "qa")
    text = " ".join((folder / "answers.md").read_text(encoding="utf-8").split())
    assert sentence.rstrip(".") not in text and own in text


@pytest.mark.parametrize("checker", CHECKERS)
@pytest.mark.parametrize("bullet,sentence", [
    ("Built a dashboard to track sales.", "I built a sales dashboard."), ("Built a report to track churn.", "I built a churn report."), ("Analyzed weekly reports on customer churn.", "I analyzed weekly churn reports."),
    ("Presented my churn findings to the product team.", "I joined sensor readings with weather tables and presented the churn findings to the product team.")])
def test_a_true_sentence_stays_in_every_file(tmp_path, monkeypatch, bullet, sentence, checker):
    monkeypatch.setattr("test_invented_experience.PROFILE", with_bullet(bullet))
    assert all(sentence.rstrip(".") in t and TRUE in t for t in delivered(tmp_path, letter(tmp_path, sentence, llm=checked_by(checker, sentence))))


MY, THE, ON = "Presented my churn findings to the product team.", "Presented the churn findings to the product team.", "Presented my findings on churn to the product team."


@pytest.mark.parametrize("text,facts", [
    ('I joined sensor readings with weather tables and presented the findings to the product team.', [W, MY]),
    ('I joined sensor readings with weather tables and presented the findings to the product team.', [W, THE]),
    ('I joined sensor readings with weather tables and presented the findings to the product team.', [W, ON]),
    ('I joined sensor readings with weather tables and presented the findings to the product team.', [W, P]),
    ('I joined sensor readings with weather tables and presented the findings to the product team.', [W, 'I presented the churn findings to the product team.']),
    ('I joined sensor readings with weather tables and presented findings to the product team.', [W, MY]),
    ('I joined sensor readings with weather tables and presented findings to the product team.', [W, P]),
    ('I joined sensor readings with weather tables, then presented the findings to the product team.', [W, MY]),
    ('I joined sensor readings with weather tables. I presented the findings to the product team.', [W, MY]),
    ('I joined sensor readings with weather tables and presented those findings to the product team.', [W, MY]),
    ('I wrote Snowflake SQL and presented the resulting findings to the product team.', [W, MY]),
    ('I joined weather tables, KPI reports and sensor readings.', [W, P]),
    ('I joined sensor readings, weather tables and KPI reports.', [W, P]),
    ('I wrote SQL to join sensor readings, weather tables and KPI reports.', [W, P]),
    ('I wrote SQL to join sensor readings to KPI reports.', [W, P]),
    ('I joined sensor readings using KPI reports.', [W, P]),
    ('I joined sensor readings via KPI reports.', [W, P]),
    ('I joined sensor readings with weather tables and KPI reports.', [W, P]),
    ('I joined sensor readings, KPI reports, and weather tables.', [W, P]),
    ('I joined sensor readings with weather tables, KPI reports.', [W, P]),
    ('I joined sensor readings with weather tables from KPI reports.', [W, P]),
    ('I joined KPI reports for sensor readings.', [W, P]),
    ('I joined sensor readings for weather tables.', [W, P]),
    ('I used KPI reports to join sensor readings with weather tables.', [W, P]),
    ('I wrote KPI reports to join sensor readings with weather tables.', [W, P]),
    ('KPI reports were joined with sensor readings.', [W, P]),
    ('Sensor readings and KPI reports were joined with weather tables.', [W, P]),
    ('I wrote weekly SQL to join sensor readings with weather tables.', [W, P]),
    ('I wrote weekly Snowflake SQL.', [W, P]),
    ('I wrote SQL weekly to join sensor readings with weather tables.', [W, P]),
    ('I wrote SQL every week to join sensor readings with weather tables.', [W, P]),
    ('Every week I wrote SQL to join sensor readings with weather tables for KPI reports.', [W, P]),
    ('Weekly, I wrote SQL to join sensor readings.', [W, P]),
    ('I joined weekly weather tables with sensor readings.', [W, P]),
    ('I joined sensor readings with weekly weather tables.', [W, P]),
    ('I wrote SQL for weekly joins of sensor readings with weather tables.', [W, P]),
    ('I joined sensor readings and weather tables with KPI reports.', [W, P]),
    ('I joined the KPI reports with weather tables.', [W, P]),
    ('I joined sensor readings against KPI reports.', [W, P]),
    ('I joined sensor readings into weather tables for weekly sensor reports.', [W, P]),
    ('I wrote sensor SQL reports.', [W, P]),
    ('I built a sales dashboard.', ['Built a dashboard for the finance team.']),
    ('I built a returns dashboard.', ['Built a dashboard to track sales with returns data.']),
    ('I built a sensor script.', ['Built a script to join sensor readings with weather tables.']),
])
def test_words_of_a_true_line_put_together_into_something_else(text, facts):
    assert not holds(text, facts)


@pytest.mark.parametrize("text,facts", [
    ('I built a sales dashboard.', ['Built a dashboard to track sales.']),
    ('I built a churn report.', ['Built a report to track churn.']),
    ('I analyzed weekly churn reports.', ['Analyzed weekly reports on customer churn.']),
    ('I built a churn model.', ['Built a model that predicts churn.']),
    ('I built a sales performance dashboard.', ['Built a dashboard to monitor sales performance.']),
    ('I built a dashboard to track sales.', ['Built a dashboard to track sales.']),
    ('I built a customer churn dashboard.', ['Built a dashboard to track customer churn.']),
    ('I analyzed weekly customer churn reports.', ['Analyzed weekly reports on customer churn.']),
    ('I built a weekly sales dashboard.', ['Built a weekly dashboard to track sales.']),
    ('I analyzed churn and presented the findings to the product team.', ['Analyzed churn in SQL.', MY]),
    ('I analyzed churn and presented my findings to the product team.', ['Analyzed churn in SQL.', THE]),
    ('I joined sensor readings with weather tables and presented churn findings to the product team.', [W, MY]),
    ('I joined sensor readings with weather tables and presented my churn findings to the product team.', [W, MY]),
    ('I joined sensor readings with weather tables and presented the churn findings to the product team.', [W, P]),
    ('I presented my findings to the product team.', [W, MY]),
    ('I presented the findings on churn to the product team.', [W, ON]),
    ('I joined tables with Fivetran.', ['Joined tables with Fivetran.']),
    ('I joined survey data with sales data using Fivetran.', ['Used Fivetran to join survey data with sales data.']),
    ('I joined sensor readings with weather tables for weekly KPI reports.', [W, P]),
    ('I joined weather tables with sensor readings for weekly KPI reports.', [W, P]),
    ('I joined sensor readings, weather tables for weekly KPI reports.', [W, P]),
    ('I joined sensor readings and weather tables using Snowflake SQL.', [W, P]),
    ('I joined sensor readings with weather tables in Snowflake for weekly KPI reports.', [W, P]),
    ('I joined sensor readings with weather tables, using Snowflake SQL, for weekly KPI reports.', [W, P]),
    ('For weekly KPI reports, I joined sensor readings with weather tables.', [W, P]),
    ('I wrote SQL for weekly KPI reports to join sensor readings with weather tables.', [W, P]),
    ('I wrote Snowflake SQL for weekly KPI reports.', [W, P]),
    ('I used Snowflake SQL to join 800K+ sensor readings with weather tables.', [W, P]),
    ('Sensor readings were joined with weather tables for weekly KPI reports.', [W, P]),
    ('I wrote weekly KPI reports.', [W, P]),
    ('I built weekly KPI reports by joining sensor readings with weather tables.', [W, P]),
    ('I wrote Snowflake SQL and presented churn findings to the product team.', [W, P]),
    ('I wrote SQL joining sensor readings with weather tables.', [W, P]),
])
def test_the_same_fact_in_other_words_stays(text, facts):
    assert holds(text, facts)


# ---------------------------------------------------------------- places
HQ, BOSTON, TORONTO = {"name": "HQ"}, {"name": "Boston, MA"}, {"name": "Toronto, ON, Canada"}


@pytest.mark.parametrize("label,offices,place", [
    ("Canada - Multiple Locations", [HQ], "Canada - Multiple Locations; HQ"), ("Toronto, ON (Multiple Locations)", [BOSTON], "Toronto, ON (Multiple Locations); Boston, MA"),
    ("Remote - Multiple Locations", [HQ], "Remote - Multiple Locations; HQ"), ("Multiple Canada Locations", [HQ], "Multiple Canada Locations; HQ"), ("Canada - Various Locations", [], "Canada - Various Locations"),
    ("Boston, MA (Multiple Locations)", [BOSTON, TORONTO], "Boston, MA (Multiple Locations); Boston, MA; Toronto, ON, Canada"), ("Multiple Locations", [BOSTON, TORONTO], "Boston, MA; Toronto, ON, Canada")])
def test_a_place_beside_the_vague_words_is_kept(label, offices, place):
    assert greenhouse(label, offices) == [place]


@pytest.mark.parametrize("label", ["Multiple Locations", "Boston, MA", "Boston, MA (Multiple Locations)", "Hybrid / Multiple Locations", "3 office locations"])
def test_a_job_in_boston_alone_stays_out(label):
    assert greenhouse(label, [BOSTON]) == []


@pytest.mark.parametrize("places", [PLACES, ["canada"]])
@pytest.mark.parametrize("listed,detail,want", [
    ("Calgary", ("Calgary", "AB", "Canada"), ["Calgary, AB, Canada"]), ("Calgary, AB", ("Calgary", "AB", "Canada"), ["Calgary, AB, Canada"]), ("Calgary, Alberta", ("Calgary", "AB", "Canada"), ["Calgary, AB, Canada"]),
    ("Calgary, AB", ("Calgary", "", "Canada"), ["Calgary, AB, Canada"]), ("Calgary", ("Calgary", "TX", "US"), []), ("Calgary, AB", ("Calgary", "TX", "US"), []), ("Calgary, TX", ("Calgary", "TX", "US"), []),
    ("Canada - Multiple Locations", ("HQ", "", ""), ["Canada - Multiple Locations; HQ"])])
def test_the_list_and_the_job_page_of_phenom_say_it_together(listed, detail, want, places):
    assert [r["location"] for r in phenom(listed, ld([detail]), places=places)[0]] == want


@pytest.mark.parametrize("listed,detail,want", [
    ("Toronto, ON", "Toronto, Ontario, Canada", "Toronto, Ontario, Canada"), ("Toronto, Ontario, Canada", "Toronto, ON", "Toronto, Ontario, Canada"), ("Toronto, CA", "Toronto, ON, Canada", "Toronto, ON, Canada"),
    ("London, ON", "London, England, UK", "London, ON; London, England, UK"), ("Toronto, ON; Austin, TX", "Austin, TX, United States", "Toronto, ON; Austin, TX, United States"), ("Toronto, ON, Canada", "Multiple Locations", "Toronto, ON, Canada")])
def test_two_spellings_are_one_place_unless_they_contradict(listed, detail, want):
    assert _both(listed, detail) == want


@pytest.mark.parametrize("place,wanted,ok", [
    ("Ontario, CA, 91761", ["Ontario, CA"], True), ("Ontario, California", ["California"], True), ("Ontario, San Bernardino County, CA", ["San Bernardino County"], True), ("Ontario, CA, 91761", ["ontario, ca, 91761"], True),
    ("Ontario, CA, 91761", ["ontario"], False), ("Ontario, CA, 91761", PLACES, False), ("Ontario, California", ["Toronto", ", ON"], False), ("Ottawa, Ontario, CA", ["Ontario"], True), ("Toronto, ON", PLACES, True)])
def test_a_search_of_your_own_for_california_is_honoured(place, wanted, ok):
    assert ats.location_ok({"location": place}, wanted) is ok


# ---------------------------------------------------------------- one odd entry of a list
@pytest.mark.parametrize("odd,kept,status", [
    ({"locations": [None]}, 2, "partial"), ({"locations": [{"city": "Toronto"}]}, 2, "partial"), ({"locations": 7}, 2, "partial"), ({"id": True}, 2, "partial"), ({"name": 5}, 2, "partial"),
    ({"locations": [None], "standardizedLocations": ["Toronto, Canada"]}, 3, "ok"), ({"locations": [None, "Toronto, Canada"]}, 3, "ok"), ({"locations": "Toronto, Canada"}, 3, "ok")])
def test_an_odd_field_costs_no_more_than_its_own_job(tmp_path, odd, kept, status):
    f, http, reg = eightfold({1: GOOD, 2: GOOD, 3: GOOD})
    url = next(iter(http.pages))
    page = json.loads(http.pages[url])
    page["data"]["positions"][1].update(odd)
    http.pages[url] = json.dumps(page)
    counts, (batch,), raw, jobs = saved(reg, f, tmp_path)
    assert (list(counts.values()), batch["status"], raw, len(jobs), len(http.asked)) == ([kept], status, kept, kept, kept + 1)


# ---------------------------------------------------------------- "come back later"
GH = "https://boards-api.greenhouse.io/x"


def http_after(monkeypatch, asked, c):
    net = Transport(monkeypatch, lambda url, n: (429, {"Retry-After": asked}, "") if n == 1 else "{}", c)
    return net, lambda **kw: ats.Http(sleep=c.sleep, clock=lambda: c.now, **kw)


def test_a_wait_outlives_the_run_that_was_told_to(monkeypatch, tmp_path):
    c, file = Clock(), tmp_path / "state" / "waits.json"
    net, new = http_after(monkeypatch, "3600", c)
    for i in range(3):
        if i == 2:
            ats._ASKED.clear()                                # the program is started again
        with pytest.raises(ats.NotNow, match="60 minutes"):
            new(waits=file).json(GH)
        c.now += 1
    assert len(net.asked) == 1 and list(json.loads(file.read_text())) == ["boards-api.greenhouse.io"]
    assert new(waits=file).json("https://api.lever.co/x") == {}                 # nobody else has to wait
    real = ats.time.time
    monkeypatch.setattr(ats.time, "time", lambda: real() + 3601)
    ats._ASKED.clear()
    assert new(waits=file).json(GH) == {}


@pytest.mark.parametrize("text", ["", "{", "[]", '{"boards-api.greenhouse.io": "soon"}', '{"boards-api.greenhouse.io": 99999999999}'])
def test_a_damaged_file_of_waits_stops_nothing(monkeypatch, tmp_path, text):
    (tmp_path / "waits.json").write_text(text)
    c = Clock()
    Transport(monkeypatch, lambda url, n: "{}", c)
    assert ats.Http(sleep=c.sleep, clock=lambda: c.now, waits=tmp_path / "waits.json").json(GH) == {} and c.now == 0


def test_more_than_a_run_waits_stays_for_the_next_run(monkeypatch):
    c = Clock()
    net, new = http_after(monkeypatch, "601", c)
    http = new()
    for now in (0, 2, 500):
        c.now = now
        with pytest.raises(ats.NotNow):
            http.json(GH)
        assert c.now == now
    c.now = 602
    assert http.json(GH) == {} and [t for t, _ in net.asked] == [0, 602]


def test_a_date_is_never_a_moment_too_early(monkeypatch):
    c = Clock()
    net, new = http_after(monkeypatch, "Thu, 01 Jan 1970 00:05:00 GMT", c)
    monkeypatch.setattr(ats.time, "time", lambda: c.now + .75)
    assert new().json(GH) == {} and [t for t, _ in net.asked] == [0, 300]


def test_an_answer_ends_the_wait(monkeypatch):
    c = Clock()
    net, new = http_after(monkeypatch, "600", c)
    assert new().json(GH) == {} and ats._ASKED == {} and new().json(GH) == {} and [t for t, _ in net.asked] == [0, 600, 600]


def test_the_runs_of_the_program_keep_the_wait(monkeypatch, tmp_path):
    c = Clock()
    net = Transport(monkeypatch, lambda url, n: (429, {"Retry-After": "3600"}, ""), c)
    s = Settings({"ats": {"enabled": True, "directory": False, "boards": [{"ats": "greenhouse", "board": "acme", "company": "Acme"}], "title_keywords": ["analyst"]}, "paths": {"output_dir": str(tmp_path)}}, root=tmp_path)
    for _ in range(2):
        ats._ASKED.clear()
        discovery.collect(s, sleep=lambda x: None)
    assert len(net.asked) == 1


@pytest.mark.parametrize("size,ok", [(100, True), (101, False)])
def test_the_largest_answer_that_is_read(monkeypatch, size, ok):
    c = Clock()
    Transport(monkeypatch, lambda url, n: '"' + "x" * (size - 2) + '"', c)
    http = ats.Http(sleep=c.sleep, clock=lambda: c.now)
    if ok:
        assert len(http.open(GH, max_bytes=100, whole=True)[1]) == 100
    else:
        with pytest.raises(ValueError, match="larger than"):
            http.open(GH, max_bytes=100, whole=True)


# ---------------------------------------------------------------- whose job it is
def lever(text):
    job = {"id": "1", "text": "Data Analyst", "hostedUrl": "https://jobs.lever.co/wattpad/1", "categories": {"location": "Toronto"}, "descriptionPlain": text}
    return fetch("lever", {"https://api.lever.co/v0/postings/wattpad?mode=json": [job]}, {"board": "wattpad", "company": "Wattpad"})


@pytest.mark.parametrize("text", [
    "Join WEBTOON as a Data Analyst. You analyze data with SQL.", "At WEBTOON, the Data Analyst will analyze data with SQL.", "At WEBTOON, you analyze data with SQL.", "WEBTOON is looking for a Data Analyst who knows SQL.",
    "About the job\nAt WEBTOON, every analyst writes SQL.", "Join WEBTOON! You analyze data with SQL.", "WEBTOON seeks an experienced analyst."])
def test_a_text_of_a_third_company_on_lever_is_asked_about(tmp_path, text):
    (found,), http = lever(text)
    _, out = letter_for(tmp_path, found)
    assert out.needs_review and any("the employer may be WEBTOON" in p for p in out.check.problems) and found["board_owner"] == "Wattpad" and len(http.calls) == 1


def test_a_text_of_a_third_company_on_workday_is_asked_about():
    (found,), http = workday([("Cytiva Sweden AB", "Join Beckman Coulter Diagnostics as a Data Analyst. We are part of Danaher.")])
    assert found["company"] == "Danaher" and found["employer_unsure"] == "Beckman Coulter Diagnostics / Cytiva Sweden AB" and len(http.calls) == 2


@pytest.mark.parametrize("text", [
    "Join Wattpad as a Data Analyst.", "At Wattpad, the Data Analyst will write SQL.", "Join WEBTOON as a Data Analyst. Wattpad is where stories begin.", "Join Our Team as a Data Analyst.", "Join Us and write SQL.", "Join Today!",
    "At Toronto, the office is open.", "At Head Office, the team meets.", "Our Client is looking for a Data Analyst.", "The Company is seeking an analyst.", "The Data Analyst is looking for a pattern.", "Join Data Science and write SQL.",
    "We use Tableau. Tableau is looking for trends."])
def test_other_names_are_not_asked_about(text):
    assert "employer_unsure" not in settle({"title": "Data Analyst", "description": text, "company": "Wattpad"}, "Wattpad")


# ---------------------------------------------------------------- the directory
SUPER, SOLACE, RITUAL, FABLE = "https://boards.greenhouse.io/super", "https://jobs.ashbyhq.com/solace", "https://boards.greenhouse.io/ritual", "https://jobs.ashbyhq.com/fable"


@pytest.mark.parametrize("company,url,ok", [
    ("Super.com (Canada)", SUPER, False), ("Super.com（加拿大）（软件）", SUPER, False), ("Super.com（加拿大） (software)", SUPER, False), ("Super.com - Canada", SUPER, False), ("Super.com Canada", SUPER, False), ("SUPER.COM [Canada]", SUPER, False),
    ("Solace (Canadian software)", SOLACE, False), ("Solace, Canada", SOLACE, False), ("Solace（医疗导航）", SOLACE, True), ("Solace (医疗导航)", SOLACE, True), ("Ritual（加密 AI）", RITUAL, True), ("Ritual (vitamins)", RITUAL, False),
    ("Fable (Canada)", FABLE, False), ("Fable Security", FABLE, True), ("dbt Labs (US)", "https://boards.greenhouse.io/fivetran", False), ("Bolt (payments)", "https://jobs.ashbyhq.com/bolt", False), ("Acme (Canada)", "https://jobs.ashbyhq.com/acme", True)])
def test_a_shared_name_needs_the_right_company_in_any_language(tmp_path, company, url, ok):
    got = directory.merge([row(company, url)], tmp_path / "none.json", dry_run=True)
    assert (got["added"], got["ready"]) == ((1, True) if ok else (0, False))


def test_what_the_list_says_behind_a_name_is_no_part_of_it():
    assert directory.entry(row("Acme（加拿大）（软件）", "https://jobs.ashbyhq.com/acme"))["company"] == "Acme"


# ---------------------------------------------------------------- a whole run over the directory
def test_a_mixed_run_counts_every_company(monkeypatch, tmp_path):
    seen = []

    def read(self, b):
        seen.append(b)
        if len(seen) <= 84:
            raise ValueError("no answer")
        found = ats.Found()
        if len(seen) == 85:
            found.append(ats.row(site=b.ats, board=b.board, company=b.company, title="Data Analyst", location="Toronto, ON", url="https://acme.example/1", description="You write SQL."))
            found.missed = [ValueError("one page")]
        return found
    monkeypatch.setattr(ats.Fetcher, "fetch", read)
    jobs, path = discovery.collect(Settings({"ats": {"enabled": True, "companies_at_once": 1}, "paths": {"output_dir": str(tmp_path)}}, root=tmp_path), sleep=lambda x: None)
    notices = " | ".join(json.loads((path / "manifest.json").read_text(encoding="utf-8"))["notices"])
    assert len(seen) == 1502 and [j.title for j in jobs] == ["Data Analyst"] and "84 of the 1502 companies" in notices and seen[84].company in notices.split("only in part")[1]
