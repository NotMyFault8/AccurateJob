"""Skill evidence (skill_evidence.py): JD skills expanded into evidence skills with weights, highest weight wins,
three tiers, must / nice weighting, traceable rows, and "related" never reaching writing. Fictional data, fake models, offline."""
from __future__ import annotations

import json
from unittest.mock import Mock

import pytest

from accuratejob.config import PersonalData, Settings
from accuratejob.matching import evidence_units, job_skill_rows, score_job, skill_groups
from accuratejob.models import Job, MatchReport
from accuratejob.skill_evidence import (EvidenceTable, claim_lines, cover, coverage_score, priority, skill_rows, tier,
                                        trace)


def person(**extra):
    return PersonalData(profile={
        "basics": {"first_name": "Sam", "last_name": "Example"},
        "skills": ["SQL", "Python"],
        "target": {"years_of_experience": 1},
        "experience": [{"title": "Data Analyst Intern", "company": "Northwind",
                        "bullets": ["Wrote SQL for weekly KPI reports.", "Cleaned survey data in Python."]}],
        "projects": [{"name": "NYC Taxi Fare Prediction", "tech": ["Python", "XGBoost", "scikit-learn"],
                      "bullets": ["Predicted taxi fares from 4 million trips with a time-ordered split."]}],
        **extra})


def job(desc, title="Data Scientist"):
    return Job("j1", title, "Acme", "Toronto, ON", "https://example.org/jobs/1", desc)


class Emb:
    backend = "mock"

    def similarity(self, queries, docs):
        return [[0.5 for _ in docs] for _ in queries]


def settings(tmp_path, **matching):
    return Settings({"paths": {"data_dir": str(tmp_path / "data"), "output_dir": str(tmp_path / "out")},
                     "matching": matching}, root=tmp_path)


def offline(s):
    from accuratejob.llm import LLMRouter
    return LLMRouter(s, force_offline=True)


def rows_for(desc, pd=None, table=None):
    pd = pd or person()
    return {r["term"]: r for r in skill_rows(desc, evidence_units(pd), skill_groups(pd.profile), table or EvidenceTable())}


# ---------------------------------------------------------------- expansion, highest weight, tiers
def test_machine_learning_is_have_through_xgboost_in_a_project():
    row = rows_for("We need machine learning experience and SQL.")["machine learning"]
    assert row["tier"] == "have" and row["coverage"] == pytest.approx(0.85)
    assert row["via"] == "XGBoost" and row["source"] == "project_name"
    assert trace(row) == "machine learning ✓ ← XGBoost 0.85 (from project NYC Taxi Fare Prediction)"


def test_highest_weight_never_a_sum():
    """Python 0.4 + SQL … are each related evidence for machine learning; several related skills never add up to "have"."""
    pd = person()
    pd.profile["projects"] = []
    row = rows_for("Machine learning is required.", pd)["machine learning"]
    assert row["tier"] == "related" and row["coverage"] == pytest.approx(0.4) and row["via"] == "Python"


@pytest.mark.parametrize("weight,expected", [(1.0, "have"), (0.8, "have"), (0.79, "related"), (0.3, "related"),
                                             (0.29, "gap"), (0.0, "gap")])
def test_tiers(weight, expected):
    assert tier(weight) == expected


def test_gap_when_nothing_supports_the_skill():
    row = rows_for("Kafka streaming experience.")["kafka"]
    assert row["tier"] == "gap" and row["via"] == "" and trace(row) == "kafka ✗ no evidence in your profile"


def test_direct_mention_beats_expansion_and_prefers_concrete_source():
    """SQL is in the skills line and in a bullet: weight 1.0, and the bullet is cited, not the skills line."""
    row = rows_for("Strong SQL.")["sql"]
    assert row["coverage"] == 1.0 and row["source"] == "experience" and row["section"] == "Data Analyst Intern at Northwind"


# ---------------------------------------------------------------- must / nice
def test_priority_from_sentence_and_heading():
    jd = "Requirements:\n- SQL and Python\nNice to have:\n- Tableau\n- Docker is a plus"
    assert priority(["sql"], jd) == "must"
    assert priority(["tableau"], jd) == "nice"
    assert priority(["docker"], jd) == "nice"
    assert priority(["python"], "Python is preferred.\nYou will write Python daily.") == "must"   # one plain mention → must


