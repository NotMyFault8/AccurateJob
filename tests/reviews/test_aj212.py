"""AJ-215: what the second review of the AJ-200 repairs (AJ-212) still found. The 37 sentences are its own list; those without a number are the same kind in other words."""
import json

import pytest
import yaml
from test_aj200_app import API, PAGES, SITE, SPOKEN, backups, letter_for, workday
from test_aj200_facts import delivered
from test_eligibility import D, K, N, experience, look
from test_extensions import FakeHttp
from test_invented_experience import BASE, JOB, OWN, TRUE, answer, letter, model
from test_settings_files import files, web  # noqa: F401
from fake_checker import json_task, says

from accuratejob import ats as A
from accuratejob import directory
from accuratejob.checks.grounding import actions, ground_sentences
from accuratejob.discovery import _row_to_job
from accuratejob.employer import settle
from accuratejob.models import ApplicationPackage, FilterResult, MatchReport
from accuratejob.report import write_package

SAYS = {"drop": D, "note": N, "keep": K}

# ---------------------------------------------------------------- years
LISTED = [
    (1, "P0-1", "note", "We require you to analyze 10 years of customer data and have 2 years of experience."),
    (2, "P0-1", "note", "We require you to analyze 10 years of customer data, with 2 years of experience."),
    (3, "P0-1", "note", "We require you to analyze 10 years of customer data. We require 2 years of experience."),
    (4, "P0-1", "keep", "Salary range: candidates with 5+ years of experience qualify for the higher band."),
    (5, "P0-1", "keep", "5+ years of experience qualifies for a higher salary."),
    (6, "P0-2", "note", "Minimum 5 years of experience or 2 with a bachelor's degree."),
    (7, "P0-2", "note", "Minimum 5 years of experience or 2 for candidates with a degree."),
    (8, "P0-2", "note", "We require 5 years of experience. This requirement is waived for degree holders."),
    (9, "P0-2", "note", "We require 5 years of experience. Candidates with a degree need no experience."),
    (10, "P0-2", "note", "We require 5 years of experience. No experience required with a degree."),
    (11, "P0-2", "note", "We require 5 years of experience unless you have a degree."),
    (12, "P0-2", "drop", "At least 6 years of experience required, and the degree requirement can be waived."),
    (13, "P0-3", "note", "Senior: 6 years of experience. Junior: 1+."),
    (14, "P0-3", "note", "Junior: 1+. Senior: 6 years of experience."),
    (15, "P0-3", "note", "Analyst I: 1+. Analyst II: 6 years of experience."),
    (16, "P0-3", "note", "Analyst I: no experience required. Analyst II: 6 years of experience."),
    (17, "P0-3", "note", "7+ years of experience for Senior, 10+ for Staff or 2+ for Junior."),
    (18, "P0-3", "note", "7+ years of experience for Senior, 10+ for Staff, no experience required for Junior."),
    (19, "P0-3", "note", "7+ years of experience for Senior, 10+ for Staff, 2+ for Junior."),
    (20, "P0-3", "note", "7+ years of experience for Senior, 10+ for Staff, 0 for Junior."),
    (21, "P0-3", "note", "7+ years of experience for Senior, 10+ for Staff, 2 years for Junior."),
    (22, "P0-3", "drop", "7+ years for Senior, 10+ for Staff."),
    (23, "P0-4", "keep", "5+ years of experience (preferred, but not a prerequisite)."),
    (24, "P0-4", "keep", "5+ years of experience (preferred but not compulsory)."),
    (25, "P0-4", "keep", "5+ years of experience (preferred, but not a requirement)."),
    (26, "P0-4", "keep", "5+ years of experience (preferred but not required for this role)."),
    (27, "P0-4", "keep", "5+ years of experience (preferred but not necessary)."),
    (28, "P0-4", "keep", "5+ years of experience (preferred, not essential for this role)."),
    (29, "P1-1", "note", "Minimum 6 years of experience. We welcome new graduates to our internship program, including this opening."),
    (30, "P1-1", "note", "Minimum 6 years of experience. We welcome new graduates to our internship program, including this role."),
    (31, "P1-1", "drop", "Minimum 6 years of experience required. We welcome new graduates to our virtual career fair."),
    (32, "P1-1", "drop", "Minimum 6 years of experience required. New graduates are welcome to apply for our summer internships."),
    (33, "P1-2", "drop", "Required: 5 years of experience and bonus points for SQL."),
    (34, "P1-2", "drop", "Required: 5 years of experience and extra points awarded for Excel."),
    (35, "P1-2", "drop", "Required: 5 years of experience and Python is a bonus."),
    (36, "P1-2", "drop", "5 years of experience required and Excel is a plus."),
    (37, "P1-2", "keep", "Bonus points for 5 years of experience and extra points for Excel."),
]


