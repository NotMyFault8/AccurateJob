"""Several resume versions + importing jobs by link: all offline (fictional Sam Example, fake HTTP).

- PDF layouts without bullet symbols (dots drawn as graphics), page numbers inside the text, wrapped headings and skill lines
- merging versions: the same role / a renamed project becomes one entry, one of any near-identical sentences is kept
- the generated resume picks only the most relevant bullets per role, one wording per achievement, the rest as alternates
- single job links: Workday (JSON-LD + city in the path), SuccessFactors (microdata), removing tracking parameters
- interface backend: the resume library keeps every parse, merges all, the demo workspace is read-only, paths are restricted
"""

from __future__ import annotations

import json

import pytest

from accuratejob.ats import clean_job_url, fetch_job_url, fetch_job_urls, microdata_posting
from accuratejob.embeddings import Embedder
from accuratejob.models import Job
from accuratejob.resume import resume_markdown, same_fact, tailor_resume
from accuratejob.resume_parse import merge_into_profile, normalize, rule_parse, same_project
from accuratejob.ui.api import ApiError
from test_ui import app, root  # noqa: F401  (pytest fixtures)

PLAIN = """SAM EXAMPLE
Ottawa, ON · 613 555 0199 · sam.example@example.com
Education
Example University — Bachelor of Arts | Sep 2018 – Jun 2022
Major: Geography; Minors: Economics;
Relevant coursework: Probability, Linear
Algebra, Time Series
Technical Skills
Programming: Python (pandas, scikit-learn), SQL (Snowflake,
PostgreSQL), R
Statistics: hypothesis testing, survey weight
calibration
Experience
Northwind Analytics — Data Analyst Intern | Ottawa, ON | May 2025 – Dec 2025
Wrote Snowflake SQL joining 700K+ readings across 4 station tables to build weekly
energy-use datasets.
1 / 2
Drew Tableau maps on parking demand for Planning; cut report
printing by roughly 3 days each quarter.
Example Health — Research Assistant | Remote (Ottawa, ON) |
Jan 2024 – Dec 2024
Cleaned survey data in R and flagged duplicate respondent records for the study team.
Selected Projects
Library Loan Forecaster | GitHub | Python, LightGBM, PostgreSQL,
Airflow
Forecast how many library loans each branch will issue next month using
90K cleaned records.
2 / 2
Plotted LightGBM forecasts beside a seasonal average for branch managers.
"""


def test_rules_parse_resume_without_bullet_glyphs():
    text = normalize(PLAIN, wrapped=True)
    assert "1 / 2" not in text and "2 / 2" not in text                    # page number lines removed
    d = rule_parse(text)
    exp = {e["company"]: e for e in d["experience"]}
    assert set(exp) == {"Northwind Analytics", "Example Health"}
    n = exp["Northwind Analytics"]
    assert n["title"] == "Data Analyst Intern" and n["location"] == "Ottawa, ON" and (n["start"], n["end"]) == ("2025-05", "2025-12")
    assert n["bullets"] == ["Wrote Snowflake SQL joining 700K+ readings across 4 station tables to build weekly energy-use datasets.",
                            "Drew Tableau maps on parking demand for Planning; cut report printing by roughly 3 days each quarter."]
    h = exp["Example Health"]                                               # heading ends with | and the date wraps to the next line
    assert h["title"] == "Research Assistant" and h["location"] == "Remote (Ottawa, ON)" and h["start"] == "2024-01"
    p = d["projects"][0]
    assert p["name"] == "Library Loan Forecaster"
    assert p["tech"] == ["Python", "LightGBM", "PostgreSQL", "Airflow"]      # wrapped tech stack rejoined
    assert len(p["bullets"]) == 2 and p["bullets"][0].endswith("90K cleaned records.")
    assert len(d["education"]) == 1                                         # wrapped coursework doesn't become a second school
    assert d["education"][0]["school"] == "Example University" and d["education"][0]["major"] == "Geography"
    assert {"Snowflake", "PostgreSQL", "R", "survey weight calibration"} <= set(d["skills"])


