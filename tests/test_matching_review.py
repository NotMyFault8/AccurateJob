"""Offline acceptance: fictional people and fake models only."""
import json
from datetime import date, timedelta
from pathlib import Path
from unittest.mock import Mock

import pytest

from accuratejob.calibration import calibrate_semantic
from accuratejob.config import PersonalData, Settings, load_personal
from accuratejob.db import JobDB
from accuratejob.filters import apply_filters
from accuratejob.matching import score_job, semantic_match, skill_coverage, unsupported_terms
from accuratejob.models import ApplicationPackage, Job
from accuratejob.report import write_package
from accuratejob.resume import duplicate_groups, resume_markdown, tailor_resume
from accuratejob.resume_parse import parse_resume
from accuratejob.ui.api import ApiError
from test_ui import app, root  # noqa: F401


def posting(jd):
    return Job("sam", "Analyst", "Northwind", "Toronto, ON", "https://example.org/jobs/1", jd)


def person():
    return PersonalData(profile={"skills": ["SQL", "Python", "Excel"],
                        "target": {"years_of_experience": 1},
                        "experience": [{"title": "Analyst", "company": "Example",
                                        "bullets": ["Built SQL reports.", "Used Python and Excel."]}]})


class Emb:
    backend = "mock"
    model = "v1"

    def similarity(self, queries, docs):
        return [[1.0 for d in docs] for q in queries]


def test_broken_words_and_uncertainty(monkeypatch):
    from accuratejob import resume_parse
    monkeypatch.setattr(resume_parse, "_dictionary", lambda: {"integrate", "to", "inter", "interaction"})
    text = ("Sam Example\nExperience\nNorthwind | Data Analyst  May 2025 - Dec 2025\n"
            "- Built end-to-\nend systems by inte-\ngrating cross-\nsite feeds.\n"
            "- Checked inter-\naction logs and interaction events for zorb-\nflag issues.")
    result = parse_resume(text.encode(), "sam.txt")
    assert "end-to-end systems by integrating cross-site feeds" in result["text"]
    assert "interaction logs" in result["text"]
    assert "Possibly a line-break hyphen: zorb-flag" in result["warnings"]
    assert result["summary"]["missing"] == 0
    assert resume_parse.normalize("inte-\ngrating", wrapped=True) == "integrating"
    assert resume_parse.normalize("Already inte-grating") == "Already inte-grating"


def test_proof_and_must_cap(app, tmp_path):
    pd = person()
    job = posting("SQL. Python. Excel. Reports. Experience with Acme Planner.")
    llm = Mock()
    llm.complete_json.return_value = {"requirements": [
        {"requirement": req, "priority": "must", "status": "met", "evidence": proof}
        for req, proof in [("SQL", "BUILT   SQL reports."), ("Python", "Python"),
                           ("Excel", "Excel"), ("Reports", "Built SQL reports."),
                           ("Acme Planner", "I used Acme Planner for 8 years.")]]}
    settings = app.settings()
    m = score_job(job, pd, settings, llm, Emb())
    # one required item without evidence only lowers coverage (4/5 → 0.7·0.8 + 0.1 years, then normalized); the cap of 3 needs over half missing
    assert m.components["llm"] == pytest.approx(0.825) and m.score == 5
    worse = Mock()
    # Excel is labelled unmet but a profile bullet uses it, so the skill fallback finds it; Reports and Acme Planner have no evidence
    worse.complete_json.return_value = {"requirements": [
        {**row, "status": "unmet", "evidence": ""} for row in llm.complete_json.return_value["requirements"][2:]]}
    capped = score_job(job, pd, settings, worse, Emb())
    assert capped.score == 3 and "Over half the requirements lack evidence" in capped.rationale
    assert capped.requirements[0]["status"] == "met" and capped.requirements[0]["evidence"] == "Used Python and Excel."
    assert m.requirements[0]["status"] == "met"
    assert m.requirements[0]["evidence"] == "Built SQL reports."
    assert m.requirements[-1]["status"] == "unmet" and not m.requirements[-1]["evidence"]
    assert "Acme Planner" not in m.rationale
    pkg = ApplicationPackage(job, apply_filters(job, settings, pd.profile), m)
    path = write_package(pkg, settings.output_dir / "queue")
    report = (path / "report.md").read_text()
    assert "Requirements checklist" in report and "Acme Planner" in report and "8 years" not in report
    with JobDB(settings.db_path) as db:
        db.insert_new([job])
        db.update(job.id, package_dir=str(path))
    assert app.job(job.id)["package"]["meta"]["match"]["requirements"] == m.requirements


