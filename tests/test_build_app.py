"""macOS launcher: the generated AccurateJob.app has the right structure and only replaces an app it built itself."""
import importlib.util
import plistlib
import shutil
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
pytestmark = pytest.mark.skipif(sys.platform != "darwin" or not shutil.which("iconutil"), reason="The .app is only built on macOS")


def _mod():
    spec = importlib.util.spec_from_file_location("build_app", ROOT / "scripts" / "build_app.py")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def test_app_bundle_points_at_this_project(tmp_path):
    m = _mod()
    app = m.build_launcher(tmp_path)
    info = plistlib.loads((app / "Contents" / "Info.plist").read_bytes())
    assert info["CFBundleIdentifier"] == m.BUNDLE_ID and info["CFBundleExecutable"] == "AccurateJob"
    launcher = (app / "Contents" / "MacOS" / "AccurateJob").read_text(encoding="utf-8")
    assert str(ROOT) in launcher and "ui --native" in launcher
    assert (app / "Contents" / "MacOS" / "AccurateJob").stat().st_mode & 0o111
    assert (app / "Contents" / "Resources" / "AccurateJob.icns").stat().st_size > 10_000
    m.build_launcher(tmp_path)                                    # an app built by the script can be rebuilt


def test_refuses_to_replace_someone_elses_app(tmp_path):
    m = _mod()
    other = tmp_path / "AccurateJob.app" / "Contents"
    other.mkdir(parents=True)
    (other / "Info.plist").write_bytes(plistlib.dumps({"CFBundleIdentifier": "com.example.other"}))
    with pytest.raises(SystemExit):
        m.build_launcher(tmp_path)
    assert (other / "Info.plist").exists()
