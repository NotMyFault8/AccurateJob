"""Project tech stacks (profile.projects[].tech): parse → save → skill matching / project order / writing FACTS / fact checks. All offline."""

from __future__ import annotations

import numpy as np
import pytest

from accuratejob.checks.facts import allowed_text, rule_check
from accuratejob.config import PersonalData
from accuratejob.matching import profile_text, project_tech, skill_coverage, skill_groups
from accuratejob.models import Job
from accuratejob.resume import resume_markdown, tailor_resume
from accuratejob.resume_parse import drop_missing, merge_into_profile, parse_resume, rule_parse, verify
from accuratejob.tailoring.rewriter import _profile_facts
from accuratejob.ui.api import App
from test_resume_parse import LINES
from test_ui import _pdf, root  # noqa: F401  (fixture)

PROFILE = {
    "skills": [["python"], ["sql", "postgresql"], ["airflow"], ["docker"]],
    "projects": [
        {"name": "Trial Risk Model", "tech": ["Python", "XGBoost", "NLP", "Apache Airflow"],
         "bullets": ["Predicted early trial termination from registry text."]},
        {"name": "Delay Dashboard", "tech": ["Tableau"], "bullets": ["Built a delay dashboard for operations."]},
    ],
}
JD = "We need Python, SQL and NLP experience; XGBoost is a plus. You will build Airflow pipelines."


def test_rules_extract_tech_lines_but_not_sentences():
    d = rule_parse("\n".join([
        "Sam Example", "PROJECTS",
        "Library Loan Forecaster GitHub project", "Python, Apache Airflow, PostgreSQL, Docker",
        "- Built an Airflow pipeline.",
        "Survey Checker | Python, pandas", "- Flagged speeders.",
        "Course Project", "Worked with a team of four, in two sprints, to build a model.", "- Did things."]))
    assert [(p["name"], p["tech"]) for p in d["projects"]] == [
        ("Library Loan Forecaster", ["Python", "Apache Airflow", "PostgreSQL", "Docker"]),
        ("Survey Checker", ["Python", "pandas"]),
        ("Course Project", [])]                       # a sentence isn't a tech stack


def test_model_tech_is_verified_and_filled_from_rules():
    pytest.importorskip("pypdf")

    class FakeLLM:
        def complete_json(self, *a, **k):
            return {"basics": {"first_name": "Sam"}, "education": [], "experience": [], "skills": ["Python"],
                    "projects": [{"name": "Library Loan Forecaster", "tech": ["Python", "Apache Airflow", "Kubernetes"],
                                  "bullets": []},
                                 {"name": "Survey Quality Checker", "bullets": []}]}       # the model missed tech

    res = parse_resume(_pdf(LINES), "resume.pdf", FakeLLM())
    by = {c["path"]: c["status"] for c in res["checks"]}
    assert by["projects[0].tech.Apache Airflow"] == "verbatim"
    assert by["projects[0].tech.Kubernetes"] == "missing"                   # not in the source → not saved by default
    kept = drop_missing(res["draft"], res["checks"])
    assert kept["projects"][0]["tech"] == ["Python", "Apache Airflow"]
    assert kept["projects"][1]["tech"] == ["Python", "pandas"]              # filled in by the rules
    merged = merge_into_profile({"skills": [["python"]]}, kept)
    assert merged["projects"][1]["tech"] == ["Python", "pandas"]


def test_skill_groups_add_project_tech_without_double_counting():
    groups = skill_groups(PROFILE)
    assert project_tech(PROFILE) == ["Python", "XGBoost", "NLP", "Apache Airflow", "Tableau"]
    # python / airflow are already in the skills section (Apache Airflow is covered by airflow) → no repeats; xgboost / nlp / tableau are added
    assert groups[4:] == [["xgboost"], ["nlp"], ["tableau"]]
    without, m0, miss0 = skill_coverage(JD, PROFILE["skills"])
    with_tech, m1, miss1 = skill_coverage(JD, groups)
    assert "xgboost" in miss0 and "nlp" not in m0          # without tech, NLP is only related (← Python 0.3): scored, never "have"
    assert {"nlp", "xgboost"} <= set(m1) and not ({"nlp", "xgboost"} & set(miss1))
    assert m1.count("airflow") == 1 and with_tech > without


def test_profile_text_includes_projects_and_tech_first():
    txt = profile_text(PersonalData(profile=PROFILE))
    assert txt.splitlines()[0].startswith("Skills: python, sql, airflow, docker, xgboost, nlp, tableau")
    assert "Project Trial Risk Model (Python, XGBoost, NLP, Apache Airflow): Predicted early trial" in txt


def test_project_order_gets_tech_bonus_but_skill_line_stays_unchanged():
    class Emb:                                         # two projects with equal semantic similarity that differ only in tech
        def similarity(self, queries, texts):
            return np.array([[0.5 for _ in texts]])

    job = Job("1", "Data Engineer", "Acme", "Toronto", "", JD)
    profile = {**PROFILE, "projects": list(reversed(PROFILE["projects"]))}
    plan = tailor_resume(job, profile, Emb())
    first = plan["projects"][0]
    assert first["title"] == "Trial Risk Model" and first["tech_hits"] == ["Python", "XGBoost", "NLP"]
    assert first["relevance"] == pytest.approx(0.5 * 1.3) and plan["projects"][1]["relevance"] == 0.5
    assert plan["skills_order"] == ["python", "sql", "airflow", "docker"]    # project words aren't added to the skills line
    md = resume_markdown(job, plan)
    assert "*Python, XGBoost, NLP, Apache Airflow*  <!-- JD matches: Python, XGBoost, NLP -->" in md


def test_writer_facts_and_fact_check_know_project_tech():
    facts = _profile_facts(PROFILE)
    assert "Projects: Trial Risk Model (Python, XGBoost, NLP, Apache Airflow); Delay Dashboard (Tableau)" in facts
    allowed = allowed_text(PROFILE, [])
    assert not [p for p in rule_check("I used NLP and XGBoost in a project.", allowed) if "Skills" in p]
    assert rule_check("I used Kubernetes.", allowed) == ["Skill without a source: kubernetes"]


def test_profile_save_normalizes_tech(root):  # noqa: F811
    app = App(root, probe_ollama=False)
    prof = app.profile()["profile"]
    prof["projects"] = [{"name": "A", "tech": "Python", "bullets": []},
                        {"name": "B", "tech": [" SQL ", "SQL", "", "dbt"], "bullets": []}]
    app.save_profile({"profile": prof})
    saved = app.profile()["profile"]["projects"]
    assert [p["tech"] for p in saved] == [["Python"], ["SQL", "dbt"]]
