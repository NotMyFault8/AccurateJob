"""The company directory (directory.py): official career pages only, one entry per board, nothing guessed."""
import json

import pytest

from accuratejob import directory
from accuratejob.ats import Board, registry_for
from accuratejob.config import Settings


def test_the_shipped_directory_is_valid():
    rows = directory.load()
    assert [directory.entry(r) for r in rows] == rows
    assert len({Board.from_cfg(r).key for r in rows}) == len(rows)


def test_merge_reads_links_and_reports_what_it_leaves_out(tmp_path):
    path = tmp_path / "companies.json"
    res = directory.merge([
        {"company": "Acme", "careers_url": "https://boards.greenhouse.io/acme", "size": "Small"},
        {"name": "Acme again", "ats": "Greenhouse", "board": "ACME"},                 # the same board
        {"company": "Beta", "ats": "lever", "board": "beta", "careers": "https://beta.example/careers"},
        {"company": "Gamma", "url": "https://www.linkedin.com/company/gamma"},
        {"company": "Delta", "careers": "https://delta.example/jobs"},                # no readable board
        {"company": "Eps", "ats": "workday"}, {"careers": "https://boards.greenhouse.io/x"},
        {"company": "Zeta", "ats": "ashby", "board": "z", "size": "huge"},
    ], path)
    assert res["added"] == res["total"] == 2 and len(res["problems"]) == 5 and "job site" in res["problems"][0]
    assert [e["company"] for e in directory.load(path)] == ["Acme again", "Beta"]
    listed = tmp_path / "more.csv"
    listed.write_text("company,url,size\nEta,https://jobs.ashbyhq.com/eta,medium\n", encoding="utf-8")
    res = directory.merge(directory.read_rows(listed), path)
    assert (res["added"], res["total"], res["sizes"]["medium"]) == (1, 3, 1)
    with pytest.raises(ValueError):
        (tmp_path / "bad.json").write_text(json.dumps({"x": 1}))
        directory.read_rows(tmp_path / "bad.json")


def test_a_run_reads_the_directory_unless_turned_off(tmp_path, monkeypatch):
    monkeypatch.setattr(directory, "load", lambda: [{"ats": "lever", "board": "acme", "company": "Acme"}, {"ats": "ashby", "board": "b", "company": "B"}])
    cfg = {"boards": [{"ats": "lever", "board": "acme", "company": "Mine"}]}
    reg = registry_for(Settings({"ats": cfg}, root=tmp_path))
    assert {b.key: b.source for b in reg.boards.values()} == {"lever:acme": "config", "ashby:b": "directory"}
    reg.save()
    assert json.loads(reg.state_path.read_text())["boards"] == []                     # not copied into the found boards
    assert len(registry_for(Settings({"ats": {**cfg, "directory": False}}, root=tmp_path)).boards) == 1
