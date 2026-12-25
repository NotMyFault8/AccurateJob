"""AJ-110: the way from the README, walked with a real Ollama and qwen3:8b. After setup-model no Ollama is running, and the next command needs one."""
import io
from types import SimpleNamespace
from urllib.error import HTTPError

import pytest

from accuratejob import cli, local_models
from accuratejob import model_profiles as mp
from accuratejob.config import Settings
from accuratejob.ui.api import App

RESUME = b"""Riley Sample
Toronto, ON | riley@example.com

EXPERIENCE
Data Analyst Intern
Pinebrook Grocers
May 2023 - December 2023
- Built a weekly SQL report on stock levels for 14 store managers
"""


@pytest.fixture
def ollama(monkeypatch):
    """Counts the programs that are started and stopped; one runs at a time."""
    state = {"log": []}

    class Program:
        def poll(self):
            return 0 if state["log"][-1] == "stopped" else None

        def terminate(self):
            state["log"].append("stopped")

        def wait(self, timeout=None):
            return 0
        kill = terminate

    def serve(root, host, log=None):
        state["log"].append("started")
        return Program()
    monkeypatch.setattr(local_models, "serve_ollama", serve)
    monkeypatch.setattr(local_models, "ollama_up", lambda host, timeout=2: bool(state["log"]) and state["log"][-1] == "started")
    state["up"] = lambda: bool(state["log"]) and state["log"][-1] == "started"
    return state


def settings(tmp_path):
    return Settings({"llm": {"local": {"backend": "ollama", "model": "qwen3:8b", "host": "http://localhost:11434"}}, "embeddings": {"backend": "ollama"}}, root=tmp_path)


COMMANDS = {
    "models --check": (cli.cmd_models, {"check": True}, "accuratejob.cli._show_models"),
    "resume import": (cli.cmd_resume, {"action": "import", "files": ["r.txt"], "rules": False, "save": False, "only_these": False}, "accuratejob.cli._resume_action"),
    "style build": (cli.cmd_style, {"action": "build", "offline": False, "require_ollama": False, "phrases": []}, "accuratejob.tailoring.style.build_style_profile"),
    "doctor": (cli.cmd_doctor, {}, "accuratejob.model_profiles.model_mode"),
    "verify-ollama": (cli.cmd_verify_ollama, {}, "accuratejob.llm.LLMRouter.complete_json"),
    "import-url --run": (cli.cmd_import_url, {"run": True, "urls": ["https://x.example/1"], "no_tailor": False, "limit": None}, "accuratejob.pipeline.run"),
}


@pytest.mark.parametrize("name", COMMANDS)
def test_a_command_that_uses_the_model_starts_it_and_stops_it(tmp_path, monkeypatch, ollama, name):
    command, args, inside = COMMANDS[name]
    seen = []

    def work(*a, **k):
        seen.append(ollama["up"]())
        raise RuntimeError("far enough")
    monkeypatch.setattr(inside, work)
    monkeypatch.setattr("accuratejob.pipeline.require_own_profile", lambda pd: None)
    monkeypatch.setattr("accuratejob.ats.fetch_job_urls", lambda urls: ([{"company": "", "title": "", "location": "", "date_posted": "", "site": "", "description": ""}], []))
    monkeypatch.setattr(cli, "ROOT", tmp_path)
    if name == "verify-ollama":
        monkeypatch.setattr("accuratejob.llm.LLMRouter.__init__", lambda self, *a, **k: None)
        monkeypatch.setattr("accuratejob.embeddings.Embedder.__init__", lambda self, *a, **k: None)
    with pytest.raises(RuntimeError, match="far enough"):
        command(SimpleNamespace(**args), settings(tmp_path))
    assert seen == [True] and ollama["log"] == ["started", "stopped"]


@pytest.mark.parametrize("name,change", [("models --check", {"check": False}), ("resume import", {"rules": True}), ("resume import", {"action": "merge"}), ("style build", {"offline": True})])
def test_without_need_nothing_is_started(tmp_path, monkeypatch, ollama, name, change):
    command, args, inside = COMMANDS[name]
    monkeypatch.setattr(inside, lambda *a, **k: {"corpus_docs": 1, "corpus_words": 1, "description": ""})
    monkeypatch.setattr(cli, "ROOT", tmp_path)
    command(SimpleNamespace(**{**args, **change}), settings(tmp_path))
    assert ollama["log"] == []


