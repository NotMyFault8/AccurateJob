"""Cover letter quality and form detection: problems found by testing 4 real jobs on 2026-12-17.

Offline acceptance tests for tracing letters to sources and detecting forms.
Uses only the fictional Sam Example and fake models; no network.
"""
from unittest.mock import Mock

import pytest

from accuratejob.config import PersonalData, Settings
from accuratejob.models import Job

BULLETS = ["Wrote Snowflake SQL to join 800K+ sensor readings with weather tables for weekly KPI reports.",
           "Presented churn findings to the product team."]


def sam():
    return PersonalData(profile={
        "basics": {"first_name": "Sam", "last_name": "Example"}, "skills": ["SQL", "Python", "Snowflake"],
        "target": {"years_of_experience": 1},
        "experience": [{"title": "Data Analyst Intern", "company": "Northwind", "bullets": list(BULLETS)}]})


def posting():
    return Job("j1", "Data Analyst", "Acme", "Toronto, ON", "https://example.org/jobs/1",
               "You will build weekly KPI reports with SQL and present findings to product teams.")


class Emb:
    backend = "mock"

    def similarity(self, queries, docs):
        return [[0.5 for _ in docs] for _ in queries]


def writer(reply):
    """Fake model: writing returns reply; the fact check blocks nothing (which is how the tested Deloitte letter slipped through)."""
    llm = Mock()
    llm.writing_tier = "local"
    llm.complete.return_value = (reply, "fake")
    llm.complete_json.side_effect = lambda task, *a, **k: {"unsupported": []} if task == "fact_check" else None
    return llm


def cfg(tmp_path):
    return Settings({"paths": {"output_dir": str(tmp_path)}}, root=tmp_path)


def letter_for(reply, tmp_path):
    from accuratejob.tailoring import AnswerBank, cover_letter_from_facts
    return cover_letter_from_facts(posting(), cfg(tmp_path), sam(), writer(reply), AnswerBank([], [], Emb()),
                                   highlights=["Data Analyst Intern at Northwind"],
                                   hook="build weekly KPI reports with SQL")


GROUNDED = ("Dear Hiring Team,\n\nI’m applying for the Data Analyst role at Acme. At Northwind I wrote Snowflake SQL "
            "to join 800K+ sensor readings with weather tables for weekly KPI reports, and I presented churn findings "
            "to the product team.\n\nBest regards,\nSam Example")
# The same kind of problem as in the tested Deloitte letter: the skill is in the profile (Python), but "built an automated pipeline" is invented
INVENTED = ("Dear Hiring Team,\n\nI’m applying for the Data Analyst role at Acme. I developed a Python-based pipeline "
            "to automate the extraction and analysis of user behavior data.\n\nBest regards,\nSam Example")


def test_sentence_grounding_separates_claims_from_inventions():
    from accuratejob.checks.grounding import ground_sentences
    rows = ground_sentences(INVENTED.replace("Best regards", "I wrote Snowflake SQL to join 800K+ sensor readings "
                                             "with weather tables.\n\nBest regards"), BULLETS, employer="Acme")
    by_kind = {r["kind"] for r in rows}
    assert {"greeting", "intent", "claim", "closing"} <= by_kind
    claims = {r["sentence"]: r for r in rows if r["kind"] == "claim"}
    invented = next(v for k, v in claims.items() if "Python-based pipeline" in k)
    real = next(v for k, v in claims.items() if "Snowflake SQL" in k)
    assert invented["supported"] is False and invented["source"] is None
    assert real["supported"] is True and real["source"] == BULLETS[0]


def test_facts_letter_has_no_retention_noise(tmp_path):
    letter = letter_for(GROUNDED, tmp_path)
    assert letter.model == "fake" and letter.needs_review is True
    assert not any("Retention" in p or "too far from the base answer" in p for p in letter.check.problems)
    assert letter.check.metrics.get("grounded_claims") == 1.0


def test_invented_claim_falls_back_to_extractive_letter(tmp_path):
    letter = letter_for(INVENTED, tmp_path)
    assert "Python-based pipeline" not in letter.text
    assert letter.model == "extractive" and letter.needs_review is True
    assert letter.text.startswith("Dear Hiring Team")                      # a letter, not a list of bullets
    assert "I wrote Snowflake SQL to join 800K+ sensor readings" in letter.text  # bullets turned into first person, otherwise word for word
    assert letter.text.rstrip().endswith("Sam Example")
    assert any("unsourced" in p and "Python-based pipeline" in p for p in letter.check.problems)


