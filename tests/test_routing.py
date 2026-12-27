"""Routing (routing.py). Uses only the fictional Sam Example and fake models; no network.

"""
import hashlib
import json
from pathlib import Path
from unittest.mock import Mock

import pytest

from accuratejob.config import PersonalData, Settings
from accuratejob.models import Job, MatchReport
from test_core import demo  # noqa: F401
from accuratejob.routing import (cover_letter_slot, overqualified, pick_resume_file, route, route_markdown,
                              submission_channel)


def job(desc="SQL and Python. 1+ years of experience.", site="workday", title="Data Analyst", **extra):
    return Job("j1", title, "Northwind", "Toronto, ON", "https://example.org/jobs/1", desc, site=site, extra=extra)


def match(score, **kw):
    base = dict(score=score, raw=0.7, components={"skills": 0.8}, matched_skills=["sql"], missing_skills=[],
                highlights=["Data Analyst Intern at Northwind"], requirements=[])
    return MatchReport(**{**base, **kw})


def person(years=1):
    return PersonalData(profile={"skills": ["SQL", "Python"], "target": {"years_of_experience": years}})


class Emb:
    backend = "mock"

    def similarity(self, queries, docs):
        return [[0.5 for _ in docs] for _ in queries]


def settings(tmp_path):
    return Settings({"paths": {"data_dir": str(tmp_path / "data"), "output_dir": str(tmp_path / "out")}}, root=tmp_path)


# ---------- framework: should pass ----------

def test_cover_letter_slot_sources():
    assert cover_letter_slot(job(application={"cover_letter": "required", "source": "greenhouse"}))["slot"] == "required"
    assert cover_letter_slot(job("Please include a cover letter with your resume."))["slot"] == "required"
    assert cover_letter_slot(job("No cover letter needed."))["slot"] == "none"
    assert cover_letter_slot(job("A cover letter is welcome."))["slot"] == "optional"
    assert cover_letter_slot(job("SQL and Python."))["slot"] == "unknown"


def test_no_channel_is_auto_submitted():
    for site, kind in [("workday", "login"), ("successfactors", "login"), ("greenhouse", "captcha"), ("jsonld", "unknown")]:
        ch = submission_channel(job(site=site))
        assert ch["auto_submit"] is False and ch["human_check"] == kind
    ch = submission_channel(job(site="greenhouse", application={"human_check": "captcha", "human_check_detail": "The form has reCAPTCHA"}))
    assert ch["why"] == "The form has reCAPTCHA"


def test_overqualified_signals():
    assert overqualified(job("1+ years of experience with SQL."), match(4), person(years=4).profile)
    assert not overqualified(job("2+ years of experience with SQL."), match(4), person(years=1).profile)


@pytest.mark.parametrize("score,desc,tier,letter", [
    (5, "SQL. 1+ years of experience.", "focus", True),                       # unsure about a cover letter field: focus still writes one
    (4, "SQL. No cover letter needed.", "focus", False),                      # clearly none: no letter, everything else is done
    (3, "SQL. Please include a cover letter.", "quick", True),                # quick + cover letter field: draft one
    (3, "SQL and Python.", "quick", False),                                   # quick + unsure: no letter
    (2, "SQL and Python.", "skip", None),
])
def test_route_tiers(tmp_path, score, desc, tier, letter):
    r = route(job(desc), match(score), settings(tmp_path), person(), Emb())
    assert r["tier"] == tier
    if letter is not None:
        assert r["write_letter"] is letter and r["channel"]["auto_submit"] is False
        assert any("you submit" in x or "submit" in x for x in r["reminders"])
        assert "you submit" in "\n".join(route_markdown(r))


def test_overqualified_goes_to_quick(tmp_path):
    r = route(job("SQL. 1+ years of experience."), match(5), settings(tmp_path), person(years=4), Emb())
    assert r["tier"] == "quick" and "overqualified" in r["why"]


