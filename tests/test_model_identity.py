"""AJ-038 P01, P02, P03, P13: no cloud service as the local model, and nothing private goes to a model that can't be shown to run here."""
import json
from contextlib import contextmanager
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from threading import Thread
from unittest.mock import Mock

import pytest

from accuratejob import llm as llm_mod
from accuratejob import local_models as lm
from accuratejob.config import Settings
from accuratejob.embeddings import Embedder
from accuratejob.llm import LLMRouter
from accuratejob.model_profiles import apply_profile, model_mode
from accuratejob.ollama_api import NotLocal, OllamaAPI, OllamaError, full_name, has_model
from accuratejob.personal_writing import CHECK, CONTENT, VOICE, LocalModels

SECRET = "Wrote Snowflake SQL at Northwind"
JSON_TASKS = ("score", "fact_check", "resume_parse", "skill_evidence", "hook")
TEXT_TASKS = ("rewrite", "cover_letter", "voice_letter", "voice_expand", "style_describe")


def ask_everything(llm):
    for task in JSON_TASKS:
        llm.complete_json(task, "s", SECRET, {"type": "object"})
    for task in TEXT_TASKS:
        llm.complete(task, "s", SECRET)
        llm.complete(task, "s", SECRET, escalate=True)


# ---------------------------------------------------------------- P01
@pytest.fixture
def cloud(monkeypatch):
    """Both keys are set and both services would answer."""
    calls = []
    for key in ("ANTHROPIC_API_KEY", "OPENAI_API_KEY"):
        monkeypatch.setenv(key, "sk-test")
    for backend in (llm_mod.OpenAIBackend, llm_mod.AnthropicBackend):
        monkeypatch.setattr(backend, "available", lambda self: calls.append("probe") or True)
        monkeypatch.setattr(backend, "complete", lambda self, *a, **k: calls.append("text") or "{}")
    return calls


@pytest.mark.parametrize("backend", ["openai", "anthropic", "OpenAI", "something"])
def test_a_cloud_service_is_never_the_local_model(cloud, tmp_path, backend):
    from accuratejob.nightly import night_settings
    bad = {"local": {"backend": backend, "model": "m"}, "cloud": {"backend": "none"}, "writing_tier": "local"}
    ways = [Settings({"llm": bad}), Settings({"llm": {**bad, "writing_tier": "cloud"}}), apply_profile(Settings({"local_model": {"backend": backend, "model": "m"}}), "local"),
            apply_profile(Settings({"model_profiles": {"mine": {"llm": bad}}}), "mine"),
            night_settings(Settings({"active_model_profile": "auto", "local_model": {"backend": backend, "model": "m"}}, root=tmp_path)),
            night_settings(Settings({"active_model_profile": "local", "nightly": {"allow_cloud": False}, "model_profiles": {"local": {"llm": bad}}}, root=tmp_path))]
    for s in ways:
        r = LLMRouter(s)
        assert r.local.name == "none", s.raw["llm"]
        ask_everything(r)
        assert model_mode(r, Mock(backend="tfidf", wanted="tfidf"))["mode"] == "none"
    assert cloud == []


@pytest.mark.parametrize("backend", ["ollama", "openai_local", "mystery"])
def test_a_local_program_is_never_the_cloud_model(cloud, backend):
    assert LLMRouter(Settings({"llm": {"cloud": {"backend": backend, "model": "m"}}})).cloud.name == "none"


def test_when_the_cloud_fails_only_a_checked_local_model_is_asked(cloud, monkeypatch):
    def down(self, *a, **k):
        cloud.append("text")
        raise RuntimeError("down")
    monkeypatch.setattr(llm_mod.OpenAIBackend, "complete", down)
    r = LLMRouter(Settings({"llm": {"local": {"backend": "anthropic", "model": "m"}, "cloud": {"backend": "openai", "model": "m"}, "writing_tier": "cloud"}}))
    assert r.complete("rewrite", "s", SECRET) == (None, "error") and cloud.count("text") == 1


# ---------------------------------------------------------------- P02
@pytest.fixture
def ollama(monkeypatch):
    """An Ollama whose list the test changes; ollama.private holds every request with your text in it."""
    state = Mock(rows=[{"name": "qwen3:8b"}, {"name": "nomic-embed-text:latest"}], requests=[])

    def request(self, endpoint, payload=None, timeout=0):
        state.requests.append(endpoint + json.dumps(payload))
        if endpoint == "/api/tags":
            if isinstance(state.rows, Exception):
                raise state.rows
            return {"models": state.rows}
        return {"embeddings": [[1.0, 2.0]] * len((payload or {}).get("input") or []), "message": {"content": '{"problems": [], "draft": "d", "missing_information": []}'}, "done": True}
    monkeypatch.setattr(OllamaAPI, "request", request)
    state.private = lambda: [r for r in state.requests if SECRET in r]
    return state