def test_double_bullet_glyph_and_double_dash_separator():
    d = rule_parse(normalize("Sam Example\nEDUCATION\nExample University —— Bachelor of Arts Sep 2018 - Jun 2022\n"
                             "EXPERIENCE\nNorthwind Analytics | Data Analyst Intern  May 2025 - Dec 2025\n"
                             "• • Wrote weekly SQL reports for the finance team.\n"))
    assert d["education"][0]["school"] == "Example University"
    assert d["experience"][0]["bullets"] == ["Wrote weekly SQL reports for the finance team."]


V1 = {"basics": {"first_name": "Sam"},
      "experience": [{"company": "Northwind Analytics", "title": "Data Analyst Intern", "start": "2025-05", "end": "present",
                      "bullets": ["Wrote Snowflake SQL joining 700K+ readings across 4 station tables to build weekly datasets.",
                                  "Drew Tableau maps on parking demand for Planning."]}],
      "projects": [{"name": "Library Loan Forecaster", "tech": ["Python", "LightGBM"],
                    "bullets": ["Forecast how many library loans each branch will issue next month."]}],
      "education": [{"school": "Example University", "degree": "BSc"}], "skills": ["Python", "SQL"]}
V2 = {"basics": {"first_name": "Sam", "email": "sam.example@example.com"},
      "experience": [{"company": "Northwind Analytics", "title": "Data Analyst Intern", "start": "2025-05", "end": "2025-12",
                      "location": "Ottawa, ON",
                      "bullets": ["Wrote Snowflake SQL to join 700K+ readings across 4 station tables to build weekly datasets.",   # nearly identical
                                  "Prepared Snowflake energy datasets by joining about 700K+ readings from 4 station tables.",     # another wording
                                  "Presented parking findings to the planning team every week."]}],
      "projects": [{"name": "Library Loan Risk System", "tech": ["Python", "Airflow"],                              # same project with a new name
                    "bullets": ["Scheduled Airflow loads of 90K library loan records."]},
                   {"name": "Survey Quality Checker", "bullets": ["Flagged duplicate survey responses."]}],
      "education": [{"school": "Example University", "major": "Statistics"}], "skills": ["Python", "Tableau"]}


def test_union_merge_of_resume_versions():
    assert same_project("Churn Alert Scoring Model", "Churn Scoring and Alert Monitoring Platform")
    assert same_project("Library Loan Forecaster", "Library Loan Risk System")
    assert not same_project("Library Loan Forecaster", "Survey Quality Checker")
    assert not same_project("Bike Rental Prediction", "Library Loan Prediction")            # only one content word in common
    m = merge_into_profile(merge_into_profile({}, V1), V2, union=True)
    (e,) = m["experience"]
    assert e["end"] == "present" and e["location"] == "Ottawa, ON"                          # the first one wins, empty fields are filled
    assert len(e["bullets"]) == 4                                                           # the nearly identical sentence isn't repeated
    assert [p["name"] for p in m["projects"]] == ["Library Loan Forecaster", "Survey Quality Checker"]
    assert m["projects"][0]["tech"] == ["Python", "LightGBM", "Airflow"] and len(m["projects"][0]["bullets"]) == 2
    assert m["education"] == [{"school": "Example University", "degree": "BSc", "major": "Statistics"}]
    assert m["basics"]["email"] == "sam.example@example.com"
    assert ["Tableau"] in m["skills"] and sum([a.casefold() for a in g] == ["python"] for g in m["skills"]) == 1   # spelling kept, no case duplicates
    # the default (union=False) still replaces whole sections: used while the profile is the template
    assert merge_into_profile(V1, V2)["projects"] == V2["projects"]


