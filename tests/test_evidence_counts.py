"""Scores need evidence: none caps the score, the same skill counts once, a quote must be about the requirement,
an accepted equivalent replaces the degree, and "Python, not Java" doesn't ask for Java."""
import pytest

from accuratejob.config import PersonalData, Settings
from accuratejob.matching import check_requirements, evidence_units, score_job
from accuratejob.models import Job
from accuratejob.negation import asserted


class Emb:
    backend = "mock"

    def similarity(self, queries, docs):
        return [[0.5 for _ in docs] for _ in queries]


class LLM:
    model = ""
    local = None

    def __init__(self, *rows):
        self.rows = [dict(zip(("requirement", "priority", "kind", "status", "evidence"), r)) for r in rows]

    def complete_json(self, *a, **k):
        return {"requirements": self.rows}


def person(bullets, *, skills=(), roles=("data analyst",), education=(), title="Analyst", years=5):
    return PersonalData(profile={"skills": list(skills), "education": list(education), "target": {"years_of_experience": years, "roles": list(roles)},
                                 "experience": [{"title": title, "company": "Northwind", "start": "2020-01", "end": "2024-01", "bullets": list(bullets)}]})


def score(tmp_path, jd, pd, *rows, title="Data Analyst"):
    s = Settings({"paths": {"data_dir": str(tmp_path / "data"), "output_dir": str(tmp_path / "out")}}, root=tmp_path)
    return score_job(Job("1", title, "Acme", "Toronto, ON", "", jd), pd, s, LLM(*rows), Emb())


# ---------------------------------------------------------------- #5 no evidence
def test_a_title_match_alone_is_not_a_quick_job(tmp_path):
    barista = person(["Served 200 customers a day", "Trained new baristas"], title="Barista")
    m = score(tmp_path, "Join our growing company. You will work with great people.", barista)
    assert m.score <= 2 and "Nothing in your profile backs this job up; max 2" in m.rationale


def test_unmet_requirements_alone_are_no_evidence(tmp_path):
    barista = person(["Served 200 customers a day"], title="Barista")
    m = score(tmp_path, "Own our forecasting roadmap. Shape pricing decisions.", barista,
              ("Own our forecasting roadmap", "must", "domain", "unmet", ""), ("Shape pricing decisions", "must", "domain", "unmet", ""))
    assert m.score <= 2


def test_real_evidence_is_not_capped(tmp_path):
    m = score(tmp_path, "Write SQL queries. Build dashboards in Power BI.", person(["Wrote SQL queries for finance", "Built Power BI dashboards"], skills=["SQL", "Power BI"]),
              ("Write SQL queries", "must", "tool", "met", "Wrote SQL queries for finance"), ("Build dashboards in Power BI", "must", "tool", "met", "Built Power BI dashboards"))
    assert m.score >= 4 and "max 2" not in m.rationale


# ---------------------------------------------------------------- #8 the same skill counts once
JD_SQL = "SQL. Strong SQL skills. Experience with SQL. Kubernetes. Terraform."


def test_three_wordings_of_one_skill_count_once(tmp_path):
    me = person(["Wrote SQL queries for finance"], skills=["SQL"])
    once = [("SQL", "must", "tool", "met", "Wrote SQL queries for finance"), ("Kubernetes", "must", "tool", "unmet", ""), ("Terraform", "must", "tool", "unmet", "")]
    again = [("Strong SQL skills", "must", "tool", "met", "Wrote SQL queries for finance"), ("Experience with SQL", "must", "tool", "met", "Wrote SQL queries for finance")]
    a, b = score(tmp_path, JD_SQL, me, *once), score(tmp_path, JD_SQL, me, *once[:1], *again, *once[1:])
    assert a.components["llm"] == b.components["llm"] and a.score == b.score == score(tmp_path, JD_SQL, me, *again, *once).score
    assert "Over half the requirements lack evidence; max 3" in b.rationale


def test_missing_skills_are_not_counted_twice_either(tmp_path):
    rows = check_requirements({"requirements": [dict(requirement=r, priority="must", kind="tool", status="unmet", evidence="") for r in
                                                ("Kubernetes", "Experience with Kubernetes", "Kubernetes and Terraform", "Terraform")]},
                              "Kubernetes. Experience with Kubernetes. Kubernetes and Terraform. Terraform.", evidence_units(person(["Wrote SQL"])), profile=person(["Wrote SQL"]).profile)
    assert [r["requirement"] for r in rows] == ["Kubernetes", "Kubernetes and Terraform"]


def test_a_required_wording_beats_a_nice_one():
    me = person(["Wrote SQL queries for finance"])
    rows = check_requirements({"requirements": [
        dict(requirement="SQL is a plus", priority="nice", kind="tool", status="met", evidence="Wrote SQL queries for finance"),
        dict(requirement="Strong SQL skills", priority="must", kind="tool", status="met", evidence="Wrote SQL queries for finance")]},
        "SQL is a plus for juniors. Strong SQL skills.", evidence_units(me), profile=me.profile)
    assert [(r["requirement"], r["priority"]) for r in rows] == [("Strong SQL skills", "must")]


