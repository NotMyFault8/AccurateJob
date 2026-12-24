"""Second round of review fixes: application history, calibration labels, confirmed finals, job sources. All offline."""
import json
from datetime import date, datetime, timedelta

import pytest
import yaml

from accuratejob import ats as A
from accuratejob.calibration import load_outcomes
from accuratejob.checks.facts import rule_check
from accuratejob.checks.grounding import ground_sentences
from accuratejob.config import PersonalData, load_settings
from accuratejob.db import JobDB
from accuratejob.matching import _mentions
from accuratejob.models import Job
from accuratejob.tailoring.retrieval import AnswerBank, original, reusable, without_job
from accuratejob.ui.api import ApiError, App, set_in_yaml

CANADA = ["canada", "toronto", "ontario", ", on", "remote"]
TODAY = date.today().isoformat()


def ago(days):
    return (date.today() - timedelta(days=days)).isoformat()


@pytest.fixture
def db(tmp_path):
    with JobDB(tmp_path / "jobs.sqlite") as d:
        d.insert_new([Job(f"id{i}", "Data Analyst", f"Co{i}", "Toronto", f"https://x.com/{i}", "SQL " * 30) for i in range(5)])
        for i in range(5):
            d.update(f"id{i}", status="tailored", score=4, raw_score=.7, components={"skills": .6})
        yield d


def labels(db, **kw):
    path = db.conn.execute("PRAGMA database_list").fetchone()[2]
    from pathlib import Path
    return {o["id"]: o["label"] for o in load_outcomes(Path(path), **kw)}


# ---------------------------------------------------------------- history and calibration
def test_interview_then_rejection_counts_as_an_interview(db):
    for st in ("applied", "interview", "rejected"):
        db.update("id0", status=st)
    db.update("id1", status="applied")
    db.update("id1", status="rejected")
    assert [e["status"] for e in db.history("id0")] == ["tailored", "applied", "interview", "rejected"]
    assert labels(db) == {"id0": 1, "id1": 0}


def test_going_back_undoes_later_steps(db):
    for st in ("applied", "interview", "applied"):          # the interview was a wrong click
        db.update("id0", status=st)
    db.update("id0", status="rejected")
    assert "interview" not in [e["status"] for e in db.history("id0")] and labels(db) == {"id0": 0}
    db.update("id0", status="interview")                    # and here the rejection was
    assert "rejected" not in [e["status"] for e in db.history("id0")] and labels(db) == {"id0": 1}


def test_no_reply_is_counted_from_the_application_date(db):
    db.update("id0", status="applied", at=ago(40))
    db.update("id1", status="applied", at=ago(5))
    db.conn.execute("UPDATE jobs SET updated_at='2020-01-01T00:00:00' WHERE id='id1'")
    db.conn.commit()
    assert labels(db) == {"id0": 0} and labels(db, ghost_days=0) == {}


def test_old_database_gets_a_history_once(tmp_path):
    path = tmp_path / "old.sqlite"
    with JobDB(path) as d:
        d.insert_new([Job("a", "Analyst", "Co", "Toronto", "https://x.com/a", "SQL " * 30)])
        d.update("a", status="rejected", score=3)
        d.conn.execute("DROP TABLE status_history")
        d.conn.execute("UPDATE jobs SET outcome_at='2026-01-02T00:00:00'")
        d.conn.commit()
    for _ in range(2):
        with JobDB(path) as d:
            assert [(e["status"], e["at"][:10]) for e in d.history("a")] == [("rejected", "2026-01-02")]


def test_follow_ups(db):
    db.update("id0", status="applied", at=ago(12))
    db.update("id1", status="applied", at=ago(12))
    db.set_follow_up("id1", "")
    db.update("id2", status="interview")
    db.set_follow_up("id2", TODAY)
    assert {r["id"]: r["due"] for r in db.follow_ups(10)} == {"id0": ago(2), "id2": TODAY}
    assert [r["id"] for r in db.follow_ups(0)] == ["id2"]
    db.update("id0", status="rejected")
    assert [r["id"] for r in db.follow_ups(10)] == ["id2"]


@pytest.fixture
def app(tmp_path):
    root = tmp_path / "root"
    for d in ("config", "data", "samples"):
        (root / d).mkdir(parents=True)
    (root / "config/settings.yaml").write_text("# mine\nmatching:\n  weights:   # keep\n    skills: 0.35\n    semantic: 0.25\n    llm: 0.40\n"
                                               "routing: {focus_min_score: 4}\n")
    (root / "samples/jobs.json").write_text("[]")
    return App(root, probe_ollama=False)