NOT_SHOWN = [[], None, "qwen3:8b", [{"name": "qwen3:4b"}], [{"size": 1}], ["qwen3:8b"], OllamaError("timed out"),
             [{"name": "qwen3:8b", "remote_host": "https://ollama.com"}, {"name": "nomic-embed-text", "remote_model": "x"}],
             [{"name": "qwen3:8b"}, {"name": "QWEN3:8B", "remote_host": "https://ollama.com"}, {"name": "nomic-embed-text"}, {"model": "nomic-embed-text:latest", "remote_host": "h"}]]


@pytest.mark.parametrize("rows", NOT_SHOWN, ids=range(len(NOT_SHOWN)))
@pytest.mark.parametrize("before", [False, True], ids=["from the start", "after it worked"])
def test_no_text_for_a_model_that_is_not_shown_to_be_here(ollama, rows, before):
    s = Settings({"llm": {"local": {"backend": "ollama", "model": "qwen3:8b", "host": "http://localhost:4321"}, "cloud": {"backend": "none"}, "writing_tier": "local"},
                  "embeddings": {"backend": "ollama", "model": "nomic-embed-text"}})
    api = OllamaAPI("http://localhost:4321")
    if before:
        router, emb, writer = LLMRouter(s), Embedder(s), LocalModels(s)
        assert router.local.available() and emb.backend == "ollama"
        api.chat("qwen3:8b", "s", "p")
        writer.call("content", CONTENT, {})
    ollama.rows = rows
    if not before:
        router, emb, writer = LLMRouter(s), Embedder(s), LocalModels(s)
    ask_everything(router)
    emb.encode([SECRET])
    for call in (lambda: api.chat("qwen3:8b", "s", SECRET), lambda: api.embed("nomic-embed-text", [SECRET]), lambda: writer.call("content", CONTENT, {"x": SECRET}),
                 lambda: writer.call("voice", VOICE, {"x": SECRET}), lambda: writer.call("content", CHECK, {"x": SECRET})):
        with pytest.raises(OllamaError):
            call()
    assert ollama.private() == [] and emb.backend == "tfidf"


def test_a_model_that_is_here_gets_every_text(ollama):
    api = OllamaAPI("http://localhost:4321")
    api.chat("qwen3:8b", "s", SECRET)
    api.embed("nomic-embed-text", [SECRET])
    assert len(ollama.private()) == 2


# ---------------------------------------------------------------- P03
@contextmanager
def program(tags, ids=("m",)):
    """A local server with /v1/models, whose /api/tags answers (status, body), or never when tags is None."""
    got = []

    class Handler(BaseHTTPRequestHandler):
        def _send(self, code, data):
            body = data if isinstance(data, bytes) else json.dumps(data).encode()
            self.send_response(code)
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def do_GET(self):
            if self.path == "/v1/models":
                return self._send(200, {"data": [{"id": i} for i in ids]})
            if tags is None:                              # hangs up without an answer
                return self.close_connection
            self._send(*(tags() if callable(tags) else tags))

        def do_POST(self):
            got.append(self.rfile.read(int(self.headers["Content-Length"])).decode())
            self._send(200, {"choices": [{"message": {"content": "{}"}, "finish_reason": "stop"}]})

        def log_message(self, *a):
            pass
    srv = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    Thread(target=srv.serve_forever, daemon=True).start()
    try:
        yield f"http://127.0.0.1:{srv.server_port}", got
    finally:
        srv.shutdown()
        srv.server_close()


def studio(host, **more):
    return LLMRouter(Settings({"llm": {"local": {"backend": "openai_local", "model": "m", "host": host, **more}, "cloud": {"backend": "none"}, "writing_tier": "local"}}))


@pytest.mark.parametrize("tags", [None, (500, {}), (503, b"busy"), (200, b"<html>"), (200, {}), (200, {"error": "timeout"}), (200, {"models": []}), (401, {}), (302, {}), (200, {"models": [{"name": "other"}]})],
                         ids=str)
def test_unknown_gets_nothing(tags):
    with program(tags) as (host, got):
        r = studio(host, read_style=True)
        ask_everything(r)
        r.local._ok = True                                # as if it had been fine a minute ago
        ask_everything(r)
        assert not got and r.local.unsure() and not r.local.not_local()
        r.local._ok = None
        assert "couldn't be checked" in model_mode(r, Mock(backend="tfidf", wanted="tfidf"))["notice"]


def test_a_forwarded_model_gets_nothing():
    with program((200, {"models": [{"name": "m:latest", "remote_host": "https://ollama.com"}]})) as (host, got):
        r = studio(host, read_style=True)
        ask_everything(r)
        assert not got and "ollama.com" in r.local.not_local() and not r.local.unsure()


