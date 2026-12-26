import json
from pathlib import Path
from unittest.mock import Mock

import pytest
from accuratejob.config import ROOT, Settings, load_settings
from accuratejob.db import JobDB
from accuratejob.discovery import _row_to_job, dedupe
from accuratejob.embeddings import Embedder
from accuratejob.llm import LLMRouter, _valid_schema
from accuratejob.matching import SCORE_SCHEMA
from accuratejob.profile_rules import derive_fields, is_canada
from accuratejob.pipeline import run
from accuratejob.learn import learn
from accuratejob.checks.facts import rule_check

@pytest.fixture
def cfg(tmp_path):
    import shutil
    s = load_settings(ROOT / "samples/demo_settings.yaml")
    shutil.copytree(ROOT / "samples/demo_data", tmp_path / "data")
    s.raw["paths"] = {"data_dir": str(tmp_path/"data"), "output_dir": str(tmp_path/"out"),
                      "db_path": str(tmp_path/"jobs.sqlite")}
    s.raw["routing"].pop("focus_min_score", None)  # old settings inherit the cutoff from matching
    s.raw["matching"]["min_score_to_tailor"] = 1
    return s

def execute(cfg, **kwargs):
    """Run on the first five sample jobs: three pass the filters."""
    sample = cfg.output_dir.parent / "five_jobs.json"
    sample.write_text(json.dumps(json.loads((ROOT/"samples/jobs.json").read_text())[:5]))
    return run(cfg, sample=sample, offline=True, **kwargs)

def test_backlog_and_queue_preserved(cfg):
    one = execute(cfg, limit=1)
    idx = Path(one["index"])
    assert one["tailored"] == 1 and one["deferred"] == 2
    first = next(idx.parent.glob("*/answers.md"))
    first.write_text(first.read_text() + "\nMANUAL EDIT")
    two = execute(cfg, limit=1)
    assert two["new"] == 0 and two["tailored"] == 1 and two["queue_size"] == 3
    assert first.read_text().endswith("MANUAL EDIT")
    assert execute(cfg, limit=0)["queue_size"] == 3
    assert execute(cfg)["queue_size"] == 3
    assert execute(cfg)["queue_size"] == 3

def test_rescore_preserves_application_status(cfg):
    execute(cfg)
    with JobDB(cfg.db_path) as db:
        row = db.by_status("tailored")[0]
        db.update(row["id"], status="applied")
    result = execute(cfg, rescore=True)
    with JobDB(cfg.db_path) as db:
        assert db.get(row["id"])["status"] == "applied"
    assert result["queue_size"] == 2

def test_no_tailor_can_resume(cfg):
    first = execute(cfg, tailor=False, limit=1)
    assert first["tailored"] == 0 and first["deferred"] == 3
    assert execute(cfg)["tailored"] == 3

def test_learn_idempotence_and_no_unedited_drafts(cfg):
    result = execute(cfg, limit=1)
    d = next(Path(result["index"]).parent.glob("*/package.json")).parent
    assert learn(cfg, d)["added_to_bank"] == 0
    a = d/"answers.md"
    text = a.read_text()
    # edit first answer, not the question/header
    a.write_text(text.replace("Honestly,", "To be honest,", 1))
    if a.read_text() == text:
        pytest.skip("sample changed")
    assert learn(cfg, d)["added_to_bank"] == 1
    assert learn(cfg, d)["added_to_bank"] == 0
    assert len((cfg.output_dir/"feedback.jsonl").read_text().splitlines()) == 1

def test_job_discovery_different_locations_and_remote_boolean():
    base = {"company":"A", "title":"Data Analyst", "description":"SQL", "url":"https://example.org/a"}
    a = _row_to_job({**base, "location":"Toronto", "is_remote":"false"})
    b = _row_to_job({**base, "url":"https://example.org/b", "location":"Vancouver", "is_remote":"true"})
    assert not a.is_remote and b.is_remote and len(dedupe([a,a,b])) == 2

def test_local_only_never_calls_cloud():
    router = LLMRouter(Settings({"llm":{"writing_tier":"local"}}))
    router.local, router.cloud = Mock(), Mock()
    router.local.available.return_value = False
    router.cloud.available.return_value = True
    assert router.complete("rewrite","s","p") == (None,"none")
    router.cloud.complete.assert_not_called()

def test_schema_rejects_bad_scores():
    row = {"requirement": "SQL", "priority": "must", "kind": "tool", "status": "met", "evidence": "SQL"}
    assert _valid_schema({"requirements": [row]}, SCORE_SCHEMA)
    assert not _valid_schema({"score": 5, "rationale": "ok", "missing": [], "highlights": []}, SCORE_SCHEMA)
    for invalid in ({"priority": "maybe"}, {"status": 5}, {"evidence": True}):
        assert not _valid_schema({"requirements": [{**row, **invalid}]}, SCORE_SCHEMA)
    assert not _valid_schema({"requirements": [row] * 9}, SCORE_SCHEMA)

