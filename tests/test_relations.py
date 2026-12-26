"""AJ-038 P06, P08: the same words are not the same statement, and what the matching infers is no fact about you."""
import pytest

from accuratejob.checks.facts import Permission, allowed_text, rule_check, skill_permission
from accuratejob.checks.grounding import ground_sentences
from accuratejob.checks.relations import mismatch

SQL = "I used SQL but not Kubernetes for the monthly sales reports sent to our finance team."


@pytest.mark.parametrize("claim,source,why", [
    ("I used Kubernetes but not SQL for the monthly sales reports sent to our finance team.", SQL, "polarity"),
    ("I used SQL and Kubernetes for the monthly sales reports sent to our finance team.", SQL, "polarity"),
    ("I deployed Kubernetes services at Northwind.", "I have never deployed Kubernetes services at Northwind.", "polarity"),
    ("I used Spark for the reports.", "I used neither Spark nor Kafka for the reports.", "polarity"),
    ("I used Kafka for the reports.", "I used neither Spark nor Kafka for the reports.", "polarity"),
    ("I led the monthly report.", "I helped prepare the monthly report.", "action"),
    ("I prepared and built the monthly report.", "I helped build the monthly report.", "action"),
    ("I used Kubernetes for a course project.", "I learned Kubernetes for a course project.", "action"),
    ("I deployed the churn model to production.", "I built the churn model as a prototype.", "action"),
    ("I independently improved the process.", "The team improved the process.", "action"),
    ("I improved the process.", "The team improved the process.", "actor"),
    ("I wrote the report.", "My manager wrote the report and I checked it.", "actor"),
    ("I deployed Kubernetes and learned SQL reports.", "I learned Kubernetes and deployed SQL reports.", "action"),
    ("Project B cut costs by 20% and Project A cut costs by 5%.", "Project A cut costs by 20% and Project B cut costs by 5%.", "number"),
    ("I sent finance reports to the sales team.", "I sent sales reports to the finance team.", "recipient"),
])
def test_the_same_words_with_another_meaning(claim, source, why):
    assert mismatch(claim, source) == why
    assert ground_sentences(claim, [source])[0]["supported"] is False


def test_sentence_boundaries_and_roles():
    for claim, source in (("I managed production systems.", "I did not manage production systems."), ("I never managed production systems.", "I managed production systems."),
                          ("Alice managed Bob and I watched.", "Bob managed Alice and I watched them."), ("I trained it on about 9 million rows.", "Trained it on about 2 million rows.")):
        assert not ground_sentences(claim, [source])[0]["supported"], claim


@pytest.mark.parametrize("claim,source", [
    (SQL, SQL), ("For the monthly sales reports sent to our finance team I used SQL but not Kubernetes.", SQL),
    ("I built and deployed the churn model in Python.", "Built and deployed the churn model in Python."),
    ("I built reports in SQL and dashboards in Tableau.", "Built reports and dashboards in SQL and Tableau."),
    ("I helped build the monthly report.", "Built the monthly report."), ("I used Kubernetes for deployments.", "Deployed services with Kubernetes for deployments."),
    ("I wrote the report and my manager presented it.", "I wrote the report and my manager presented it."),
    ("I have never deployed Kubernetes.", "I have never deployed Kubernetes."),
    ("I presented churn findings to the product team.", "Presented churn findings to the product team."),
    ("I used SQL and Python.", "SQL, Python"),
])
def test_the_same_statement_in_other_words(claim, source):
    assert mismatch(claim, source) == ""


def test_one_project_s_denial_leaves_the_other_s_experience():
    facts = ["I did not use Kubernetes for the taxi project at Northwind.", "I deployed services with Kubernetes for the store project at Northwind."]
    assert ground_sentences("I deployed services with Kubernetes for the store project at Northwind.", facts)[0]["supported"]
    assert rule_check("I used Kubernetes.", "\n".join(facts)) == []


def test_a_model_that_agrees_with_everything_and_keeps_every_word_changes_nothing(tmp_path):
    from test_invented_experience import BASE, answer
    mine = {**BASE, "answer": SQL + " The reports went out on the first Monday, and I checked every total by hand before that."}
    swapped = mine["answer"].replace("SQL but not Kubernetes", "Kubernetes but not SQL")
    out = answer(tmp_path, swapped, base=mine)
    assert out.text == mine["answer"] and out.model == "none" and out.needs_review and out.attempts == 2


# ---------------------------------------------------------------- P08
def test_what_you_may_say_comes_from_your_own_words():
    own = "Built Spark jobs in Scala. Runs in Docker. Never used Kafka. Deployed with k8s."
    assert skill_permission("spark", own) is Permission.ALLOW and skill_permission("kubernetes", own) is Permission.ALLOW
    assert skill_permission("kafka", own) is Permission.DENY
    for skill in ("pyspark", "airflow", "sql"):
        assert skill_permission(skill, own) is Permission.UNKNOWN
    assert rule_check("I used PySpark and Docker.", own) == ["Skill without a source: pyspark"]
    assert skill_permission("kubernetes", "Runs in Docker.") is Permission.UNKNOWN


def test_weights_and_a_model_s_met_change_no_permission(monkeypatch):
    from accuratejob import skill_evidence
    profile = {"skills": ["Spark", "Scala", "Docker"], "experience": [{"title": "Analyst", "company": "N", "bullets": ["Built Spark jobs in Scala."]}]}
    before = allowed_text(profile, [])
    monkeypatch.setattr(skill_evidence, "BUILTIN", {"pyspark": {"spark": 1.0}, "kubernetes": {"docker": 1.0}})
    assert allowed_text(profile, []) == before and "pyspark" not in before.casefold()
    assert rule_check("I used PySpark and Kubernetes.", before) == ["Skill without a source: pyspark", "Skill without a source: kubernetes"]


def test_a_quote_about_another_skill_proves_nothing():
    assert not ground_sentences("I used Kubernetes for the weekly reports.", ["I used SQL for the weekly reports."])[0]["supported"]


def test_writing_samples_are_no_facts():
    from accuratejob.config import PersonalData
    from accuratejob.matching import evidence_units
    pd = PersonalData(profile={"experience": []}, stories=[], style={"signature_phrases": ["when I ran Kafka at Hooli"], "description": "ran Kafka at Hooli"})
    assert "Hooli" not in allowed_text(pd.profile, pd.stories) and not any("Hooli" in u[2] for u in evidence_units(pd))