def test_model_dates_and_split_minor_are_corrected_by_rules():
    from accuratejob.resume_parse import parse_resume, structure_warnings

    class FakeLLM:
        def complete_json(self, task, system, user, schema):
            return {"basics": {"first_name": "Sam", "last_name": "Example", "email": "sam.example@example.com"},
                    "education": [{"school": "Example University", "degree": "Bachelor of Arts", "graduated": "2018-09"},
                                  {"school": "Example University", "degree": "Minors", "major": "Economics"}],   # the minor was split into its own entry
                    "experience": [{"company": "Northwind Analytics", "title": "Data Analyst Intern", "start": "2025-12",
                                    "end": "2025-05", "bullets": []}],                                         # start and end swapped
                    "projects": [{"name": "Library Loan Forecaster", "tech": ["Airflow", "Apache Airflow"], "bullets": []}],
                    "skills": ["Python"]}

    res = parse_resume(PLAIN.encode(), "sam.txt", FakeLLM())
    assert all(ed["graduated"] == "2022-06" and ed["degree"] == "Bachelor of Arts" for ed in res["draft"]["education"])
    (edu,) = merge_into_profile({}, res["draft"])["education"]                               # the split-off entry is folded back
    assert edu["major"] == "Geography"
    e = res["draft"]["experience"][0]
    assert (e["start"], e["end"]) == ("2025-05", "2025-12")
    assert structure_warnings({"education": [{"school": "X University", "degree": "Minors", "graduated": "2025"}]})
    m = merge_into_profile({}, {"projects": [{"name": "P one two", "tech": ["Airflow", "Apache Airflow", "SQL", "PostgreSQL"]}]})
    assert m["projects"][0]["tech"] == ["Airflow", "Apache Airflow", "SQL", "PostgreSQL"]    # unchanged inside a single draft
    m = merge_into_profile(m, {"projects": [{"name": "P one two", "tech": ["apache airflow", "Docker"]}]}, union=True)
    assert m["projects"][0]["tech"] == ["Airflow", "Apache Airflow", "SQL", "PostgreSQL", "Docker"]


class Emb(Embedder):
    def __init__(self):
        self.backend, self.calls = "fake", 0

    def similarity(self, a, b):
        jd = a[0].casefold()
        return [[sum(w in jd for w in t.casefold().split()) / max(1, len(t.split())) for t in b]]


def test_resume_plan_picks_top_bullets_and_one_wording_per_fact():
    assert same_fact(V2["experience"][0]["bullets"][1], V1["experience"][0]["bullets"][0])
    assert not same_fact(V1["experience"][0]["bullets"][1], V1["experience"][0]["bullets"][0])
    profile = merge_into_profile(merge_into_profile({}, V1), V2, union=True)
    profile["projects"] += [{"name": f"Extra {i}", "bullets": [f"Did extra thing {i}."]} for i in range(3)]
    job = Job("j1", "Data Analyst", "Acme", "Toronto", "", "Snowflake SQL datasets and Tableau dashboards for energy use")
    plan = tailor_resume(job, profile, Emb(), limits={"max_bullets_per_role": 2})
    (sec,) = plan["sections"]
    kept = [b for b in sec["bullets"] if b["keep"]]
    assert len(kept) == 2 and len(sec["bullets"]) == 4                                      # the set of texts is unchanged, only marked
    assert not any(same_fact(a["text"], b["text"]) for a in kept for b in kept if a is not b)
    assert any("achievement" in b.get("why_not", "") for b in sec["bullets"])
    assert sum(p["selected"] for p in plan["projects"]) == 3 and plan["limits"]["max_projects"] == 3
    md = resume_markdown(job, plan)
    assert "alternate" in md and "Projects not selected" in md
    assert sum(md.count(b["text"]) for b in sec["bullets"]) == 4                            # alternates are written out too, so you can swap them back


# ---------------------------------------------------------------- importing by link
WORKDAY_PAGE = """<html><head><script type="application/ld+json">{"@context":"http://schema.org","@type":"JobPosting",
"title":"Data Analyst","hiringOrganization":{"name":"Example Bank Inc."},"identifier":{"value":"JR42"},
"datePosted":"2026-11-02","employmentType":"FULL_TIME",
"jobLocation":{"@type":"Place","address":{"addressLocality":"HQ - 1 Example St","addressCountry":"Canada"}},
"description":"&lt;p&gt;Build SQL reports.&lt;/p&gt;"}</script></head><body></body></html>"""
SF_PAGE = """<html><head><title>Analyst, Insights Job Details | Example Consulting</title></head><body>
<h1><span itemprop="title">Analyst, Insights </span></h1>
<span class="joblayouttoken-label">Posting Start Date: 12/14/26</span>
<span itemprop="description"><p><strong>Reference code: </strong>9876<br><strong>Primary Location: </strong>Toronto, ON</p></span>
<span itemprop="description"><p>You will build dashboards in Power BI and SQL.</p><ul><li>Python</li></ul></span>
</body></html>"""


