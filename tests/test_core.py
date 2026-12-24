"""Core logic tests (all offline, no model needed). Run: pytest"""

from __future__ import annotations

import json
from pathlib import Path
from datetime import date

import pytest

from accuratejob.checks import facts, run_checks, style_metrics
from accuratejob.config import ROOT, Settings, _load_yaml, load_personal, load_settings
from accuratejob.filters import apply_filters, required_years
from accuratejob.models import Job
from accuratejob.profile_rules import can_relocate_to, derive_fields, detect_province, stale_fields

DEMO = ROOT / "samples" / "demo_settings.yaml"


@pytest.fixture
def demo(tmp_path) -> Settings:
    s = load_settings(DEMO)
    # Lower the focus cutoff so this regression covers every job's open questions and the learning flow.
    s.raw["routing"]["focus_min_score"] = 3
    s.raw["paths"] = {"data_dir": "samples/demo_data", "output_dir": str(tmp_path / "out"),
                      "db_path": str(tmp_path / "out" / "jobs.sqlite")}
    return s


def _job(**kw) -> Job:
    base = dict(id="x", title="Data Analyst", company="Acme", location="Toronto, ON",
                url="u", description="1+ years of Python and SQL.")
    base.update(kw)
    return Job(**base)


# ---------- derived rules ----------
def test_relocation_all_canada():
    p = {"relocation": {"rule": "all_canada"}, "basics": {"city": "Toronto"}}
    assert can_relocate_to(p, "Vancouver, BC") is True
    assert can_relocate_to(p, "Seattle, WA") is None          # not covered by the rules → needs a person
    p2 = {"relocation": {"rule": "provinces", "provinces": ["ON"]}, "basics": {}}
    assert can_relocate_to(p2, "Ottawa, ON") is True
    assert can_relocate_to(p2, "Calgary, AB") is False
    assert detect_province("Montréal, QC") == "QC"


def test_stale_fields():
    from datetime import date
    p = {"stale_after_days": 30, "work_authorization": {"last_verified": "2026-01-01"},
         "relocation": {"last_verified": "2026-12-10"}}
    out = stale_fields(p, today=date(2026, 12, 15))
    assert len(out) == 1 and out[0].startswith("work_authorization")


def test_derive_fields_flags_unknowns():
    p = {"relocation": {"rule": "all_canada", "last_verified": date.today().isoformat()}, "work_authorization": {"canada": "FILL_IN"}}
    d = derive_fields(p, "Data Analyst", "Halifax, NS", False)
    assert d["willing_to_relocate"] == "Yes"
    assert d["work_authorization"] == "Needs your confirmation"


# ---------- filters ----------
@pytest.mark.parametrize("text,yrs", [
    ("Minimum of 7 years of experience with Spark", 7),
    ("3+ years of relevant experience", 3),
    ("at least two years of professional experience", 2),
    ("0-2 years of experience", 0),
    ("5-7 years of experience", 5),
    ("Experience with SQL is a plus", None),
    ("You must be at least 18 years of age", None),
    ("Must be at least 18 years old. 2+ years of experience required", 2),
    ("Minimum 19 years or older", None),
    ("You will join our 25 years old firm", None),
    ("At least 5 years of experience is an asset", None),
    ("At least 5 years of experience in asset management", 5),
])
def test_required_years(text, yrs):
    assert required_years(text) == yrs


def test_filters(demo):
    prof = load_personal(demo).profile
    assert not apply_filters(_job(title="Senior Data Engineer"), demo, prof).passed
    assert not apply_filters(_job(description="Must be a US citizen."), demo, prof).passed
    assert apply_filters(_job(location="Vancouver, BC"), demo, prof).passed


@pytest.mark.parametrize("text,blocked", [
    ("PhD required", True), ("A Ph.D. is required", True), ("Master's degree and PhD required", True),
    ("Master's or PhD required", False), ("MS/PhD required", False), ("Master's or a Ph.D. required", False), ("PhD is not required", False),
    ("Security clearance required", True), ("Must be able to obtain a security clearance.", False), ("Top secret clearance", True),
    ("Security clearance is required, and French is an asset", True), ("Nice to have:\n- dbt\nSecurity clearance is mandatory", True),
    ("Security clearance is an asset", False), ("Secret clearance preferred", False), ("Nice to have:\n- Security clearance", False),
    ("Security clearance is not required but is an asset", False), ("No security clearance required", False),
])
def test_blockers_only_for_real_requirements(demo, text, blocked):
    r = apply_filters(_job(description="Data analyst. SQL.\n" + text), demo, load_personal(demo).profile)
    assert bool([x for x in r.reasons if "clearance" in x or "PhD" in x]) is blocked, r.reasons


# ---------- style metrics ----------
def test_retention_and_banned():
    base = "I like finding out why a model is wrong. That is the fun part."
    assert style_metrics.retention(base, base) == 1.0
    assert style_metrics.retention(base, "Totally different words here.") < 0.3
    assert style_metrics.banned_hits("I am passionate about leveraging data", style_metrics.DEFAULT_BANNED) \
        == ["passionate about", "leveraging"]


