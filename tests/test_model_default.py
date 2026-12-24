"""A model is the default; offline is only a fallback, and a run that fell back says so (model_profiles.model_mode).
Fake backends only; nothing connects to Ollama or the network."""
from __future__ import annotations

from pathlib import Path
from types import SimpleNamespace

import pytest
import yaml

from accuratejob.config import Settings
from accuratejob.model_profiles import OFFLINE_NOTICE, apply_profile, model_mode, profiles
from test_ui import app, root  # noqa: F401  (fixtures)

ROOT = Path(__file__).resolve().parents[1]


def backend(name, ok, model=""):
    return SimpleNamespace(name=name, model=model, available=lambda: ok)


def router(local=None, cloud=None, tier="cloud"):
    return SimpleNamespace(local=local or backend("none", False), cloud=cloud or backend("none", False), writing_tier=tier)


def emb(backend_="ollama", wanted="ollama"):
    return SimpleNamespace(backend=backend_, wanted=wanted)


def test_auto_is_the_default_and_uses_every_model():
    raw = yaml.safe_load((ROOT / "config/settings.yaml").read_text(encoding="utf-8"))
    assert raw["active_model_profile"] == "auto"
    s = apply_profile(Settings(raw, root=ROOT), None)
    assert s.get("llm.local.backend") == "ollama" and s.get("llm.cloud.backend") == "anthropic"
    assert s.get("llm.writing_tier") == "cloud" and s.get("embeddings.backend") == "ollama"
    assert list(profiles(s))[0] == "auto" and "fallback" in profiles(s)["offline"]["description"]


def test_all_models_answer():
    m = model_mode(router(backend("ollama", True, "qwen3:8b"), backend("anthropic", True, "claude")), emb())
    assert m["mode"] == "model" and m["notice"] == ""


def test_no_api_key_is_not_a_fallback():
    m = model_mode(router(backend("ollama", True, "qwen3:8b"), backend("anthropic", False)), emb())
    assert m["mode"] == "model" and m["notice"] == "" and "local model wrote the drafts" in m["info"]


def test_nothing_reachable_is_offline_with_a_fix():
    m = model_mode(router(backend("ollama", False, "qwen3:8b"), backend("anthropic", False)), emb("tfidf"))
    assert m["mode"] == "offline" and m["notice"].startswith(OFFLINE_NOTICE)
    assert "qwen3:8b isn't reachable and there is no ANTHROPIC_API_KEY" in m["notice"] and "System → Local model" in m["notice"]


def test_chosen_offline_still_says_so():
    m = model_mode(router(), emb("tfidf", "tfidf"), chose_offline=True)
    assert m["mode"] == "offline" and m["notice"] == f"{OFFLINE_NOTICE} You chose the offline profile."


def test_partial_fallbacks_are_named():
    m = model_mode(router(backend("ollama", False, "qwen3:8b"), backend("anthropic", True, "claude")), emb("tfidf"))
    assert m["mode"] == "partial"
    assert m["notice"] == ("Partly without a model: the local model isn't reachable, so scoring and fact checks used rules; "
                           "the embedding model is missing, so semantic match used TF-IDF.")


def test_a_key_without_the_package_is_named():
    cloud = backend("anthropic", False)
    cloud.missing = lambda: "package"
    m = model_mode(router(backend("ollama", True, "qwen3:8b"), cloud), emb())
    assert m["mode"] == "partial" and "anthropic package isn't installed" in m["notice"] and "API_KEY" not in m["notice"]
    m = model_mode(router(backend("ollama", False, "qwen3:8b"), cloud), emb("tfidf"))
    assert m["mode"] == "offline" and "and the anthropic package isn't installed." in m["notice"]