@pytest.mark.parametrize("tags", [(404, {}), (405, {}), (200, {"error": "Unexpected endpoint or method. (GET /api/tags). Returning 200 anyway"}), (200, {"models": [{"name": "m"}]})], ids=str)
def test_the_program_you_named_works_but_reads_no_samples_unasked(tags):
    with program(tags) as (host, got):
        r = studio(host)
        ask_everything(r)
        assert len(got) == len(JSON_TASKS) + 4            # rewrite and cover_letter, each twice
        assert "may not read your style profile" in model_mode(r, Mock(backend="tfidf", wanted="tfidf"), True)["notice"]
        assert not model_mode(r, Mock(backend="tfidf", wanted="tfidf"), False)["notice"]
        for almost in ("true", 1, "yes"):
            assert not studio(host, read_style=almost).may_read_style()
        r = studio(host, read_style=True)
        assert r.complete("voice_letter", "s", SECRET)[0] and not model_mode(r, Mock(backend="tfidf", wanted="tfidf"), True)["notice"]


def test_it_is_checked_again_before_every_text():
    answer = [(404, {})]
    with program(lambda: answer[0]) as (host, got):
        r = studio(host)
        assert r.complete("rewrite", "s", SECRET)[0] and len(got) == 1
        answer[0] = (200, {"models": [{"name": "m", "remote_host": "h"}]})
        assert r.complete("rewrite", "s", SECRET) == (None, "error") and len(got) == 1


def test_the_interface_tells_down_from_unidentified(tmp_path):
    from accuratejob.ui.api import App
    (tmp_path / "config").mkdir()
    app = App(tmp_path)
    try:
        for tags, want in (((404, {}), "ready"), ((503, {}), "unidentified"), ((200, {"models": [{"name": "m", "remote_host": "h"}]}), "elsewhere")):
            with program(tags) as (host, _):
                s = Settings({"llm": {"local": {"backend": "openai_local", "model": "m", "host": host}}}, root=tmp_path)
                assert app._local_state(s)["state"] == want
        assert app._local_state(s) == {"state": "down", "why": ""}
        assert app._local_state(Settings({}, root=tmp_path))["state"] == "none"
    finally:
        app.tasks.close()


def test_the_choice_about_samples_is_kept():
    out = lm.set_local_model("", {"backend": "openai_local", "model": "m", "host": "http://localhost:1234", "read_style": True})
    import yaml
    s = apply_profile(Settings(yaml.safe_load(out)), "local")
    assert s.get("llm.local.read_style") is True and LLMRouter(s).may_read_style()
    for kw in ({"read_style": "true"}, {"read_style": False}, {}):
        assert "read_style" not in lm.set_local_model(out, {"backend": "openai_local", "model": "m", **kw})


# ---------------------------------------------------------------- P13
SAME = ["qwen3", "Qwen3", "qwen3:latest", "library/qwen3", "registry.ollama.ai/library/qwen3:latest", "registry.ollama.ai/library/QWEN3", " qwen3 "]


def test_one_way_to_compare_names():
    assert {full_name(n) for n in SAME} == {"qwen3:latest"}
    assert full_name("qwen3:8b") != full_name("qwen3:14b") and full_name("someone/qwen3") != full_name("qwen3")
    assert full_name("hf.co/me/model") == "hf.co/me/model:latest" and full_name("localhost:5000/me/model") == "localhost:5000/me/model:latest"
    assert has_model(["library/Qwen3"], "qwen3:latest") and not has_model(["qwen3:8b"], "qwen3")


@pytest.mark.parametrize("name", SAME)
def test_installing_running_and_privacy_agree(ollama, tmp_path, monkeypatch, name):
    from accuratejob.ui.api import App
    ollama.rows = [{"name": "Qwen3:latest"}]
    (tmp_path / "config").mkdir()
    (tmp_path / "config/settings.yaml").write_text(json.dumps({"llm": {"local": {"backend": "ollama", "model": name, "host": "http://localhost:4321"}},
                                                               "embeddings": {"backend": "tfidf"}, "paths": {"data_dir": "data", "output_dir": "output", "db_path": "output/j.db"}}))
    pulled = []
    monkeypatch.setattr(lm, "pull", lambda host, n, progress=None: pulled.append(n))
    app = App(tmp_path)
    try:
        assert app.ollama_status()["missing"] == [] and LLMRouter(app.settings()).local.available()
        task = app.tasks.get(app.pull_local_model({"model": name, "use": False, "with_embeddings": False})["task"])
        for _ in range(200):
            if task.status in {"done", "failed"}:
                break
            __import__("time").sleep(.02)
        assert task.status == "done" and pulled == []
    finally:
        app.tasks.close()
    ollama.rows = [{"name": "Qwen3:latest", "remote_host": "https://ollama.com"}]
    with pytest.raises(NotLocal):
        OllamaAPI("http://localhost:4321").chat(name, "s", SECRET)
    assert not ollama.private()
