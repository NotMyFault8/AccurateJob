"""AJ-038 P11, P12: chat and embeddings may use two addresses, and a run says what it really used."""
import json
from pathlib import Path

import numpy as np
import pytest

from accuratejob import local_models as lm
from accuratejob.config import Settings
from accuratejob.embeddings import Embedder
from accuratejob.model_profiles import EMBED_STOPPED, apply_profile
from accuratejob.ollama_api import OllamaAPI, OllamaError, chat_ollama_host, embedding_ollama_host
from fake_ollama import fake_ollama
from test_core import demo  # noqa: F401

STUDIO = {"backend": "openai_local", "model": "llama", "host": "http://localhost:1234"}
CHAT = {"backend": "ollama", "model": "qwen3:8b", "host": "http://localhost:11500"}
ROWS = [(STUDIO, None, "http://localhost:11434"), (STUDIO, "http://localhost:11600", "http://localhost:11600"), (CHAT, None, "http://localhost:11500"),
        (CHAT, "http://localhost:11600", "http://localhost:11600")]


@pytest.mark.parametrize("local,emb,want", ROWS)
@pytest.mark.parametrize("way", ["yaml", "interface", "profile"])
def test_where_the_embeddings_are(local, emb, want, way):
    """The same answer whether the model stands in the llm section, was chosen in the interface (local_model), or comes with a profile."""
    raw = {"embeddings": {"backend": "ollama", "model": "nomic-embed-text", **({"host": emb} if emb else {})}}
    raw |= {"llm": {"local": local}} if way == "yaml" else {"local_model": local}
    s = Settings(raw)
    if way != "yaml":
        s = apply_profile(s, "local" if way == "profile" else "auto")
    assert embedding_ollama_host(s) == want
    if local is CHAT:
        assert chat_ollama_host(s) == CHAT["host"]
    assert lm.ollama_hosts(s) == ([CHAT["host"]] if local is CHAT else []) + ([want] if want != CHAT["host"] else [])


def test_an_address_elsewhere_is_never_asked(monkeypatch):
    asked = []
    monkeypatch.setattr(OllamaAPI, "request", lambda self, *a, **k: asked.append(self.host))
    e = Embedder(Settings({"llm": {"local": CHAT}, "embeddings": {"backend": "ollama", "host": "http://192.0.2.9:11434"}}))
    assert e.backend == "tfidf" and e.fallback["stage"] == "config" and not asked


class Proc:
    def __init__(self):
        self.stopped = False

    def poll(self):
        return 0 if self.stopped else None

    def terminate(self):
        self.stopped = True

    def wait(self, t=None):
        return 0


@pytest.fixture
def machine(monkeypatch):
    """Ollamas that start at once; up holds the addresses that answer."""
    up, procs = {}, []

    def serve(root, host, log=None):
        procs.append(Proc())
        up[host] = ["nomic-embed-text:latest"] if "11600" in host else ["qwen3:8b"]
        return procs[-1]

    def request(self, endpoint, payload=None, timeout=0):
        if self.host not in up:
            raise OllamaError("refused")
        return {"models": [{"name": n} for n in up[self.host]]}
    monkeypatch.setattr(lm, "serve_ollama", serve)
    monkeypatch.setattr(OllamaAPI, "request", request)
    monkeypatch.setattr(lm, "ollama_binary", lambda root: "/usr/bin/ollama")
    monkeypatch.setattr(lm.time, "sleep", lambda s: None)
    return up, procs


def test_a_run_starts_both_and_stops_both(machine, tmp_path):
    up, procs = machine
    two = Settings({"llm": {"local": CHAT}, "embeddings": {"backend": "ollama", "host": "http://localhost:11600"}}, root=tmp_path)
    started = lm.ensure_ollama(two)
    assert set(up) == {"http://localhost:11500", "http://localhost:11600"} and len(procs) == 2
    started.terminate()
    assert all(p.stopped for p in procs)
    assert lm.ensure_ollama(two) is None                    # both answer


def test_one_address_in_two_spellings_is_started_once(machine, tmp_path):
    up, procs = machine
    lm.ensure_ollama(Settings({"llm": {"local": CHAT}, "embeddings": {"backend": "ollama", "host": "http://127.0.0.1:11500/"}}, root=tmp_path))
    assert len(procs) == 1