@pytest.mark.parametrize("n,item,expected,text", LISTED)
def test_the_sentences_of_the_review(n, item, expected, text):
    assert look(text)[1] == SAYS[expected], experience(text)


@pytest.mark.parametrize("expected,text", [
    # P0-1: each number of years with its own words
    ("note", "You will review 12 years of claims records and bring 2 years of experience."), ("drop", "You will review 12 years of claims records and must have 6 years of experience."),
    ("drop", "Analyze 3 years of customer data. 5+ years of experience required."), ("drop", "7 years of data analysis experience required."), ("drop", "5+ years of data and reporting experience."),
    ("keep", "Pay: those with 8+ years of experience are placed in the upper range."), ("drop", "Salary: $90k. 5+ years of experience required."),
    ("drop", "Salary range $90k-$110k. Candidates must have 5+ years of experience."), ("drop", "Minimum 5 years of experience required; salary depends on experience."),
    ("drop", "8+ years of experience in investment banking, top tier management consulting or corporate development."), ("drop", "8+ years of experience closing sales with the highest tier of Enterprise customers."),
    # P0-2: a way in without the years, and a waiver of something else
    ("note", "5+ years of experience, but 2 for candidates holding a master's degree."), ("note", "At least 6 years of experience. That requirement does not apply to degree holders."),
    ("note", "6 years of experience required. This may be waived for candidates with a degree."), ("note", "Degree holders do not need experience. Everyone else needs 6 years of experience."),
    ("drop", "6 years of experience required. The background check can be waived."), ("drop", "6 years of experience required, and the application fee is waived."),
    ("drop", "Candidates with a degree need 5 years of experience."), ("drop", "5 years of experience and a degree required."),
    # P0-3: every level counts, in any order and form
    ("note", "3+ years for Intermediate, 6+ for Senior, 0-1 for Junior."), ("note", "Junior (1+), Intermediate (3+), Senior (6+ years of experience)."), ("note", "Senior Analyst: 7+ years. Analyst: 2+."),
    ("note", "Level 1: 0-1. Level 2: 5+ years of experience."), ("note", "7+ years for a Senior Analyst; 1+ for a Junior Analyst."), ("drop", "7+ years of experience. Mentor junior analysts."),
    ("drop", "6+ years of experience. You will support senior leaders and junior staff."), ("drop", "7+ years for Senior and 5+ for Lead."),
    # P0-4: not needed, in other words
    ("keep", "5 years of experience is preferred but never a requirement."), ("keep", "5+ years of experience would be nice, though it is not a strict requirement for this position."),
    ("keep", "5+ years of experience preferred, but not mandatory to apply."), ("drop", "5+ years of experience required. A degree is preferred but not a prerequisite."),
    ("drop", "5+ years of experience is not optional."), ("drop", "Minimum 5 years of experience (banking preferred)."), ("drop", "Minimum 5 years of experience (not optional)."),
    # P1-1 and AJ-212-A: welcome to this job, or to something else
    ("drop", "6 years of experience required. New graduates are welcome at our hiring events."), ("drop", "6 years of experience required. We encourage new graduates to join our upcoming online information session."),
    ("drop", "6 years of experience required. New graduates are welcome to apply to our summer analyst program."), ("drop", "6 years of experience required. New graduates are welcome in our internship program, not this role."),
    ("drop", "6 years of experience required. New graduates are welcome to our internships, but not to this opening."), ("note", "6 years of experience required. New graduates are welcome to apply for this position."),
    ("note", "6 years of experience required. New graduates are encouraged to apply."), ("note", "6 years of experience required. We welcome new graduates to all our roles, this position included."),
    ("note", "6 years of experience required. We welcome new graduates to the Data Analyst position."),
    # P1-2: a wish beside the years
    ("drop", "Minimum 5 years of experience, and Tableau is an asset."), ("drop", "5+ years of experience required, plus Python would be nice."), ("drop", "Excel is a plus and 5+ years of experience is required."),
    ("drop", "At least 5 years of experience required with bonus points for SQL."), ("drop", "5 years of experience is required but a degree is optional."), ("note", "5+ years of experience and Python is a plus."),
    ("keep", "Ideally 5+ years of experience and Python."), ("keep", "5+ years of experience is a plus and Python is required."), ("keep", "5 years of experience and a degree are preferred."),
])
def test_the_same_in_other_words(expected, text):
    assert look(text)[1] == SAYS[expected], experience(text)


