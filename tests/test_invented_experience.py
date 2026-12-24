"""Invented experience must not pass, in whatever kind of sentence it hides. The model fact check here always finds nothing,
as a weak model often does, so only the program's own checks count."""
from unittest.mock import Mock

import pytest

from accuratejob.checks.facts import hard_claims, missing_claims, words_to_digits
from accuratejob.config import PersonalData, Settings
from accuratejob.models import Job
from accuratejob.tailoring import AnswerBank, cover_letter_from_facts
from accuratejob.tailoring.rewriter import Rewriter

PROFILE = {"basics": {"first_name": "Sam", "last_name": "Example"}, "skills": ["SQL", "Python", "Snowflake"],
           "target": {"years_of_experience": 1},
           "education": [{"degree": "BSc", "major": "Statistics", "school": "University of Toronto", "graduated": "2023-06"}],
           "experience": [{"title": "Data Analyst Intern", "company": "Northwind", "bullets": [
               "Wrote Snowflake SQL to join 800K+ sensor readings with weather tables for weekly KPI reports.",
               "Presented churn findings to the product team."]}]}
JOB = Job("j1", "Data Analyst", "Acme", "Toronto, ON", "https://example.org/1",
          "You will build weekly KPI reports with SQL and present findings to product teams. You will help with the Falcon rollout.")
TRUE = "I wrote Snowflake SQL to join 800K+ sensor readings with weather tables for weekly KPI reports."
INTENT = "I’m applying for the Data Analyst role at Acme."
OWN = ("I wrote Snowflake SQL to join sensor readings with weather tables for weekly KPI reports. I checked the joins by hand first because "
       "the tables used different time zones. Then I presented the churn findings to the product team, and they changed the weekly report.")
BASE = {"id": "a1", "question": "Tell us about a project", "question_type": "project", "approved": True, "answer": OWN}


def model(*replies):
    replies = list(replies)
    m = Mock(writing_tier="local")
    m.complete.side_effect = lambda *a, **k: (replies.pop(0) if len(replies) > 1 else replies[0], "ollama:qwen3:8b")
    m.complete_json.side_effect = lambda task, *a, **k: {"unsupported": []} if task == "fact_check" else None
    return m


def setup(tmp_path):
    return Settings({"paths": {"output_dir": str(tmp_path)}}, root=tmp_path), Mock(**{"similarity.side_effect": lambda q, d: [[.5] * len(d) for _ in q]})


def letter(tmp_path, sentence="", intent=INTENT, greeting="Dear Hiring Team,", name="Sam Example", llm=None):
    settings, emb = setup(tmp_path)
    text = f"{greeting}\n\n{intent} {TRUE} {sentence}\n\nBest regards,\n{name}"
    return cover_letter_from_facts(JOB, settings, PersonalData(profile=PROFILE), llm or model(text), AnswerBank([], [], emb),
                                   highlights=["Data Analyst Intern at Northwind"], hook="build weekly KPI reports with SQL")


def answer(tmp_path, *replies, base=BASE, profile=PROFILE):
    settings, emb = setup(tmp_path)
    pd = PersonalData(profile=profile, answers=[base])
    return Rewriter(settings, pd, model(*replies), AnswerBank(pd.answers, [], emb)).tailor(
        "Tell us about a project you are proud of.", "project", JOB, "build weekly KPI reports with SQL")


miss = pytest.mark.xfail(strict=True, reason="needs a verdict per sentence from the model (not built yet) or a person")


