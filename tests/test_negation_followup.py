"""Denials outside skill coverage: the fact check of written text, semantic similarity, degrees and "not required" lists.
Fictional data, fake models, offline."""
from __future__ import annotations

import re
from unittest.mock import Mock

import pytest
from test_skill_evidence import job, person, rows_for, settings

from accuratejob.checks.facts import allowed_text, rule_check
from accuratejob.checks.grounding import ground_sentences
from accuratejob.config import Settings
from accuratejob.filters import apply_filters, required_years
from accuratejob.matching import check_requirements, evidence_units, score_job, semantic_match
from accuratejob.resume import tailor_resume


def me(*bullets, **extra):
    return person(skills=["SQL"], projects=[],
                  experience=[{"title": "Analyst", "company": "Northwind", "bullets": list(bullets)}], **extra)


# ---------------------------------------------------------------- 1. fact check of written text
@pytest.mark.parametrize("line", ["没用过 Spark", "没用过Spark", "没有 Spark 经验", "I have never used Spark.", "No experience with Spark.",
                                  "Note: I don't know Spark.", "Never used Kafka or Spark, wrote SQL daily."])
def test_a_denied_tool_is_no_source(line):
    allowed = allowed_text(me(line).profile, [])
    assert "Skill without a source: spark" in rule_check("I built pipelines in Spark.", allowed)
    assert rule_check("I wrote SQL.", allowed) == []


def test_denials_in_stories_and_the_original_answer_are_no_source():
    story = {"title": "Migration", "action": "Moved reports to SQL.\nI have never used Spark.", "result": "Done."}
    for allowed in (allowed_text(me("Wrote SQL.").profile, [story]), allowed_text(me("Wrote SQL.").profile, [], "I haven't used Spark yet.")):
        assert "Skill without a source: spark" in rule_check("I used Spark.", allowed)


def test_a_denial_does_not_hide_real_use_elsewhere():
    allowed = allowed_text(me("Never used Spark at Northwind.", "Ran Spark jobs at school.").profile, [])
    assert rule_check("I used Spark.", allowed) == []


def test_saying_honestly_that_you_lack_a_tool_is_fine_only_when_your_materials_say_so():
    assert rule_check("I have never used Spark.", allowed_text(me("Never used Spark.").profile, [])) == []
    assert rule_check("I have never used Spark.", allowed_text(me("Wrote SQL.").profile, [])) == ["Skill without a source: spark"]


def test_a_denied_tool_no_list_knows_is_no_source():
    allowed = allowed_text(me("Never used FooDB.").profile, [])
    assert rule_check("I used FooDB.", allowed) == ["Skill without a source: FooDB"]
    assert rule_check("I used FooDB.", allowed_text(me("Used FooDB.").profile, [])) == []


def test_letter_sentences_are_not_backed_by_a_denial():
    def ok(sentence, fact):
        return ground_sentences(sentence, [fact])[0]["supported"]
    assert not ok("I used Spark for weekly reports.", "Never used Spark for weekly reports.")
    assert not ok("I used Spark, not Excel, for weekly reports.", "Used Excel, never used Spark, for weekly reports.")
    assert not ok("I would use Spark first.", "I have never used Spark.")
    assert ok("I would use Spark first.", "Used Spark for weekly reports.")
    assert ok("I have never used Spark for weekly reports.", "Never used Spark for weekly reports.")


# ---------------------------------------------------------------- 2. semantic similarity
class Words:
    """Similarity = shared words, so a denied sentence would score like a real one."""
    backend, model = "mock", "words"

    def __init__(self):
        self.seen = []

    def similarity(self, queries, docs):
        assert all(t.strip() for t in [*queries, *docs])
        self.seen += [*queries, *docs]

        def words(t):
            return set(re.findall(r"\w+", t.casefold()))
        return [[len(words(q) & words(d)) / max(1, len(words(q))) for d in docs] for q in queries]