def job_in(app, jid="job1"):
    with JobDB(app.settings().db_path) as d:
        d.insert_new([Job(jid, "Data Analyst", "Co", "Toronto", "https://x.com/1", "SQL " * 30)])
    return jid


def test_interface_records_steps_notes_and_reminders(app):
    jid = job_in(app)
    app.set_status(jid, "applied", at=ago(20))
    assert [r["due"] for r in app.overview()["follow_ups"]] == [ago(10)]
    app.edit_history(jid, {"kind": "note", "note": "Called the recruiter", "at": ago(3)})
    app.set_status(jid, "rejected")
    r = app.edit_history(jid, {"kind": "interview", "at": ago(8), "note": "Round 1"})      # added afterwards: the outcome stays
    assert r["status"] == "rejected" and [e["status"] for e in r["history"]] == ["applied", "interview", None, "rejected"]
    d = app.job(jid)
    assert d["applied_at"] == ago(20) and d["follow_up"] == "" and app.overview()["funnel"][-1]["n"] == 1
    app.edit_history(jid, {"event": r["history"][0]["id"], "at": ago(30)})
    assert app.job(jid)["applied_at"] == ago(30)
    app.edit_history(jid, {"event": r["history"][1]["id"], "remove": True})
    assert app.overview()["funnel"][-1]["n"] == 0
    for bad in ({"kind": "note"}, {"kind": "x"}, {"event": 999, "note": "x"}, {"kind": "interview", "at": "soon"},
                {"kind": "interview", "at": (date.today() + timedelta(days=2)).isoformat()}):
        with pytest.raises(ApiError):
            app.edit_history(jid, bad)


def test_accepted_calibration_is_written_and_comments_stay(app):
    sug = {"enough_data": True, "weights": {"skills": .5, "semantic": .1, "llm": .4}, "min_score_to_tailor": 3}
    with pytest.raises(ApiError):
        app.apply_calibration({"suggestion": sug})
    out = app.settings().output_dir / "calibration" / TODAY
    out.mkdir(parents=True)
    (out / "calibration.json").write_text(json.dumps({"suggestion": sug}))
    with pytest.raises(ApiError):
        app.apply_calibration({"suggestion": {**sug, "min_score_to_tailor": 1}})          # not what the page showed
    app.apply_calibration({"suggestion": sug})
    text = (app.root / "config/settings.yaml").read_text()
    s = app.settings()
    assert "# mine" in text and "# keep" in text
    assert s.get("matching.weights") == {"skills": .5, "semantic": .1, "llm": .4} and s.get("routing.focus_min_score") == 3


@pytest.mark.parametrize("text", ["", "a: 1\n", "m:\n", "m: {}\n", "m: {x: 1}\n", "m:\n  x: 1  # c\n", "m:\n  w: {k: 1}\nz: 2\n", "m:\n  w:\n    k: 1\n"])
def test_set_in_yaml(text):
    before, after = yaml.safe_load(text) or {}, yaml.safe_load(set_in_yaml(text, ["m", "w", "k"], "7"))
    assert after["m"]["w"]["k"] == 7 and all(after[k] == v for k, v in before.items() if k != "m")


# ---------------------------------------------------------------- sample jobs and imports
def test_sample_jobs_need_a_yes_in_the_main_workspace(app, monkeypatch):
    monkeypatch.setattr(app.tasks, "submit", lambda *a, **k: type("T", (), {"id": "t"})())
    with pytest.raises(ApiError, match="fictional"):
        app.run_pipeline({"mode": "sample", "sample": "samples/jobs.json"})
    assert app.run_pipeline({"mode": "sample", "sample": "samples/jobs.json", "allow_sample": True})
    imported = app.settings().output_dir / "imports/jobs_1.json"
    imported.parent.mkdir(parents=True)
    imported.write_text("[]")
    assert app.run_pipeline({"mode": "sample", "sample": str(imported.relative_to(app.root))})
    batch = app.settings().output_dir / "bronze/b1"
    batch.mkdir(parents=True)
    (batch / "manifest.json").write_text('{"mode": "sample"}')
    with pytest.raises(ApiError, match="sample file"):
        app.run_pipeline({"mode": "bronze", "bronze_run": str(batch.relative_to(app.root))})


def test_imported_links_need_your_own_profile(app, tmp_path):
    from accuratejob.pipeline import run
    with pytest.raises(ApiError, match="your own profile"):
        app.run_pipeline({"mode": "urls", "urls": "https://x.com/job"})
    s = app.settings()
    path = A.save_import(s.output_dir, [])
    with pytest.raises(ValueError, match="your own profile"):
        run(s, sample=path, offline=True)


