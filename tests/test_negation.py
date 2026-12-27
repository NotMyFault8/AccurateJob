"""Negated skills (negation.py): a posting that says it does not need X asks for nothing, and "no experience with X" in your
own materials is no evidence of X. Fictional data, fake models, offline."""
from __future__ import annotations

from unittest.mock import Mock

import pytest
from test_skill_evidence import Emb, job, offline, person, rows_for, settings

from accuratejob.matching import check_requirements, evidence_units, score_job, skill_coverage
from accuratejob.negation import asserted
from accuratejob.resume import tailor_resume


def me(*bullets, skills=("SQL",)):
    return person(skills=list(skills), projects=[],
                  experience=[{"title": "Analyst", "company": "Northwind", "bullets": list(bullets)}])


# ---------------------------------------------------------------- the posting
@pytest.mark.parametrize("jd, gone", [
    ("Python is not required.", {"python"}),
    ("Python experience isn’t necessary.", {"python"}),
    ("No Python experience required.", {"python"}),
    ("No prior experience with Python or SQL is needed.", {"python", "sql"}),
    ("You don't need to know Python.", {"python"}),
    ("We do not require Java, Scala, or Python.", {"java", "scala", "python"}),
    ("Python: not required", {"python"}),
    ("Not required: Python, Java", {"python", "java"}),
    ("There is no need for Python.", {"python"}),
    ("Java and Python are not required.", {"java", "python"}),
    ("不需要 Python", {"python"}),
    ("不要求会 Python 或 SQL。", {"python", "sql"}),
    ("无需 Python、SQL 经验", {"python", "sql"}),
    ("Python 经验不是必须的。", {"python"}),
    ("没有 Python 经验也可以申请。", {"python"}),
])
def test_a_skill_the_posting_does_not_need_is_no_requirement(jd, gone):
    assert not gone & set(rows_for(jd))
    assert skill_coverage(jd, [["python"], ["sql"]], min_evidence=1)[0] == 0.5      # neutral, never a full match


@pytest.mark.parametrize("jd, kept, gone", [
    ("Strong Python skills, Java not required.", {"python"}, {"java"}),
    ("You need Python and SQL; Java is not required.", {"python", "sql"}, {"java"}),
    ("Must have Python, Java is not required.", {"python"}, {"java"}),
    ("You don't need Java or Scala, Python and SQL are a must.", {"python", "sql"}, {"java", "scala"}),
    ("You don't need Java, but Python is essential.", {"python"}, {"java"}),
    ("需要 Python 不需要 Java", {"python"}, {"java"}),
    ("不需要 Java，但需要 Python。", {"python"}, {"java"}),
    ("Java is not required for this team.\nThe platform team works in Java daily.", {"java"}, set()),
])
def test_only_the_negated_skill_goes(jd, kept, gone):
    got = set(rows_for(jd))
    assert kept <= got and not gone & got


@pytest.mark.parametrize("jd", [
    "Not only Python but also SQL.", "You cannot do this job without Python and SQL.",
    "Candidates without Python and SQL experience will not be considered.",
    "没有 Python 和 SQL 经验者请勿投递。", "不仅需要 Python 和 SQL，还要会沟通。",
    "You don't need to be an expert in Python, but SQL matters.",
    "You will not use Python alone; SQL too.", "If you do not have Python and SQL experience, please do not apply.",
    "No nonsense: Python and SQL required.",
])
def test_these_still_ask_for_the_skill(jd):
    assert {"python", "sql"} <= set(rows_for(jd))


@pytest.mark.parametrize("jd", ["Python is not required but is a plus.", "Python not required, but preferred.",
                                "不要求 Python，但有经验者优先。", "Python 不是必须的，会的话加分。"])
def test_not_required_but_a_plus_is_nice_to_have(jd):
    assert rows_for(jd)["python"]["priority"] == "nice"


def test_a_plus_for_another_skill_does_not_bring_it_back():
    assert set(rows_for("Python is not required, but SQL is a plus.")) == {"sql"}


# ---------------------------------------------------------------- your own materials
@pytest.mark.parametrize("text", [
    "No experience with Kubernetes.", "I have never used Kubernetes.", "No Kubernetes experience yet.",
    "I haven't worked with Docker or Kubernetes.", "Not familiar with Kubernetes.", "Lacks Kubernetes experience.",
    "Kubernetes: none", "没有 Kubernetes 经验", "从未使用过 Kubernetes。", "不熟悉 Kubernetes", "不会 Docker 和 Kubernetes",
])
def test_a_denied_skill_is_no_evidence(text):
    row = rows_for("Kubernetes required.", me(text))["kubernetes"]
    assert row["tier"] == "gap" and row["coverage"] == 0
    assert skill_coverage("Kubernetes required.", [["sql"]], candidate_text=text)[1:] == ([], ["kubernetes"])


def test_a_denial_in_one_line_leaves_real_evidence_in_another():
    row = rows_for("Kubernetes required.", me("No experience with Kubernetes at Northwind.", "Ran Kubernetes jobs at school."))["kubernetes"]
    assert row["tier"] == "have" and row["quote"].startswith("Ran")
    assert rows_for("SQL required.", me("Never used Kubernetes, wrote SQL daily.", skills=[]))["sql"]["tier"] == "have"


@pytest.mark.parametrize("text", ["Ran Kubernetes jobs with no errors.", "Shipped not only Docker but Kubernetes.",
                                  "Cut Kubernetes costs without downtime.", "Kubernetes jobs never failed."])
def test_other_negative_words_keep_the_evidence(text):
    assert rows_for("Kubernetes required.", me(text))["kubernetes"]["tier"] == "have"


# ---------------------------------------------------------------- the model's checklist, the score, the resume
def check(jd, req, evidence, pd):
    return check_requirements({"requirements": [{"requirement": req, "priority": "must", "kind": "tool", "status": "met",
                                                 "evidence": evidence}]}, jd, evidence_units(pd), profile=pd.profile)


def test_checklist_drops_a_requirement_the_posting_negates():
    pd = me("Used Python daily.")
    assert check("Python is not required.", "Python", "Used Python daily.", pd) == []
    assert check("Python is not required.", "Python is not required", "Used Python daily.", pd) == []
    assert check("Python is required.", "Python", "Used Python daily.", pd)[0]["status"] == "met"


def test_checklist_rejects_a_denial_as_proof():
    pd = me("No experience with Kubernetes.")
    for quote in ("No experience with Kubernetes.", "Kubernetes"):
        assert check("Kubernetes required.", "Kubernetes", quote, pd)[0]["status"] == "unmet"


def test_score_and_resume_ignore_negated_skills(tmp_path):
    s = settings(tmp_path)
    m = score_job(job("Python is not required. Kafka is required."), person(), s, offline(s), Emb())
    assert "python" not in m.matched_skills and m.missing_skills == ["kafka"]
    llm = Mock()
    llm.complete_json.return_value = {"requirements": [{"requirement": "Python", "priority": "must", "kind": "tool",
                                                        "status": "met", "evidence": "Cleaned survey data in Python."}]}
    assert score_job(job("Python is not required. Kafka is required."), person(), s, llm, Emb()).requirements == []
    plan = tailor_resume(job("SQL is a must. Python is not required."), person().profile, Emb())
    assert plan["jd_skills"] == ["SQL"]


def test_text_keeps_its_length():
    text = "SQL needed. Python is not required."
    assert len(asserted(text, "job")) == len(text) and "SQL needed." in asserted(text, "job")
