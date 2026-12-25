"""A model is the default, there is no profile without one, and a run that fell back to rules says so (model_profiles.model_mode).
Fake backends only; nothing connects to Ollama or the network."""
from __future__ import annotations

from pathlib import Path
from types import SimpleNamespace

import pytest
import yaml

from accuratejob.config import Settings
from accuratejob.llm import CLOUD
from accuratejob.model_profiles import NO_MODEL_NOTICE, apply_profile, model_mode, profiles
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
    assert list(profiles(s))[0] == "auto" and "offline" not in profiles(s)


def test_all_models_answer():
    m = model_mode(router(backend("ollama", True, "qwen3:8b"), backend("anthropic", True, "claude")), emb())
    assert m["mode"] == "model" and m["notice"] == ""


def test_no_api_key_is_not_a_fallback():
    m = model_mode(router(backend("ollama", True, "qwen3:8b"), backend("anthropic", False)), emb())
    assert m["mode"] == "model" and m["notice"] == "" and "local model wrote the drafts" in m["info"]


def test_nothing_reachable_is_named_with_a_fix():
    m = model_mode(router(backend("ollama", False, "qwen3:8b"), backend("anthropic", False)), emb("tfidf"))
    assert m["mode"] == "none" and m["notice"].startswith(NO_MODEL_NOTICE)
    assert "qwen3:8b isn't reachable and there is no ANTHROPIC_API_KEY" in m["notice"] and "System → Local model" in m["notice"]


@pytest.mark.parametrize("more", [
    {}, {"cloud_model": {"backend": "openai", "model": "gpt"}}, {"llm": {"cloud": {"backend": "anthropic", "model": "x"}, "writing_tier": "cloud"}},
    {"model_profiles": {"local": {"llm": {"cloud": {"backend": "openai", "model": "gpt"}, "writing_tier": "cloud"}}}},
    {"nightly": {"allow_cloud": True}},
])
def test_an_old_offline_setting_never_reaches_the_cloud(monkeypatch, more):
    """The offline profile sent nothing anywhere. What replaces it may use a model on this computer, but never a key that happens to be set."""
    from accuratejob import llm
    from accuratejob.nightly import night_settings
    for key in ("ANTHROPIC_API_KEY", "OPENAI_API_KEY"):
        monkeypatch.setenv(key, "sk-test")
    sent = []
    for backend in (llm.OpenAIBackend, llm.AnthropicBackend):
        monkeypatch.setattr(backend, "complete", lambda self, *a, **k: sent.append(a) or "x")
        monkeypatch.setattr(backend, "available", lambda self: True)
    old = Settings({"active_model_profile": "offline", **more}, root=ROOT)
    for s in (apply_profile(old, None), apply_profile(Settings(more, root=ROOT), "offline"), night_settings(old), night_settings(apply_profile(old, None))):
        assert s.get("active_model_profile") == "local" and s.get("llm.cloud") == {"backend": "none"} and s.get("llm.writing_tier") == "local"
        r = llm.LLMRouter(s)
        assert r.cloud.name == "none"
        for task in ("rewrite", "cover_letter", "voice_letter", "fact_check"):
            r.complete(task, "s", "my text", escalate=True)
    assert not sent
    assert "No local model is set." in model_mode(router(), emb("tfidf", "tfidf"))["notice"]


def test_your_own_offline_profile_is_used_as_you_wrote_it():
    s = Settings({"active_model_profile": "offline", "model_profiles": {"offline": {"llm": {"local": {"backend": "none"}, "cloud": {"backend": "none"}}}}}, root=ROOT)
    assert apply_profile(s, None).get("llm.local.backend") == "none"


@pytest.mark.parametrize("backend", ["openai", "anthropic"])
@pytest.mark.parametrize("night", [False, True])
def test_your_own_offline_profile_keeps_the_promise_of_its_name(monkeypatch, backend, night):
    """AJ-091: a profile of your own under this name keeps its local model, and what it says about a cloud service doesn't count."""
    from accuratejob import llm
    from accuratejob.nightly import night_settings
    monkeypatch.setenv("ANTHROPIC_API_KEY", "sk-test")
    monkeypatch.setenv("OPENAI_API_KEY", "sk-test")
    sent = []
    for b in (llm.OpenAIBackend, llm.AnthropicBackend):
        monkeypatch.setattr(b, "complete", lambda self, *a, **k: sent.append(a) or "x")
        monkeypatch.setattr(b, "available", lambda self: True)
    own = {"llm": {"local": {"backend": "ollama", "model": "mine", "host": "http://127.0.0.1:9"}, "cloud": {"backend": backend, "model": "a", "escalate_model": "b"}, "writing_tier": "cloud"}}
    raw = Settings({"active_model_profile": "offline", "model_profiles": {"offline": own}, "cloud_model": {"backend": backend}, "nightly": {"allow_cloud": True}}, root=ROOT)
    s = night_settings(raw) if night else apply_profile(raw, None)
    assert s.get("llm.local.model") == "mine" and s.get("llm.cloud") == {"backend": "none"} and s.get("active_model_profile") == "offline"
    r = llm.LLMRouter(s)
    for task in ("rewrite", "cover_letter"):
        for escalate in (False, True):
            r.complete(task, "s", "my text", escalate=escalate)
    assert not sent