def test_imported_links_may_use_the_resolver(app, monkeypatch):
    from accuratejob import pipeline
    s = app.settings()
    (s.data_dir / "profile.yaml").write_text("basics: {first_name: Alex}\n")
    row = dict(site="jsonld", title="Data Analyst", company="Co", location="Toronto", job_url="https://x.com/1", description="SQL " * 40)
    seen = []
    monkeypatch.setattr(pipeline, "_run", lambda *a, **k: seen.append(a[10]))
    monkeypatch.setattr(pipeline, "LLMRouter", lambda *a, **k: type("L", (), {"describe": lambda self: ""})())
    monkeypatch.setattr(pipeline, "Embedder", lambda *a, **k: type("E", (), {"backend": "x"})())
    monkeypatch.setattr(pipeline, "model_mode", lambda *a, **k: {})
    sample = app.root / "samples/jobs.json"
    for path in (A.save_import(s.output_dir, [row]), sample):
        pipeline.run(s, sample=path)
    assert seen[0] is not None and seen[1] is None


# ---------------------------------------------------------------- collection
class Http:
    def __init__(self, reply):
        self.reply, self.calls = reply, []

    def json(self, url, body=None):
        self.calls.append(url)
        return self.reply(url)


def fetcher(http, **kw):
    return A.Fetcher(http, title_ok=lambda t: "Data" in t, max_jobs=40, locations_any=CANADA, **kw)


def test_location_is_checked_before_the_cap():
    jobs = [{"id": i, "title": "Data Analyst", "location": {"name": "Toronto, ON" if i >= 60 else "Austin, TX"},
             "absolute_url": f"https://x.com/{i}", "content": "x"} for i in range(65)]
    rows = fetcher(Http(lambda u: {"jobs": jobs})).fetch(A.Board("greenhouse", board="acme"))
    assert len(rows) == 5 and all(r["location"] == "Toronto, ON" for r in rows)


def test_smartrecruiters_reads_all_pages_and_opens_only_local_jobs():
    def reply(url):
        if "limit=100" not in url:
            return {}
        start = 100 if "offset=100" in url else 0
        return {"totalFound": 130, "content": [{"id": str(i), "name": "Data Analyst", "location": {"city": "Toronto" if i >= 125 else "Austin", "country": "us"}}
                                                for i in range(start, min(start + 100, 130))]}
    http = Http(reply)
    assert len(fetcher(http).fetch(A.Board("smartrecruiters", board="acme"))) == 5
    assert len(http.calls) == 2 + 5


def test_workday_opens_known_local_jobs_first():
    posts = ([{"title": "Data Analyst", "externalPath": "/job/many", "locationsText": "3 Locations"}]
             + [{"title": "Data Analyst", "externalPath": f"/job/us{i}", "locationsText": "Austin, TX"} for i in range(5)]
             + [{"title": "Data Analyst", "externalPath": "/job/to", "locationsText": "Toronto, Ontario"}])

    def reply(url):
        if url.endswith("/jobs"):
            return {"total": 7, "jobPostings": posts}
        extra = ["Toronto, Canada"] if url.endswith("many") else []
        return {"jobPostingInfo": {"title": "Data Analyst", "location": "Toronto" if url.endswith("to") else "Austin", "additionalLocations": extra}}
    http = Http(reply)
    rows = fetcher(http, search_terms=["data"]).fetch(A.Board("workday", url="https://acme.wd3.myworkdayjobs.com/External"))
    assert len(rows) == 2 and [c.rsplit("/", 1)[1] for c in http.calls] == ["jobs", "to", "many"]


def test_career_pages_are_read_without_jobspy(tmp_path, monkeypatch):
    import sys
    from accuratejob import discovery
    monkeypatch.setitem(sys.modules, "jobspy", None)
    row = A.row(site="lever", board="acme", company="Acme", title="Data Analyst", location="Toronto", url="https://jobs.lever.co/acme/1",
                description="SQL " * 40)
    monkeypatch.setattr(discovery, "_collect_ats", lambda s, c, r, run, sleep=None: run.capture("lever", {}, [row], status="ok"))
    (tmp_path / "s.yaml").write_text("discovery: {searches: [{term: data}], sites: [indeed]}\nats: {enabled: true}\n")
    s = load_settings(tmp_path / "s.yaml")
    s.raw["paths"] = {**(s.raw.get("paths") or {}), "output_dir": str(tmp_path / "out")}
    jobs, path = discovery.collect(s)
    man = json.loads((path / "manifest.json").read_text())
    assert len(jobs) == 1 and "JobSpy missing" in man["notices"][0] and man["coverage"]["indeed"]["search_statuses"] == ["error"]
    s.raw["ats"] = {"enabled": False}
    with pytest.raises(RuntimeError, match="JobSpy missing"):
        discovery.collect(s)


