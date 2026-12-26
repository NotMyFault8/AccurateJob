"""Offline tests never load the developer's keys or personal workspace."""
from pathlib import Path

import pytest

from accuratejob import ats, config, local_models
from accuratejob.ollama_api import OllamaAPI, OllamaError


_binary = local_models.ollama_binary
_INSTALLED_HERE = _binary(Path("/nowhere"))


@pytest.fixture(autouse=True)
def isolate_workspace(monkeypatch):
    ats._ASKED.clear()                                   # what a site asked for in another test
    # nor start it: commands start an installed Ollama
    monkeypatch.setattr(local_models, "ollama_binary", lambda root: None if (found := _binary(root)) == _INSTALLED_HERE else found)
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