@pytest.mark.parametrize("sentence", [
    "As a certified accountant with eight years in banking, this role is a natural next step.",
    "Ten years of banking experience make this a natural fit.",
    "Leading teams at Google taught this lesson.",
    "Leading large teams taught this lesson.",
    "Spearheaded a company-wide migration.",
    "A decade in finance shapes how these reports get built.",
    "This work won two national awards.",
    "Acme would gain a certified accountant with eight years in banking.",
    "Would a CPA with eight years in banking help your team?",
    "I would bring the habits of a senior manager at Google to your reports.",
    "I presented churn findings to the product team at Google.",
    "I presented churn findings to the product team as a senior manager.",
    "Banking taught the value of careful joins.",
    "I presented churn findings to the product team, winning praise from the CEO.",
    "Google taught the value of careful joins.",
    "These reports ran for twenty-five clients.",
    "The role suits a PhD from MIT.",
    "The team would get a veteran of large migrations.",
    "Having run three departments, the step is small.",
    pytest.param("Nobody else on the last team could build reports this fast.", marks=miss),
    pytest.param("Finance clients at large banks relied on these reports.", marks=miss),
    pytest.param("I presented churn findings to the product team and the executive board.", marks=miss),
])
def test_a_letter_drops_invented_experience(tmp_path, sentence):
    got = letter(tmp_path, sentence).text
    assert sentence not in got and TRUE in got


@pytest.mark.parametrize("intent", [
    "I’m applying for the Data Analyst role at Acme as a certified accountant with eight years in banking.",
    "I am writing to apply for the Data Analyst role at Acme, bringing a PhD from MIT.",
    "I’m applying for the Data Analyst role at Acme after a decade at Google.",
    "I’m applying for the Data Analyst role at Acme, a long-time leader of data teams.",
])
def test_the_opening_can_not_carry_a_claim(tmp_path, intent):
    got = letter(tmp_path, intent=intent).text
    assert intent not in got and "banking" not in got and "MIT" not in got and "Google" not in got and "leader" not in got


@pytest.mark.parametrize("intent", [INTENT, "I am applying for the Data Analyst position on the team at Acme.", "I am writing to apply for the role of Data Analyst at Acme."])
def test_a_plain_opening_stays(tmp_path, intent):
    assert intent in letter(tmp_path, intent=intent).text


def test_greeting_and_signature_can_not_carry_a_claim(tmp_path):
    assert "certified" not in letter(tmp_path, greeting="Dear team from a certified accountant of ten years,").text
    assert "PhD" not in letter(tmp_path, name="Sam Example, CPA, PhD").text


@pytest.mark.parametrize("sentence", [
    "I presented churn findings to the product team.",
    "At Northwind I presented churn findings to the product team.",
    "Clear weekly reports help product teams decide faster.",
    "I would start by checking which KPI the product team reads first.",
    "I would check the joins first, then the KPI definitions.",
    "How would the Falcon rollout change the weekly reports?",
    "How can we check 100 reports by Friday?",
    "What does the product team do when two reports disagree?",
    "Acme builds weekly KPI reports with SQL.",
    "Checking joins by hand prevents wrong totals.",
    "Strong SQL makes weekly reports easier to trust.",
])
def test_a_letter_keeps_what_is_true_or_not_about_you(tmp_path, sentence):
    assert sentence in letter(tmp_path, sentence).text


def test_the_model_checks_every_sentence_it_wrote_about_the_job_too(tmp_path):
    bridge = "Checking joins by hand prevents wrong totals."
    llm = model(f"Dear Hiring Team,\n\n{INTENT} {TRUE} {bridge} Which report comes first?\n\nBest regards,\nSam Example")
    letter(tmp_path, llm=llm)
    checked = next(c.args[2] for c in llm.complete_json.call_args_list if c.args[0] == "fact_check").rpartition("ANSWER:\n")[2]
    assert bridge in checked and TRUE in checked and "Which report" in checked
    assert "Dear" not in checked and "applying" not in checked and "regards" not in checked


FALSE_ANSWERS = [
    OWN + " I hold a PhD from MIT.",
    OWN + " I did this at Google.",
    OWN + " I led a team of twelve engineers.",
    OWN + " I have five years of SQL experience.",
    OWN + " I doubled revenue.",
    OWN + " I am a certified accountant.",
    OWN + " Spearheaded a company-wide migration.",
    OWN + " I managed the Google relationship.",
    OWN + " I'd get to work on sensor data, and I'd already led that at a bank.",
    OWN + " I'd explain what I built for the national bank.",
    OWN.replace("the product team", "the product team at Google"),
    OWN.replace("I wrote", "As a senior manager, I wrote"),
    OWN.replace("I checked", "My team of ten checked"),
    pytest.param(OWN + " The board praised it.", marks=miss),
    pytest.param(OWN.replace("the product team", "the executive board"), marks=miss),
]