class FakeHttp:
    def __init__(self, pages):
        self.pages, self.seen = pages, []

    def text(self, url):
        self.seen.append(url)
        if url not in self.pages:
            raise OSError("404")
        return self.pages[url]


def test_clean_job_url_drops_tracking_and_workday_apply():
    assert clean_job_url("https://ex.wd3.myworkdayjobs.com/Site/job/Toronto-ON/Data-Analyst_JR42/apply?source=LinkedIn") \
        == "https://ex.wd3.myworkdayjobs.com/Site/job/Toronto-ON/Data-Analyst_JR42"
    assert clean_job_url("https://www.example.com/careers/job/analyst_123?dept=Data&gh_src=abc&gh_jid=123") \
        == "https://www.example.com/careers/job/analyst_123?gh_jid=123"
    with pytest.raises(ValueError):
        clean_job_url("javascript:alert(1)")


def test_fetch_job_url_workday_jsonld_and_successfactors_microdata():
    wd = "https://ex.wd3.myworkdayjobs.com/Site/job/Toronto-ON/Data-Analyst_JR42"
    sf = "https://careers.example.ca/job/Analyst,-Insights/9876-en_US"
    http = FakeHttp({wd: WORKDAY_PAGE, sf: SF_PAGE.replace("<body>", "<body><!-- rmkcdn.successfactors.com -->")})
    r = fetch_job_url(wd + "/apply?source=LinkedIn", http)
    assert http.seen == [wd]
    assert (r["site"], r["company"], r["title"], r["ats_job_id"]) == ("workday", "Example Bank Inc.", "Data Analyst", "JR42")
    assert r["location"] == "Toronto, ON (HQ - 1 Example St, Canada)"                       # the city comes from the path
    assert r["job_url"] == wd and r["description"] == "Build SQL reports."
    s = fetch_job_url(sf + "?src=JB-1", http)
    assert (s["site"], s["company"], s["title"], s["location"], s["date_posted"], s["ats_job_id"]) == \
        ("successfactors", "Example Consulting", "Analyst, Insights", "Toronto, ON", "2026-12-14", "9876")
    assert "Power BI" in s["description"] and "- Python" in s["description"]
    rows, errors = fetch_job_urls([wd, "https://nowhere.example/job/1", wd], http)          # a repeated link is fetched once
    assert len(rows) == 1 and len(errors) == 1 and "OSError" in errors[0]["error"]
    assert microdata_posting("<html><body>no job here</body></html>") is None


# ---------------------------------------------------------------- interface backend: resume library
def _resume(company: str, bullet: str) -> bytes:
    return (f"Sam Example\nsam.example@example.com\nEXPERIENCE\n{company} | Data Analyst Intern  May 2025 - Dec 2025\n"
            f"- {bullet}\nSKILLS\nPython, SQL\n").encode()