def test_empty_vocabulary():
    emb = Embedder(Settings({}), force_offline=True)
    assert emb.similarity(["the"], ["and"])[0,0] == 0

def test_work_authorization_unknowns():
    p = {"work_authorization":{"canada":"FILL_IN","canada_requires_sponsorship":False,"us":"citizen","us_requires_sponsorship":False}}
    assert derive_fields(p,"Data Analyst","Toronto, ON",False)["requires_sponsorship"] == "Needs your confirmation"
    assert derive_fields(p,"Data Analyst","London, UK",False)["work_authorization"] == "Needs your confirmation"
    assert not is_canada("Vancouver, WA")

def test_fact_numbers_preserve_units():
    assert rule_check("I improved results by 5%.","5 projects")
    assert rule_check("I worked for 3 years.","2 years")


def test_experience_requirement_does_not_hide_high_requirement():
    from accuratejob.filters import required_years
    assert required_years("1 year of SQL experience. 5 years of relevant experience") == 5
    assert required_years("1 year of SQL experience. 5 years of relevant experience preferred") == 1

def test_style_ban_preserves_defaults(cfg):
    from accuratejob.tailoring.style import append_banned, banned_list
    from accuratejob.config import load_personal
    append_banned(cfg, ["my phrase"])
    assert "my phrase" in banned_list(load_personal(cfg).style)
    assert "leverage" in banned_list(load_personal(cfg).style)

def test_real_discovery_refuses_example_identity(tmp_path):
    settings = Settings({}, root=tmp_path)
    settings.data_dir.mkdir()
    (settings.data_dir / "profile.example.yaml").write_text("basics: {first_name: Sam}")
    (settings.data_dir / "answer_bank.yaml").write_text("answers: []")
    (settings.data_dir / "story_bank.yaml").write_text("stories: []")
    with pytest.raises(ValueError, match="example"):
        run(settings, offline=True)


def test_legacy_scored_and_crash_recovery(cfg, tmp_path, monkeypatch):
    import accuratejob.pipeline as pipeline
    real = pipeline.score_job
    def crash(*args):
        raise RuntimeError("interrupted")
    monkeypatch.setattr(pipeline, "score_job", crash)
    with pytest.raises(RuntimeError,match="interrupted"):
        execute(cfg)
    with JobDB(cfg.db_path) as db:
        assert db.by_status("new")
    monkeypatch.setattr(pipeline,"score_job",real)
    empty = tmp_path/"empty.json"
    empty.write_text("[]")
    first = run(cfg, sample=empty,offline=True,limit=1)
    assert first["new"] == 0 and first["tailored"] == 1
    with JobDB(cfg.db_path) as db:
        for row in db.by_status("deferred"):
            db.update(row["id"],status="scored")
    def outage(*args,**kwargs):
        raise OSError("outage")
    monkeypatch.setattr(pipeline,"collect",outage)
    second = run(cfg,offline=True)
    assert second["tailored"] == 2 and second["queue_size"] == 3
    assert second["discovery_error"] == "outage"


def test_cover_revisions_and_legacy_duplicates(cfg):
    from accuratejob.config import load_personal
    from accuratejob.tailoring.retrieval import original
    d = next(Path(execute(cfg,limit=1)["index"]).parent.glob("*/package.json")).parent
    letter=d/"cover_letter.md"
    assert learn(cfg,d)["added_to_bank"] == 0
    letter.write_text("First edit")
    assert learn(cfg,d)["added_to_bank"] == 1
    path=cfg.output_dir/"feedback.jsonl"
    path.write_text(path.read_text()*2)
    letter.write_text("Revised edit")
    assert learn(cfg,d)["edited_by_you"] == 1
    assert learn(cfg,d)["edited_by_you"] == 0
    assert json.loads(path.read_text())["final"] == "Revised edit"
    learned=[a for a in load_personal(cfg).answers if a.get("learned_job_id")]
    assert len(learned)==1 and not original(learned[0]) and learned[0]["answer"]=="Revised edit"
    assert list((cfg.output_dir/"feedback_history").glob("*.jsonl"))