def test_style_similarity_prefers_own_voice(demo):
    pd = load_personal(demo)
    corpus = [a["answer"] for a in pd.answers]
    own = pd.answers[0]["answer"]
    corporate = ("Furthermore, I am confident that my robust skill set aligns perfectly with the "
                 "requirements of this dynamic position, enabling seamless contributions to the organization.")
    assert style_metrics.style_similarity(own, corpus) > style_metrics.style_similarity(corporate, corpus)


# ---------- fact check ----------
def test_fact_check_catches_invented_numbers_and_skills(demo):
    pd = load_personal(demo)
    allowed = facts.allowed_text(pd.profile, pd.stories)
    ok = "I built a model on about 2 million rows with XGBoost."
    bad = "I built Kafka pipelines processing 50 million events and cut costs by 35%."
    assert facts.rule_check(ok, allowed) == []
    probs = facts.rule_check(bad, allowed, jd="We use Kafka")
    assert any("kafka" in p for p in probs) and any("35%" in p for p in probs)


def test_run_checks_flags_overwrite(demo):
    pd = load_personal(demo)
    base = pd.answers[1]["answer"]
    r = run_checks("Completely new generic text about synergy.", base=base, corpus=[base],
                   profile=pd.profile, stories=pd.stories, jd="", banned=style_metrics.DEFAULT_BANNED,
                   min_retention=0.7)
    assert not r.passed and any("Retention" in p for p in r.problems)


# ---------- end to end (offline) ----------
def test_pipeline_offline_end_to_end(demo):
    from accuratejob.pipeline import run

    s = run(demo, sample=ROOT / "samples" / "jobs.json", offline=True)
    assert s["scraped"] == 6 and s["new"] == 6
    assert s["passed_filter"] == 4                      # senior + US citizen / clearance are filtered out
    idx = Path(s["index"])
    assert idx.exists()
    pkgs = list(idx.parent.glob("*/package.json"))
    assert len(pkgs) == s["tailored"] >= 1
    pkg = json.loads(pkgs[0].read_text())
    assert pkg["answers"] and pkg["answers"][0]["text"]  # offline = your own text
    assert pkg["derived_fields"]["willing_to_relocate"] == "Yes"

    # second run: every job has been seen → deduplicated
    s2 = run(demo, sample=ROOT / "samples" / "jobs.json", offline=True)
    assert s2["new"] == 0



def test_demo_shows_a_focus_job_with_letter_and_answers():
    """The demo's point: with its real settings and no model, one job earns a 4 and gets answers and a letter in Alex's own words."""
    import tempfile
    from accuratejob.config import load_settings
    from accuratejob.model_profiles import with_overrides
    from accuratejob.pipeline import run

    with tempfile.TemporaryDirectory() as out:
        s = with_overrides(load_settings(ROOT / "samples/demo_settings.yaml"),
                           {"paths.output_dir": out, "paths.db_path": f"{out}/jobs.sqlite"})
        summary = run(s, sample=ROOT / "samples/jobs.json", offline=True)
        assert summary["routes"] == {"focus": 3, "quick": 1, "skip": 0}
        folder = next(Path(summary["index"]).parent.glob("*kingfisher*"))
        letter = (folder / "cover_letter.md").read_text()
        pkg = json.loads((folder / "package.json").read_text())
    assert "the Data Analyst, Demand Forecasting role at Kingfisher Bikeshare" in letter and "[" not in letter
    assert "I'm still early in my career, so I want a team where I can learn fast" in letter          # base text, unchanged
    assert pkg["match"]["score"] == 4 and len(pkg["answers"]) == 3 and all(a["text"] for a in pkg["answers"])
    assert pkg["cover_letter"]["needs_review"] and not any("words" in p for p in pkg["cover_letter"]["check"]["problems"])


def test_fill_job_only_replaces_known_names():
    from accuratejob.models import Job
    from accuratejob.tailoring.rewriter import fill_job
    job = Job(id="1", title="Data Analyst", company=r"A\1 & Co", location="", url="", description="")
    base = {"id": "x", "answer": "The [role] role at [Company], [name] [something]."}
    assert fill_job(base, job)["answer"] == r"The Data Analyst role at A\1 & Co, [name] [something]."
    assert "[role]" in base["answer"]


def test_learn_roundtrip(demo, tmp_path):
    import shutil

    from accuratejob.learn import learn
    from accuratejob.pipeline import run

    data = tmp_path / "data"
    shutil.copytree(ROOT / "samples" / "demo_data", data)
    demo.raw["paths"]["data_dir"] = str(data)
    s = run(demo, sample=ROOT / "samples" / "jobs.json", offline=True)
    pkg_dir = sorted(Path(s["index"]).parent.glob("*/"))[0]
    md = pkg_dir / "answers.md"
    md.write_text(md.read_text().replace("Honestly,", "To be honest,"), encoding="utf-8")
    res = learn(demo, pkg_dir)
    assert res["added_to_bank"] >= 1 and res["edited_by_you"] >= 1
    bank = _load_yaml(data / "answer_bank.yaml")["answers"]
    assert any(str(a.get("source", "")).startswith("learned") for a in bank)
