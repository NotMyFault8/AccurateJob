import json

import pytest

from accuratejob import experiments
from accuratejob.config import ROOT, Settings, load_settings
from accuratejob.evaluation import blind_test, metrics, save_metrics, voice_review
from accuratejob.model_profiles import with_overrides
from fake_ollama import fake_ollama


@pytest.fixture
def cfg(tmp_path):
    return with_overrides(load_settings(ROOT / "samples/demo_settings.yaml"), {"paths.output_dir": str(tmp_path), "paths.db_path": str(tmp_path / "j.sqlite")})


def answer(text, passed, kind="why_role", model="ollama:m", **kw):
    return {"question_type": kind, "text": text, "model": model, "attempts": 1, "needs_review": not passed,
            "check": {"passed": passed, "problems": [] if passed else ["Style similarity 0.40 is low", "Clichés found: passion"],
                      "metrics": {"retention": .8, "style_similarity": .6, "banned_hits": 0 if passed else 1}}, **kw}


def package(cfg, name, answers):
    folder = cfg.output_dir / "queue/2026-01-01" / name
    folder.mkdir(parents=True)
    (folder / "package.json").write_text(json.dumps({"job": {"id": name}, "answers": answers}))


def test_metrics_sum_up_the_checks(cfg):
    assert "No answers" in metrics(cfg)["note"]
    package(cfg, "a", [answer("I like SQL.", True), answer("I like data.", False), {"question_type": "x", "text": ""}])
    package(cfg, "b", [answer("I like SQL.", True, attempts=2)])
    rows = [dict(job_id="a", question="q", edited=True, draft="x", final="y", draft_retention_in_final=.2),
            dict(job_id="a", question="q", edited=True, draft="x", final="z", draft_retention_in_final=.6),       # the last edit of an answer counts
            dict(job_id="b", question="q", edited=True, draft="x", final="x ", draft_retention_in_final=1)]       # unchanged
    (cfg.output_dir / "feedback.jsonl").write_text("\n".join(map(json.dumps, rows)) + "\n\n")
    m = metrics(cfg)
    assert (m["packages"], m["answers"], m["pass_rate"], m["final_pass_rate"], m["needs_review_rate"]) == (2, 3, .333, .667, .333)
    assert m["problem_counts"] == {"Style similarity": 1, "Clichés found": 1} and m["banned_hits_total"] == 1
    assert m["feedback_rows"] == 1 and m["draft_kept_after_your_edits"] == .6 and "why_role" in m["homogeneity_by_type"]
    assert json.loads(save_metrics(cfg, m).read_text()) == json.loads(json.dumps(m))


def test_blind_test_counts_right_answers(cfg, monkeypatch, capsys):
    blind_test(cfg)
    assert "Not enough samples" in capsys.readouterr().out
    package(cfg, "a", [answer(f"Generated {i}", True) for i in range(3)] + [answer("Yours, unchanged", True, model="none")])
    replies = iter(["?"] + ["g"] * 20)
    monkeypatch.setattr("builtins.input", lambda _: next(replies))
    blind_test(cfg, n=4, seed=1)
    shown = capsys.readouterr().out
    assert "Identified correctly: 50% (2/4)" in shown and "Yours, unchanged" not in shown
    assert json.loads((cfg.output_dir / "blind_tests.jsonl").read_text()) == {"n": 4, "accuracy": .5}


def test_voice_review_needs_something_to_compare(cfg, capsys):
    package(cfg, "a", [answer("x", True, base_answer_id="missing"), answer("x", True, base_answer_id="why_role_analyst", model="none")])
    voice_review(cfg)
    assert "No pairs" in capsys.readouterr().out


def test_experiment_without_a_model_says_so_once(cfg):
    out = experiments.run_experiment(cfg, experiments.load_jobs(ROOT / "samples/jobs.json"), ["baseline"], [.6, .7, .8])
    res, text = json.loads((out / "results.json").read_text()), (out / "report.md").read_text()
    assert len(res["runs"]) == 1 and res["runs"][0]["min_retention"] is None and res["runs"][0]["written_by_model"] == 0
    assert "**No model took part.**" in text and "| baseline | any |" in text


def test_experiment_with_a_model_compares_every_limit(cfg):
    with fake_ollama() as (host, _):
        s = with_overrides(cfg, {"local_model": {"backend": "ollama", "model": "qwen3:8b", "host": host}})
        s.raw["model_profiles"] = {"mine": {"llm": {"local": {"backend": "ollama", "model": "qwen3:8b", "host": host}, "cloud": {"backend": "none"}, "writing_tier": "local"},
                                            "embeddings": {"backend": "ollama", "model": "nomic-embed-text"}}}
        out = experiments.run_experiment(s, experiments.load_jobs(ROOT / "samples/jobs.json"), ["mine"], [.701, .709], limit=1)
    assert len(list((out / "drafts").iterdir())) == 2
    res, text = json.loads((out / "results.json").read_text()), (out / "report.md").read_text()
    assert [r["min_retention"] for r in res["runs"]] == [.701, .709] and all(r["written_by_model"] and r["problem_counts"] for r in res["runs"])
    assert res["profiles"]["mine"]["models"] == {"local": "qwen3:8b", "cloud": None, "embeddings": "nomic-embed-text"}
    assert "No model took part" not in text and "local qwen3:8b" in text
    with pytest.raises(ValueError):
        experiments.run_experiment(cfg, [], ["baseline"], [1.5])