# ---------------------------------------------------------------- P0-5: number, object, recipient and what a word points at, together
FALSE = ["I wrote 800K+ reports and presented churn findings to the product team.", "I joined sensor readings with weather tables and presented these findings to the product team.",
         "I joined sensor readings with weather tables and presented the data to the product team.", "I wrote 800K+ KPI reports."]
CHECKERS = {"agrees": None, "disagrees": json_task(says("unsupported")), "is missing": lambda *a, **k: None}


def checked_by(kind, sentence):
    """The writing model of the review, with a checker that agrees with all, disagrees with all, or gives no answer."""
    llm = model(f"Dear Hiring Team,\n\nI’m applying for the Data Analyst role at Acme. {TRUE} {sentence}\n\nBest regards,\nSam Example")
    if CHECKERS[kind]:
        llm.complete_json.side_effect = CHECKERS[kind]
    return llm


@pytest.mark.parametrize("checker", CHECKERS)
@pytest.mark.parametrize("sentence", FALSE)
def test_a_false_combination_reaches_no_file(tmp_path, sentence, checker):
    out = letter(tmp_path, sentence, llm=checked_by(checker, sentence))
    assert sentence not in out.text and TRUE in out.text
    for text in delivered(tmp_path, out):
        assert sentence.rstrip(".") not in text and TRUE.rstrip(".") in text


@pytest.mark.parametrize("checker", CHECKERS)
def test_two_facts_of_their_own_stay_in_one_sentence(tmp_path, checker):
    sentence = "I wrote Snowflake SQL and presented churn findings to the product team."
    out = letter(tmp_path, sentence, llm=checked_by(checker, sentence))
    assert all(sentence.rstrip(".") in text for text in delivered(tmp_path, out))


@pytest.mark.parametrize("sentence", FALSE[1:3])
def test_a_false_combination_reaches_no_answer(tmp_path, sentence):
    out = answer(tmp_path, OWN.replace(OWN.split(". ")[0] + ".", sentence))
    folder = write_package(ApplicationPackage(JOB, FilterResult(True), MatchReport(4, .8, {}, [], []), answers=[out]), tmp_path / "out")
    text = " ".join((folder / "answers.md").read_text(encoding="utf-8").split())
    assert sentence not in text and out.text == BASE["answer"] and OWN.split(". ")[0] in text


W, P = "Wrote Snowflake SQL to join 800K+ sensor readings with weather tables for weekly KPI reports.", "Presented churn findings to the product team."
ARCHIVED = ["Archived the pricing report and read churn findings."]
KPI = ["Built weekly KPI reports in SQL.", "Presented weekly KPI reports to the product team.", "Trained the churn model.", "Tested the churn model on 40 accounts."]
NOW = ["Build dashboards in Tableau and present findings to the product team."]


def holds(text, facts):
    rows = ground_sentences(text, facts, "Acme", skills=["SQL", "Python", "Snowflake"], units=[("experience", "Data Analyst Intern at Northwind", f) for f in facts], title="Data Analyst")
    return all(r["supported"] for r in rows)


@pytest.mark.parametrize("text,facts", [
    ("I joined 800K+ weather tables.", [W, P]), ("I presented the data to the product team.", [W, P]), ("I presented analyst findings to the product team.", [W, P]),
    ("I joined sensor readings with weather tables. I presented these findings to the product team.", [W, P]), ("I wrote Snowflake SQL to join sensor readings, then presented those findings to the product team.", [W, P]),
    ("I wrote weekly KPI reports and presented the findings to the product team.", [W, P]), ("I read the pricing report.", ARCHIVED), ("I archived churn findings.", ARCHIVED),
    ("I presented dashboards to the product team.", NOW), ("I tested 40 models.", KPI), ("I built 40 reports.", KPI),
])
def test_words_of_true_lines_put_together_wrongly(text, facts):
    assert not holds(text, facts)


