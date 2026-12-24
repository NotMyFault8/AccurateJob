"""AJ-038 P09, P10: every request to a local model program goes through one address check, follows no redirect, and the program gets no keys."""
import http.server
import json
import threading
from contextlib import contextmanager
from pathlib import Path

import pytest

from accuratejob import local_models as lm
from accuratejob.config import Settings
from accuratejob.embeddings import Embedder
from accuratejob.llm import LLMRouter, OpenAILocalBackend
from accuratejob.ollama_api import NotLocal, OllamaAPI, is_loopback, not_local_reason

AWAY = ["http://192.0.2.9:11434", "http://10.0.0.5:11434", "https://ollama.example", "http://localhost.evil.example:11434", "http://0.0.0.0:11434",
        "http://localhost@evil.example:11434", "http://me:hunter2@localhost:11434", "http://[::1", "file:///etc/passwd", "localhost:11434", ""]


@pytest.fixture
def opened(monkeypatch):
    """Every address that a request would really go to, through whichever opener."""
    from urllib.request import OpenerDirector
    urls = []

    def open_(self, req, data=None, timeout=None):
        urls.append(req if isinstance(req, str) else req.full_url)
        raise OSError("no network in this test")
    monkeypatch.setattr(OpenerDirector, "open", open_)
    return urls


@pytest.mark.parametrize("host", ["http://localhost:4321", "http://127.0.0.1:4321", "http://[::1]:4321", "http://LOCALHOST:4321"])
def test_the_three_local_addresses_are_asked(opened, host):
    assert is_loopback(host) and not_local_reason(host) == ""
    lm.ollama_up(host)
    assert opened == [host + "/api/tags"]


@pytest.mark.parametrize("host", AWAY)
def test_no_probe_leaves_this_computer(opened, tmp_path, host):
    from accuratejob import nightly
    from accuratejob.ui.api import App
    assert not is_loopback(host) and "hunter2" not in not_local_reason(host)
    assert lm.ollama_up(host) is False
    s = Settings({"llm": {"local": {"backend": "ollama", "model": "m", "host": host or "x"}, "cloud": {"backend": "none"}}, "embeddings": {"backend": "ollama", "host": host or "x"}},
                 root=tmp_path)
    assert lm.ensure_ollama(s) is None
    assert lm.serve_ollama(tmp_path, host) is None
    assert not LLMRouter(s).local.available() and Embedder(s).backend == "tfidf"
    assert lm.detect(tmp_path, host, servers=(("x", host),))["ollama"]["running"] is False
    with pytest.raises(lm.SetupError) as e:
        lm.pull(host, "qwen3:8b")
    assert "hunter2" not in str(e.value)
    with pytest.raises(nightly.Skip):
        nightly._style(Settings({**s.raw, "paths": {"data_dir": str(tmp_path / "d"), "output_dir": str(tmp_path / "o")}}, root=tmp_path))
    app = App(tmp_path)
    try:
        st = app.ollama_status(s)
        assert st["running"] is False and st["can_start"] is False and "hunter2" not in json.dumps(st)
    finally:
        app.tasks.close()
    assert opened == []


@pytest.mark.parametrize("host", ["http://192.0.2.9:4321", "http://10.0.0.5:4321"])
def test_a_raw_request_is_refused_too(opened, host):
    for endpoint, payload in (("/api/tags", None), ("/api/chat", {"messages": ["mine"]}), ("/api/anything", {})):
        with pytest.raises(NotLocal):
            OllamaAPI(host).request(endpoint, payload)
    assert opened == []


@contextmanager
def server(answer):
    seen = []

    class Handler(http.server.BaseHTTPRequestHandler):
        def _any(self):
            seen.append(self.path)
            self.rfile.read(int(self.headers.get("Content-Length") or 0))
            answer(self)
        do_GET = do_POST = _any

        def log_message(self, *a):
            pass
    srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    try:
        yield f"http://127.0.0.1:{srv.server_port}", seen
    finally:
        srv.shutdown()
        srv.server_close()


