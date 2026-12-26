from pathlib import Path
import sys
import json
from types import SimpleNamespace

import pytest
from accuratejob.config import ROOT, load_settings, load_personal
from accuratejob.bronze import BronzeRun, load_bronze
from accuratejob.embeddings import Embedder
from accuratejob.llm import LLMRouter
from accuratejob.ollama_api import OllamaError
from accuratejob.tailoring import AnswerBank, Rewriter
from accuratejob.discovery import load_sample
from accuratejob.models import TailoredAnswer, CheckResult


def test_original_only_letter(tmp_path):
    cfg = load_settings(ROOT / "samples/demo_settings.yaml")
    cfg.raw["paths"]["output_dir"] = str(tmp_path)
    pd = load_personal(cfg)
    rows = pd.answers[:3] + [dict(pd.answers[0], id="bad", source="learned draft")]
    bank = AnswerBank(rows, pd.stories, Embedder(cfg, force_offline=True))
    rw = Rewriter(cfg, pd, LLMRouter(cfg, force_offline=True), bank)
    a = rw.tailor("Cover letter", "cover_letter", load_sample(ROOT / "samples/jobs.json")[0], "pricing")
    assert len(a.source_ids) == 3 and "bad" not in a.source_ids and a.needs_review
    assert a.base_answer_id == a.source_ids[0]


def test_bronze_lineage(tmp_path):
    b = BronzeRun(tmp_path, "test")
    row = dict(site="linkedin", title="Data", company="A", description="SQL", job_url="https://linkedin.com/jobs/view/123")
    b.capture("linkedin", {}, [row, dict(row, description="SQL Python"), dict(row, description="")], status="partial")
    j, = b.finish()
    assert len(j.extra["source_refs"]) == 2 and j.extra["primary_raw_record_id"].endswith(":2")
    path = b.path / "raw/jobs.jsonl"
    path.write_text(path.read_text() + " ")
    with pytest.raises(ValueError, match="checksum"):
        load_bronze(b.path)


def test_strict_ollama_schema(monkeypatch):
    from accuratejob.ollama_api import OllamaAPI
    monkeypatch.setattr(OllamaAPI, "require_model", lambda *a: None)
    monkeypatch.setattr(OllamaAPI, "chat", lambda *a: '{"score":8}')
    llm = LLMRouter(load_settings(), require_local=True)
    with pytest.raises(OllamaError):
        llm.complete_json("score", "s", "p", {"type": "object", "properties": {"score": {"type": "integer", "maximum": 5}}})
    assert not llm.usage


def test_dspy_search(tmp_path):
    pytest.importorskip("dspy")
    sys.path.insert(0, str(ROOT / "optimize"))
    from dspy_tune import optimize, split_feedback
    path = tmp_path / "feedback.jsonl"
    path.write_text("\n".join(json.dumps(dict(job_id=str(i), title="Data", company=c, location="ON", edited=True,
                                              hook="SQL", description="SQL", question="Why?", question_type="why_role", final="I use SQL"))
                              for i, c in enumerate(["A", "A", "B"])))
    train, test = split_feedback(path)
    assert len(train) == 2 and len(test) == 1
    def editor(policy, *args):
        ok = policy["k"] == 2
        return TailoredAnswer("Why?", "why_role", "I use SQL", "x", model="ollama:fixture",
                              check=CheckResult(ok, dict(style_similarity=1, retention=1), [] if ok else ["Style similarity 0.40 is low"]))
    result = optimize(train, test, editor, dict(k=3, voice="full", edit="direct"))
    assert result["promoted"] and result["policy"]["k"] == 2 and len(result["search"]) == 8


def test_letter_rejects_repetition_and_missing_role():
    from accuratejob.tailoring.rewriter import letter_problems
    job = SimpleNamespace(title="Data Analyst")
    line = "I want to check the numbers before I start building the dashboard."
    issues = letter_problems(line + " " + line, job, [])
    assert len(issues) == 4
    assert not letter_problems("Dear Hiring Team,\n\nData Analyst\n" + line + "\n\nBest regards,", job, [])


def test_voice_review_records_blind_ratings(tmp_path, monkeypatch):
    from accuratejob.evaluation import voice_review
    cfg = load_settings(ROOT / "samples/demo_settings.yaml")
    cfg.raw["paths"]["output_dir"] = str(tmp_path)
    folder = tmp_path / "queue/day/job"
    folder.mkdir(parents=True)
    a = load_personal(cfg).answers[0]
    pkg = dict(job=dict(id="job"), answers=[dict(base_answer_id=a["id"], question_type=a["question_type"],
                                                 text="A different answer.", model="ollama:fixture")])
    (folder / "package.json").write_text(json.dumps(pkg))
    monkeypatch.setattr("builtins.input", lambda prompt: "4")
    voice_review(cfg, 1)
    result = json.loads((tmp_path / "voice_reviews.jsonl").read_text())
    assert result["means"] == {"original": 4, "generated": 4}
    assert len(result["ratings"]) == 2


def test_job_title_near_duplicate():
    from accuratejob.tailoring.rewriter import letter_problems
    body = ("Dear Hiring Team,\nMarketing Database Analyst — that’s the role I’m applying for. "
            "Marketing Database Analyst at Michael Page — that’s the role I’m applying for.\nBest regards,")
    assert any("repeated" in issue for issue in letter_problems(body, SimpleNamespace(title="Marketing Database Analyst"), []))