@pytest.mark.parametrize("text,facts", [
    ("I joined 800K+ sensor readings with weather tables.", [W, P]), ("I joined 800K+ readings.", [W, P]), ("As a Data Analyst Intern at Northwind, I presented churn findings to the product team.", [W, P]),
    ("I archived the pricing report.", ARCHIVED), ("I read churn findings.", ARCHIVED), ("I archived the pricing report and read churn findings.", ARCHIVED), ("I presented findings to the product team.", NOW),
    ("I built weekly KPI reports in SQL and presented these reports to the product team.", KPI), ("I built weekly KPI reports in SQL. I presented these reports to the product team.", KPI),
    ("I trained the churn model and tested the model on 40 accounts.", KPI),
])
def test_what_points_at_its_own_evidence_stays(text, facts):
    assert holds(text, facts)


def test_a_verb_that_looks_the_same_in_the_past_begins_an_action():
    assert len(actions(ARCHIVED[0])) == 2 and len(actions(NOW[0])) == 2 and len(actions("Built a data set of prices and reports.")) == 1


# ---------------------------------------------------------------- P1-4: [] or {} in the place of a text
@pytest.mark.parametrize("text,field", [
    ("active_model_profile: trial\nmodel_profiles: {trial: {llm: {cloud: {backend: []}}}}", "model_profiles.trial.llm.cloud.backend"), ("active_model_profile: trial\nmodel_profiles: {trial: {llm: {cloud: {backend: {}}}}}", "model_profiles.trial.llm.cloud.backend"),
    ("model_profiles: {trial: {llm: {local: []}}}", "model_profiles.trial.llm.local"), ("model_profiles: {trial: {embeddings: []}}", "model_profiles.trial.embeddings"), ("model_profiles: {trial: []}", "model_profiles"), ("model_profiles: []", "model_profiles"),
    ("model_profiles: {trial: {description: []}}", "model_profiles.trial.description"), ("llm: {local: {model: {}}}", "llm.local.model"), ("llm: []", "llm"), ("cloud_model: []", "cloud_model"), ("cloud_model: {backend: false}", "cloud_model.backend"),
])
def test_an_empty_list_is_no_empty_section(web, text, field):       # noqa: F811
    before, kept = files(web.root), backups(web.root)
    status, error = web.ask("POST", "/api/config", {"text": text + "\n"})
    assert status == 400 and field in error and files(web.root) == before and backups(web.root) == kept


@pytest.mark.parametrize("text", ["model_profiles: {trial: {llm: {cloud: {backend: }}}}", "model_profiles: {trial: {llm: {cloud: {backend: '', escalate_model: false}}}}", "model_profiles:", "llm:\nembeddings:"])
def test_an_empty_section_is_still_fine(web, text):                 # noqa: F811
    active = "active_model_profile: trial\n" if "trial" in text else ""
    assert web.ask("POST", "/api/config", {"text": f"{active}{text}\n"})[0] == 200
    assert [web.ask("GET", page)[0] for page in PAGES] == [200] * len(PAGES) and yaml.safe_load(web.settings.read_text(encoding="utf-8")) == yaml.safe_load(active + text)


# ---------------------------------------------------------------- P1-5 and AJ-212-B: who employs
@pytest.mark.parametrize("text,asked", [(SPOKEN, "Beckman Coulter Diagnostics / Cytiva Sweden"), ("You analyze data. Danaher is an equal opportunity employer.", "Cytiva Sweden")])
def test_two_names_are_asked_about(tmp_path, text, asked):
    rows, http = workday([("Cytiva Sweden AB", text), ("Beckman Coulter, Inc.", SPOKEN)])
    assert rows[0]["company"] == "Danaher" and asked in rows[0]["employer_unsure"] and rows[1]["company"] == "Beckman Coulter Diagnostics" and "employer_unsure" not in rows[1]
    assert len(http.calls) == 1 + len(rows)
    _, out = letter_for(tmp_path, rows[0])
    assert "role at Danaher" in out.text and out.needs_review and any("the employer may be " + asked in p for p in out.check.problems)


def test_the_owner_that_speaks_for_itself_is_not_asked_about():
    for text in ("At Broadcom, you analyze data.", "Broadcom builds chips. Broadcom is an equal opportunity employer."):
        assert "employer_unsure" not in settle({"company": "Broadcom", "description": text, "title": "Data Analyst"}, "Broadcom", "5034 Avago Technologies Sdn. Bhd.")