@pytest.mark.parametrize("text", FALSE_ANSWERS)
def test_an_answer_that_keeps_an_invented_claim_becomes_your_own_text(tmp_path, text):
    out = answer(tmp_path, text)
    assert out.text == OWN and out.model == "none" and out.needs_review and out.attempts == 2
    assert any(p.startswith("The model's draft still had claims without a source, so this is your own text") for p in out.check.problems)


def test_a_retry_that_drops_the_claim_is_kept(tmp_path):
    fixed = OWN.replace("Then I presented", "I then presented")
    out = answer(tmp_path, OWN + " I hold a PhD from MIT.", fixed)
    assert out.text == fixed and out.model == "ollama:qwen3:8b" and out.attempts == 2


@pytest.mark.parametrize("text", [
    OWN, OWN.replace("Then I presented", "I then presented"), OWN.replace("different time zones", "two different time zones"),
    OWN.replace("Then I presented", "After that I presented"), OWN.replace("weekly report.", "weekly KPI report."),
    OWN + " I have one year of experience.",
    OWN + " I'd get to work on sensor data, and I'd get to explain it to operations managers.",
    OWN + " I’d get to work on sensor data, and I’d get to explain what I find to operations managers.",
    OWN.replace("KPI reports. I checked", "KPI reports, and I checked"),
])
def test_an_edit_that_adds_nothing_is_kept(tmp_path, text):
    out = answer(tmp_path, text)
    assert out.text == text and out.model == "ollama:qwen3:8b" and not [p for p in out.check.problems if "without a source" in p]


def test_your_own_answer_is_a_source(tmp_path):
    mine = {**BASE, "answer": OWN + " I hold a PhD from MIT."}
    out = answer(tmp_path, mine["answer"].replace("Then I presented", "I then presented"), base=mine)
    assert "PhD" in out.text and out.model != "none"


def test_a_job_name_filled_into_your_answer_is_no_source(tmp_path):
    mine = {**BASE, "answer": OWN + " I want to do this at [company]."}
    filled = OWN + " I want to do this at Acme."
    assert answer(tmp_path, filled, base=mine).text == filled
    assert answer(tmp_path, filled + " I worked at Acme as a certified accountant.", base=mine).text == filled


def test_a_model_opinion_alone_only_asks_for_review(tmp_path):
    """Small models are often wrong here, so only what the program can check itself replaces the draft."""
    settings, emb = setup(tmp_path)
    llm = model(OWN.replace("Then I presented", "I then presented"))
    llm.complete_json.side_effect = lambda *a, **k: {"unsupported": ["The candidate likes tea"]}
    pd = PersonalData(profile=PROFILE, answers=[BASE])
    out = Rewriter(settings, pd, llm, AnswerBank(pd.answers, [], emb)).tailor("Q", "project", JOB, "build weekly KPI reports with SQL")
    assert "I then presented" in out.text and out.needs_review


def test_numbers_in_words():
    assert words_to_digits("eight years, twenty-five clients, a decade, two decades, a dozen people") == "8 years, 25 clients, 10 years, 20 years, 12 people"
    assert words_to_digits("one report in one year, halved, cut by half, doubled, tripled") == "one report in 1 year, 50%, cut 50%, 2x, 3x"


def test_claims_and_their_sources():
    assert {k for k, _ in hard_claims("As a senior manager at Google I hold an MBA and led 40 people.")} == {"title", "name", "credential", "number"}
    assert not hard_claims("At Northwind I checked it by hand with my team for the first time in May.") - {("name", "northwind")}
    assert not missing_claims("I worked twelve weeks as an analyst at Northwind’s office.", "title: Data Analyst Intern\ncompany: Northwind\n12 weeks")
    assert not missing_claims("I hold a bachelor's degree.", "degree: BSc")
    assert missing_claims("I was a data manager.", "Data Analyst Intern\nPresented to the product manager") == [("title", "data manager")]
