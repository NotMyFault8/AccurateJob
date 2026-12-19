"""离线测试不加载开发机的密钥或个人工作区。"""
import pytest

from accuratejob import config


@pytest.fixture(autouse=True)
def isolate_workspace(monkeypatch):
    monkeypatch.setattr(config, "_load_dotenv", lambda path: None)
    private = [(config.ROOT / name).resolve() for name in ("data", "output")]

    def guarded(prop):
        def get(settings):
            path = prop.fget(settings)
            assert not any(path.resolve().is_relative_to(root) for root in private), "测试必须使用临时目录或演示资料"
            return path
        return property(get)

    for name in ("data_dir", "db_path", "output_dir"):
        monkeypatch.setattr(config.Settings, name, guarded(getattr(config.Settings, name)))