@pytest.mark.parametrize("org,asked", [("Cytiva", "Cytiva"), ([{"name": "Cytiva"}], "Cytiva"), (["Cytiva", {"name": "Pall"}], "Cytiva / Pall"), (None, ""), (7, ""), ({"name": None}, ""), ({"name": ["Cytiva"]}, "Cytiva"), ([], "")])
def test_an_odd_form_of_one_field_loses_no_job(org, asked):
    routes = {f"{API}/jobs": {"total": 2, "jobPostings": [{"title": "Data Analyst", "externalPath": f"/job/x_{i}"} for i in range(2)]}}
    for i, x in enumerate(({"name": "Danaher"}, org)):
        routes[f"{API}/job/x_{i}"] = {"jobPostingInfo": {"title": "Data Analyst", "jobDescription": "<p>You analyze data.</p>", "location": "Toronto", "jobReqId": f"R{i}"}, "hiringOrganization": x}
    http, kept = FakeHttp(routes), []
    fetcher = A.Fetcher(http, title_ok=lambda t: True, search_terms=["data"])
    registry = A.BoardRegistry([{"ats": "workday", "url": SITE, "company": "Danaher"}])
    counts = A.crawl(registry, fetcher, [], lambda kind, params, rows, **k: kept.append((rows, k.get("status"))), workers=1)
    (rows, status), = kept
    assert len(rows) == 2 and "error" not in str(status) and list(counts.values()) == [2] and len(http.calls) == 3
    assert [r["company"] for r in rows] == ["Danaher"] * 2 and rows[1].get("employer_unsure", "") == asked
    assert _row_to_job(rows[1]).company == "Danaher"


def test_other_readers_take_the_same_forms():
    page = lambda org: json.loads(json.dumps({"title": "Data Analyst", "hiringOrganization": org, "jobLocation": {"address": ["Toronto"]}}))         # noqa: E731
    row = lambda org: A._row_from_ld(page(org), A.Board("jsonld", company="Acme"), "https://acme.example/1")                                        # noqa: E731
    assert [row(o)["company"] for o in ("Beta", {"name": "Beta"}, [{"name": "Beta"}], None, 7)] == ["Beta", "Beta", "Beta", "Acme", "Acme"] and row(None)["location"] == "Toronto"
    job = {"title": "Data Analyst", "content": "x", "id": 1, "absolute_url": "https://x.example/1", "location": {"name": "Toronto"}, "offices": ["Toronto"]}
    http = FakeHttp({"https://boards-api.greenhouse.io/v1/boards/acme/jobs?content=true": {"jobs": [{**job, "location": "Toronto"}, {**job, "id": 2}]}})
    assert len(A.Fetcher(http, title_ok=lambda t: True).fetch(A.Board("greenhouse", "acme"))) == 2


def test_a_job_that_can_not_be_read_at_all_leaves_the_others():
    fetcher = A.Fetcher(FakeHttp({}), title_ok=lambda t: True)
    found = fetcher._take([{"n": 1}, 5, {"n": 2}], lambda x: "Data Analyst", lambda x: {"location": "Toronto", "n": x["n"]})
    assert [r["n"] for r in found] == [1, 2] and "can't be read" in str(fetcher._this.missed[0])


# ---------------------------------------------------------------- the directory
def test_a_board_that_nothing_ties_to_the_company_is_out(tmp_path):
    assert not any(r["company"] == "Bolt" for r in directory.load())
    res = directory.merge([{"company": "Bolt", "careers_url": "https://jobs.ashbyhq.com/bolt", "confidence": "确信"}], tmp_path / "c.json", dry_run=True)
    assert res["added"] == 0 and "nothing on this job board shows" in res["problems"][0]


def test_a_board_has_the_name_of_the_company_that_hires_there(tmp_path):
    """The jobs on it are about measuring proteins: Nomic Bio. A letter would have named Nomic AI."""
    assert [r["company"] for r in directory.load() if r.get("board") == "nomic"] == ["Nomic Bio"]
    res = directory.merge([{"company": "Nomic AI", "careers_url": "https://jobs.ashbyhq.com/nomic", "confidence": "确信"}], tmp_path / "c.json", dry_run=True)
    assert res["added"] == 0 and "Nomic Bio" in res["problems"][0]