@pytest.mark.parametrize("jd, denied", [
    ("Experience with Kubernetes required.", "No experience with Kubernetes."),
    ("Experience with Kubernetes required.", "I have never worked with Kubernetes, no experience."),
    ("You have led a team of engineers.", "I have never led a team of engineers."),
    ("需要 Kubernetes 经验", "没有 Kubernetes 经验"),
    ("需要 团队管理 经验", "没有 团队管理 经验"),
])
def test_a_denied_bullet_adds_nothing(tmp_path, jd, denied):
    s = settings(tmp_path)
    base = semantic_match(job(jd), me("Baked bread."), Words(), s)[1]
    assert semantic_match(job(jd), me("Baked bread.", denied), Words(), s)[1] == base
    assert semantic_match(job(jd), me(denied), Words(), s) == (0.0, 0.0)


@pytest.mark.parametrize("line", ["Python experience is not required.", "No Python experience required.", "You do not need Python experience.",
                                  "不需要 Python 经验", "Not required:\n- Python experience"])
def test_a_negated_posting_line_adds_nothing(tmp_path, line):
    pd, s = me("Python experience."), settings(tmp_path)
    base = semantic_match(job("You bring curiosity."), pd, Words(), s)
    assert semantic_match(job("You bring curiosity.\n" + line), pd, Words(), s) == base


def test_the_rest_of_the_sentence_still_counts(tmp_path):
    emb = Words()
    semantic_match(job("You don't need Java, but Python experience is essential."), me("Never used Kubernetes, wrote SQL daily."), emb, settings(tmp_path))
    text = " | ".join(emb.seen)
    assert "Python experience is essential" in text and "wrote SQL daily" in text and "Java" not in text and "Kubernetes" not in text


@pytest.mark.parametrize("text", ["Never missed a deadline in two years.", "Built a tool for users with no coding experience.",
                                  "Cut costs without downtime.", "Not only wrote reports but automated them.",
                                  "Do not use personal data in models.", "没有依赖外部经验独立完成报表", "不会出错的流水线", "无监督学习项目",
                                  "Never wrote a report by hand again after automating it."])
def test_other_negative_wording_is_passed_on_unchanged(tmp_path, text):
    emb = Words()
    semantic_match(job("Experience needed."), me(text), emb, settings(tmp_path))
    assert text in emb.seen


def test_resume_order_does_not_favour_a_denied_bullet():
    plan = tailor_resume(job("Experience with Kubernetes in production"),
                         me("No experience with Kubernetes in production", "Wrote production reports").profile, Words())
    first, last = plan["sections"][0]["bullets"]
    assert first["text"] == "Wrote production reports" and last["similarity"] == 0


# ---------------------------------------------------------------- 3a. degrees
def check(jd, req, kind="degree"):
    pd = me("Wrote SQL daily.")
    return check_requirements({"requirements": [{"requirement": req, "priority": "must", "kind": kind, "status": "unmet",
                                                 "evidence": ""}]}, jd, evidence_units(pd), profile=pd.profile)


@pytest.mark.parametrize("jd, req", [
    ("A bachelor's degree is not required.", "bachelor's degree"), ("No degree required.", "No degree required"),
    ("You don’t need a PhD.", "PhD"), ("We do not require a university degree or diploma.", "university degree or diploma"),
    ("No bachelor's, master's or PhD is needed.", "master's or PhD"), ("不要求本科学历。", "本科学历"), ("学历不限", "学历不限"), ("There is no degree requirement.", "degree"),
    ("没有本科学位也可以申请。", "本科学位"),
])
def test_a_degree_the_posting_does_not_need_is_no_requirement(tmp_path, jd, req):
    assert check(jd, req) == []
    llm = Mock()
    llm.complete_json.return_value = {"requirements": [
        {"requirement": req, "priority": "must", "kind": "degree", "status": "unmet", "evidence": ""},
        {"requirement": "Strong SQL", "priority": "must", "kind": "tool", "status": "met", "evidence": "Wrote SQL daily."}]}
    m = score_job(job(jd + "\nStrong SQL"), me("Wrote SQL daily."), settings(tmp_path), llm, Words())
    assert "education requirement" not in m.rationale and [r["requirement"] for r in m.requirements] == ["Strong SQL"]


@pytest.mark.parametrize("jd, req", [
    ("Bachelor's degree required.", "Bachelor's degree"), ("Candidates who do not have a degree will not be considered.", "degree"),
    ("No exceptions: a degree is required.", "degree"), ("No less than a bachelor's degree is required.", "bachelor's degree"),
    ("A PhD is not required, but a master's degree is.", "master's degree"),
])
def test_a_degree_that_is_needed_stays(jd, req):
    row = check(jd, req)[0]
    assert row["kind"] == "degree" and row["status"] == "unmet" and row["priority"] == "must"