def test_same_company_reminder(tmp_path):
    r = route(job(), match(4), settings(tmp_path), person(), Emb(), same_company=2)
    assert any("at this company" in x for x in r["reminders"])


def test_pick_resume_file_prefers_skill_hits(tmp_path):
    s = settings(tmp_path)
    folder = s.data_dir / "resume"
    (folder / ".parsed").mkdir(parents=True)
    for name, text in [("analyst.pdf", "SQL Tableau Python dashboards"), ("engineer.pdf", "Kafka Spark Airflow")]:
        (folder / name).write_bytes(text.encode())
        rec = {"filename": name, "text": text, "sha256": hashlib.sha256(text.encode()).hexdigest()}
        (folder / ".parsed" / f"{name}.json").write_text(json.dumps(rec))
    best = pick_resume_file(job("SQL, Tableau and Python for reporting."), s, person(), Emb())
    assert best["file"] == "analyst.pdf" and best["coverage"] == 1.0 and not best["stale"]
    s.raw["matching"] = {"extra_skills": [["data visualization", "dashboards"]]}
    best = pick_resume_file(job("SQL, Kafka and data visualization."), s, person(), Emb())
    assert best["file"] == "analyst.pdf" and "data visualization" in best["skill_hits"]   # the resume says dashboards
    assert best["addable"] == [] and best["gaps"] == ["kafka"]                           # Kafka isn't in the profile: a gap
    assert best["others"][0]["file"] == "engineer.pdf"
    (folder / "analyst.pdf").write_bytes(b"changed")
    assert pick_resume_file(job("SQL, Tableau and Python."), s, person(), Emb())["stale"] is True


# ---------- acceptance: integration ----------

GH_PAGE = """<html><head><script type="application/ld+json">{"@type":"JobPosting","title":"Data Analyst",
"description":"<p>SQL and Python.</p>","hiringOrganization":{"name":"Northwind"},"datePosted":"2026-12-01",
"jobLocation":{"address":{"addressLocality":"Toronto","addressRegion":"ON"}}}</script></head>
<body><iframe src="https://job-boards.greenhouse.io/embed/job_app?for=northwind&token=123"></iframe></body></html>"""
GH_QUESTIONS = {"questions": [
    {"required": True, "label": "Resume/CV", "fields": [{"name": "resume", "type": "input_file"}]},
    {"required": True, "label": "Cover Letter", "fields": [{"name": "cover_letter", "type": "input_file"}]},
    {"required": True, "label": "Are you legally authorized to work in Canada?",
     "fields": [{"name": "question_1", "type": "multi_value_single_select"}]}]}
GH_FORM = "<html><script src='https://www.recaptcha.net/recaptcha/enterprise.js'></script></html>"


class FakeHttp:
    def __init__(self, pages, data):
        self.pages, self.data = pages, data

    def text(self, url):
        if url not in self.pages:
            raise OSError("404")
        return self.pages[url]

    def json(self, url, body=None):
        if url not in self.data:
            raise OSError("404")
        return self.data[url]


def test_greenhouse_import_reads_application_form():
    from accuratejob.ats import fetch_job_url
    url = "https://www.northwind.example/careers/job/123?gh_jid=123"
    http = FakeHttp({url: GH_PAGE, "https://job-boards.greenhouse.io/embed/job_app?for=northwind&token=123": GH_FORM},
                    {"https://boards-api.greenhouse.io/v1/boards/northwind/jobs/123?questions=true": GH_QUESTIONS})
    r = fetch_job_url(url, http)
    app = r["application"]
    assert app["source"] == "greenhouse" and app["cover_letter"] == "required" and app["human_check"] == "captcha"
    assert app["required_questions"] == ["Are you legally authorized to work in Canada?"]