def test_requirements_without_a_named_skill_are_merged_only_when_they_say_the_same():
    me = person(["Presented churn findings"])
    asked = ["Improve warehouse safety", "Improving warehouse safety", "Improve driver schedules", "Warehouse schedules"]
    rows = check_requirements({"requirements": [dict(requirement=r, priority="must", kind="domain", status="unmet", evidence="") for r in asked]},
                              ". ".join(asked), evidence_units(me), profile=me.profile)
    assert [r["requirement"] for r in rows] == [asked[0], *asked[2:]]


# ---------------------------------------------------------------- #8 the quote is about the requirement
@pytest.mark.parametrize("req,quote,status", [
    ("Manage a surgical team", "Presented churn findings to the product team", "unmet"),
    ("Drive a forklift in the warehouse", "Presented churn findings to the product team", "unmet"),
    ("Manage a surgical team", "Led a team of five analysts", "partial"),
    ("Present findings to stakeholders", "Presented churn findings to the product team", "met"),
    ("Analyze customer behaviour", "Customer analysis for the loyalty program", "met"),
    ("Report insights to executives", "Presented churn findings to the product team", "partial"),
])
def test_a_quote_about_something_else_is_no_evidence(req, quote, status):
    me = person(["Presented churn findings to the product team", "Led a team of five analysts", "Customer analysis for the loyalty program"])
    row, = check_requirements({"requirements": [dict(requirement=req, priority="must", kind="domain", status="met", evidence=quote)]},
                              req + ".", evidence_units(me), profile=me.profile)
    assert row["status"] == status, row
    assert bool(row["evidence"]) is (status != "unmet")


def test_a_quote_without_the_named_skill_is_no_evidence_for_it():
    me = person(["Presented churn findings to the product team"])
    row, = check_requirements({"requirements": [dict(requirement="Kafka streaming", priority="must", kind="tool", status="met", evidence="Presented churn findings to the product team")]},
                              "Kafka streaming.", evidence_units(me), profile=me.profile)
    assert row["status"] == "unmet"


# ---------------------------------------------------------------- #13 degree or equivalent
SQL_ROWS = [("Write SQL queries", "must", "tool", "met", "Wrote SQL queries for finance"), ("Build dashboards in Power BI", "must", "tool", "met", "Built Power BI dashboards"),
            ("Python scripts", "must", "tool", "met", "Python scripts for month-end checks")]


@pytest.mark.parametrize("sentence,quoted,free", [
    ("Bachelor's degree or equivalent experience", "Bachelor's degree or equivalent experience", True),
    ("Bachelor's degree in business, or an equivalent combination of education and experience", "Bachelor's degree in business", True),
    ("Bachelor's degree in business", "Bachelor's degree in business", False),
    ("Bachelor's or Master's degree", "Bachelor's or Master's degree", False),
    ("Bachelor's degree or equivalent", "Bachelor's degree or equivalent", False),           # an equivalent diploma
])
def test_an_accepted_equivalent_replaces_the_degree(tmp_path, sentence, quoted, free):
    me = person(["Wrote SQL queries for finance", "Built Power BI dashboards", "Python scripts for month-end checks"], skills=["SQL", "Power BI", "Python"])
    jd = f"Write SQL queries. Build dashboards in Power BI. Python scripts.\n{sentence}."
    m = score(tmp_path, jd, me, *SQL_ROWS, (quoted, "must", "degree", "unmet", ""))
    assert ("No source text for the education requirement; max 3" in m.rationale) is not free
    assert (m.score > 3) is free and ("equivalent experience" in m.rationale) is free


# ---------------------------------------------------------------- #14 "Python, not Java"
@pytest.mark.parametrize("text,gone,kept", [
    ("We work in Python, not Java.", ["java"], ["python"]), ("Python (not Java) is our language", ["java"], ["python"]), ("Python rather than Java", ["java"], ["python"]),
    ("We use Python instead of Java", ["java"], ["python"]), ("Python as opposed to Java or Scala", ["java", "scala"], ["python"]), ("Python, not Java or Scala", ["java", "scala"], ["python"]),
    ("Python, not Java, SQL and Spark", ["java"], ["python", "sql", "spark"]), ("用 Python 而不是 Java", ["java"], ["python"]), ("Python 而非 Java", ["java"], ["python"]),
    ("Not only Java but also Python", [], ["java", "python"]), ("Python, not just Java", [], ["java", "python"]), ("SQL rather than only Excel", [], ["sql", "excel"]),
    ("Java, not Java 8 only", [], ["java"]), ("If not Java, then Python", [], ["java", "python"]),
])
@pytest.mark.parametrize("side", ["job", "own"])
def test_the_rejected_alternative_is_no_skill(text, gone, kept, side):
    left = asserted(text, side).lower()
    assert [t for t in gone if t in left] == [] and [t for t in kept if t not in left] == [], left