def test_repost_lineage_and_location(cfg):
    from dataclasses import replace
    from accuratejob.discovery import load_sample
    a=load_sample(ROOT/"samples/jobs.json")[0]
    b=replace(a,id="other",url="https://other.org/42",site="indeed")
    c=replace(b,id="elsewhere",location="Ottawa")
    with JobDB(cfg.db_path) as db:
        db.insert_new([a])
        db.update(a.id,status="applied")
    with JobDB(cfg.db_path) as db:
        assert db.insert_new([b,c]) == [c]
        assert db.canonical[b.id]==a.id and db.get(a.id)["status"]=="applied"
        assert db.conn.execute("SELECT count(*) FROM observations WHERE job_id=?",(a.id,)).fetchone()[0]==2


def test_skills_and_units():
    from accuratejob.matching import skill_coverage
    assert not rule_check("R&D teams excel at testing. I chose 3.", "")
    assert not skill_coverage("R&D teams excel at testing.",[])[2]
    assert set(skill_coverage("R/Python, Excel and SQL",[])[2])=={"r","python","excel","sql"}
    for claim in ["5%","3x","3×","4 years","5 percent","3.5"]:
        assert rule_check(claim,"5 3 4")
        assert not rule_check(claim,claim)


@pytest.mark.parametrize("jd,expected",[
    ("5+ years Python … 2+ years Airflow",5),
    ("We have 12 years of industry experience. 2 years of SQL experience",2),
    ("12 years of industry experience",None),
    ("Minimum 5 years of industry experience",5),
    ("2 years of experience\nPreferred qualifications:\n7+ years Python",2),
])
def test_year_clauses(jd,expected):
    from accuratejob.filters import required_years
    assert required_years(jd)==expected


@pytest.mark.parametrize("loc,jd,ok",[("Remote, USA","SQL",False),("Remote","US only",False),
    ("Canada","Must be based in the United States",False),("Toronto, ON","SQL",True)])
def test_remote(cfg,loc,jd,ok):
    from accuratejob.filters import apply_filters
    from accuratejob.config import load_personal
    from accuratejob.models import Job
    assert apply_filters(Job("1","Data Analyst","Acme",loc,"u",jd,is_remote=True),cfg,load_personal(cfg).profile).passed==ok


def test_hooks_review_and_privacy(cfg):
    from accuratejob.checks.facts import allowed_text
    assert "x@y.net" not in allowed_text({"basics":{"email":"x@y.net"}},[])
    router=LLMRouter(cfg,force_offline=True)
    router.cloud=Mock()
    router.cloud.available.return_value=True
    assert router.complete_json("fact_check","s","p",{}) is None
    router.cloud.complete.assert_not_called()
    folder=next(Path(execute(cfg,limit=1)["index"]).parent.glob("*/package.json")).parent
    pkg=json.loads((folder/"package.json").read_text())
    hooks=[a["hook"] for a in pkg["answers"]+[pkg["cover_letter"]] if a["hook"]]
    assert len(hooks)==len(set(hooks)) and all(h in pkg["job"]["description"] for h in hooks)
    assert "✅" not in (folder/"report.md").read_text()


@pytest.mark.parametrize("tier,retries,expected", [("local",0,[False]),("local",1,[False,False]),("cloud",1,[False,True])])
def test_retry_limit(cfg,tier,retries,expected):
    from accuratejob.config import load_personal
    from accuratejob.discovery import load_sample
    from accuratejob.tailoring import AnswerBank,Rewriter
    cfg.raw["tailoring"]["max_retries"]=retries
    pd=load_personal(cfg)
    bank=AnswerBank(pd.answers,pd.stories,Embedder(cfg,True))
    llm=Mock(writing_tier=tier)
    llm.complete.return_value=("I claim 98765%.","fake")
    rw=Rewriter(cfg,pd,llm,bank)
    a=rw.tailor("Project?","project",load_sample(ROOT/"samples/jobs.json")[0],"")
    assert [call.kwargs.get("escalate",False) for call in llm.complete.call_args_list]==expected
    assert a.attempts==len(expected)


def test_original_cedar_lane_case(cfg):
    cfg.raw["matching"]["min_score_to_tailor"]=4
    cfg.raw["routing"]["quick_min_score"]=4            # leaves the two strong matches: Maple and Cedar Lane
    first=execute(cfg,limit=1)
    second=execute(cfg,limit=1)
    assert first["deferred"]==1 and second["new"]==0 and second["tailored"]==1
    assert "Cedar Lane" in Path(second["index"]).read_text()
    assert second["queue_size"]==2


def test_offline_report_when_rules_pass():
    from accuratejob.models import TailoredAnswer, CheckResult
    from accuratejob.report import _check_line
    a=TailoredAnswer("What?","project","sample","base",needs_review=True,check=CheckResult(True,{}))
    assert "Needs review" in _check_line(a)