def test_application_survives_bronze(tmp_path):
    from accuratejob.discovery import collect
    s = settings(tmp_path)
    sample = tmp_path / "jobs.json"
    sample.write_text(json.dumps([{"site": "greenhouse", "title": "Data Analyst", "company": "Northwind",
                                   "location": "Toronto, ON", "job_url": "https://example.org/j/1",
                                   "description": "SQL and Python. " * 20,
                                   "application": {"source": "greenhouse", "cover_letter": "required", "human_check": "captcha"}}]))
    jobs, _ = collect(s, sample=sample)
    assert jobs[0].extra["application"]["cover_letter"] == "required"


def test_cover_letter_from_facts_when_answer_bank_empty(tmp_path):
    from accuratejob.tailoring import AnswerBank, cover_letter_from_facts
    pd = PersonalData(profile={"basics": {"first_name": "Sam", "last_name": "Example"}, "skills": ["SQL"],
                               "experience": [{"title": "Data Analyst Intern", "company": "Northwind",
                                               "bullets": ["Wrote SQL for weekly KPI reports."]}]})
    llm = Mock()
    llm.writing_tier = "local"
    llm.complete.return_value = ("Dear Hiring Team,\n\nI’m applying for the Data Analyst role at Acme. "
                                 "I wrote SQL for weekly KPI reports.\n\nBest regards,\nSam Example", "fake")
    llm.complete_json.return_value = None
    j = Job("j1", "Data Analyst", "Acme", "Toronto, ON", "https://example.org", "Weekly KPI reporting with SQL.")
    letter = cover_letter_from_facts(j, Settings({}, root=tmp_path), pd, llm, AnswerBank([], [], Emb()),
                                     highlights=["Data Analyst Intern at Northwind"])
    assert letter.base_answer_id == "facts" and letter.needs_review is True
    assert "I wrote SQL for weekly KPI reports" in letter.text and letter.check is not None
    assert letter.model == "fake" and any("couldn't check the facts" in p for p in letter.check.problems)


def test_pipeline_routes_jobs(demo):
    """Demo workspace offline: the jobs that pass the filters are tiered by score, every package has a plan and no job is submitted automatically."""
    from accuratejob.pipeline import run
    from test_core import ROOT
    demo.raw.setdefault("routing", {}).update({"focus_min_score": 4, "quick_min_score": 2})
    summary = run(demo, sample=ROOT / "samples" / "jobs.json", offline=True)
    assert set(summary["routes"]) <= {"focus", "quick", "skip"} and sum(summary["routes"].values()) == summary["passed_filter"]
    pkgs = [json.loads(p.read_text()) for p in Path(summary["index"]).parent.glob("*/package.json")]
    assert pkgs and all(p["route"]["tier"] in {"focus", "quick"} for p in pkgs)
    assert not any(p["route"]["channel"]["auto_submit"] for p in pkgs)
    dirs = [p.parent for p in Path(summary["index"]).parent.glob("*/package.json")]
    assert all("Plan" in (d / "report.md").read_text() for d in dirs)
    readme = Path(summary["index"]).read_text()
    assert "Focus" in readme or "Quick" in readme


def test_cache_rechecks_current_evidence_and_can_refresh(tmp_path):
    from accuratejob.matching import score_job
    s = settings(tmp_path)
    pd = person()
    pd.profile["experience"] = [{"bullets": ["Reviewed monthly invoices."]}]
    llm = Mock()
    llm.local.model = "fake:v1"
    llm.complete_json.return_value = {"requirements": [
        dict(requirement="Review invoices", priority="must", kind="domain",
             evidence="Reviewed monthly invoices.", status="met")]}
    j = job("Review invoices")
    assert score_job(j, pd, s, llm, Emb()).requirements[0]["status"] == "met"
    pd.profile["experience"] = []
    assert score_job(j, pd, s, llm, Emb()).requirements[0]["status"] == "unmet"
    assert llm.complete_json.call_count == 2
    score_job(j, pd, s, llm, Emb(), refresh_llm=True)
    llm.local.model = "fake:v2"
    score_job(j, pd, s, llm, Emb())
    score_job(job("Review invoices daily"), pd, s, llm, Emb())
    assert llm.complete_json.call_count == 5