@pytest.mark.parametrize("code", [301, 302, 303, 307, 308])
def test_a_redirect_is_not_followed(code):
    def ok(h):
        h.send_response(200)
        h.end_headers()
        h.wfile.write(b'{"models": [{"name": "m:latest"}], "data": [{"id": "m"}], "status": "success"}')

    with server(ok) as (second, reached):
        def away(h):
            h.send_response(code)
            h.send_header("Location", second.replace("127.0.0.1", "localhost") + h.path)
            h.send_header("Content-Length", "0")
            h.end_headers()
        with server(away) as (first, asked):
            assert lm.ollama_up(first) is False
            assert lm.detect(Path("/nowhere"), first, servers=(("x", first),))["ollama"]["running"] is False
            with pytest.raises(lm.SetupError):
                lm.pull(first, "m")
            studio = OpenAILocalBackend("m", first)
            assert not studio.available()
            with pytest.raises(Exception):
                studio.complete("s", "my text")
            with pytest.raises(Exception):
                OllamaAPI(first).chat("m", "s", "my text")
            assert asked and reached == []


# ---------------------------------------------------------------- P10
KEYS = {"OPENAI_API_KEY": "sk-openai-made-up", "ANTHROPIC_API_KEY": "sk-ant-made-up", "OLLAMA_API_KEY": "ol-made-up", "GITHUB_TOKEN": "gh-made-up",
        "AWS_SECRET_ACCESS_KEY": "aws-made-up", "DB_PASSWORD": "pw-made-up", "SOMETHING_ELSE": "other-made-up"}


@pytest.mark.parametrize("runtime", [True, False])
def test_ollama_gets_no_keys(tmp_path, monkeypatch, runtime):
    import os
    for k, v in KEYS.items():
        monkeypatch.setenv(k, v)
    monkeypatch.setenv("HTTPS_PROXY", "http://user:proxy-made-up@proxy.example:8080")
    monkeypatch.setenv("NO_PROXY", "localhost")
    monkeypatch.setenv("OLLAMA_MODELS", "/models")
    monkeypatch.setenv("CUDA_VISIBLE_DEVICES", "0")
    monkeypatch.setenv("LC_ALL", "C.UTF-8")
    before, got = dict(os.environ), {}
    monkeypatch.setattr(lm.subprocess, "Popen", lambda cmd, env, **kw: got.update(env=env) or "started")
    monkeypatch.setattr(lm, "ollama_binary", lambda root: "/usr/bin/ollama")
    if runtime:
        (tmp_path / ".runtime").mkdir()
        (tmp_path / ".runtime/ollama").write_text("x")
    assert lm.serve_ollama(tmp_path, "http://127.0.0.1:11500") == "started"
    env = got["env"]
    assert "made-up" not in json.dumps(env) and not set(KEYS) & set(env)
    assert env["PATH"] == before["PATH"] and env["OLLAMA_HOST"] == "127.0.0.1:11500" and env["OLLAMA_NO_CLOUD"] == "1"
    assert env["CUDA_VISIBLE_DEVICES"] == "0" and env["LC_ALL"] == "C.UTF-8" and env["HTTPS_PROXY"] == "http://proxy.example:8080" and env["NO_PROXY"] == "localhost"
    assert env["OLLAMA_MODELS"] == (str(tmp_path / ".runtime/models") if runtime else "/models")
    assert dict(os.environ) == before


def test_a_failed_start_tells_no_values(tmp_path, monkeypatch, caplog):
    from accuratejob.ui.api import ApiError, App
    for k, v in KEYS.items():
        monkeypatch.setenv(k, v)

    def popen(cmd, env, **kw):
        raise OSError(f"exec failed {env} {KEYS}")
    monkeypatch.setattr(lm.subprocess, "Popen", popen)
    monkeypatch.setattr(lm, "ollama_binary", lambda root: "/usr/bin/ollama")
    assert lm.serve_ollama(tmp_path) is None and "made-up" not in caplog.text and "OSError" in caplog.text
    (tmp_path / "config").mkdir()
    (tmp_path / "config/settings.yaml").write_text("llm:\n  local: {backend: ollama, model: m}\n")
    app = App(tmp_path, probe_ollama=False)
    try:
        with pytest.raises(ApiError) as e:
            app.start_ollama()
        assert "made-up" not in str(e.value)
    finally:
        app.tasks.close()