def test_production_policy_knn_facts_and_hook(cfg):
    from accuratejob.config import load_personal
    from accuratejob.discovery import load_sample
    from accuratejob.tailoring import AnswerBank,Rewriter
    pd=load_personal(cfg)
    directory=cfg.output_dir/"dspy"
    directory.mkdir(parents=True)
    (directory/"policy.json").write_text(json.dumps({"policy":{"k":2,"voice":"description","edit":"decision"}}))
    bank=AnswerBank(pd.answers,pd.stories,Embedder(cfg,True))
    llm=Mock(writing_tier="local")
    llm.complete.return_value=(None,"none")
    llm.complete_json.return_value={"unsupported":[]}
    job=load_sample(ROOT/"samples/jobs.json")[0]
    detail=job.description[:55]
    ans=Rewriter(cfg,pd,llm,bank).tailor("Project?","project",job,detail)
    _,system,prompt=llm.complete.call_args.args
    assert len(ans.source_ids)==2 and "Lead with" in system
    assert "FACTS" in prompt and "rental_leakage" in prompt and detail in prompt
    assert next(x["answer"].strip() for x in pd.answers if x["id"]==ans.source_ids[1]) in prompt


def test_queue_view_preserves_run_summary(cfg, capsys):
    from accuratejob.cli import cmd_queue
    index = Path(execute(cfg, limit=1)["index"])
    original = index.read_bytes()
    cmd_queue(None, cfg)
    assert index.read_bytes() == original
    assert "Fetched 0" not in capsys.readouterr().out


def test_rescore_clears_stale_filter_and_score(cfg):
    execute(cfg, limit=0)
    with JobDB(cfg.db_path) as db:
        job = db.by_status("deferred")[0]
    cfg.raw["filters"]["company_blocklist"] = [job["company"]]
    execute(cfg, rescore=True, limit=0)
    with JobDB(cfg.db_path) as db:
        row = db.get(job["id"])
        assert row["status"] == "filtered_out" and row["notes"]
        assert row["score"] is row["components"] is row["raw_score"] is None
    cfg.raw["filters"]["company_blocklist"] = []
    execute(cfg, rescore=True, limit=0)
    with JobDB(cfg.db_path) as db:
        row = db.get(job["id"])
        assert row["status"] == "deferred" and row["notes"] is None


def test_manual_status_wins_during_scoring(cfg, monkeypatch):
    import accuratejob.pipeline as pipeline
    real = pipeline.score_job

    def mark_applied(job, *args):
        with JobDB(cfg.db_path) as other:
            other.update(job.id, status="applied")
        return real(job, *args)

    monkeypatch.setattr(pipeline, "score_job", mark_applied)
    result = execute(cfg)
    assert result["queue_size"] == result["tailored"] == 0
    with JobDB(cfg.db_path) as db:
        assert len(db.by_status("applied")) == 3


def test_experiment_limits_and_draft_names(cfg):
    from accuratejob.experiments import load_jobs, run_experiment
    jobs = load_jobs(ROOT / "samples/jobs.json")
    out = run_experiment(cfg, jobs, ["baseline"], [0.7], limit=0)
    assert json.loads((out / "results.json").read_text())["runs"][0]["jobs"] == 0
    assert not list((out / "drafts").iterdir())
    with pytest.raises(ValueError):
        run_experiment(cfg, jobs, ["baseline"], [0.7], limit=-1)
    with pytest.raises(ValueError):
        run_experiment(cfg, jobs, ["baseline"], [float("nan")])
    out = run_experiment(cfg, jobs, ["baseline"], [0.701, 0.709], limit=1)
    assert len(list((out / "drafts").iterdir())) == 1       # no model wrote, so one limit is enough (names per limit: test_evaluation)


def test_no_prediction_call_for_standard_questions():
    from accuratejob.tailoring.questions import predict_questions
    llm = Mock()
    for n in range(4):
        assert len(predict_questions(Mock(company="Acme"), llm, n)) == n
    llm.complete_json.assert_not_called()


def test_no_remote_resume_inference():
    settings = Settings({"llm": {"local": {"backend": "ollama", "host": "https://example.invalid"}}})
    router = LLMRouter(settings)
    router.local.available = Mock(return_value=True)
    router.local.complete = Mock()
    assert router.complete_json("resume_parse", "", "", {}) is None
    router.local.complete.assert_not_called()


def test_single_digit_claims_and_clearance_negation(cfg):
    from accuratejob.filters import apply_filters
    from accuratejob.models import Job
    assert rule_check("I led 3 teams.", "I worked on 3 projects.")
    job = Job("a", "Data Analyst", "Acme", "Toronto, ON", "", "No security clearance required.")
    assert apply_filters(job, cfg, {"relocation": {"rule": "all_canada"}}).passed
    job.description += " Secret clearance required."
    assert not apply_filters(job, cfg, {"relocation": {"rule": "all_canada"}}).passed
