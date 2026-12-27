"""Command-line output a person reads: short ids for mark, plain stats and doctor lines."""
from types import SimpleNamespace

import pytest

from accuratejob import cli
from accuratejob.config import Settings
from accuratejob.db import JobDB
from accuratejob.models import Job


def settings(tmp_path):
    return Settings({"paths": {"output_dir": str(tmp_path / "output"), "db": str(tmp_path / "jobs.sqlite")}}, root=tmp_path)


def fill(s, ids):
    with JobDB(s.db_path) as db:
        for i, jid in enumerate(ids):
            db.insert_new([Job(jid, f"Analyst {i}", f"Company {i}", "Toronto", f"https://example.com/{i}", "SQL")])


def test_mark_takes_the_start_of_an_id(tmp_path, capsys):
    s = settings(tmp_path)
    fill(s, ["a1b2c3d4e5f6a7b8c9d0e1f2", "a1ffffffffffffffffffffff", "0123456789abcdef01234567"])
    cli.cmd_mark(SimpleNamespace(job_id="a1b2c3", status="applied", date=None, note=None), s)
    assert "Company 0 · Analyst 0 → applied" in capsys.readouterr().out
    with JobDB(s.db_path) as db:
        assert db.get("a1b2c3d4e5f6a7b8c9d0e1f2")["status"] == "applied"
        assert [r["id"] for r in db.find("0123")] == ["0123456789abcdef01234567"]
        assert db.find("a1%") == [] and db.find("") == []                 # LIKE wildcards are not ids
    with pytest.raises(SystemExit, match="matches several jobs"):
        cli.cmd_mark(SimpleNamespace(job_id="a1", status="applied", date=None, note=None), s)
    with pytest.raises(SystemExit, match="No job with an id starting 'zz'"):
        cli.cmd_mark(SimpleNamespace(job_id="zz", status="applied", date=None, note=None), s)


def test_stats_prints_one_line_per_status(tmp_path, capsys):
    s = settings(tmp_path)
    with pytest.raises(SystemExit, match="No jobs yet"):
        cli.cmd_stats(SimpleNamespace(), s)
    fill(s, ["j1", "j2"])
    cli.cmd_stats(SimpleNamespace(), s)
    out = capsys.readouterr().out
    assert "{" not in out and out.splitlines()[-1].split() == ["total", "2"]


def test_doctor_says_which_files_are_yours(tmp_path, capsys, monkeypatch):
    from accuratejob import config
    s = Settings({"llm": {"local": {"backend": "none"}, "cloud": {"backend": "none"}}, "embeddings": {"backend": "tfidf"}},
                 root=tmp_path)
    monkeypatch.setattr(cli, "load_personal", lambda settings: config.PersonalData(profile={}, using_examples=[]))
    cli.cmd_doctor(SimpleNamespace(), s)
    out = capsys.readouterr().out
    assert "Your own data files are in use" in out and "None" not in out and "{" not in out
    assert "Local model:" in out and "No model was used" in out


def test_doctor_lists_what_nobody_has_filled_in(tmp_path, capsys, monkeypatch):
    """Right after `init` the files are yours, but still hold the template: found in a fresh clone (AJ-066)."""
    import shutil

    from accuratejob.config import ROOT
    (tmp_path / "data").mkdir()
    for name in ("profile", "story_bank", "answer_bank"):
        shutil.copy(ROOT / "data" / f"{name}.example.yaml", tmp_path / "data" / f"{name}.yaml")
    s = Settings({"llm": {"local": {"backend": "none"}, "cloud": {"backend": "none"}}, "embeddings": {"backend": "tfidf"}}, root=tmp_path)
    cli.cmd_doctor(SimpleNamespace(), s)
    out = capsys.readouterr().out
    missing = out.split("Still missing:")[1]
    for label in ("Basic profile", "Upload and parse resume", "Work permit / relocation / salary", "Own answers for", "Story bank", "First run"):
        assert f"- {label}" in missing, label
    assert "Local model available" not in out
