"""Problems found by using the app as a new user would: templates must stay templates, Greenhouse links must import,
ranking without a model must make sense, and the submit note must follow the apply link."""

import shutil
from pathlib import Path

import pytest
import yaml

from accuratejob.ats import fetch_job_url
from accuratejob.checks.facts import allowed_text, rule_check
from accuratejob.config import load_personal, load_settings, strip_template
from accuratejob.embeddings import Embedder
from accuratejob.matching import score_job, skill_groups, title_match
from accuratejob.models import Job
from accuratejob.resume_parse import merge_into_profile
from accuratejob.routing import submission_channel

ROOT = Path(__file__).resolve().parents[1]
DRAFT = {"basics": {"first_name": "Sam", "last_name": "Example"}, "skills": ["python"],
         "experience": [{"title": "Analyst", "company": "Real Co", "bullets": ["Wrote Python reports."]}]}
# the template shipped before: copies made with it are still on people's computers
OLD_TEMPLATE = {"basics": {"first_name": "YOUR_FIRST_NAME", "city": "Toronto"}, "skills": [["python"], ["xgboost"], ["docker"]],
                "education": [{"school": "Example University", "degree": "BSc"}],
                "experience": [{"title": "Data Analyst Intern", "company": "COMPANY", "bullets": ["..."]}],
                "projects": [{"name": "PROJECT NAME", "tech": ["Python", "XGBoost"], "bullets": ["..."]}],
                "target": {"years_of_experience": 1, "roles": ["data analyst"]}}


class NoModel:
    def complete_json(self, *a, **k):
        return None


class Http:
    def __init__(self, page, data=None):
        self.page, self.data, self.asked = page, data, []

    def text(self, url, **kw):
        return self.page

    def json(self, url, **kw):
        self.asked.append(url)
        if self.data is None:
            raise RuntimeError("404")
        return self.data


@pytest.fixture
def new_user(tmp_path):
    """What `accuratejob init` leaves behind."""
    s = load_settings(ROOT / "config/settings.yaml")
    s.raw["paths"] = {"data_dir": str(tmp_path / "data"), "output_dir": str(tmp_path / "out"), "db_path": str(tmp_path / "j.sqlite")}
    (tmp_path / "data").mkdir()
    for name in ("profile", "story_bank", "answer_bank"):
        shutil.copy(ROOT / f"data/{name}.example.yaml", tmp_path / "data" / f"{name}.yaml")
    return s


@pytest.mark.parametrize("template", [yaml.safe_load((ROOT / "data/profile.example.yaml").read_text()), OLD_TEMPLATE])
@pytest.mark.parametrize("union", [True, False])
def test_template_never_ends_up_in_the_merged_profile(template, union):
    m = merge_into_profile(template, DRAFT, union=union)
    assert [e["company"] for e in m["experience"]] == ["Real Co"]
    assert not m.get("projects") and not m.get("education")
    assert skill_groups(m) == [["python"]]
    assert m["basics"]["first_name"] == "Sam" and not m["basics"].get("city")


def test_filled_in_profile_is_left_alone():
    mine = {"basics": {"first_name": "Sam", "city": "Toronto"}, "skills": [["docker"]], "target": {"roles": ["data analyst"]},
            "education": [{"school": "Example University", "degree": "BSc"}],
            "experience": [{"title": "Analyst", "company": "", "bullets": ["Real work."]}, {"title": "Lead", "company": "COMPANY", "bullets": ["Real work."]}]}
    assert strip_template(mine) == mine