# ---------------------------------------------------------------- made-up skills
HAVE = "skills:\n- - python\n- - sql\nI built dashboards in Python and SQL for shipment delays, ready to go live."


@pytest.mark.parametrize("text, bad", [
    ("I built services in Go and Rust.", {"go", "rust"}), ("I used LangChain and React daily.", {"langchain", "react"}),
    ("I built Golang tools on k8s.", {"go", "kubernetes"}), ("I run jobs with Kestra and FooDB.", {"Kestra", "FooDB"}),
    ("I am ready to go to market and react quickly to change.", set()), ("I would like to work with Maple Freight in Toronto.", set()),
    ("Your team works in Kestra.", set())])
def test_unknown_skills_are_reported(text, bad):
    got = rule_check(text, HAVE, "We use Kestra at Maple Freight.", names="Data Analyst at Maple Freight")
    assert {p.rpartition(": ")[2] for p in got} == bad


@pytest.mark.parametrize("tool", ["LangChain", "Kestra"])
def test_a_tool_slipped_into_a_true_sentence_is_unsupported(tool):
    fact = "I built dashboards in Python and SQL for shipment delays."
    assert ground_sentences(fact, [fact])[0]["supported"]
    assert not ground_sentences(f"I built dashboards in Python, SQL and {tool} for shipment delays.", [fact])[0]["supported"]


@pytest.mark.parametrize("text, yes", [("Skills: go, rust", True), ("Python, Go, and SQL", True), ("- go", True),
                                       ("Go to the store", False), ("a real go-getter", False), ("Go-to-market", False), ("we go fast", False)])
def test_go_the_language(text, yes):
    assert _mentions(text, "go") is yes


# ---------------------------------------------------------------- confirmed finals
FINAL = dict(id="cl_1", question="Cover letter", question_type="cover_letter", approved=True, learned_job_id="j1", company="Maple Freight Inc.",
             role="Data Analyst", source="learned 2026-12-01 · Maple Freight Inc.", answer="I want the Data Analyst job at Maple Freight. Maple Freight Inc. ships.")


def test_a_final_is_reused_only_once_confirmed_and_without_its_names():
    assert reusable(FINAL) and not original(FINAL) and not reusable({**FINAL, "approved": False})
    assert without_job(FINAL)["answer"] == "I want the [role] job at [company]. [company] ships."
    old = {k: v for k, v in FINAL.items() if k not in ("company", "role")}           # saved before the names were stored
    assert "Maple" not in without_job(old)["answer"]
    bank = AnswerBank([FINAL], [], None)
    assert bank.by_type("cover_letter") and bank.corpus() == []


def test_your_general_letter_comes_before_a_final(tmp_path):
    from accuratejob.embeddings import Embedder
    from accuratejob.llm import LLMRouter
    from accuratejob.tailoring.rewriter import Rewriter
    (tmp_path / "s.yaml").write_text("{}\n")
    s = load_settings(tmp_path / "s.yaml")
    s.raw["paths"] = {**(s.raw.get("paths") or {}), "output_dir": str(tmp_path)}
    job = Job("n", "BI Analyst", "Cedar Lane", "Toronto", "https://x.com/n", "Dashboards in SQL.")
    own = dict(id="own", question="Cover letter", question_type="cover_letter", approved=True, answer="I like the [role] role at [company].")
    for answers, base in (([FINAL, own], "own"), ([FINAL], "cl_1")):
        pd = PersonalData(answers=answers)
        rw = Rewriter(s, pd, LLMRouter(s, force_offline=True), AnswerBank(answers, [], Embedder(s, force_offline=True)))
        ans = rw.tailor("Cover letter", "cover_letter", job, "")
        assert ans.base_answer_id == base and "Maple" not in ans.text and "Cedar Lane" in ans.text and ans.needs_review
        assert any("another job" in p for p in ans.check.problems) is (base == "cl_1")


def test_dates_in_history_are_local_timestamps(db):
    db.update("id0", status="applied")
    assert datetime.fromisoformat(db.history("id0")[-1]["at"]).date() == date.today()
