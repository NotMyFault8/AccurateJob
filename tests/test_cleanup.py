import os
import time
from datetime import datetime, timedelta

import pytest

from accuratejob import cleanup
from accuratejob.cleanup import clean
from accuratejob.config import Settings
from accuratejob.ui.api import ApiError, App
from test_ui import root

OLD = time.time() - 90 * 86400


def put(path, text="x", mtime=OLD):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text)
    os.utime(path, (mtime, mtime))
    return path


def stamp(days, fmt="%Y%m%dT%H%M%S"):
    return (datetime.now() - timedelta(days=days)).strftime(fmt)


def test_only_old_output_goes_and_the_newest_stay(tmp_path):
    s, out, data = Settings(raw={}, root=tmp_path), tmp_path / "output", tmp_path / "data"
    runs = [put(out / "bronze" / f"{stamp(100 - i)}-abc{i}" / "manifest.json").parent for i in range(8)]
    young = put(out / "bronze" / f"{stamp(1)}-abcd" / "manifest.json").parent
    odd = put(out / "bronze" / "my notes" / "a.txt")
    cache, fresh = put(out / "cache/requirements/a.json"), put(out / "cache/requirements/b.json", mtime=time.time())
    skills = put(out / "cache/evidence/m/sql.json")
    old_log, log = put(out / "logs/a.log"), put(out / "logs/app.log", "start" + "y" * 100, mtime=time.time())
    copies = [put(data / ".backups" / f"profile.{stamp(80 - i, '%Y%m%dT%H%M%S%f')}.yaml") for i in range(7)]
    single = put(data / ".backups" / f"story_bank.{stamp(300, '%Y%m%dT%H%M%S%f')}.yaml")
    gone = put(data / ".backups" / f"letter.deleted.{int(OLD)}.txt")
    archive = put(out / ".backups/queue" / stamp(60, "%Y%m%dT%H%M%S%f") / "2026-01-01/x/package.json")
    keep = [put(data / "profile.yaml"), put(out / "jobs.sqlite"), put(out / "queue/2026-01-01/x/cover_letter.md"),
            put(out / "calibration/2026-01-01/calibration.json"), put(out / "feedback.jsonl"), put(out / "imports/a.json"), odd, skills, single, fresh]

    listed = clean(s, 30)
    assert all(p.exists() for p in [*runs, *copies, cache, old_log, gone, archive]) and not listed["applied"]
    done = clean(s, 30, apply=True)
    assert [x["path"] for x in done["items"]] == [x["path"] for x in listed["items"]] and not done["failed"]
    assert [p.exists() for p in runs] == [False] * 4 + [True] * 4 and young.exists()
    assert [p.exists() for p in copies] == [False] * 2 + [True] * 5
    assert not any(p.exists() for p in (cache, old_log, gone, archive)) and all(p.exists() for p in [*keep, log])
    assert not clean(s, 30)["items"]


def test_a_log_in_use_is_cut_to_its_end(tmp_path, monkeypatch):
    monkeypatch.setattr(cleanup, "LOG_LIMIT", 50)
    monkeypatch.setattr(cleanup, "LOG_TAIL", 10)
    path = put(tmp_path / "output/logs/app.log", "a" * 100 + "0123456789", mtime=time.time())
    with path.open("a") as writer:
        out = clean(Settings(raw={}, root=tmp_path), 30, apply=True)
        writer.write("next")
    assert path.read_text() == "0123456789next" and out["bytes"] == 100


def test_links_are_not_followed(tmp_path):
    outside = put(tmp_path / "elsewhere" / f"{stamp(90)}-abc" / "manifest.json")
    root_ = tmp_path / "project"
    (root_ / "output").mkdir(parents=True)
    (root_ / "output/bronze").symlink_to(tmp_path / "elsewhere")
    (root_ / "output/logs").mkdir()
    (root_ / "output/logs/x.log").symlink_to(put(tmp_path / "x.log"))
    assert not clean(Settings(raw={}, root=root_), 1, apply=True)["items"] and outside.exists()


def test_interface_lists_first_and_the_demo_is_read_only(root):
    app = App(root, probe_ollama=False)
    try:
        path = put(root / "output/logs/a.log")
        assert app.cleanup({"days": 30})["items"][0]["path"] == "output/logs/a.log" and path.exists()
        assert app.cleanup({"days": 30, "apply": True})["bytes"] == 1 and not path.exists()
        for days in (0, "30", True, None):
            with pytest.raises(ApiError):
                app.cleanup({"days": days})
    finally:
        app.tasks.close()
    demo = App(root, workspace="demo", probe_ollama=False)
    try:
        with pytest.raises(ApiError):
            demo.cleanup({"apply": True})
    finally:
        demo.tasks.close()