def test_title_case_tool():
    job = posting("Experience with Acme Planner at Northwind")
    assert unsupported_terms("Understands Acme Planner", job, "SQL") == ["Acme Planner"]
    assert not unsupported_terms("Understands Acme Planner", job, "Acme Planner")


@pytest.mark.parametrize("years,cap", [(2, 4), (5, 3)])
def test_experience_ceiling(tmp_path, years, cap):
    s = Settings({"paths": {"output_dir": str(tmp_path)}})
    llm = Mock()
    llm.complete_json.return_value = None
    job = posting(f"{years}+ years\nSQL, Python, Excel")
    result = score_job(job, person(), s, llm, Emb())
    assert result.score == cap and result.components["experience_gap"] == years - 1
    assert f"max {cap}" in result.rationale
    s.raw["matching"] = {"experience_cap": {}}
    assert score_job(job, person(), s, llm, Emb()).score == 5


def test_domains_and_custom_aliases():
    _, matched, missing = skill_coverage("Forecasting, time series and WFM", [["workforce management"]],
                                        [["workforce management", "WFM"]])
    assert matched == ["workforce management"]
    assert set(missing) == {"forecasting", "time series"}


def test_other_versions_and_manual_groups():
    p = person().profile
    a = "Built weekly SQL reports for the regional finance team."
    b = "Built daily SQL reports for the regional finance team."
    p["experience"][0]["bullets"] = [a, b]
    assert duplicate_groups(p) == [{"section": "experience", "index": 0, "indices": [0, 1]}]
    job = posting("SQL reports")
    md = resume_markdown(job, tailor_resume(job, p, Emb()))
    assert "Other wordings of this bullet (1)" in md and md.count(a) == md.count(b) == 1


def test_semantic_separation_and_calibration(tmp_path):
    class Split(Emb):
        def similarity(self, queries, docs):
            if len(docs) == 1:
                return [[.68]]
            return [[.95 if "SQL" in q and "SQL" in d else .05 for d in docs] for q in queries]

    settings = Settings({}, root=tmp_path)
    hi, lo = posting("SQL required. SQL experience."), posting("Law degree required. Litigation experience.")
    emb = Split()
    def new(j):
        return semantic_match(j, person(), emb, settings)[0]
    def old(j):
        return emb.similarity([j.description], ["Built SQL reports. Used Python and Excel."])[0][0]
    assert new(hi) - new(lo) > old(hi) - old(lo) + .7
    with JobDB(settings.db_path) as db:
        for i in range(12):
            job = Job(str(i), "Analyst", str(i), "Toronto", "", "job")
            db.insert_new([job])
            db.update(job.id, match_detail=json.dumps({"backend": "mock:v1", "components": {"semantic_raw": i / 12}}))
        calibrate_semantic(db.conn, settings.output_dir)
    path = settings.output_dir / "calibration/semantic.json"
    assert json.loads(path.read_text())["mock:v1"]["n"] == 12
    assert new(hi) == 1 and new(lo) == 0


def test_story_is_only_source_text_and_requires_approval(app):
    p = person().profile
    p["experience"][0]["bullets"] = ["Mentored two interns.", "Built SQL reports, saving 3 hours weekly."]
    app.save_profile({"profile": p})
    drafted = app.draft_story({"section": "experience", "index": 0})
    story = drafted["story"]
    assert not story["approved"] and set(story["facts"]) == {"SQL", "3 hours"}
    # one bullet, split where it states its own result; the other bullet is not glued on as a result
    assert story["action"] == "Built SQL reports" and story["result"] == "saving 3 hours weekly."
    assert drafted["other_bullets"] == ["Mentored two interns."]
    plain = app.draft_story({"section": "experience", "index": 0, "bullet": 0})["story"]
    assert plain["action"] == "Mentored two interns." and plain["result"] == "" and plain["facts"] == []
    for value in [story["title"], story["action"], story["result"], *story["facts"]]:
        assert value in str(p)
    app.save_stories({"stories": [story]})
    assert not app.answers()["stories"]
    assert not load_personal(app.settings()).stories
    story["approved"] = True
    app.save_stories({"stories": [story]})
    assert load_personal(app.settings()).stories == [story]
    app.set_workspace("demo")
    with pytest.raises(ApiError) as err:
        app.draft_story({"section": "experience", "index": 0})
    assert err.value.status == 403