def test_style_profile_keeps_writing_local():
    claude = backend("anthropic", True, "claude")
    m = model_mode(router(backend("ollama", True, "qwen3:8b"), claude), emb(), style_private=True)
    assert m["mode"] == "model" and "not Claude" in m["info"]
    m = model_mode(router(backend("ollama", False, "qwen3:8b"), claude), emb(), style_private=True)
    assert m["mode"] == "partial" and "the drafts are your own text" in m["notice"]


def test_run_form_says_why_claude_does_not_write(app, root, monkeypatch):  # noqa: F811
    monkeypatch.setenv("ANTHROPIC_API_KEY", "test")
    style = root / "data/style_profile.yaml"
    style.unlink(missing_ok=True)
    monkeypatch.setattr("accuratejob.ui.api.cloud_missing", lambda: "")
    arch = app.architecture()
    assert "claude" in arch["profile_chips"]["hybrid"]["writing"] and not any(arch["profile_notes"].values())
    style.write_text("stats: {words: 900}\n", encoding="utf-8")
    arch = app.architecture()
    assert "claude" not in arch["profile_chips"]["hybrid"]["writing"]
    assert "style profile" in arch["profile_notes"]["hybrid"] and not arch["profile_notes"]["local"]
    monkeypatch.setattr("accuratejob.ui.api.cloud_missing", lambda: "package")
    assert "isn't installed" in app.architecture()["profile_notes"]["auto"]


def test_offline_run_is_marked_everywhere(demo, capsys):
    """Demo workspace, no model reachable: the summary, every report and the queue README carry the notice."""
    from accuratejob.pipeline import run
    from test_core import ROOT as R
    summary = run(demo, sample=R / "samples/jobs.json", offline=True)
    assert summary["models"]["mode"] == "offline" and summary["models"]["notice"].startswith(OFFLINE_NOTICE)
    index = Path(summary["index"]).read_text(encoding="utf-8")
    assert f"> ⚠️ {OFFLINE_NOTICE}" in index
    reports = list(Path(summary["index"]).parent.glob("*/report.md"))
    assert reports and all(f"> ⚠️ {OFFLINE_NOTICE}" in p.read_text(encoding="utf-8") for p in reports)


def test_letter_reminder_matches_the_letter(demo):
    """Offline, the letter is your own general letter: the plan says to adapt it, not that it is unfinished."""
    import json
    from accuratejob.pipeline import run
    from test_core import ROOT as R
    demo.raw.setdefault("routing", {}).update({"focus_min_score": 2, "quick_min_score": 2})
    summary = run(demo, sample=R / "samples/jobs.json", offline=True)
    plans = [json.loads(p.read_text(encoding="utf-8"))["route"] for p in Path(summary["index"]).parent.glob("*/package.json")]
    assert any(plan.get("letter_state") == "Your general letter, ready to adapt" for plan in plans)
    for plan in plans:
        if plan.get("letter_state") == "Your general letter, ready to adapt":
            assert "Cover letter is unfinished; write it by hand" not in plan["reminders"]
            assert any(r.startswith("No model drafted this letter") for r in plan["reminders"])


def test_ui_run_form_follows_the_chosen_profile(app):
    arch = app.architecture()
    chips = arch["profile_chips"]
    assert {"auto", "offline", "local"} <= set(chips)
    assert chips["offline"] == {"local": "None", "writing": "Your own text", "embeddings": "TF-IDF", "needs_local": False,
                                "local_ok": False}
    assert chips["local"]["needs_local"] and chips["local"]["local_ok"] is False          # not probed in tests → not running
    assert arch["local_state"]["running"] is False


@pytest.fixture
def demo(tmp_path):
    import shutil
    raw = yaml.safe_load((ROOT / "samples/demo_settings.yaml").read_text(encoding="utf-8"))
    shutil.copytree(ROOT / "samples/demo_data", tmp_path / "data")
    raw["paths"] = {"data_dir": str(tmp_path / "data"), "output_dir": str(tmp_path / "out"), "db_path": str(tmp_path / "out/jobs.sqlite")}
    return Settings(raw, root=ROOT)
