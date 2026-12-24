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


def test_collected_lists_with_their_own_column_names(tmp_path):
    path, listed = tmp_path / "companies.json", tmp_path / "list.csv"
    listed.write_text("公司名,规模,地区,官网招聘页URL,ATS类型,确信度\n"
                      "Acme,大,Canada,https://jobs.lever.co/acme,Lever,高\n"
                      "Beta,中,US,https://beta.example/careers,Greenhouse,高\n"           # no board in the link: not guessed
                      "Gamma,小,US,https://jobs.ashbyhq.com/gamma,Ashby,低\n"
                      "Delta,大,US,https://delta.wd5.myworkdayjobs.com/en-US/Careers,Workday,高\n", encoding="utf-8-sig")
    res = directory.merge(directory.read_rows(listed), path)
    assert res["added"] == 2 and res["sizes"] == {"large": 2, "medium": 0, "small": 0}
    assert res["problems"][0].startswith("row 2 (Beta)") and "low confidence" in res["problems"][1]
    assert all("region" not in e and "place" not in e for e in directory.load(path))


def test_a_run_reads_the_directory_unless_turned_off(tmp_path, monkeypatch):
    monkeypatch.setattr(directory, "load", lambda: [{"ats": "lever", "board": "acme", "company": "Acme"}, {"ats": "ashby", "board": "b", "company": "B"}])
    cfg = {"boards": [{"ats": "lever", "board": "acme", "company": "Mine"}]}
    reg = registry_for(Settings({"ats": cfg}, root=tmp_path))
    assert {b.key: b.source for b in reg.boards.values()} == {"lever:acme": "config", "ashby:b": "directory"}
    reg.save()
    assert json.loads(reg.state_path.read_text())["boards"] == []                     # not copied into the found boards
    assert len(registry_for(Settings({"ats": {**cfg, "directory": False}}, root=tmp_path)).boards) == 1


@pytest.mark.parametrize("word", ["待验证", "未验证", "pending", "Unverified", "to be checked", "?"])
def test_a_row_nobody_has_verified_stays_out_even_with_a_readable_link(word, tmp_path):
    row = {"company": "Acme", "careers_url": "https://jobs.lever.co/acme"}
    res = directory.merge([{**row, "confidence": word}], tmp_path / "companies.json")
    assert res["added"] == 0 and "not verified yet" in res["problems"][0]
    for fine in ("确信", "高", "High", "medium", "中", "", None):
        assert directory.entry({**row, "confidence": fine})["board"] == "acme"


def test_one_workday_site_in_two_languages_is_one_board(tmp_path):
    base = "https://acme.wd5.myworkdayjobs.com"
    path = tmp_path / "companies.json"
    res = directory.merge([{"company": "Acme", "careers_url": f"{base}{p}"} for p in ("/en-US/Careers", "/Careers", "/fr-CA/careers/")], path)
    assert res["added"] == res["total"] == 1
    assert directory.merge([{"company": "Acme", "careers_url": f"{base}/en-US/Interns"}], path)["total"] == 2     # another site of the same company