@pytest.mark.parametrize("days,expected", [(45, False), (46, True), (-1, False)])
def test_age_is_advisory(days, expected):
    job = posting("SQL")
    job.date_posted = (date.today() - timedelta(days=days)).isoformat() + "T05:00:00Z"
    result = apply_filters(job, Settings({}), {"relocation": {"rule": "all_canada"}})
    assert result.passed and any("may be filled" in note for note in result.notes) == expected


def test_merge_cli_reuses_parse_and_blocks_stale(app, root, monkeypatch, capsys):
    from accuratejob import cli
    from accuratejob.ui.api import App
    data = b"Sam Example\nExperience\nNorthwind | Analyst  May 2025 - Dec 2025\n- Built SQL reports."
    assert app.tasks.wait(app.parse_resume(data, "sam+.txt", "rules")["task"]).status == "done"
    monkeypatch.setattr(cli, "ROOT", root)
    monkeypatch.setattr(App, "parse_resume", lambda *a, **k: pytest.fail("parsed twice"))
    cli.main(["--config", str(root / "config/settings.yaml"), "resume", "merge", "sam+.txt", "--save"])
    assert "sam_.txt" in capsys.readouterr().out
    assert "Built SQL reports" in str(app.profile()["profile"])
    (root / "data/resume/sam_.txt").write_bytes(b"updated")
    with pytest.raises(SystemExit, match="re-parse first"):
        cli.main(["--config", str(root / "config/settings.yaml"), "resume", "merge", "--save"])


def test_experiment_report_compares_verified_scores(tmp_path):
    from accuratejob.experiments import render_report
    from dataclasses import asdict
    llm = Mock()
    llm.complete_json.return_value = {"requirements": [
        {"requirement": "SQL", "priority": "must", "status": "met", "evidence": "SQL"},
        {"requirement": "Go", "priority": "must", "status": "met", "evidence": "Used Go"}]}
    job = posting("SQL and Go. 2+ years of experience.")
    match = score_job(job, person(), Settings({}, root=tmp_path), llm, Emb())
    row = {"company": job.company, "title": job.title, **asdict(match)}
    report = render_report({"jobs_total": 1, "jobs_passed_filter": 1, "filtered": [], "runs": [],
                            "personal_data_examples": [], "profiles": {"local": {"scoring": {"jobs": [row]}}}},
                           tmp_path)
    assert "Scores per job" in report and "1 / 0 / 1 | 1 |" in report
    assert "Used Go" not in report


def test_merge_cli_respects_demo_workspace(root, monkeypatch):
    from accuratejob import cli
    monkeypatch.setattr(cli, "ROOT", root)
    with pytest.raises(SystemExit, match="read-only"):
        cli.main(["--config", str(root / "samples/demo_settings.yaml"), "resume", "merge", "--save"])


def test_letter_inside_word_is_not_evidence():
    from accuratejob.matching import check_requirements
    response = {"requirements": [{"requirement": "R", "priority": "must", "status": "met", "evidence": "R"}]}
    assert check_requirements(response, "R required", "Reports")[0]["status"] == "unmet"
    assert check_requirements(response, "R required", "SQL, R")[0]["status"] == "met"


# ---- problems found when rerunning real jobs on 2026-12-17 (fictional Sam Example only) ----

def sam():
    return PersonalData(profile={
        "skills": ["SQL", "Python", "Tableau"], "target": {"years_of_experience": 1},
        "education": [{"school": "Example University", "degree": "Bachelor of Science", "major": "Statistics", "graduated": "2025-06"}],
        "experience": [{"title": "Data Analyst Intern", "company": "Northwind",
                        "bullets": ["Wrote SQL to join 800K sensor readings with weather tables for weekly KPI reports.",
                                    "Presented churn findings to the product team."]}],
        "projects": [{"name": "Bike Rental Prediction", "tech": ["Python", "XGBoost"],
                      "bullets": ["Estimated rentals from 1M trips with gradient boosting."]}]})


def test_quotes_with_ellipsis_and_labels_are_verified():
    from accuratejob.matching import _quote_in, evidence_units
    units = evidence_units(sam())
    quote, unit = _quote_in("Data Analyst Intern at Northwind: Wrote SQL to join 800K sensor readings...", units)
    assert quote == "Wrote SQL to join 800K sensor readings" and unit[0] == "experience"
    quote, _ = _quote_in("Wrote SQL … weekly KPI reports.", units)
    assert quote == "Wrote SQL to join 800K sensor readings with weather tables for weekly KPI reports."
    assert _quote_in("Wrote Python … weekly KPI reports.", units) == (None, None)
    assert _quote_in("Bachelor of Science in Statistics", units)[1][0] == "education"