def test_must_and_nice_weighted_separately():
    rows = [dict(term="sql", coverage=1.0, priority="must"), dict(term="python", coverage=1.0, priority="must"),
            dict(term="r", coverage=1.0, priority="must"), dict(term="kafka", coverage=0.0, priority="nice")]
    assert coverage_score(rows) == pytest.approx(0.8)                     # 0.8·1.0 + 0.2·0.0
    assert coverage_score(rows, weights={"must": 1.0, "nice": 0.0}) == pytest.approx(1.0)
    flipped = [{**r, "priority": "nice" if r["priority"] == "must" else "must"} for r in rows]
    assert coverage_score(flipped) < 0.5                                   # a missing required skill costs far more


def test_few_terms_are_padded():
    assert coverage_score([dict(term="sql", coverage=1.0, priority="must")], min_evidence=3) == pytest.approx(2 / 3)


# ---------------------------------------------------------------- weights: model once per term, cache, fallback, overrides
def fake_llm(answer):
    llm = Mock()
    llm.local.model = "fake:v1"
    llm.require_local = False
    llm.complete_json.side_effect = lambda task, *a, **k: answer if task == "skill_evidence" else None
    return llm


def test_model_weights_are_cached_per_term(tmp_path):
    s = settings(tmp_path)
    llm = fake_llm({"evidence": [{"skill": "Snowflake", "weight": 0.9}, {"skill": "dbt", "weight": 0.8},
                                 {"skill": "SQL", "weight": 0.3}, {"skill": "made up", "weight": 7}]})
    t = EvidenceTable(s, llm)
    w = t.weights("data warehouse")
    assert w["snowflake"] == 0.9 and w["dbt"] == 0.8 and w["sql"] == 0.3 and w["data warehouse"] == 1.0
    assert "made up" not in w or w["made up"] <= 1.0
    assert t.origin["data warehouse"] == "model" and llm.complete_json.call_count == 1
    files = list((tmp_path / "out" / "cache" / "evidence" / "fake_v1").glob("*.json"))
    assert len(files) == 1 and json.loads(files[0].read_text())["term"] == "data warehouse"
    again = EvidenceTable(s, llm)                                          # a new run: read from the cache, no model call
    assert again.weights("data warehouse")["dbt"] == 0.8 and again.origin["data warehouse"] == "model (cached)"
    assert llm.complete_json.call_count == 1
    assert EvidenceTable(s).weights("data warehouse")["dbt"] == 0.8        # checks without a model read the same cache


def test_invalid_model_answer_falls_back_to_builtin_and_is_not_cached(tmp_path):
    s = settings(tmp_path)
    llm = fake_llm({"requirements": []})
    t = EvidenceTable(s, llm)
    assert t.weights("machine learning")["xgboost"] == 0.85 and t.origin["machine learning"] == "built-in"
    assert not (tmp_path / "out" / "cache" / "evidence").exists()
    EvidenceTable(s, llm).weights("machine learning")
    assert llm.complete_json.call_count == 1                                # not asked again for every job in the run


def test_strict_local_mode_raises():
    llm = Mock()
    llm.local.model = "fake:v1"
    llm.require_local = True
    llm.complete_json.side_effect = RuntimeError("local model down")
    with pytest.raises(RuntimeError):
        EvidenceTable(None, llm).weights("machine learning")


def test_settings_override_weights(tmp_path):
    s = settings(tmp_path, evidence_weights={"Machine Learning": {"Python": 0.85}, "Data Warehouse": {"SQL": 0.8}})
    t = EvidenceTable(s)
    assert t.weights("machine learning")["python"] == 0.85 and t.weights("machine learning")["xgboost"] == 0.85
    assert t.origin["machine learning"] == "built-in + settings"
    pd = person()
    pd.profile["projects"] = []
    assert rows_for("Machine learning.", pd, t)["machine learning"]["tier"] == "have"


# ---------------------------------------------------------------- scoring end to end
def test_score_job_no_longer_lists_machine_learning_as_missing(tmp_path):
    s = settings(tmp_path)
    m = score_job(job("Machine learning, SQL and forecasting. Kafka is a plus."), person(), s, offline(s), Emb())
    assert "machine learning" in m.matched_skills and "machine learning" not in m.missing_skills
    assert "forecasting" in m.related_skills                                # ← XGBoost 0.30: related, score only
    assert m.missing_skills == ["kafka"]
    by = {r["term"]: r for r in m.skill_rows}
    assert by["kafka"]["priority"] == "nice" and by["sql"]["priority"] == "must"