MIXED = GROUNDED.replace("product team.", "product team. I also developed a Python-based pipeline to automate "
                         "the extraction of user behavior data.")


def test_invented_sentence_is_dropped_and_reported(tmp_path):
    letter = letter_for(MIXED, tmp_path)
    assert letter.model == "fake" and "Python-based pipeline" not in letter.text
    assert "At Northwind I wrote Snowflake SQL to join 800K+ sensor readings" in letter.text      # sentences with a source are kept as they are
    assert any("Removed" in p and "Python-based pipeline" in p for p in letter.check.problems)


INLINE_PAGE = """<html><head><script type="application/ld+json">{"@type":"JobPosting","title":"Data Analyst",
"description":"<p>SQL and Python.</p>","hiringOrganization":{"name":"Northwind"},"datePosted":"2026-12-01",
"jobLocation":{"address":{"addressLocality":"Toronto","addressRegion":"ON"}}}</script></head><body><script>
$R[1]={absoluteUrl:"https://www.northwind.example/careers/job/123?gh_jid=123",questions:$R[30]=[
$R[31]={description:null,label:"First Name",required:!0,fields:$R[32]=[$R[33]={name:"first_name",type:"input_text"}]},
$R[51]={description:null,label:"Cover Letter",required:!0,fields:$R[54]=[$R[55]={name:"cover_letter",type:"input_file"}]},
$R[61]={description:null,label:"Are you legally authorized to work in Canada?",required:!0,fields:$R[62]=[$R[63]={name:"question_9",type:"multi_value_single_select"}]}]}
</script></body></html>"""


class FakeHttp:
    def __init__(self, pages):
        self.pages = pages

    def text(self, url, **kw):
        if url not in self.pages:
            raise OSError("404")
        return self.pages[url]

    def json(self, url, body=None, **kw):
        raise OSError("404")


def test_company_hosted_greenhouse_page_inline_questions():
    from accuratejob.ats import fetch_job_url
    from accuratejob.routing import submission_channel
    url = "https://www.northwind.example/careers/job/data-analyst_123"
    app = fetch_job_url(url, FakeHttp({url: INLINE_PAGE}))["application"]
    assert app["cover_letter"] == "required" and app["hosted"] == "company"
    assert app["required_questions"] == ["Are you legally authorized to work in Canada?"]
    assert app["human_check"] == "unknown"
    ch = submission_channel(Job("j", "Data Analyst", "Northwind", "Toronto", url, "SQL", site="greenhouse",
                                extra={"application": app}))
    assert ch["auto_submit"] is False and "Company-built" in ch["why"] and "Greenhouse-hosted" not in ch["why"]


def test_requirements_cache_misses_when_profile_changes(tmp_path):
    from accuratejob.matching import score_job
    s = Settings({"paths": {"output_dir": str(tmp_path)}}, root=tmp_path)
    pd = sam()
    llm = Mock()
    llm.local.model = "fake:v1"
    llm.complete_json.return_value = {"requirements": [
        dict(requirement="present findings to product teams", priority="must", kind="domain",
             evidence="Presented churn findings to the product team.", status="met")]}
    def score_calls():                                       # skill-evidence lookups are cached by term on their own
        return sum(c.args[0] == "score" for c in llm.complete_json.call_args_list)
    score_job(posting(), pd, s, llm, Emb())
    score_job(posting(), pd, s, llm, Emb())
    assert score_calls() == 1                                # profile unchanged: cached, stable score
    pd.profile["experience"][0]["bullets"].append("Built a churn dashboard in Tableau.")
    score_job(posting(), pd, s, llm, Emb())
    assert score_calls() == 2                                # profile changed: the model must see the new evidence


def test_template_bridge_sentences_are_flagged():
    from accuratejob.tailoring.rewriter import letter_problems

    def letter(middle):
        return f"Dear Hiring Team,\n\nI’m applying for the Data Analyst role at Acme. {middle}\n\nBest regards,\nSam Example"
    for s in ["This aligns with the Data team’s focus on developing data-driven solutions.",
              "This mirrors the posting’s focus on using analytics to improve business processes."]:
        assert any("Template sentence" in p for p in letter_problems(letter(s), posting(), []))
    plain = "The weekly KPI reports in this role are close to what I built at Northwind."
    assert not any("Template sentence" in p for p in letter_problems(letter(plain), posting(), []))