def test_the_interface_shows_starts_and_fills_each(machine, tmp_path, monkeypatch):
    from accuratejob.ui.api import App
    up, procs = machine
    (tmp_path / "config").mkdir()
    (tmp_path / "config/settings.yaml").write_text(
        "llm:\n  local: {backend: ollama, model: 'qwen3:8b', host: 'http://localhost:11500'}\n"
        "embeddings: {backend: ollama, model: nomic-embed-text, host: 'http://localhost:11600'}\npaths: {data_dir: data, output_dir: output, db_path: output/jobs.sqlite}\n")
    app = App(tmp_path)
    try:
        up["http://localhost:11500"] = ["qwen3:8b"]
        st = app.ollama_status()
        assert [(x["use"], x["host"], x["running"]) for x in st["servers"]] == [("chat", "http://localhost:11500", True), ("embeddings", "http://localhost:11600", False)]
        assert st["running"] is False and st["can_start"] is True and st["missing"] == ["nomic-embed-text"]
        assert app.start_ollama()["running"] is True and len(procs) == 1
        pulled = []
        up["http://localhost:11600"] = []
        monkeypatch.setattr(lm, "pull", lambda host, name, progress=None: pulled.append((host, name)))
        task = app.tasks.get(app.pull_local_model({"model": "qwen3:14b", "use": False})["task"])
        for _ in range(200):
            if task.status in {"done", "failed"}:
                break
            __import__("threading").Event().wait(0.02)
        assert pulled == [("http://localhost:11500", "qwen3:14b"), ("http://localhost:11600", "nomic-embed-text")]
        app.stop_ollama()
        assert all(p.stopped for p in procs)
    finally:
        app.tasks.close()


# ---------------------------------------------------------------- P12
def embed_settings(host):
    return Settings({"embeddings": {"backend": "ollama", "model": "nomic-embed-text", "host": host}})


@pytest.mark.parametrize("host,stage", [("http://user:pw@localhost:1", "config"), ("not an address", "config"), ("http://[::1", "config"), ("http://192.0.2.9:1", "config"),
                                        ("http://127.0.0.1:1", "start")])
def test_a_bad_address_falls_back_and_strict_mode_stops(host, stage):
    e = Embedder(embed_settings(host))
    assert e.similarity(["sql"], ["sql", "java"])[0][0] == pytest.approx(1)
    assert e.status() == {"requested_backend": "ollama", "effective_backend": "tfidf", "fallback_reason": e.fallback["reason"], "fallback_stage": stage, "fallback_count": 1}
    with pytest.raises(OllamaError) as err:
        Embedder(embed_settings(host), require_local=True)
    assert "pw@" not in str(err.value)


@pytest.mark.parametrize("bad", [lambda t: [[1.0]] * (len(t) + 1), lambda t: [], lambda t: [[float("nan"), 1.0]] * len(t), lambda t: [[0.0, 0.0]] * len(t), lambda t: [[1.0], [1.0, 2.0]]])
def test_bad_vectors_during_the_run(bad):
    replies = iter([[[1.0, 2.0]]])                          # the ping is fine

    def embed(texts):
        return next(replies, None) or bad(texts)
    with fake_ollama(embed=embed) as (host, seen):
        e = Embedder(embed_settings(host))
        assert e.backend == "ollama" and e.status()["fallback_stage"] == ""
        sims = e.similarity(["sql reports"], ["sql reports", "gardening"])
        assert np.isfinite(sims).all() and sims[0][0] == pytest.approx(1) and sims[0][1] == 0      # one space for both sides
        assert e.status()["fallback_stage"] == "encode" and e.status()["fallback_count"] == 1
        e.similarity(["a b"], ["c d"])
        assert e.fallbacks == 1
        replies = iter([[[1.0, 2.0]]])
        with pytest.raises(OllamaError):
            Embedder(embed_settings(host), require_local=True).similarity(["sql"], ["sql"])


def test_the_report_says_that_the_embeddings_stopped(demo, monkeypatch):  # noqa: F811
    from accuratejob.pipeline import run
    calls = []

    def embed(texts):
        calls.append(texts)
        return [[1.0 + len(t) % 5, 1.0 + t.count("e"), 1.0] for t in texts] if len(calls) < 5 else []
    with fake_ollama(embed=embed) as (host, _):
        demo.raw["embeddings"] = {"backend": "ollama", "model": "nomic-embed-text", "host": host}
        demo.raw["llm"] = {"local": {"backend": "ollama", "model": "qwen3:8b", "host": host}, "cloud": {"backend": "none"}, "writing_tier": "local"}
        out = run(demo, sample=Path(__file__).resolve().parents[1] / "samples/jobs.json", limit=1)
    assert out["embedding_backend"] == "tfidf" == out["models"]["embeddings"] and out["models"]["mode"] == "partial"
    assert out["embeddings"]["fallback_stage"] == "encode" and EMBED_STOPPED in out["models"]["notice"]
    index = Path(out["index"])
    assert EMBED_STOPPED in index.read_text(encoding="utf-8")
    pkg = json.loads(next(index.parent.glob("*/package.json")).read_text(encoding="utf-8"))
    assert EMBED_STOPPED in pkg["model_notice"]
