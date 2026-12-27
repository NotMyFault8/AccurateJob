"""AJ-082 P1-04: what docs/network.md says about turning connections off, checked against the requests a run really makes."""
import io
import json
import re
import urllib.request
from pathlib import Path
from urllib.error import URLError

import pytest
import yaml
from test_release_gate import workspace

from accuratejob.config import ROOT, load_settings
from accuratejob.model_profiles import apply_profile
from accuratejob.ollama_api import OllamaAPI, OllamaError
from accuratejob.pipeline import run
from accuratejob.ui.api import App

JOB = {"id": 1, "title": "Data Analyst", "absolute_url": "https://boards.greenhouse.io/acme/jobs/1", "location": {"name": "Toronto, ON"}, "updated_at": "2026-12-20",
       "content": "You write SQL and Python reports for our store teams in Toronto. " * 12}
SNIPPETS = [re.search(r"```yaml\n(.*?)```", (ROOT / "docs" / f).read_text(encoding="utf-8"), re.S)[1] for f in ("network.md", "network.zh-CN.md")]


@pytest.fixture
def asked(monkeypatch):
    """Every request of this program, by address. The one board answers, nothing else does."""
    seen = []

    class Answer(io.BytesIO):
        headers, status = __import__("email").message_from_string(""), 200

        def geturl(self):
            return seen[-1]

    def open_(self, req, *a, **k):
        seen.append(req if isinstance(req, str) else req.full_url)
        if "boards-api.greenhouse.io/v1/boards/acme" in seen[-1]:
            return Answer(json.dumps({"jobs": [JOB]}).encode())
        raise URLError(OSError("offline"))
    monkeypatch.setattr(urllib.request.OpenerDirector, "open", open_)

    def ollama(self, endpoint, payload=None, timeout=120):              # conftest.py stops these before they reach the opener
        seen.append(self.host + endpoint)
        raise OllamaError("offline")
    monkeypatch.setattr(OllamaAPI, "request", ollama)
    monkeypatch.setattr("accuratejob.cancel.sleep", lambda s: None)
    for key in ("OPENAI_API_KEY", "ANTHROPIC_API_KEY"):
        monkeypatch.delenv(key, raising=False)
    return seen


def settings(tmp_path, more: dict | str = "", profile="auto"):
    raw = workspace(tmp_path, "http://127.0.0.1:9", None).raw
    for key in ("llm", "embeddings", "model_profiles"):
        raw.pop(key)
    raw.update(active_model_profile=profile, ats={"enabled": True, "directory": False, "min_interval_s": 0, "title_keywords": ["analyst"], "locations_any": ["toronto"], "boards": [{"ats": "greenhouse", "board": "acme"}]},
               dedupe={"resolve_web": True}, queue={"check_open": True, "recheck_days": 0})
    for key, value in (yaml.safe_load(more) if isinstance(more, str) and more else more or {}).items():
        raw[key] = {**raw.get(key, {}), **value} if isinstance(value, dict) else value
    path = tmp_path / "s.yaml"
    path.write_text(yaml.safe_dump(raw), encoding="utf-8")
    return apply_profile(load_settings(path), None)


def local(asked):
    return {u.split("/", 3)[-1] for u in asked if "localhost" in u or "127.0.0.1" in u}


@pytest.mark.parametrize("snippet", SNIPPETS)
@pytest.mark.parametrize("profile", ["auto", "hybrid", "cloud", "local"])
def test_without_any_model(tmp_path, asked, snippet, profile):
    s = settings(tmp_path, snippet.replace("auto:", profile + ":"), profile)
    assert run(s, sample=ROOT / "samples/jobs.json", limit=1)["models"]["mode"] == "none" and asked == []


@pytest.mark.parametrize("more", [{"llm": {"local": {"backend": "none"}}}, "model_profiles: {auto: {llm: {local: {backend: none}}}}"])
def test_what_does_not_turn_the_models_off(tmp_path, asked, more):
    run(settings(tmp_path, more), sample=ROOT / "samples/jobs.json", limit=1)
    assert local(asked) and not [u for u in asked if "localhost" not in u]


def test_the_interface_asks_ollama_only_what_it_has(tmp_path, asked):
    s = settings(tmp_path, SNIPPETS[0])
    app = App(tmp_path, cli_settings=s)
    try:
        app.ollama_status()
        assert asked and local(asked) == {"api/tags"} and len(local(asked)) == len({*asked})
    finally:
        app.tasks.close()


def live(tmp_path, more=None):
    """Jobs that wait from an earlier run, then a live run."""
    s = settings(tmp_path, {**yaml.safe_load(SNIPPETS[0]), **(more or {})})
    run(s, sample=ROOT / "samples/jobs.json", tailor=False)
    return s


def test_live_runs_and_their_switches(tmp_path, asked):
    s = live(tmp_path)
    assert asked == []
    run(s, tailor=False)
    assert any("boards-api.greenhouse.io" in u for u in asked) and [u for u in asked if "/v1/boards/acme/jobs?" not in u], "the board, and the pages of waiting jobs"


@pytest.mark.parametrize("more", [{"queue": {"check_open": False}, "dedupe": {"resolve_web": False}}, {"dedupe": {"resolve_web": False}}])
def test_only_the_board_is_asked(tmp_path, asked, more):
    run(live(tmp_path, more), tailor=False)
    assert asked and all("boards-api.greenhouse.io/v1/boards/acme/jobs?" in u for u in asked)


def test_a_look_you_ask_for_goes_out_whatever_the_settings_say(tmp_path, asked):
    s = live(tmp_path, {"queue": {"check_open": False}, "dedupe": {"resolve_web": False}, "ats": {"enabled": False}})
    with pytest.raises(ValueError, match="turned off"):
        run(s, tailor=False)
    assert asked == []
    app = App(tmp_path, probe_ollama=False, cli_settings=s)
    try:
        app.tasks.wait(app.ats_test({"ats": "greenhouse", "board": "acme"})["task"], 30)
        assert asked and all("boards-api.greenhouse.io" in u for u in asked)
        asked.clear()
        assert app.tasks.wait(app.check_open()["task"], 30).status == "done" and asked
    finally:
        app.tasks.close()


def test_both_languages_give_the_same_settings():
    assert yaml.safe_load(SNIPPETS[0]) == yaml.safe_load(SNIPPETS[1]) and Path(ROOT / "docs/network.md").exists()