@pytest.mark.parametrize("change", [
    "I wrote Snowflake SQL to join 900K+ sensor readings with weather tables for weekly KPI reports.",
    "I wrote Python and Snowflake SQL to join 800K+ sensor readings with weather tables for weekly KPI reports.",
    "I did not present churn findings to the product team.",
    "I led the product team and presented churn findings.",
    "I presented churn findings to the product team and I won awards.",
])
def test_one_source_must_cover_the_claim(change):
    from accuratejob.checks.grounding import ground_sentences
    row, = ground_sentences(change, BULLETS + ["Used Python to model 2.5M+ rows."])
    assert row["kind"] == "claim" and not row["supported"] and row["source"] is None


def test_advisory_model_and_draft_metrics(tmp_path):
    from accuratejob.tailoring import AnswerBank, cover_letter_from_facts
    from accuratejob.report import _check_line
    llm = writer(GROUNDED)
    llm.complete_json.side_effect = lambda *args: {"unsupported": ["I wrote Snowflake SQL to join 800K+ sensor readings"]}
    letter = cover_letter_from_facts(posting(), cfg(tmp_path), sam(), llm, AnswerBank([], [], Emb()), [], hook="KPI")
    assert letter.text == GROUNDED and letter.attempts == 1          # short letters are no longer retried or expanded to reach a word count
    assert any("Model said unsupported, but a source was found" in p and BULLETS[0] in p for p in letter.check.problems)
    assert any("110–130" in p for p in letter.check.problems)
    assert "Retention" not in _check_line(letter) and "Source in profile" in _check_line(letter)
    assert "retention" not in letter.check.metrics
    assert "110-130 words" in llm.complete.call_args.args[1]


def test_mixed_keeps_exact_remaining_text(tmp_path):
    result = letter_for(MIXED, tmp_path)
    assert result.text == GROUNDED
    assert result.check.metrics["grounded_claims"] == .5


def test_offline_letter_is_readable(tmp_path):
    from accuratejob.tailoring import AnswerBank, cover_letter_from_facts
    llm = writer(None)
    result = cover_letter_from_facts(posting(), cfg(tmp_path), sam(), llm, AnswerBank([], [], Emb()), [])
    assert result.model == "extractive" and result.needs_review
    assert "I presented churn findings to the product team." in result.text
    assert "I wrote Snowflake SQL" in result.text and "Education:" not in result.text
    assert result.text.endswith("Best regards,\nSam Example")


def test_inline_json_api_precedence_and_hosted_check():
    from accuratejob.ats import greenhouse_application
    url = "https://example.org/jobs?gh_jid=123"
    page = ('<script>{"questions":[{"label":"Cover Letter","fields":[{"name":"cover_letter"}],'
            '"required":false}]}</script> boards-api.greenhouse.io/v1/boards/northwind recaptcha')
    http = FakeHttp({})
    app = greenhouse_application(url, page, "", http)
    assert app["cover_letter"] == "optional" and app["human_check"] == "unknown"
    http.text = Mock(side_effect=AssertionError("hosted forms are not checked for company-built pages"))
    http.json = Mock(return_value={"questions": [{"label": "Another question?", "required": True,
                                                   "fields": [{"name": "question_2"}]}]})
    app = greenhouse_application(url, page, "", http)
    assert app["cover_letter"] == "none" and app["required_questions"] == ["Another question?"]
    assert app["hosted"] == "company" and app["human_check"] == "unknown"
    http.text.assert_not_called()


