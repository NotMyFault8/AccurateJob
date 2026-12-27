"""The commands of the README, run one after another through cli.main on the demo data."""
import json
import os
import shutil
import sys
import time

import pytest
import yaml

from accuratejob import cli
from accuratejob.config import ROOT
from fake_ollama import fake_ollama


@pytest.fixture
def run(tmp_path, capsys):
    raw = yaml.safe_load((ROOT / "samples/demo_settings.yaml").read_text(encoding="utf-8"))
    shutil.copytree(ROOT / "samples/demo_data", tmp_path / "data")
    raw["paths"] = {"data_dir": str(tmp_path / "data"), "output_dir": str(tmp_path / "out"), "db_path": str(tmp_path / "out/jobs.sqlite")}
    raw["ats"] = {"enabled": True, "state_file": str(tmp_path / "boards.json"), "boards": [{"ats": "lever", "board": "acme", "company": "Acme"}]}
    raw["dedupe"] = {"resolve_web": False}
    config = tmp_path / "settings.yaml"

    def call(*argv, **changes):
        config.write_text(yaml.safe_dump(raw | changes), encoding="utf-8")
        capsys.readouterr()
        cli.main(["--config", str(config), *map(str, argv)])
        return capsys.readouterr().out
    call.root = tmp_path
    return call


def test_from_jobs_to_files_and_records(run):
    sample = ROOT / "samples/jobs.json"
    with pytest.raises(SystemExit, match="No jobs yet"):
        run("stats")
    out = run("run", "--sample", sample)
    summary = json.loads(out[out.index("{"):out.index("\n}") + 2])
    assert summary["tailored"] >= 2 and "No model was used" in out and "Start here in the morning" in out
    assert "tailored" in run("stats") and "Kingfisher" in run("queue")
    folder = next((run.root / "out/queue").glob("*/*/cover_letter.md")).parent
    jid = json.loads((folder / "package.json").read_text(encoding="utf-8"))["job"]["id"]

    made = run("export", jid[:8], "--format", "docx").split("\n")
    assert made[0].endswith(".docx") and os.path.isfile(made[0]) and "marked for review" in "\n".join(made)
    with pytest.raises(SystemExit, match="No job with this id"):
        run("export", "zzz")
    run("mark", jid[:8], "applied", "--date", "2026-01-02")
    assert jid[:8] in run("followups")
    for bad in ("2999-01-01", "yesterday"):
        with pytest.raises(SystemExit):
            run("mark", jid[:8], "applied", "--date", bad)
    assert "can be archived" not in run("queue", "prune")
    with pytest.raises(SystemExit):
        run("queue", "--apply")
    assert json.loads(run("eval", "metrics").rsplit("Saved:", 1)[0])["packages"] == summary["tailored"]
    assert "calibration.json" in run("calibrate")

    batch = next((run.root / "out/bronze").iterdir())
    assert '"new": 0' in run("run", "--bronze-run", batch, "--no-tailor")
    assert "Bronze:" in run("discover", "--sample", sample)


def test_clean_lists_and_then_deletes(run):
    log = run.root / "out/logs/old.log"
    log.parent.mkdir(parents=True)
    log.write_text("x")
    os.utime(log, (time.time() - 90 * 86400,) * 2)
    assert "Add --apply" in run("clean") and log.exists()
    assert "Deleted: 1 items" in run("clean", "--older-than", 60, "--apply") and not log.exists()
    with pytest.raises(SystemExit, match="Days must be"):
        run("clean", "--older-than", 0)


def test_companies_and_models(run):
    assert "lever           acme  Acme" in run("ats", "list")
    with pytest.raises(SystemExit, match="Usage"):
        run("ats", "test", "lever")
    out = run("models", "--check", active_model_profile="auto", embeddings={"backend": "tfidf"},
              local_model={"backend": "ollama", "model": "m", "host": "http://127.0.0.1:1"})
    assert "offline" not in out and "❌ local" in out
    with pytest.raises(SystemExit):
        cli.main(["no-such-command"])


def test_setup_cloud_explains_your_own_key(run):
    out = run("setup-cloud")
    assert "YOUR OWN API key" in out and "no OPENAI_API_KEY" in out and "is not an API key" in out