def test_a_degree_that_is_a_plus_is_nice_to_have():
    assert check("A master's degree is not required but is a plus.", "master's degree")[0]["priority"] == "nice"


def test_a_mixed_phrase_is_judged_by_the_part_that_is_asked_for():
    row = check("Strong SQL, no degree required", "Strong SQL, no degree required", "tool")[0]
    assert row["kind"] == "tool" and row["status"] == "met"


def passes(jd):
    return apply_filters(job(jd), Settings({}), {"relocation": {"rule": "all_canada"}, "education": [{"degree": "BSc"}]}).passed


def test_hard_filter_does_not_reject_for_a_phd_nobody_asks_for():
    assert passes("No PhD required.") and passes("Not required:\n- PhD required elsewhere")
    assert not passes("PhD required.") and not passes("No exceptions, PhD required.")


# ---------------------------------------------------------------- 3b. lists under "not required"
@pytest.mark.parametrize("jd", [
    "要求：\n- SQL\n以下不要求：\n- Python\n- Spark\n\n福利：\n- 年假",
    "Requirements:\n- SQL\n\nNot required:\n- Python\n- Spark\n\nBenefits:\n- Time off",
    "## What you need\n- SQL\n\n## What you don't need\n\n- Python\n- Spark",
    "SQL is a must.\n**Not required**\nPython\nSpark",
    "SQL is a must.\n以下技能不要求：Python、Spark",
    "Not required:\n* Python\n* Spark\nWe do work in SQL.",
])
def test_a_not_required_list_asks_for_nothing(jd):
    assert set(rows_for(jd)) == {"sql"}
    assert check(jd, "Spark", "tool") == [] and check(jd, "SQL", "tool")[0]["status"] == "met"


@pytest.mark.parametrize("jd", [
    "Not required:\n- Java\n\nRequirements:\n- Python\n- Spark", "Not required:\n- Java\nWhat we look for\n- Python\n- Spark",
    "What you need (degree not required):\n- Python\n- Spark", "不要求：\n- Java\n任职要求：\n- Python\n- Spark",
    "Not required:\nJava\n\nPython and Spark every day.", "Python and Spark are used here. Java is not required:\nwe mean it.",
])
def test_the_list_ends_where_the_next_part_begins(jd):
    assert {"python", "spark"} <= set(rows_for(jd)) and "java" not in rows_for(jd)


@pytest.mark.parametrize("head", ["Not required, but a plus:", "Not required but nice to have:", "不要求，但加分："])
def test_a_list_of_extras_is_nice_to_have(head):
    row = rows_for(f"SQL\n{head}\n- Python")["python"]
    assert row["priority"] == "nice"


def test_an_extra_inside_a_not_required_list_stays_nice():
    assert rows_for("Not required:\n- Python (a plus)\n- Spark").keys() == {"python"}


@pytest.mark.parametrize("jd, years", [
    ("This role does not require travel and requires 5+ years of experience.", 5), ("No more than 2 years of experience required.", None),
    ("You don't need a degree but 5+ years of experience is required.", 5), ("Must have 5+ years experience and a degree is not required.", 5),
    ("We do not require 5+ years of experience.", None),
])
def test_only_denied_years_are_ignored(jd, years):
    assert required_years(jd) == years


@pytest.mark.parametrize("jd, kept, gone", [
    ("Not required: Java. Python is a must.", "python", "java"), ("What you won't need:\n- Java\n\nPython is a must.", "python", "java"),
    ("There is no Java requirement. Python is a must.", "python", "java"), ("不需要坐班 要求熟悉 Python", "python", "java"),
])
def test_what_follows_a_denial_is_still_read(jd, kept, gone):
    assert kept in rows_for(jd) and gone not in rows_for(jd)
    assert check(jd, "Python", "tool")


def test_years_and_degrees_in_the_list_do_not_count():
    jd = "SQL needed.\nNot required:\n- 8+ years of experience\n- Master's degree\n"
    assert required_years(jd) is None and passes(jd)
    assert check(jd, "Master's degree") == []
    assert required_years("Requirements:\n- 8+ years of experience") == 8
