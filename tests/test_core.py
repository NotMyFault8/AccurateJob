"""核心逻辑测试（全部离线，不需要任何模型）。运行：pytest"""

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
    # 离线样例最高 3 分，核心回归需覆盖精投的开放题与学习流程。
    s.raw["routing"]["focus_min_score"] = 3
    s.raw["paths"] = {"data_dir": "samples/demo_data", "output_dir": str(tmp_path / "out"),
                      "db_path": str(tmp_path / "out" / "jobs.sqlite")}
    return s


def _job(**kw) -> Job:
    base = dict(id="x", title="Data Analyst", company="Acme", location="Toronto, ON",
                url="u", description="1+ years of Python and SQL.")
    base.update(kw)
    return Job(**base)


# ---------- 推导规则 ----------
def test_relocation_all_canada():
    p = {"relocation": {"rule": "all_canada"}, "basics": {"city": "Toronto"}}
    assert can_relocate_to(p, "Vancouver, BC") is True
    assert can_relocate_to(p, "Seattle, WA") is None          # 规则覆盖不到 → 需人工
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
    assert d["work_authorization"] == "需人工确认"


# ---------- 过滤 ----------
@pytest.mark.parametrize("text,yrs", [
    ("Minimum of 7 years of experience with Spark", 7),
    ("3+ years of relevant experience", 3),
    ("at least two years of professional experience", 2),
    ("0-2 years of experience", 0),
    ("5-7 years of experience", 5),
    ("Experience with SQL is a plus", None),
])
def test_required_years(text, yrs):
    assert required_years(text) == yrs


def test_filters(demo):
    prof = load_personal(demo).profile
    assert not apply_filters(_job(title="Senior Data Engineer"), demo, prof).passed
    assert not apply_filters(_job(description="Must be a US citizen."), demo, prof).passed
    assert apply_filters(_job(location="Vancouver, BC"), demo, prof).passed


# ---------- 风格指标 ----------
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


# ---------- 事实核查 ----------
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
    assert not r.passed and any("保留率" in p for p in r.problems)


# ---------- 端到端（离线）----------
def test_pipeline_offline_end_to_end(demo):
    from accuratejob.pipeline import run

    s = run(demo, sample=ROOT / "samples" / "jobs.json", offline=True)
    assert s["scraped"] == 5 and s["new"] == 5
    assert s["passed_filter"] == 3                      # senior + 美国公民/安全许可 被过滤
    idx = Path(s["index"])
    assert idx.exists()
    pkgs = list(idx.parent.glob("*/package.json"))
    assert len(pkgs) == s["tailored"] >= 1
    pkg = json.loads(pkgs[0].read_text())
    assert pkg["answers"] and pkg["answers"][0]["text"]  # 离线时 = 你的原话
    assert pkg["derived_fields"]["willing_to_relocate"] == "Yes"

    # 第二次运行：全部是见过的职位 → 去重
    s2 = run(demo, sample=ROOT / "samples" / "jobs.json", offline=True)
    assert s2["new"] == 0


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