def test_report_shows_traceable_rows(tmp_path):
    from accuratejob.models import ApplicationPackage, FilterResult
    from accuratejob.report import write_package
    j = job("Machine learning and SQL; Kafka is a plus.")
    s = settings(tmp_path)
    m = score_job(j, person(), s, offline(s), Emb())
    pkg = ApplicationPackage(job=j, filter=FilterResult(True), match=m, resume={}, answers=[], cover_letter=None)
    text = (write_package(pkg, tmp_path / "q") / "report.md").read_text(encoding="utf-8")
    assert "## Skill coverage" in text
    assert "- machine learning ✓ ← XGBoost 0.85 (from project NYC Taxi Fare Prediction)" in text
    assert "- kafka ✗ no evidence in your profile · nice to have" in text


# ---------------------------------------------------------------- related never reaches writing
def test_claims_include_have_but_never_related():
    pd = person()
    lines = claim_lines(evidence_units(pd), skill_groups(pd.profile), EvidenceTable())
    assert any(x.startswith("machine learning (shown by XGBoost") for x in lines)
    assert not any(x.startswith("forecasting") for x in lines)             # XGBoost is only related to forecasting


def test_fact_check_allows_have_and_flags_related():
    from accuratejob.checks.facts import allowed_text, rule_check
    pd = person()
    allowed = allowed_text(pd.profile, [])
    assert not rule_check("I have applied machine learning to fare prediction.", allowed)
    assert rule_check("I built forecasting models.", allowed) == ["Skill without a source: forecasting"]


def test_letter_never_uses_related_requirement_rows(tmp_path, monkeypatch):
    from accuratejob.tailoring import AnswerBank, cover_letter_from_facts
    from accuratejob.tailoring import letters
    seen = []
    monkeypatch.setattr(letters, "select_bullets", lambda selected, used: seen.extend(selected) or [])
    owner = "Data Analyst Intern at Northwind"
    rows = [dict(requirement="forecasting", status="partial", tier="related", source="experience", section=owner,
                 evidence="Cleaned survey data in Python."),
            dict(requirement="SQL", status="met", source="experience", section=owner, evidence="Wrote SQL")]
    cover_letter_from_facts(job("Forecasting and SQL."), settings(tmp_path), person(), Mock(), AnswerBank([], [], Emb()),
                            [], requirements=rows, plan={"sections": [], "projects": []})
    assert seen == ["Wrote SQL for weekly KPI reports."]


def test_requirement_backstop_marks_related_rows(tmp_path):
    from accuratejob.matching import check_requirements
    pd = person()
    t = EvidenceTable()
    response = {"requirements": [
        dict(requirement="machine learning", priority="must", kind="tool", evidence="", status="unmet"),
        dict(requirement="forecasting", priority="must", kind="tool", evidence="", status="unmet")]}
    rows = {r["requirement"]: r for r in check_requirements(response, "We need machine learning and forecasting.",
                                                           evidence_units(pd), profile=pd.profile, table=t)}
    assert rows["machine learning"]["status"] == "met" and rows["machine learning"]["tier"] == "have"
    assert rows["machine learning"]["via"].startswith("machine learning ✓ ← XGBoost 0.85")
    assert rows["forecasting"]["status"] == "partial" and rows["forecasting"]["tier"] == "related"


# ---------------------------------------------------------------- routing reminders
def test_routing_reminders_follow_tiers(tmp_path):
    from accuratejob.routing import route
    j = job("Machine learning, SQL and forecasting. Kafka is a plus.")
    s = settings(tmp_path)
    m = score_job(j, person(), s, offline(s), Emb())
    plan = route(j, MatchReport(**{**m.__dict__, "score": 4}), s, person(), Emb())
    text = "\n".join(plan["reminders"])
    assert "In the JD but not in your profile: kafka (a gap" in text
    assert "machine learning" not in text.split("In the JD but not in your profile:")[1]
    assert "Only related evidence: forecasting ← XGBoost 0.30" in text


def test_job_skill_rows_use_project_tech(tmp_path):
    rows = {r["term"]: r for r in job_skill_rows(job("Machine learning."), person(), EvidenceTable(settings(tmp_path)))}
    assert rows["machine learning"]["via"] == "XGBoost"
