"""Offline tests never load the developer's keys or personal workspace."""
import pytest

from accuratejob import config
from accuratejob.ollama_api import OllamaAPI, OllamaError


@pytest.fixture(autouse=True)
def isolate_workspace(monkeypatch):
    monkeypatch.setattr(config, "_load_dotenv", lambda path: None)
    for key in ("ANTHROPIC_API_KEY", "OPENAI_API_KEY"):
        monkeypatch.delenv(key, raising=False)
    real = OllamaAPI.request

    def no_real_ollama(self, *args, **kw):               # a developer's own Ollama must not change the results
        if self.host.endswith(":11434"):
            raise OllamaError("Tests don't use the Ollama on this computer")
        return real(self, *args, **kw)
    monkeypatch.setattr(OllamaAPI, "request", no_real_ollama)
    private = [(config.ROOT / name).resolve() for name in ("data", "output")]

    def guarded(prop):
        def get(settings):
            path = prop.fget(settings)
            assert not any(path.resolve().is_relative_to(root) for root in private), "Tests must use temporary folders or the demo data"
            return path
        return property(get)

    for name in ("data_dir", "db_path", "output_dir"):
        monkeypatch.setattr(config.Settings, name, guarded(getattr(config.Settings, name)))