def test_requirement_kinds_priority_and_skill_evidence(tmp_path):
    jd = ("Requirements:\n- 2+ years of experience in analytics\n- Bachelor's degree in a quantitative field\n"
          "- Strong SQL skills\n- Experience with Tableau\n- Ability to work with large and complex datasets\n"
          "- Strong communication skills\n- Master's degree in Analytics preferred.\n")
    rows = [("2+ years of experience in analytics", "domain", "partial", "Data Analyst Intern at Northwind"),
            ("Bachelor's degree in a quantitative field", "degree", "met", "Bachelor of Science in Statistics"),
            ("Strong SQL skills", "tool", "met", "SQL"),
            ("Experience with Tableau", "tool", "met", "Skills: SQL, Python, Tableau"),
            ("Ability to work with large and complex datasets", "soft", "unmet", ""),
            ("Strong communication skills", "soft", "unmet", ""),
            ("Master's degree in Analytics", "degree", "unmet", "")]
    llm = Mock()
    llm.complete_json.return_value = {"requirements": [
        {"requirement": r, "priority": "must", "kind": k, "status": st, "evidence": ev} for r, k, st, ev in rows]}
    m = score_job(posting(jd), sam(), Settings({}, root=tmp_path), llm, Emb())
    got = {r["requirement"]: r for r in m.requirements}
    assert got["2+ years of experience in analytics"]["kind"] == "years"
    assert got["2+ years of experience in analytics"]["status"] == "unmet"          # profile 1 year < 2 years, decided by code
    assert got["Strong SQL skills"]["status"] == "met" and got["Strong SQL skills"]["source"] == "experience"
    assert got["Experience with Tableau"]["status"] == "partial"                     # only in the skills line
    assert got["Experience with Tableau"]["evidence"] == "Tableau"
    assert got["Ability to work with large and complex datasets"]["kind"] == "domain"
    assert got["Strong communication skills"]["kind"] == "soft"
    assert got["Master's degree in Analytics"]["priority"] == "nice"                 # the JD says preferred
    assert "education requirement" not in m.rationale and m.components["experience_gap"] == 1
    assert m.score == 4 and "Data Analyst Intern at Northwind" in m.highlights


def test_missing_degree_caps_and_thin_checklists_weigh_less(tmp_path):
    llm = Mock()
    llm.complete_json.return_value = {"requirements": [
        {"requirement": "PhD in Physics", "priority": "must", "kind": "degree", "status": "unmet", "evidence": ""}]}
    m = score_job(posting("PhD in Physics. SQL and Python."), sam(), Settings({}, root=tmp_path), llm, Emb())
    assert m.score == 3 and "education requirement" in m.rationale and m.components["evidence_rows"] == 1


def test_profile_text_includes_education():
    from accuratejob.matching import profile_text
    assert "Education: Bachelor of Science in Statistics, Example University (2025-06)" in profile_text(sam())


def test_ollama_context_is_sized_and_overflow_rejected(monkeypatch):
    from accuratejob.ollama_api import OllamaAPI, OllamaError, context_size
    assert context_size("s", "x" * 3000) == 8192 and context_size("s", "x" * 30000) == 16384
    api, sent = OllamaAPI("http://127.0.0.1:11434"), {}

    def fake(endpoint, payload=None, timeout=120):
        sent.update(payload or {})                      # the model list is asked for first, without a payload
        return {"models": [{"name": "qwen3:8b"}], "done": True, "message": {"content": "{}"}, "prompt_eval_count": 8000, "eval_count": 500}
    monkeypatch.setattr(api, "request", fake)
    with pytest.raises(OllamaError, match="overflowed"):
        api.chat("qwen3:8b", "system", "prompt")
    assert sent["options"]["num_ctx"] == 8192


def test_skill_found_in_bullets_counts_as_known():
    jd = "Build dashboards and data visualization in SQL. Predictive modeling a plus."
    groups = [["SQL"]]
    extra = [["data visualization", "dashboards"], ["predictive modeling", "predictive models"]]
    cov, matched, missing = skill_coverage(jd, groups, extra, "Maintained Tableau dashboards for store teams.")
    assert "data visualization" in matched and missing == ["predictive modeling"]
    assert skill_coverage(jd, groups, extra)[2] == ["data visualization", "predictive modeling"]