def test_your_cloud_model_replaces_the_one_of_every_profile():
    s = Settings({"cloud_model": {"backend": "openai"}}, root=ROOT)
    assert apply_profile(s, "hybrid").get("llm.cloud") == {"backend": "openai", **{k: CLOUD["openai"][k] for k in ("model", "escalate_model")}}
    assert apply_profile(s, "cloud").get("llm.cloud") == {"backend": "openai", "model": CLOUD["openai"]["escalate_model"]}
    assert apply_profile(s, "local").get("llm.cloud.backend") == "none"
    mine = Settings({"cloud_model": {"backend": "anthropic", "model": "my-model"}}, root=ROOT)
    assert apply_profile(mine, "auto").get("llm.cloud") == {"backend": "anthropic", "model": "my-model", "escalate_model": "my-model"}
    with pytest.raises(ValueError, match="cloud_model.backend"):
        apply_profile(Settings({"cloud_model": {"backend": "x"}}, root=ROOT), "auto")
    m = model_mode(router(backend("ollama", True, "qwen3:8b"), backend("openai", False)), emb())
    assert "no OPENAI_API_KEY" in m["info"]
    m = model_mode(router(backend("ollama", True, "qwen3:8b"), backend("openai", True)), emb(), style_private=True)
    assert "not OpenAI" in m["info"]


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
    assert m["mode"] == "none" and "and the anthropic package isn't installed." in m["notice"]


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
    monkeypatch.setattr("accuratejob.ui.api.cloud_missing", lambda *a: "")
    arch = app.architecture()
    assert "claude" in arch["profile_chips"]["hybrid"]["writing"] and not any(arch["profile_notes"].values())
    style.write_text("stats: {words: 900}\n", encoding="utf-8")
    arch = app.architecture()
    assert "claude" not in arch["profile_chips"]["hybrid"]["writing"]
    assert "style profile" in arch["profile_notes"]["hybrid"] and not arch["profile_notes"]["local"]
    monkeypatch.setattr("accuratejob.ui.api.cloud_missing", lambda *a: "package")
    assert "isn't installed" in app.architecture()["profile_notes"]["auto"]


def test_run_without_a_model_is_marked_everywhere(demo, capsys):
    """Demo workspace, no model reachable: the summary, every report and the queue README carry the notice."""
    from accuratejob.pipeline import run
    from test_core import ROOT as R
    summary = run(demo, sample=R / "samples/jobs.json", offline=True)
    assert summary["models"]["mode"] == "none" and summary["models"]["notice"].startswith(NO_MODEL_NOTICE)
    index = Path(summary["index"]).read_text(encoding="utf-8")
    assert f"> ⚠️ {NO_MODEL_NOTICE}" in index
    reports = list(Path(summary["index"]).parent.glob("*/report.md"))
    assert reports and all(f"> ⚠️ {NO_MODEL_NOTICE}" in p.read_text(encoding="utf-8") for p in reports)


def test_letter_reminder_matches_the_letter(demo):
    """Without a model, the letter is your own general letter: the plan says to adapt it, not that it is unfinished."""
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
    assert {"auto", "local"} <= set(chips) and "offline" not in chips
    assert chips["local"]["needs_local"] and chips["local"]["local_ok"] is False          # not probed in tests → not running
    assert arch["local_state"]["running"] is False


@pytest.fixture
def demo(tmp_path):
    import shutil
    raw = yaml.safe_load((ROOT / "samples/demo_settings.yaml").read_text(encoding="utf-8"))
    shutil.copytree(ROOT / "samples/demo_data", tmp_path / "data")
    raw["paths"] = {"data_dir": str(tmp_path / "data"), "output_dir": str(tmp_path / "out"), "db_path": str(tmp_path / "out/jobs.sqlite")}
    return Settings(raw, root=ROOT)
