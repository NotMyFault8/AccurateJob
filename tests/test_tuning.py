"""Tuning on your edits (optimize/dspy_tune.py). The search itself needs dspy and is skipped without it."""
import json
import sys
from types import SimpleNamespace

import pytest
import yaml

from accuratejob.config import ROOT
from accuratejob.models import CheckResult, TailoredAnswer
from accuratejob.tailoring.voice import LIMITS
from fake_ollama import fake_ollama, write as fake_write
from test_ui import root

sys.path.insert(0, str(ROOT / "optimize"))
import dspy_tune  # noqa: E402

FINAL = SimpleNamespace(final="I wrote SQL reports every week.")


def score(problems=(), text=FINAL.final, model="ollama:m", passed=False):
    a = TailoredAnswer("Why?", "why_role", text, "x", model=model, needs_review=True,
                       check=CheckResult(passed, {"style_similarity": 1, "retention": 1}, list(problems)))
    return dspy_tune.metric(FINAL, SimpleNamespace(draft=a))


def test_drafts_with_a_style_profile_get_a_real_score():
    good = score()                                                   # such drafts are always marked "needs review"
    assert good == 1.0 and score([LIMITS["too_short"]]) == good
    assert good > score(["Vague sentence: x"]) > score(["Vague sentence: x", "Length 3 words"]) > 0
    assert score(text="Something else entirely") < good
    assert score(model="openai_local:m") == good


def test_unsourced_claims_and_missing_drafts_score_nothing():
    for problem in ("Number without a source: 40%", "Skill without a source: Rust", "Claim without a source: google · x", "Sentence without a source: x", "Couldn't be confirmed from your materials: x"):
        assert score([problem]) == 0
    assert score(text="") == score(model="none") == score(model="anthropic:x") == 0


def test_only_policies_that_matter_are_tried():
    now, answers, letters = {"k": 3, "voice": "full", "edit": "direct"}, [{"question_type": "why_role"}], [{"question_type": "cover_letter"}]
    assert dspy_tune.candidates(answers, {"x": 1}, now) == [{**now, "k": 2}, {**now, "k": 3}]
    assert len(dspy_tune.candidates(answers, None, now)) == len(dspy_tune.candidates(letters, {"x": 1}, now)) == 8


def feedback(root, n=6):
    rows = [dict(job_id=str(i), title="Data Analyst", company=f"Co {i}", location="Toronto", edited=True, hook="weekly SQL reports",
                 description="You will write weekly SQL reports.", question="Why this role?", question_type="why_role",
                 final="I like checking the numbers myself. I want to work on weekly reports.") for i in range(n)]
    path = root / "output/feedback.jsonl"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(map(json.dumps, rows)))


def settings_for(root, host):
    path = root / "config/settings.yaml"
    raw = yaml.safe_load(path.read_text())
    raw |= {"active_model_profile": "", "embeddings": {"backend": "ollama", "model": "nomic-embed-text"},
            "llm": {"local": {"backend": "ollama", "model": "qwen3:8b", "host": host}, "cloud": {"backend": "anthropic", "model": "x"}, "writing_tier": "cloud"},
            "paths": {k: str(root / v) for k, v in raw["paths"].items()}}
    path.write_text(yaml.safe_dump(raw))
    return path


def test_whole_run_with_a_local_model(root, monkeypatch, capsys):
    pytest.importorskip("dspy")
    monkeypatch.setenv("ANTHROPIC_API_KEY", "unused")
    feedback(root)
    out = root / "output/dspy"
    with fake_ollama() as (host, seen):
        monkeypatch.setattr(sys, "argv", ["dspy_tune", "--min-rows", "5", "--config", str(settings_for(root, host))])
        dspy_tune.main()
        report = json.loads((out / "evaluation.json").read_text())
        assert report["train"] == 5 and report["held"] == 1 and all(r["score"] > 0 for r in report["search"]) and report["baseline"] > 0
        assert not report["promoted"] and not (out / "policy.json").exists()        # the same text everywhere: nothing better to switch to
        assert "Tuning: " in capsys.readouterr().out and seen
        dspy_tune.main()
        assert "unchanged" in capsys.readouterr().out


def test_a_model_that_stops_changes_nothing(root, monkeypatch):
    pytest.importorskip("dspy")
    feedback(root)
    calls = []

    def failing(system, prompt):
        calls.append(1)
        return None if len(calls) > 3 else fake_write(system, prompt)
    with fake_ollama(write=failing) as (host, _):
        monkeypatch.setattr(sys, "argv", ["dspy_tune", "--min-rows", "5", "--config", str(settings_for(root, host))])
        with pytest.raises((SystemExit, Exception)):
            dspy_tune.main()
    assert not (root / "output/dspy/policy.json").exists() and not (root / "output/dspy/evaluation.json").exists()