def test_greenhouse_partial_failure_and_disclosure(tmp_path):
    from accuratejob.ats import fetch_job_url
    url = "https://job-boards.greenhouse.io/northwind/jobs/123"
    endpoint = "https://boards-api.greenhouse.io/v1/boards/northwind/jobs/123?questions=true"
    data = {"include_ai_disclaimer": True, "questions": [{"required": True, "label": "LinkedIn Profile",
                                                          "fields": [{"name": "question_3"}]}]}
    app = fetch_job_url(url, FakeHttp({url: GH_PAGE}, {endpoint: data}))["application"]
    assert app["human_check"] == "unknown" and app["cover_letter"] == "none" and not app["required_questions"]
    r = route(job(application=app), match(5), settings(tmp_path), person(), Emb())
    assert "AI-use statement" in "\n".join(route_markdown(r))
    failed = fetch_job_url(url, FakeHttp({url: GH_PAGE}, {}))["application"]
    assert failed["human_check"] == failed["cover_letter"] == "unknown"


def test_low_score_is_not_promoted_for_seniority(tmp_path):
    assert route(job(), match(2), settings(tmp_path), person(8), Emb())["tier"] == "skip"


def test_generated_files_reused_and_edits_preserved(tmp_path):
    from accuratejob.report import write_package, render_index, pending_rows
    from accuratejob.models import ApplicationPackage, FilterResult, TailoredAnswer
    from accuratejob.db import JobDB
    j, m = job(), match(4)
    pkg = ApplicationPackage(j, FilterResult(True), m, route=route(j, m, settings(tmp_path), person(), Emb()))
    pkg.cover_letter = TailoredAnswer("Cover letter", "cover_letter", "draft", "facts")
    q = tmp_path / "queue"
    d = write_package(pkg, q)
    assert write_package(pkg, q) == d
    (d / "cover_letter.md").write_text("manual")
    pkg.cover_letter = None
    pkg.match.score = 3
    pkg.route = route(j, pkg.match, settings(tmp_path), person(), Emb())
    new = write_package(pkg, q)
    assert new != d and (d / "cover_letter.md").read_text() == "manual"
    assert not (new / "cover_letter.md").exists() and not (new / "answers.md").exists()
    assert write_package(pkg, q) == new
    with JobDB(tmp_path / "jobs.sqlite") as db:
        db.insert_new([j])
        db.update(j.id, status="tailored", package_dir=str(new))
        readme = render_index(q, pending_rows(db, q), {"homogeneity": {"cover_letter": .93}})
        assert "old version edited by hand" in readme and "Cover letter similarity" in readme


def test_separate_quotas_and_rescore(demo, monkeypatch):
    from accuratejob import pipeline
    from accuratejob.db import JobDB
    sample = demo.output_dir.parent / "sample.json"
    rows = [dict(company=f"Demo {i}", title="Analyst", job_url=f"https://example.org/jobs/{i}",
                 location="Toronto, ON", description="Data reporting. " * 10, site="greenhouse",
                 application={"cover_letter": "none"}) for i in range(4)]
    sample.write_text(json.dumps(rows))
    demo.raw["routing"] = dict(focus_min_score=4, quick_min_score=3, quick_max_per_night=1)
    demo.raw["tailoring"]["max_jobs_per_night"] = 1
    def fixed(j, *args, **kwargs):
        i = int(j.company[-1])
        return match(4 if i < 2 else 3, raw=.8 - i * .05)
    monkeypatch.setattr(pipeline, "score_job", fixed)
    s = pipeline.run(demo, sample=sample, offline=True)
    assert s["routes"] == {"focus": 2, "quick": 2, "skip": 0}
    assert s["tailored"] == s["deferred"] == 2
    q = Path(s["index"]).parent
    packages = [json.loads(p.read_text()) for p in q.glob("*/package.json")]
    assert {p["job"]["company"] for p in packages} == {"Demo 0", "Demo 2"}
    assert all(not p["cover_letter"] and bool(p["answers"]) == (p["route"]["tier"] == "focus") for p in packages)
    rows[-1]["application"]["cover_letter"] = "required"
    sample.write_text(json.dumps(rows))
    pipeline.run(demo, sample=sample, offline=True, rescore=True)
    with JobDB(demo.db_path) as db:
        row = next(r for r in db.by_status("tailored") if r["company"] == "Demo 3")
        assert db._row_job(row).extra["application"]["cover_letter"] == "required"
        assert (Path(row["package_dir"]) / "cover_letter.md").exists()


