"""The standalone app: what it bundles, and how it treats the user's data folder."""
import importlib.util
import stat

import pytest

from accuratejob.config import ROOT, load_settings
from accuratejob.desktop import prepare_home
from fake_llama import install_program


def build_app():
    spec = importlib.util.spec_from_file_location("build_app", ROOT / "scripts/build_app.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def bundled(tmp_path):
    import shutil
    for rel in build_app().STARTER:
        target = tmp_path / "bundle" / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy(ROOT / rel, target)
    return tmp_path / "bundle"


def test_only_templates_and_the_demo_are_bundled():
    for rel in build_app().STARTER:
        assert (rel.startswith("samples/") or ".example" in rel
                or rel in {"config/settings.yaml", "data/writing_samples/README.md"}), rel


def test_first_start_creates_a_working_folder(tmp_path):
    home = tmp_path / "home"
    prepare_home(home, bundled(tmp_path))
    assert load_settings(home / "config/settings.yaml").get("ats.directory") is True
    assert load_settings(home / "samples/demo_settings.yaml").raw
    assert stat.S_IMODE((home / ".env").stat().st_mode) == 0o600 and not (home / "data/profile.yaml").exists()


def test_updating_the_app_keeps_your_files(tmp_path):
    home, source = tmp_path / "home", bundled(tmp_path)
    prepare_home(home, source)
    mine = ["config/settings.yaml", ".env", "data/profile.yaml", "data/writing_samples/mine.md", "output/jobs.sqlite"]
    for rel in mine:
        (home / rel).parent.mkdir(parents=True, exist_ok=True)
        (home / rel).write_text("mine")
    (source / "samples/jobs.json").write_text("[]")
    prepare_home(home, source)
    assert all((home / rel).read_text() == "mine" for rel in mine)
    assert (home / "samples/jobs.json").read_text() == "[]"


def test_the_app_opens_its_own_window_and_logs_to_its_folder(tmp_path, monkeypatch):
    import os
    import sys
    from accuratejob import cli, config, desktop
    home, source = tmp_path / "home", bundled(tmp_path)
    source.rename(tmp_path / "starter")
    seen = []
    monkeypatch.setattr(sys, "_MEIPASS", str(tmp_path), raising=False)
    monkeypatch.setattr(sys, "argv", ["AccurateJob"])
    monkeypatch.setitem(sys.modules, "certifi", type(sys)("certifi"))
    sys.modules["certifi"].where = lambda: "/certs.pem"
    monkeypatch.setenv("SSL_CERT_FILE", "x")
    monkeypatch.delenv("SSL_CERT_FILE")
    monkeypatch.setattr(config, "ROOT", home)
    monkeypatch.setattr(sys, "stdout", sys.stdout)                 # main() replaces both; put back afterwards
    monkeypatch.setattr(sys, "stderr", sys.stderr)
    monkeypatch.setattr(cli, "main", lambda: (seen.append(sys.argv[1:]), print("hello"), sys.stdout.close()))
    desktop.main()
    assert seen == [["ui", "--native", "--no-browser"]] and os.environ["SSL_CERT_FILE"] == "/certs.pem"
    assert (home / "config/settings.yaml").is_file() and (home / "output/logs/app.log").read_text() == "hello\n"


def test_self_test_checks_everything_loaded_later(tmp_path, monkeypatch, capsys):
    import ssl
    import sys
    from accuratejob import desktop
    pem = tmp_path / "c.pem"
    pem.write_text("")
    for name in ("anthropic", "bs4", "certifi", "ollama", "pypdf", "webview"):
        monkeypatch.setitem(sys.modules, name, type(sys)(name))
    sys.modules["certifi"].where = lambda: str(pem)
    monkeypatch.setattr(ssl, "create_default_context", lambda cafile: None)
    monkeypatch.setattr(sys, "argv", ["AccurateJob", "--self-test"])
    monkeypatch.chdir(tmp_path)
    with pytest.raises(AssertionError, match="built-in model program is missing"):
        desktop.main()
    install_program(tmp_path)
    desktop.main()
    assert "passed" in capsys.readouterr().out
    monkeypatch.setitem(sys.modules, "webview", None)              # a part missing from the bundle fails the build
    with pytest.raises(ImportError):
        desktop.self_test()