def test_prune_is_preview_first_and_preserves_unverified_versions(tmp_path):
    import json
    from accuratejob.db import JobDB
    from accuratejob.models import ApplicationPackage, FilterResult, MatchReport
    from accuratejob.queue_prune import prune
    from accuratejob.report import write_package
    s = cfg(tmp_path)
    pkg = ApplicationPackage(posting(), FilterResult(True), MatchReport(4, .75, {}, [], []))
    root = tmp_path / "queue"
    old, edited, legacy = [write_package(pkg, root / str(i)) for i in range(3)]
    (edited / "answers.md").write_text("manual")
    (legacy / "package.json").write_text(json.dumps({"job": {"id": pkg.job.id}}))
    current = write_package(pkg, root / "3")
    with JobDB(s.db_path) as db:
        db.insert_new([pkg.job])
        db.update(pkg.job.id, status="tailored", package_dir=str(current))
    preview = dict(prune(s))
    assert preview["can be archived"] == old and old.exists() and not (tmp_path / ".backups").exists()
    assert preview["kept (old version without checksums)"] == legacy
    archived = dict(prune(s, apply=True))["archived"]
    assert not old.exists() and (archived / "package.json").is_file()
    assert current.exists() and legacy.exists() and (edited / "answers.md").read_text() == "manual"


# ================================================================ round 2 (after testing on 2026-12-17, tasks M1–M3)
PROJECT_BULLET = "Built a churn forecast in Python with weekly retraining and drift checks."


def sam_with_project():
    pd = sam()
    # enough role bullets that project bullets don't make the first 3 for the letter (in testing only 3 of 49 were chosen)
    pd.profile["experience"][0]["bullets"] += ["Cleaned weekly campaign data in SQL before each KPI review.",
                                               "Documented KPI definitions for the product team."]
    pd.profile["projects"] = [{"name": "Churn Forecast", "tech": ["Python"], "bullets": [PROJECT_BULLET]}]
    return pd


def letter_from(reply, tmp_path, pd):
    from accuratejob.tailoring import AnswerBank, cover_letter_from_facts
    return cover_letter_from_facts(posting(), cfg(tmp_path), pd, writer(reply), AnswerBank([], [], Emb()),
                                   highlights=["Data Analyst Intern at Northwind"], hook="build weekly KPI reports with SQL")


def test_true_fact_outside_selected_bullets_is_kept(tmp_path):
    claim = "In my Churn Forecast project, I built a churn forecast in Python with weekly retraining and drift checks."
    letter = letter_from(GROUNDED.replace("\n\nBest regards", " " + claim + "\n\nBest regards"), tmp_path, sam_with_project())
    assert claim in letter.text
    assert not any("Removed" in p and "churn forecast" in p for p in letter.check.problems)


def test_project_work_claimed_at_employer_is_rejected(tmp_path):
    wrong = "At Northwind, I built a churn forecast in Python with weekly retraining and drift checks."
    letter = letter_from(GROUNDED.replace("\n\nBest regards", " " + wrong + "\n\nBest regards"), tmp_path, sam_with_project())
    assert wrong not in letter.text
    assert any("Wrong attribution" in p and "Churn Forecast" in p and "Northwind" in p for p in letter.check.problems)


@pytest.mark.parametrize("ending", ["\n\nBest regards,\nSam Example\nWhat tools does the team use for KPI reports?",
                                    "\n\nBest regards,"])
def test_letter_always_ends_with_signoff_and_name(tmp_path, ending):
    body = GROUNDED.split("\n\nBest regards")[0]
    letter = letter_from(body + ending, tmp_path, sam())
    assert letter.text.endswith("Best regards,\nSam Example")
    if "What tools" in ending:
        assert letter.text.index("What tools") < letter.text.index("Best regards,")


def test_question_numbers_and_batch_diversity(tmp_path):
    from accuratejob.tailoring import AnswerBank, cover_letter_from_facts
    bank = AnswerBank([], [], Emb())
    llm = writer(None)
    def generate():
        return cover_letter_from_facts(posting(), cfg(tmp_path), sam(), llm, bank, [], hook="SQL")
    first, second = generate(), generate()
    assert first.text != second.text
    result = letter_for(GROUNDED.replace("Best regards,", "How are 120 reports checked?\n\nBest regards,"), tmp_path)
    assert "120 reports" in result.text
    assert not any("Number without a source" in p for p in result.check.problems)


def test_team_question_is_not_a_claim_but_past_achievement_is():
    from accuratejob.checks.grounding import ground_sentences
    rows = ground_sentences("How can we check 100 reports? How can we repeat the 25% savings we achieved?", [])
    assert rows[0]["kind"] == "question"
    assert rows[1]["kind"] == "claim" and not rows[1]["supported"]