def test_short_letter_rejects_unverified_claims(tmp_path):
    from accuratejob.tailoring import AnswerBank, cover_letter_from_facts
    pd = person()
    pd.profile["experience"] = [{"bullets": ["Reviewed invoices.", "Reviewed client requests."]}]
    llm = Mock(writing_tier="local")
    llm.complete.return_value = ("Dear team, I won 57 awards.", "fake")
    llm.complete_json.return_value = {"unsupported": ["I won 57 awards."]}
    s = settings(tmp_path)
    s.raw["routing"] = {"quick_letter_words": [110, 140]}
    ans = cover_letter_from_facts(job(), s, pd, llm, AnswerBank([], [], Emb()), [], short=True,
        requirements=[dict(source="experience", evidence="client requests", status="met")])
    assert "110-140 words" in llm.complete.call_args.args[1]
    assert ans.model == "extractive" and "I reviewed client requests." in ans.text and "57" not in ans.text
    assert ans.needs_review and not ans.check.passed


def test_company_count_uses_recent_other_jobs(tmp_path):
    from accuratejob.db import JobDB
    with JobDB(tmp_path / "jobs.sqlite") as db:
        items = [Job(str(i), f"Role {i}", "Northwind", "Toronto", f"https://example.org/{i}", "") for i in range(5)]
        db.insert_new(items)
        for i, status in enumerate(["tailored", "applied", "interview", "skipped", "tailored"]):
            db.update(str(i), status=status)
        db.conn.execute("UPDATE jobs SET updated_at='2000-01-01' WHERE id='4'")
        assert db.recent_company_count("0") == 2


def test_real_profile_can_prepare_without_answer_or_story_bank(tmp_path, monkeypatch):
    from accuratejob import pipeline
    s = settings(tmp_path)
    s.data_dir.mkdir()
    (s.data_dir / "profile.yaml").write_text(
        "basics: {first_name: Sam}\nrelocation: {rule: all_canada}\nexperience:\n- title: Analyst\n  bullets: ['Reviewed invoices.']\n")
    monkeypatch.setattr(pipeline, "collect", lambda *a, **k: ([job()], tmp_path))
    monkeypatch.setattr(pipeline, "score_job", lambda *a: match(4))
    summary = pipeline.run(s, offline=True)
    p = next(Path(summary["index"]).parent.glob("*/package.json"))
    pkg = json.loads(p.read_text())
    assert pkg["cover_letter"]["base_answer_id"] == "facts"
    assert pkg["answers"] and all(a["needs_review"] and not a["text"] for a in pkg["answers"])
    assert pkg["cover_letter"]["model"] == "extractive" and "excerpts" in pkg["route"]["letter_state"]


def test_skill_quote_cannot_prove_a_degree():
    from accuratejob.matching import check_requirements, evidence_units
    row = dict(requirement="PhD in Physics", priority="must", kind="degree", status="met", evidence="SQL")
    result = check_requirements({"requirements": [row]}, row["requirement"], evidence_units(person()))
    assert result[0]["status"] == "unmet"
