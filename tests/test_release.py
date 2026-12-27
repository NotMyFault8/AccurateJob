"""scripts/release.py: what .github/workflows/release.yml asks before a draft release is made."""
import importlib.util
import re
import shutil
import sys

import pytest

from accuratejob import __version__
from accuratejob.config import ROOT

sys.path.insert(0, str(ROOT / "scripts"))
spec = importlib.util.spec_from_file_location("release", ROOT / "scripts/release.py")
release = importlib.util.module_from_spec(spec)
spec.loader.exec_module(release)
TAG = f"v{__version__}"
APP = "AccurateJob.app/Contents/Resources/"


def copy(tmp_path):
    for name in (*release.PUBLIC, "pyproject.toml", "uv.lock", "src/accuratejob/__init__.py"):
        (tmp_path / name).parent.mkdir(parents=True, exist_ok=True)
        shutil.copy(ROOT / name, tmp_path / name)
    return tmp_path


def test_the_tag_the_version_and_the_texts_fit_together(tmp_path):
    root = copy(tmp_path)
    assert release.problems(TAG, root) == []
    assert release.problems("v9.9.9", root) and release.problems(__version__, root) and release.problems(TAG + "-rc1", root)


@pytest.mark.parametrize("name,old,new", [("README.md", "Download version", "Not published yet: version"), ("docs/release-notes.zh-CN.md", "发布说明", "发布说明（草稿）"),
                                          ("CHANGELOG.zh-CN.md", f"## {__version__}（", f"## {__version__}（1"), ("uv.lock", f'name = "accuratejob"\nversion = "{__version__}"', 'name = "accuratejob"\nversion = "0.0.9"')])
def test_a_text_that_was_forgotten_stops_the_release(tmp_path, name, old, new):
    path = copy(tmp_path) / name
    text = path.read_text(encoding="utf-8")
    assert old in text
    path.write_text(text.replace(old, new, 1), encoding="utf-8")
    assert release.problems(TAG, tmp_path)


def test_only_the_listed_starting_files_may_be_in_the_app():
    fine = [f"{APP}starter/", f"{APP}starter/data/", f"{APP}certifi/cacert.pem", *(f"{APP}starter/{s}" for s in release.STARTER)]
    assert release.unexpected(fine) == []
    assert release.unexpected(fine[:-1]) == [f"missing: {release.STARTER[-1]}"]
    for own in ("starter/data/profile.yaml", "starter/.env", "starter/output/state/updates.json", "output/jobs.sqlite", "docs/handoff.md", ".env"):
        assert release.unexpected([*fine, APP + own]), own


def test_the_notes_are_in_both_languages_and_every_link_is_a_whole_one():
    text = release.notes(TAG)
    links = re.findall(r"\]\(([^)]+)\)", text)
    assert links and all(x.startswith("https://github.com/NotMyFault8/AccurateJob") or x == "#zh" for x in links)
    for x in links:
        if "/blob/" in x:
            assert f"/blob/{TAG}/" in x and (ROOT / x.split(f"/blob/{TAG}/")[1].split("#")[0]).is_file(), x
    assert "**Known limits of this version**" in text and "**这个版本的已知限制**" in text and "release-notes" not in text


def test_the_job_that_may_write_installs_nothing():
    text = (ROOT / ".github/workflows/release.yml").read_text(encoding="utf-8")
    assert text.count("contents: write") == 1 and "--draft" in text
    assert not re.search(r"pip install|uv sync|npm ", text)
