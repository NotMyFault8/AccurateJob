import json

import pytest

from accuratejob import nightly as N
from accuratejob.config import PersonalData, Settings


@pytest.fixture
def settings(tmp_path, monkeypatch):
    monkeypatch.setattr(N, "load_personal", lambda s: PersonalData(profile={"basics": {"first_name": "Sam"}}))
    monkeypatch.setattr("accuratejob.local_models.ensure_ollama", lambda s, **k: None)
    return Settings(raw={"active_model_profile": "auto", "local_model": {"backend": "openai_local", "model": "m", "host": "http://127.0.0.1:1"}}, root=tmp_path)


def test_a_failed_step_does_not_end_the_night(settings, monkeypatch):
    monkeypatch.setattr(N, "_style", lambda s: (_ for _ in ()).throw(SystemExit("broken")))
    seen = []
    out = N.nightly(settings, run=lambda s: seen.append(s) or {"scraped": 3, "models": {"notice": "n"}})
    by = {x["step"]: x["status"] for x in out["steps"]}
    assert by == {"local model": "failed", "style profile": "failed", "tuning": "skipped", "run": "ok"}
    assert out["status"] == "done" and out["summary"]["notice"] == "n"
    assert json.loads(N.state_file(settings).read_text()) == out
    llm = seen[0].raw["llm"]
    assert llm["cloud"]["backend"] == "none" and llm["local"]["backend"] == "openai_local"       # local only, any local server


def test_a_failed_run_is_reported(settings):
    out = N.nightly(settings, run=lambda s: (_ for _ in ()).throw(RuntimeError("no network")))
    assert out["status"] == "failed" and "no network" in out["steps"][-1]["detail"] and out["finished"]


def test_waits_for_your_profile(settings, monkeypatch):
    monkeypatch.setattr(N, "load_personal", lambda s: PersonalData(profile={}, using_examples=["profile"]))
    assert N.nightly(settings, run=lambda s: pytest.fail("ran"))["status"] == "waiting"


def test_cloud_only_when_allowed(tmp_path):
    def cloud(raw):
        return N.night_settings(Settings(raw=raw, root=tmp_path)).get("llm.cloud.backend", "none")
    mine = {"llm": {"local": {"backend": "ollama", "model": "x"}, "cloud": {"backend": "anthropic"}, "writing_tier": "cloud"}}
    assert cloud({"active_model_profile": "cloud"}) == cloud({"active_model_profile": "own", **mine}) == "none"
    assert cloud({**mine, "nightly": {"allow_cloud": True}}) == "anthropic"


def test_stopping_is_recorded(settings):
    with pytest.raises(KeyboardInterrupt):
        N.nightly(settings, run=lambda s: (_ for _ in ()).throw(KeyboardInterrupt()))
    assert json.loads(N.state_file(settings).read_text())["status"] == "failed"
