"""Offline tests never load the developer's keys or personal workspace."""
import pytest

from accuratejob import config


@pytest.fixture(autouse=True)
def isolate_workspace(monkeypatch):
    monkeypatch.setattr(config, "_load_dotenv", lambda path: None)
    private = [(config.ROOT / name).resolve() for name in ("data", "output")]

    def guarded(prop):
        def get(settings):
            path = prop.fget(settings)
            assert not any(path.resolve().is_relative_to(root) for root in private), "Tests must use temporary folders or the demo data"
            return path
        return property(get)

    for name in ("data_dir", "db_path", "output_dir"):
        monkeypatch.setattr(config.Settings, name, guarded(getattr(config.Settings, name)))