def test_setup_cloud_shows_the_service_just_chosen(run, monkeypatch):
    """It printed the models from before the change (AJ-081)."""
    from accuratejob import config
    from accuratejob.llm import CLOUD
    root = run.root / "project"
    (root / "config").mkdir(parents=True)
    shutil.copy(ROOT / "config/settings.yaml", root / "config/settings.yaml")
    monkeypatch.setattr(config, "ROOT", root)
    from accuratejob.cli import cmd_setup_cloud
    from types import SimpleNamespace
    settings = config.load_settings(root / "config/settings.yaml")
    settings.root = root
    import io
    from contextlib import redirect_stdout
    with redirect_stdout(io.StringIO()) as out:
        cmd_setup_cloud(SimpleNamespace(use="openai", model=None, strong_model=None, config=None, profile=None), settings)
    text = out.getvalue()
    assert f"Models now: {CLOUD['openai']['model']}" in text and "→ openai" in text and "claude" not in text.split("Models now:")[1].lower()


def test_style_and_expand_with_a_local_model(run):
    assert "Style profile written" in run("style", "build", "--offline")
    assert run("style", "show").strip()
    draft = run.root / "draft.txt"
    draft.write_text("I wrote weekly SQL reports for the operations team.")
    with fake_ollama() as (host, _):
        local = {"active_model_profile": "", "llm": {"local": {"backend": "ollama", "model": "qwen3:8b", "host": host}},
                 "embeddings": {"backend": "ollama", "model": "nomic-embed-text"}}
        run("style", "build", **local)
        out = run("expand", "--file", draft, "--target", "5-40", **local)
        assert "To check" in out
        with pytest.raises(RuntimeError, match="smoke check failed"):        # the stand-in can't answer the check questions
            run("verify-ollama", **local)
    made = next((run.root / "out/expanded").iterdir()).read_text()
    assert made.startswith("I wrote weekly SQL reports for the operations team.")
    with pytest.raises(SystemExit, match="positive range"):
        run("expand", "--file", draft, "--target", "40")


def test_experiment_arguments(run):
    out = run("experiment", "--jobs", ROOT / "samples/jobs.json", "--profiles", "baseline", "--publish", run.root / "pub")
    assert "No model took part" in out and {p.name for p in (run.root / "pub").iterdir()} == {"REPORT.md", "results.json", "results.csv"}
    for bad in ([], ["voice", "--jobs", "x"], ["--sample-file", "x"]):
        with pytest.raises(SystemExit):
            run("experiment", *bad)


def test_import_url_and_github(run, monkeypatch):
    from accuratejob import ats, github_import
    row = {"company": "Acme", "title": "Data Analyst", "location": "Toronto", "date_posted": "", "site": "jsonld", "description": "SQL " * 50,
           "job_url": "https://acme.example/1"}
    monkeypatch.setattr(ats, "fetch_job_urls", lambda urls: ([row] if "ok" in urls[0] else [], [] if "ok" in urls[0] else [{"url": urls[0], "error": "gone"}]))
    out = run("import-url", "https://acme.example/ok")
    assert "date unknown" in out and "Next: accuratejob run --sample" in out
    with pytest.raises(SystemExit, match="No jobs imported"):
        run("import-url", "https://acme.example/no")
    rec = {"user": "alex", "fetched_at": "2026-01-01", "repos": [{"name": "bikes", "language": None, "readme_words": 5, "candidates": [{"text": "Trained a model"}]}]}
    monkeypatch.setattr(github_import, "fetch", lambda user, http: rec)
    with pytest.raises(SystemExit, match="Nothing read yet"):
        run("github", "show")
    assert "[0] Trained a model" in run("github", "fetch", "alex")
    with pytest.raises(SystemExit):
        run("github", "fetch", "not a name!")


def test_resume_import_shows_without_saving(run, monkeypatch):
    before = (run.root / "data/profile.yaml").read_text(encoding="utf-8")
    out = run("resume", "import", ROOT / "samples/demo_data/resume/alex_demo_resume.txt", "--rules")
    assert "Merged:" in out and "Not saved" in out and (run.root / "data/profile.yaml").read_text(encoding="utf-8") == before
    with pytest.raises(SystemExit, match="needs a file name"):
        run("resume", "import")


def test_nightly_exit_code(run, monkeypatch):
    from accuratejob import nightly
    monkeypatch.setattr(nightly, "nightly", lambda s: {"status": "done"})
    assert "done" in run("nightly")
    monkeypatch.setattr(nightly, "nightly", lambda s: {"status": "failed"})
    with pytest.raises(SystemExit):
        run("nightly")
