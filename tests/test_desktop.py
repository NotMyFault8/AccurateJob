"""The standalone app: what it bundles, and how it treats the user's data folder."""
import importlib.util
import stat

from accuratejob.config import ROOT, load_settings
from accuratejob.desktop import prepare_home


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
    assert load_settings(home / "config/settings.yaml").get("discovery.sites") == ["indeed"]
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