def test_template_stories_are_not_facts(new_user):
    path = new_user.data_dir / "story_bank.yaml"
    assert load_personal(new_user).stories == []
    # an older copy: no approved flag, example facts
    path.write_text(yaml.safe_dump({"stories": [{"id": "example_hard_problem", "title": "One line", "action": "...", "result": "...",
                                                 "facts": ["about 100 thousand rows", "XGBoost", "PostgreSQL"]}]}))
    pd = load_personal(new_user)
    pd.profile = merge_into_profile(pd.profile, DRAFT)
    assert pd.stories == []
    problems = " ".join(rule_check("I used XGBoost and PostgreSQL on about 100 thousand rows.", allowed_text(pd.profile, pd.stories)))
    assert "xgboost" in problems and "postgresql" in problems and "100" in problems
    path.write_text(yaml.safe_dump({"stories": [{"id": "mine", "title": "Fix", "action": "I fixed it.", "result": "It worked."}]}))
    assert len(load_personal(new_user).stories) == 1


API_JOB = {"id": 123, "title": "Data Analyst", "company_name": "Acme", "location": {"name": "Toronto, ON"},
           "content": "&lt;p&gt;You know &lt;b&gt;SQL&lt;/b&gt;.&lt;/p&gt;", "first_published": "2026-12-01T00:00:00Z", "questions": []}


@pytest.mark.parametrize("url", ["https://job-boards.greenhouse.io/acme/jobs/123", "https://boards.greenhouse.io/acme/jobs/123?gh_src=x",
                                 "https://app.careerpuck.com/job-board/acme/job/123?gh_jid=123"])
def test_greenhouse_link_without_json_ld_uses_the_public_api(url):
    http = Http("<html><div id=root></div></html>", API_JOB)
    r = fetch_job_url(url, http)
    assert (r["title"], r["company"], r["location"], r["description"], r["date_posted"]) == (
        "Data Analyst", "Acme", "Toronto, ON", "You know SQL.", "2026-12-01")
    assert r["site"] == "greenhouse" and "application" in r
    assert http.asked[0] == "https://boards-api.greenhouse.io/v1/boards/acme/jobs/123"


def test_company_page_without_a_board_still_refuses_to_guess():
    http = Http("<html></html>", API_JOB)
    with pytest.raises(ValueError, match="No job data"):
        fetch_job_url("https://careers.acme.example/role?gh_jid=123", http)
    assert http.asked == []


def test_title_match():
    roles = ["data analyst", "data engineer"]
    assert title_match("Senior Data Analyst, Growth", roles) == 1
    assert title_match("Jr. Policy Analyst", roles) == 0.25
    assert title_match("Account Executive", roles) == 0
    assert title_match("Data Analyst", []) is None


def _score(s, pd, title, text):
    return score_job(Job(title, title, "Acme", "", "", text), pd, s, NoModel(), Embedder(s, force_offline=True))


def test_without_a_model_the_real_match_outranks_a_job_with_one_known_word(new_user):
    pd = load_personal(new_user)
    pd.profile = merge_into_profile(pd.profile, {**DRAFT, "skills": ["python", "sql", "excel", "tableau", "pandas"]})
    real = _score(new_user, pd, "Data Analyst", "You write Python reports with SQL, Excel and Tableau. Power BI is required.")
    policy = _score(new_user, pd, "Jr. Policy Analyst", "You draft policy briefs for the board. Excel is required.")
    lacking = _score(new_user, pd, "Data Engineer", "You need Python, Spark, Kafka, Airflow, Scala, Docker and Kubernetes.")
    assert real.score == 4 and policy.score == 2 and lacking.score == 2
    assert real.raw > policy.raw


@pytest.mark.parametrize("url, kind, words", [
    ("https://ca.indeed.com/viewjob?jk=1", "login", "Indeed"),
    ("https://mcgill.wd3.myworkdayjobs.com/McGill/job/x", "login", "Workday"),
    ("https://jobs.lever.co/acme/1", "captcha", "Lever"),
    ("https://careers.stantec.com/job/1", "unknown", "company's own site"),
    ("", "login", "Indeed"),
])
def test_submit_note_follows_the_apply_link(url, kind, words):
    ch = submission_channel(Job("1", "Data Analyst", "Acme", "", url, "SQL", site="indeed"))
    assert ch["human_check"] == kind and words in ch["why"] and ch["auto_submit"] is False