def test_resume_library_keeps_each_parse_and_merges_all(app, root):
    for name, company, bullet in (("v1.txt", "Northwind Analytics", "Wrote weekly SQL reports for the finance team."),
                                  ("v2.txt", "Northwind Analytics", "Built Power BI dashboards for the facilities team.")):
        t = app.tasks.wait(app.parse_resume(_resume(company, bullet), name, "rules")["task"], timeout=30)
        assert t.status == "done", t.error
    rec = json.loads((root / "data/resume/.parsed/v2.txt.json").read_text(encoding="utf-8"))
    assert rec["method"] == "rules" and rec["summary"]["missing"] == 0 and rec["sha256"]
    lib = app.resume_library()["resumes"]
    assert [r["name"] for r in lib] == ["v2.txt", "v1.txt", "alex_demo_resume.txt"]         # newest first
    assert all(r["parsed"] and not r["parsed"]["stale"] for r in lib[:2]) and lib[2]["parsed"] is None   # the old file was never parsed
    m = app.merge_resume_library()
    north = [e for e in m["merged"]["experience"] if e["company"] == "Northwind Analytics"]
    assert len(north) == 1 and len(north[0]["bullets"]) == 2 and m["sources"] == ["v2.txt", "v1.txt"]
    assert app.merge_resume_library(["v1.txt"])["sources"] == ["v1.txt"]
    step = next(c for c in app.checklist(app.settings()) if c["id"] == "resume")
    assert "3 uploaded" in step["detail"]                                                   # leave out .parsed / .backups
    (root / "data/resume/v1.txt").write_bytes(b"changed")
    assert next(r for r in app.resume_library()["resumes"] if r["name"] == "v1.txt")["parsed"]["stale"]
    with pytest.raises(ApiError):
        app.resume_record("../../config/settings.yaml")
    with pytest.raises(ApiError):
        app.merge_resume_library("v1.txt")                                                  # must be a list


def test_demo_workspace_does_not_store_parse_results_or_import_urls(app, root):
    app.set_workspace("demo")
    t = app.tasks.wait(app.parse_resume(_resume("Northwind Analytics", "Wrote weekly SQL reports."), "x.txt", "rules")["task"], timeout=30)
    assert t.status == "done" and not (root / "samples/demo_data/resume/.parsed").exists()
    with pytest.raises(ApiError) as e:
        app.run_pipeline({"mode": "urls", "urls": "https://ex.wd3.myworkdayjobs.com/Site/job/Toronto-ON/A_JR1"})
    assert e.value.status == 403
    app.set_workspace("main")
    with pytest.raises(ApiError):
        app.run_pipeline({"mode": "urls", "urls": "not a url"})


def test_example_banks_are_templates_not_facts(tmp_path):
    from accuratejob.config import load_personal, load_settings

    d = tmp_path / "data"
    d.mkdir()
    (d / "story_bank.example.yaml").write_text(
        "stories:\n  - id: s1\n    title: Demo story\n    action: '...'\n    facts: ['about 9 million rows']\n")
    (d / "answer_bank.example.yaml").write_text("answers:\n  - id: a1\n    question: Why?\n    answer: I like data.\n")
    (d / "profile.yaml").write_text("basics: {first_name: Sam}\n")
    s = load_settings(None)
    s.raw["paths"] = {**(s.raw.get("paths") or {}), "data_dir": str(d)}
    pd = load_personal(s)
    assert pd.stories == [] and pd.answers == [] and pd.using_examples == ["story_bank", "answer_bank"]


def test_location_country_code_and_sparse_skill_evidence():
    from accuratejob.matching import skill_coverage, unsupported_terms
    from accuratejob.models import Job
    from accuratejob.profile_rules import detect_province, is_canada

    assert detect_province("Toronto, ON, CA") == "ON" and is_canada("Toronto, ON, CA")
    assert detect_province("San Jose, CA") is None
    for place in ("Victoria, Australia", "Surrey, UK", "Hamilton, New Zealand", "Waterloo, IA", "Richmond, Virginia", "London, England", "Ontario, California"):
        assert not is_canada(place), place
    for place, code in (("Victoria, BC", "BC"), ("Surrey, British Columbia, Canada", "BC"), ("Hamilton, Ontario", "ON"), ("Toronto; London, UK", "ON"), ("St. John's, NL", "NL")):
        assert detect_province(place) == code, place
    cov, matched, _ = skill_coverage("Forecasting role. Advanced Excel required.", [["excel"], ["python"]])
    assert matched == ["excel"] and cov < 0.7                    # only 1 skill word found: not full marks
    assert skill_coverage("Python, SQL and Excel", [["python"], ["sql"], ["excel"]])[0] == 1.0
    job = Job(id="j1", site="t", url="u", title="Forecasting Analyst", company="Northwind",
              location="Toronto, ON", description="Experience with JDA Software and Excel. SQL a plus.")
    assert unsupported_terms("Has JDA and Excel experience; strong SQL.", job, "Skills: excel, python") == ["sql", "JDA"]