@pytest.mark.parametrize("what", ["resume", "style"])
def test_the_interface_starts_it_as_well(tmp_path, monkeypatch, what):
    app = App(tmp_path, probe_ollama=True)
    woken = []
    monkeypatch.setattr(app, "settings", lambda: settings(tmp_path))
    monkeypatch.setattr(app, "ollama_status", lambda s=None: {"running": False, "can_start": True, "servers": []})
    monkeypatch.setattr(app, "start_ollama", lambda: woken.append(1) or {"running": True})
    monkeypatch.setattr("accuratejob.tailoring.style.build_style_profile", lambda *a, **k: {"corpus_docs": 1})
    try:
        started = app.parse_resume(RESUME, "r.txt") if what == "resume" else app.build_style()
        assert app.tasks.wait(started["task"], timeout=20).status == "done" and woken == [1]
        started = app.parse_resume(RESUME, "r.txt", "rules") if what == "resume" else app.build_style(offline=True)
        app.tasks.wait(started["task"], timeout=20)
        assert woken == [1]
    finally:
        app.tasks.close()


def test_a_model_from_another_program_reads_the_resume_too(tmp_path, monkeypatch):
    """README, "Use a model you already have": LM Studio, llama.cpp and the like."""
    from accuratejob.llm import OpenAILocalBackend
    s = Settings({"local_model": {"backend": "openai_local", "model": "mine", "host": "http://127.0.0.1:1234"}, "embeddings": {"backend": "tfidf"}}, root=tmp_path)
    app = App(tmp_path, probe_ollama=False)
    monkeypatch.setattr(app, "settings", lambda: s)
    monkeypatch.setattr(OpenAILocalBackend, "available", lambda self: True)
    asked = []
    monkeypatch.setattr(OpenAILocalBackend, "complete", lambda self, system, prompt, **k: asked.append(prompt) or None)
    try:
        task = app.tasks.wait(app.parse_resume(RESUME, "r.txt")["task"], timeout=20)
        assert task.status == "done" and asked and "Pinebrook Grocers" in asked[0] and any("Calling local model mine" in x for x in task.logs)
    finally:
        app.tasks.close()


@pytest.mark.parametrize("local,embeddings,key,ready", [(True, True, False, True), (True, True, True, True), (False, True, False, False), (False, True, True, False), (True, False, False, False)])
def test_auto_is_ready_with_a_local_model_alone(tmp_path, monkeypatch, local, embeddings, key, ready):
    class Emb:
        def __init__(self, s, **k):
            self.backend = "ollama" if embeddings else "tfidf"
    monkeypatch.setattr("accuratejob.embeddings.Embedder", Emb)
    monkeypatch.setattr("accuratejob.llm.OllamaBackend.available", lambda self: local)
    monkeypatch.setattr("accuratejob.llm.AnthropicBackend.available", lambda self: key)
    s = Settings({}, root=tmp_path)
    got = mp.availability(s, "auto")
    assert got["ready"] is ready and got["cloud"] is (True if key else None)
    assert mp.availability(s, "hybrid")["ready"] is (local and embeddings and key)


# ------------------------------------------------------------ installing
def installer(tmp_path, monkeypatch, yes=False, answer=None):
    def ask(prompt):
        if answer is None:
            raise EOFError
        return answer
    monkeypatch.setattr("builtins.input", ask)
    args = SimpleNamespace(install_ollama=True, yes=yes, pull=None, use=None, server=None, config=None)
    return lambda: cli.cmd_setup_model(args, settings(tmp_path))


def test_installing_in_a_script_says_what_to_add(tmp_path, monkeypatch):
    with pytest.raises(SystemExit, match="Add --yes"):
        installer(tmp_path, monkeypatch)()
    with pytest.raises(SystemExit, match="Not installed"):
        installer(tmp_path, monkeypatch, answer="")()


@pytest.mark.parametrize("code", [403, 429])
def test_when_github_refuses_the_message_says_what_to_do(tmp_path, monkeypatch, code):
    class Refuses:
        def open(self, request, timeout=None):
            raise HTTPError(request.full_url, code, "Forbidden", {}, io.BytesIO(b""))
    monkeypatch.setattr(local_models, "build_opener", Refuses)
    with pytest.raises(SystemExit, match=rf"HTTP {code}.*ollama\.com/download"):
        installer(tmp_path, monkeypatch, answer="yes")()
