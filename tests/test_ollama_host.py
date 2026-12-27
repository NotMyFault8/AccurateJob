"""With LM Studio or another program as the local model, Ollama still makes the embeddings, at Ollama's own address."""
import pytest

from accuratejob import local_models as lm
from accuratejob.config import Settings
from accuratejob.embeddings import Embedder
from accuratejob.model_profiles import apply_profile
from accuratejob.ollama_api import OllamaAPI

STUDIO = {"backend": "openai_local", "model": "llama", "host": "http://127.0.0.1:1234"}


@pytest.fixture
def asked(monkeypatch):
    hosts = []

    def request(self, endpoint, payload=None, timeout=0):
        hosts.append(self.host)
        return {"embeddings": [[1.0, 2.0]] * len(payload["input"])} if payload else {"models": [{"name": "nomic-embed-text"}]}
    monkeypatch.setattr(OllamaAPI, "request", request)
    return hosts


@pytest.mark.parametrize("local,emb,host", [
    (STUDIO, {}, "http://localhost:11434"),
    (STUDIO, {"host": "http://localhost:11500"}, "http://localhost:11500"),
    ({"backend": "ollama", "model": "m", "host": "http://localhost:11600"}, {}, "http://localhost:11600"),
    ({"backend": "ollama", "model": "m", "host": "http://localhost:11600"}, {"host": "http://localhost:11500"}, "http://localhost:11500"),
])
@pytest.mark.parametrize("profile", ["", "local"])
def test_embeddings_ask_ollama(asked, local, emb, host, profile):
    s = Settings({"local_model": local, "llm": {"local": local}, "embeddings": {"backend": "ollama", "model": "nomic-embed-text", **emb}})
    e = Embedder(apply_profile(s, profile) if profile else s)
    assert e.backend == "ollama" and set(asked) == {host}


def test_an_embedding_address_elsewhere_gets_nothing(asked):
    s = Settings({"llm": {"local": STUDIO}, "embeddings": {"backend": "ollama", "model": "nomic-embed-text", "host": "http://192.0.2.9:11434"}})
    assert Embedder(s).backend == "tfidf" and not asked


def test_ollama_is_started_at_its_own_address(tmp_path, monkeypatch):
    checked, started = [], []
    monkeypatch.setattr(lm, "ollama_up", lambda host, timeout=2: checked.append(host) or bool(started))
    monkeypatch.setattr(lm, "serve_ollama", lambda root, host, log=None: started.append(host) or type("P", (), {"poll": lambda self: None})())
    monkeypatch.setattr(lm.time, "sleep", lambda s: None)
    lm.ensure_ollama(Settings({"llm": {"local": STUDIO}, "embeddings": {"backend": "ollama"}}, root=tmp_path))
    assert started == ["http://localhost:11434"] and set(checked) == set(started)


def test_the_system_page_shows_ollamas_address(tmp_path):
    from accuratejob.ui.api import App
    (tmp_path / "config").mkdir()
    (tmp_path / "config/settings.yaml").write_text("llm:\n  local: {backend: openai_local, model: llama, host: 'http://127.0.0.1:1234'}\n"
                                                   "embeddings: {backend: ollama, model: nomic-embed-text}\npaths: {data_dir: data, output_dir: output, db_path: output/jobs.sqlite}\n")
    app = App(tmp_path, probe_ollama=False)
    try:
        assert app.ollama_status()["host"] == "http://localhost:11434"
    finally:
        app.tasks.close()
