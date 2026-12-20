"""GitHub project import: all offline, with a fake http."""
import urllib.error

import pytest

README = """# Churn Forecast

![badge](https://img.shields.io/x.svg) [![ci](https://x/y.svg)](https://x)

Built a weekly churn forecast for a subscription app using **Python** and `SQL` on 120K accounts.
The model ranks accounts by risk so the retention team can call the top 5% first.

## Features
- Feature pipeline in DuckDB with data-quality checks on every load
- Calibrated gradient-boosting model compared against a logistic baseline
- Short
- Engineering decisions · Data assessment · Evaluation · Operations

## Installation
- pip install -r requirements.txt and then run the notebook end to end
```bash
python train.py --epochs 10
```

## Results
| metric | value |
|---|---|
Recall at top 5% improved from 0.31 to 0.44 compared with the baseline model.

## License
MIT license applies to all code in this repository and its notebooks.
"""


class FakeHttp:
    def __init__(self, repos, readmes):
        self.repos, self.readmes, self.urls = repos, readmes, []

    def json(self, url):
        self.urls.append(url)
        return self.repos

    def request(self, url, accept=""):
        self.urls.append(url)
        name = url.split("/")[-2]
        if name not in self.readmes:
            raise urllib.error.HTTPError(url, 404, "nf", {}, None)
        return self.readmes[name]


def test_parse_user_accepts_links_and_rejects_anything_else():
    from accuratejob.github_import import parse_user
    for v in ("sam-example", "github.com/sam-example", "https://github.com/sam-example/", "https://www.github.com/sam-example?tab=repos"):
        assert parse_user(v) == "sam-example"
    for bad in ("", "sam example", "../etc", "https://evil.com/sam", "-sam"):
        with pytest.raises(ValueError):
            parse_user(bad)


def test_candidates_are_verbatim_and_skip_setup_code_badges_and_license():
    from accuratejob.github_import import candidates, strip_md
    rows = candidates(README)
    texts = [r["text"] for r in rows]
    assert texts[0] == "Built a weekly churn forecast for a subscription app using Python and SQL on 120K accounts."
    assert "Feature pipeline in DuckDB with data-quality checks on every load" in texts
    assert "Recall at top 5% improved from 0.31 to 0.44 compared with the baseline model." in texts
    assert not any(" · " in t for t in texts)
    assert not any("pip install" in t or "train.py" in t or "MIT" in t or "Short" == t or "badge" in t for t in texts)
    flat = strip_md(README)
    assert all(t in flat for t in texts)                             # verbatim from the README (only Markdown marks removed)
    assert {"python", "sql"} <= set(rows[0]["tools"])


def test_fetch_reads_only_public_api_skips_forks_and_handles_missing_readme():
    from accuratejob.github_import import fetch
    repos = [{"name": "churn-forecast", "description": "Weekly churn model", "language": "Python", "fork": False},
             {"name": "someone-elses-lib", "fork": True},
             {"name": "notes", "fork": False}]
    http = FakeHttp(repos, {"churn-forecast": README})
    rec = fetch("sam-example", http, now="2026-12-17T00:00:00")
    assert [r["name"] for r in rec["repos"]] == ["churn-forecast", "notes"]
    assert rec["repos"][0]["title"] == "Churn Forecast" and rec["repos"][0]["candidates"]
    assert rec["repos"][1]["candidates"] == [] and rec["repos"][1]["readme_words"] == 0
    assert all(u.startswith("https://api.github.com/") for u in http.urls)
    assert not any("someone-elses-lib" in u for u in http.urls)


def test_draft_merges_into_named_project_without_touching_other_bullets():
    from accuratejob.github_import import fetch, suggest_project, to_draft
    from accuratejob.resume_parse import merge_into_profile
    rec = fetch("sam-example", FakeHttp([{"name": "churn-forecast", "fork": False}], {"churn-forecast": README}))
    profile = {"projects": [{"name": "Churn Forecast Model", "tech": ["python"], "bullets": ["Existing resume bullet."]},
                            {"name": "Other", "bullets": ["Keep me."]}]}
    assert suggest_project(rec["repos"][0], profile["projects"]) == "Churn Forecast Model"
    draft = to_draft(rec, [{"repo": "churn-forecast", "items": [0, 2], "project": "Churn Forecast Model"}])
    merged = merge_into_profile(profile, draft, union=True)
    p = merged["projects"][0]
    assert p["bullets"][0] == "Existing resume bullet." and len(p["bullets"]) == 3
    assert p["url"] == "https://github.com/sam-example/churn-forecast"
    assert merged["projects"][1] == {"name": "Other", "bullets": ["Keep me."]}
    with pytest.raises(ValueError):
        to_draft(rec, [{"repo": "churn-forecast", "items": [99]}])


def test_ui_fetch_saves_record_and_merge_only_fills_the_form(tmp_path, monkeypatch):
    import json
    import shutil
    import time
    from pathlib import Path
    import yaml
    from accuratejob import github_import
    from accuratejob.ui.api import ApiError, App
    root = Path(__file__).resolve().parents[1]
    raw = yaml.safe_load((root / "samples/demo_settings.yaml").read_text(encoding="utf-8"))
    shutil.copytree(root / "samples/demo_data", tmp_path / "data")
    shutil.copytree(root / "samples/demo_data", tmp_path / "samples/demo_data")
    (tmp_path / "samples/demo_settings.yaml").write_text(yaml.safe_dump(raw), encoding="utf-8")
    (tmp_path / "config").mkdir()
    main = dict(raw, paths={"data_dir": "data", "output_dir": "output", "db_path": "output/jobs.sqlite"})
    (tmp_path / "config/settings.yaml").write_text(yaml.safe_dump(main), encoding="utf-8")
    real_fetch = github_import.fetch
    monkeypatch.setattr(github_import, "fetch", lambda user, http, **k: real_fetch(
        user, FakeHttp([{"name": "churn-forecast", "fork": False}], {"churn-forecast": README}), now="t"))
    app = App(tmp_path, "main", probe_ollama=False)
    try:
        with pytest.raises(ApiError):
            app.github_fetch({"user": "https://evil.com/x"})
        task = app.tasks.get(app.github_fetch({"user": "github.com/sam-example"})["task"])
        for _ in range(100):
            if task.status not in ("queued", "running"):
                break
            time.sleep(0.05)
        assert task.status == "done", task.error
        assert json.loads((tmp_path / "data/github/sam-example.json").read_text())["user"] == "sam-example"
        before = (tmp_path / "data/profile.yaml").read_bytes() if (tmp_path / "data/profile.yaml").exists() else None
        out = app.github_merge({"picks": [{"repo": "churn-forecast", "items": [0], "project": ""}]})
        assert out["added"] == 1 and any(p.get("url", "").endswith("/churn-forecast") for p in out["merged"]["projects"])
        after = (tmp_path / "data/profile.yaml").read_bytes() if (tmp_path / "data/profile.yaml").exists() else None
        assert before == after                                   # fills the form only, doesn't write the profile
        with pytest.raises(ApiError):
            app.github_merge({"picks": [{"repo": "churn-forecast", "items": []}]})
    finally:
        app.tasks.close()
    demo = App(tmp_path, "demo", probe_ollama=False)
    try:
        with pytest.raises(ApiError):
            demo.github_fetch({"user": "sam-example"})
    finally:
        demo.tasks.close()
