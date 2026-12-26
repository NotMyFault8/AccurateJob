"""The company directory (directory.py): official career pages only, one entry per board, nothing guessed."""
import json
import re
from pathlib import Path

import pytest

from accuratejob import directory
from accuratejob.ats import Board, board_from_url, registry_for
from accuratejob.config import Settings


def test_the_shipped_directory_is_valid():
    rows = directory.load()
    assert [directory.entry(r) for r in rows] == rows
    assert len({Board.from_cfg(r).key for r in rows}) == len(rows)
    assert len(rows) == 1502 and {r["confidence"] for r in rows} == {"verified"}       # approved by AJ-037 (101), AJ-056 (64 with a remark), AJ-060 (51), AJ-066 (7) and AJ-072 (21 new, 3 namesakes taken out), AJ-143 (12), AJ-147 (35), AJ-150 (63), AJ-159 and AJ-162 (26 + 19), AJ-172 (1), AJ-180 (1 new, 5 taken out, then the 9 on SmartRecruiters), AJ-201 (26 on their own career sites), AJ-215 (Bolt taken out), AJ-220 (1,093 of the lists of AJ-202 and AJ-209)


OK = {"confidence": "确信"}


def test_merge_reads_links_and_writes_nothing_while_a_row_is_left_out(tmp_path):
    path = tmp_path / "companies.json"
    good = [{**OK, "company": "Acme", "careers_url": "https://boards.greenhouse.io/acme", "size": "Small"},
            {**OK, "company": "Beta", "ats": "lever", "board": "beta", "careers": "https://beta.example/careers"}]
    bad = [{**OK, "company": "Gamma", "url": "https://www.linkedin.com/company/gamma"},
           {**OK, "company": "Delta", "careers": "https://delta.example/jobs"},                # no readable board
           {**OK, "company": "Eps", "ats": "workday"}, {**OK, "careers": "https://boards.greenhouse.io/x"},
           {**OK, "company": "Zeta", "ats": "ashby", "board": "z", "size": "huge"}]
    res = directory.merge([*good, *bad], path)
    assert res["added"] == 2 and len(res["problems"]) == 5 and "job site" in res["problems"][0]
    assert not res["written"] and not path.exists()
    res = directory.merge(good, path)
    assert res["written"] and res["total"] == 2 and [e["company"] for e in directory.load(path)] == ["Acme", "Beta"]
    listed = tmp_path / "more.csv"
    listed.write_text("company,url,size,confidence\nEta,https://jobs.ashbyhq.com/eta,medium,high\n", encoding="utf-8")
    res = directory.merge(directory.read_rows(listed), path)
    assert (res["added"], res["total"], res["sizes"]["medium"]) == (1, 3, 1)
    with pytest.raises(ValueError):
        (tmp_path / "bad.json").write_text(json.dumps({"x": 1}))
        directory.read_rows(tmp_path / "bad.json")


def test_collected_lists_with_their_own_column_names(tmp_path):
    listed = tmp_path / "list.csv"
    listed.write_text("公司名,规模,地区,官网招聘页URL,ATS类型,确信度\n"
                      "Acme,大,Canada,https://jobs.lever.co/acme,Lever,高\n"
                      "Beta,中,US,https://beta.example/careers,Greenhouse,高\n"           # no board in the link: not guessed
                      "Gamma,小,US,https://jobs.ashbyhq.com/gamma,Ashby,低\n"
                      "Delta,大,US,https://delta.wd5.myworkdayjobs.com/en-US/Careers,Workday,高\n", encoding="utf-8-sig")
    rows = directory.read_rows(listed)
    res = directory.merge(rows, tmp_path / "companies.json", dry_run=True)
    assert res["added"] == 2 and res["sizes"] == {"large": 2, "medium": 0, "small": 0}
    assert res["problems"][0].startswith("row 2 (Beta)") and "low confidence" in res["problems"][1]
    assert all("region" not in directory.entry(r) and "place" not in directory.entry(r) for r in (rows[0], rows[3]))


def test_a_run_reads_the_directory_unless_turned_off(tmp_path, monkeypatch):
    monkeypatch.setattr(directory, "load", lambda: [{"ats": "lever", "board": "acme", "company": "Acme"}, {"ats": "ashby", "board": "b", "company": "B"}])
    cfg = {"boards": [{"ats": "lever", "board": "acme", "company": "Mine"}]}
    reg = registry_for(Settings({"ats": cfg}, root=tmp_path))
    assert {b.key: b.source for b in reg.boards.values()} == {"lever:acme": "config", "ashby:b": "directory"}
    assert len(registry_for(Settings({"ats": {**cfg, "directory": False}}, root=tmp_path)).boards) == 1


@pytest.mark.parametrize("word", ["待验证", "未验证", "pending", "Unverified", "to be checked", "?"])
def test_a_row_nobody_has_verified_stays_out_even_with_a_readable_link(word, tmp_path):
    row = {"company": "Acme", "careers_url": "https://jobs.lever.co/acme"}
    res = directory.merge([{**row, "confidence": word}], tmp_path / "companies.json")
    assert res["added"] == 0 and "not verified yet" in res["problems"][0]
    for fine in ("确信", "高", "High", "medium", "中"):
        assert directory.entry({**row, "confidence": fine})["board"] == "acme"


def test_a_row_that_says_nothing_about_its_confidence_stays_out(tmp_path):
    row = {"company": "Acme", "careers_url": "https://jobs.lever.co/acme"}
    for r in (row, {**row, "confidence": ""}, {**row, "confidence": None}, {**row, "确信度": "  "}):
        with pytest.raises(ValueError, match="no confidence"):
            directory.entry(r)


REMARKS_FINE = ["确信（官网招聘页链接Ashby；API当前返回0职位）", "确信（官网职业页直链Workable；官方职位API有效、当前无职位；解析器识别直链）", "确信 (ok)", "High (seen on the careers page)", "高（官网确认）", "确信（API请求遇429限流；官网职位链接进入Workday板）", "确信（）"]
REMARKS_DOUBTFUL = ["确信（待验证）", "确信（官网未确认）", "确信（链接未能验证）", "确信（无法访问官网）", "确信（可能是旧链接）", "确信（官网返回404）", "确信（尚未核实）", "确信？", "确信（？）", "确信（疑似同名公司）", "确信（公司名与招聘板不一致）",
                    "high (not verified)", "high (unconfirmed)", "verified (link broken)", "high (probably)", "high (couldn't be confirmed)", "high (to be checked)", "verified (pending)"]
NOT_THE_WORD = ["确信但待验证", "确信度低（官网确认）", "待验证（官网确认，确信）", "不确信（官网确认）", "确信（官网确认）待验证", "（确信）", "确信（官网）（待验证）", "low (confirmed on the site)", "highly doubtful", "not verified (Ashby)", "unverified (high)", "基本确信（官网确认）"]
DIRECT = {"company": "Acme", "careers_url": "https://jobs.ashbyhq.com/acme", "ats": "Ashby"}


@pytest.mark.parametrize("said", REMARKS_FINE)
def test_a_remark_after_the_word_is_fine_with_a_direct_link(said):
    """Iris's ruling AJ-056: the confirmed word and a supported direct link are enough; how it was confirmed may follow."""
    assert directory.entry({**DIRECT, "confidence": said}) | {"confidence": "verified"} == {"company": "Acme", "ats": "ashby", "board": "acme", "confidence": "verified"}


@pytest.mark.parametrize("said", REMARKS_DOUBTFUL + NOT_THE_WORD)
def test_a_remark_that_takes_the_word_back_and_look_alikes_stay_out(said):
    with pytest.raises(ValueError, match="takes the word|not verified yet|low confidence"):
        directory.entry({**DIRECT, "confidence": said})


@pytest.mark.parametrize("row", [
    {"company": "Acme", "ats": "Ashby", "board": "acme", "careers_url": "https://acme.example/careers"},          # a board somebody typed, without a link to it
    {"company": "Acme", "ats": "Ashby", "board": "acme"}, {"company": "Acme", "ats": "jsonld", "url": "https://acme.example/careers"},
])
def test_a_remark_needs_a_direct_link(row):
    with pytest.raises(ValueError, match="could back it"):
        directory.entry({**row, "confidence": "确信（官网确认）"})
    assert directory.entry({**row, "confidence": "确信"})["company"] == "Acme"                                   # the bare word is judged as before


@pytest.mark.parametrize("row,why", [
    ({"careers_url": "https://jobs.example.com/x", "ats": "其他"}, "Unsupported ATS"), ({"careers_url": "https://www.linkedin.com/company/acme/jobs", "ats": "Ashby"}, "job site"),
    ({"careers_url": "http://jobs.ashbyhq.com/acme"}, "https"), ({"careers_url": "https://jobs.ashbyhq.com/acme", "ats": "Lever"}, "contradict"), ({"careers_url": "https://jobs.ashbyhq.com/acme", "board": "other"}, "contradict"),
    ({"careers_url": "https://jobs.ashbyhq.com.evil.example/acme", "ats": "Ashby"}, "could back it|contradict|board"), ({"company": "", "careers_url": "https://jobs.ashbyhq.com/acme"}, "no company"),
])
def test_a_remark_opens_no_other_gate(row, why):
    with pytest.raises(ValueError, match=why):
        directory.entry({"company": "Acme", **row, "confidence": "确信（官网招聘页链接Ashby；解析器识别直链）"})


def test_a_remark_does_not_hide_a_clash(tmp_path):
    rows = [{**DIRECT, "confidence": "确信"}, {**DIRECT, "company": "Other", "confidence": "确信（官网确认）"}]
    res = directory.merge(rows, tmp_path / "companies.json", approved=[DIRECT])
    assert not res["written"] and not (tmp_path / "companies.json").exists() and "already used by Acme" in res["problems"][0]


@pytest.mark.parametrize("change, why", [
    ({"company": "Other Inc"}, "already used by Acme"), ({"size": "large"}, "size"), ({"careers": "https://acme.example/jobs"}, "careers")])
def test_nothing_is_overwritten_silently(change, why, tmp_path):
    path = tmp_path / "companies.json"
    row = {**OK, "company": "Acme", "ats": "lever", "board": "acme", "size": "small", "careers": "https://acme.example/careers"}
    directory.merge([row], path)
    before = path.read_bytes()
    res = directory.merge([{**row, **change}, {**OK, "company": "New", "ats": "lever", "board": "new"}], path)      # against the file
    assert not res["written"] and why in res["problems"][0] and path.read_bytes() == before
    assert why in directory.merge([row, {**row, **change}], tmp_path / "none.json")["problems"][0]                 # within one list
    assert not (tmp_path / "none.json").exists()
    assert directory.merge([row], path)["added"] == 0 and path.read_bytes() == before                             # the same again: fine


@pytest.mark.parametrize("row", [
    {"ats": "Greenhouse", "careers_url": "https://jobs.ashbyhq.com/acme"},                                        # says one ATS, links to another
    {"ats": "ashby", "board": "other", "careers_url": "https://jobs.ashbyhq.com/acme"},
    {"url": "https://jobs.lever.co/acme", "careers": "https://jobs.lever.co/other"}])
def test_a_row_that_contradicts_itself_stays_out(row):
    with pytest.raises(ValueError, match="contradict"):
        directory.entry({**OK, "company": "Acme", **row})


def test_a_failed_write_leaves_the_old_file(tmp_path, monkeypatch):
    path = tmp_path / "companies.json"
    directory.merge([{**OK, "company": "Acme", "ats": "lever", "board": "acme"}], path)
    before = path.read_bytes()
    monkeypatch.setattr(directory.os, "replace", lambda *a: (_ for _ in ()).throw(OSError("disk")))
    with pytest.raises(OSError):
        directory.merge([{**OK, "company": "Beta", "ats": "lever", "board": "beta"}], path)
    assert path.read_bytes() == before and [p.name for p in tmp_path.iterdir()] == ["companies.json"]


def test_only_exactly_the_approved_companies_are_published(tmp_path):
    path = tmp_path / "companies.json"
    rows = [{**OK, "company": "Acme", "careers_url": "https://jobs.lever.co/acme"}, {**OK, "company": "Beta", "careers_url": "https://jobs.lever.co/beta"},
            {"company": "Gamma", "careers_url": "https://jobs.lever.co/gamma", "confidence": "待验证"}]
    approved = [{"company": r["company"], "careers_url": r["careers_url"]} for r in rows]
    res = directory.merge(rows, path, approved=approved[:2], dry_run=True)
    assert res["ready"] and not res["written"] and res["added"] == 2 and not path.exists()
    assert "not verified yet" in res["problems"][0]                                                               # reported, but nobody approved it
    for wrong, why in ((approved, "Gamma: approved, but"), (approved[:1], "Beta: not approved"),
                       ([approved[0], {**approved[1], "company": "Betta"}], "approved as Betta")):
        res = directory.merge(rows, path, approved=wrong)
        assert not res["written"] and not res["ready"] and any(why in x for x in res["differences"]) and not path.exists()
    assert directory.merge(rows, path, approved=approved[:2])["written"] and len(directory.load(path)) == 2
    with pytest.raises(ValueError, match="approved list"):
        directory.merge(rows, path, approved=[{"company": "Acme", "careers_url": "https://acme.example"}])


def test_the_command_says_what_it_would_do(tmp_path, monkeypatch, capsys):
    from accuratejob import cli
    path, listed, approved = tmp_path / "companies.json", tmp_path / "list.csv", tmp_path / "ok.csv"
    listed.write_text("company,careers_url,confidence\nAcme,https://jobs.lever.co/acme,确信\nBeta,https://jobs.lever.co/beta,待验证\n", encoding="utf-8")
    approved.write_text("company,careers_url\nAcme,https://jobs.lever.co/acme\n", encoding="utf-8")
    monkeypatch.setattr(directory, "FILE", path)

    def ats(*args):
        monkeypatch.setattr("sys.argv", ["accuratejob", "ats", "merge", *map(str, args)])
        cli.main()
        return capsys.readouterr().out
    assert "Nothing written (dry run)" in ats(listed, "--approved", approved, "--dry-run") and not path.exists()
    with pytest.raises(SystemExit):
        ats(listed)
    assert not path.exists()
    assert "1 added" in ats(listed, "--approved", approved) and [e["company"] for e in directory.load(path)] == ["Acme"]


def test_one_workday_site_in_two_languages_is_one_board(tmp_path):
    base = "https://acme.wd5.myworkdayjobs.com"
    path = tmp_path / "companies.json"
    res = directory.merge([{**OK, "company": "Acme", "careers_url": f"{base}{p}"} for p in ("/en-US/Careers", "/Careers", "/fr-CA/careers/")], path)
    assert res["added"] == res["total"] == 1
    assert directory.merge([{**OK, "company": "Acme", "careers_url": f"{base}/en-US/Interns"}], path)["total"] == 2     # another site of the same company


WD = "https://acme.wd5.myworkdayjobs.com"


@pytest.mark.parametrize("path", ["/Careers", "/en-US/Careers", "/en-us/Careers", "/fr-CA/Careers/", "/EN-us/Careers?q=data", "/en-us/Careers/job/Toronto/X_R1"])
def test_the_workday_site_that_is_asked_is_the_one_that_identifies_the_board(path):
    from accuratejob.ats import Fetcher
    asked = []

    class H:
        def json(self, url, body=None):
            asked.append(url)
            return {"jobPostings": [], "total": 0}

        def obey(self, url):
            assert url == f"{WD}/Careers/"
    b = Board.from_cfg({"ats": "workday", "url": WD + path})
    Fetcher(H(), title_ok=lambda t: True).fetch(b)
    assert asked == [f"{WD}/wday/cxs/acme/Careers/jobs"] and b.key == Board.from_cfg({"ats": "workday", "url": f"{WD}/Careers"}).key
    assert board_from_url(WD + path).key == b.key


@pytest.mark.parametrize("url", [WD, f"{WD}/", f"{WD}/en-US", f"{WD}/en-us/", f"{WD}/fr-CA?x=1", f"{WD}/wday/cxs/acme/Careers/jobs",
                                 "https://acme.wd5.myworkdayjobs.com.evil.example/Careers", "https://acme.example/Careers"])
def test_a_workday_link_without_a_site_is_refused_not_guessed(url, tmp_path):
    with pytest.raises(ValueError, match="Workday"):
        Board.from_cfg({"ats": "workday", "url": url})
    assert board_from_url(url) is None
    with pytest.raises(ValueError):
        directory.entry({**OK, "company": "Acme", "ats": "Workday", "careers_url": url})


def test_a_board_that_cannot_be_read_does_not_stop_the_others(tmp_path):
    from accuratejob.ats import crawl
    s = Settings({"ats": {"directory": False, "boards": [{"ats": "workday", "url": f"{WD}/en-US"}, "x", {"ats": "lever", "board": "acme"}]}}, root=tmp_path)
    reg, seen = registry_for(s), []

    class F:
        def fetch(self, b):
            return [{"location": "Toronto"}]
    crawl(reg, F(), [], lambda ats, params, rows, **k: seen.append((ats, k["status"], str(k.get("errors") or ""))))
    assert list(reg.boards) == ["lever:acme"] and [x[1] for x in seen] == ["error", "error", "ok"] and "Workday" in seen[0][2]


def test_a_row_listed_twice_counts_once_and_two_names_for_a_board_stop_the_list(tmp_path):
    """The collected list of AJ-060 has nine companies twice, with another remark."""
    target, link = tmp_path / "companies.json", "https://jobs.ashbyhq.com/dust"
    row = {"company": "Dust", "size": "小", "careers_url": link, "ats": "Ashby", "confidence": "确信（官方职位API确认）"}
    again = {**row, "confidence": "确信（官方职位API确认29个职位）"}
    result = directory.merge([row, again], target, approved=[row])
    assert result["written"] and result["total"] == 1 and not result["problems"]
    target.unlink()
    result = directory.merge([row, {**again, "company": "Another Dust"}], target, approved=[row])
    assert not result["ready"] and result["problems"] and not target.exists()


@pytest.mark.parametrize("company,url", [("Fable", "https://jobs.ashbyhq.com/fable"), ("Lightspeed", "https://jobs.ashbyhq.com/lightspeed"), ("Ritual", "https://boards.greenhouse.io/ritual"),
                                         ("Solace", "https://jobs.ashbyhq.com/solace"), ("Super.com", "https://boards.greenhouse.io/super")])
def test_the_board_of_a_namesake_stays_out(company, url, tmp_path):
    """The collected list calls these confirmed, but the board is another company's (AJ-072)."""
    row = {"company": company, "size": "small", "careers_url": url, "confidence": "确信（官方职位API确认）"}
    result = directory.merge([row], tmp_path / "companies.json", approved=[row])
    assert not result["written"] and "another company of the same name" in result["problems"][0]
    assert directory.merge([{**row, "company": f"{company} Labs"}], tmp_path / "companies.json", dry_run=True)["added"] == 1       # under its own name it is welcome
    from accuratejob.ats import board_from_url
    listed = {Board.from_cfg(r).key: r["company"] for r in directory.load()}              # AJ-220 brought three of them in as who they are
    assert listed.get(board_from_url(url).key) == {"Fable": "Fable Security", "Ritual": "Ritual", "Solace": "Solace"}.get(company)


def test_a_company_that_moved_to_anothers_board_is_left_out_and_stops_nothing(tmp_path):
    """dbt Labs joined Fivetran; its careers page leads to Fivetran's board."""
    fivetran = {**OK, "company": "Fivetran", "careers_url": "https://boards.greenhouse.io/fivetran"}
    dbt, path = {**fivetran, "company": "dbt Labs"}, tmp_path / "companies.json"
    for rows in ([fivetran, dbt], [dbt, fivetran]):
        res = directory.merge(rows, path, approved=[fivetran])
        assert res["ready"] and "board of Fivetran" in res["problems"][0] and [e["company"] for e in directory.load(path)] == ["Fivetran"]
    assert not directory.merge([fivetran, {**dbt, "company": "Someone Else"}], path, approved=[fivetran])["ready"]


def test_the_published_count_is_the_shipped_one():
    root, n = Path(__file__).parents[1], len(directory.load())
    for name, words in (("README.md", "{} companies, large, medium"), ("README.zh-CN.md", "{} 家大、中、小公司"), ("CHANGELOG.md", "A directory of {} companies"), ("CHANGELOG.zh-CN.md", "自带 {} 家公司"),
                        ("docs/release-notes.md", "{} companies come with the program"), ("docs/release-notes.zh-CN.md", "自带 {} 家公司")):
        assert words.format(n) in (root / name).read_text(encoding="utf-8"), name


def test_a_board_with_the_jobs_of_other_brands_is_not_listed_under_one_brand(tmp_path):
    """All jobs of a board get the name in the directory: a job at Burger King would become one at Tim Hortons, in the letter, too."""
    url, path = "https://rbi.wd3.myworkdayjobs.com/RBI_External_Career_Site", tmp_path / "companies.json"
    tims, owner, other = {**OK, "company": "Tim Hortons", "careers_url": url}, {**OK, "company": "Restaurant Brands International", "careers_url": url}, {**OK, "company": "Fivetran", "careers_url": "https://boards.greenhouse.io/fivetran"}
    res = directory.merge([tims, other], path, approved=[other])
    assert res["ready"] and "other brands" in res["problems"][0] and [e["company"] for e in directory.load(path)] == ["Fivetran"]
    res = directory.merge([tims, owner, other], path, approved=[owner, other])
    assert res["ready"] and {e["company"] for e in directory.load(path)} == {"Fivetran", "Restaurant Brands International"}
    assert "Tim Hortons" not in {e["company"] for e in directory.load()}


def test_links_corrected_after_the_board_audit():
    """Zocks and Trellis answer on Lever's US address, not on the EU one; the robots.txt of five Workday sites shuts out their boards."""
    listed = {r["company"]: r for r in directory.load()}
    assert all(listed[c]["ats"] == "lever" and "region" not in listed[c] for c in ("Zocks", "Trellis"))
    assert listed["Nymi"]["board"] == "nymi" and not listed.keys() & {"Kraft Heinz", "Verizon", "T-Mobile", "Thermo Fisher Scientific", "Zoom"}


def test_boards_that_robots_txt_shuts_out_stay_out_of_the_directory(tmp_path):
    """SmartRecruiters lets only LinkedIn's bot use its public interface. The collected list still has the nine companies, approved or not."""
    assert not [r["company"] for r in directory.load() if r["ats"] == "smartrecruiters"]
    path, closed = tmp_path / "companies.json", {**OK, "company": "AbbVie", "careers_url": "https://jobs.smartrecruiters.com/AbbVie"}
    other = {**OK, "company": "Fivetran", "careers_url": "https://boards.greenhouse.io/fivetran"}
    res = directory.merge([closed, other], path, approved=[other])
    assert res["written"] and "robots.txt" in res["problems"][0] and [e["company"] for e in directory.load(path)] == ["Fivetran"]
    assert not directory.merge([closed, other], path, approved=[closed, other])["ready"]
    assert Board.from_cfg({"ats": "smartrecruiters", "board": "AbbVie"}).ats == "smartrecruiters"          # your own list may have it


def test_a_long_reading_says_how_far_it_is(caplog):
    """One after another the whole directory takes most of an hour, and there was not one line before the end."""
    from accuratejob.ats import Board, BoardRegistry, crawl

    class F:
        def fetch(self, b):
            return []

    def said(boards):
        caplog.clear()
        reg = BoardRegistry(boards)
        with caplog.at_level("INFO"):
            assert len(crawl(reg, F(), [], lambda *a, **k: None)) == len(boards)
        return [r.getMessage() for r in caplog.records]
    lines = said(directory.load())
    n = len(directory.load())
    assert lines[0].startswith(f"Reading the career pages of {n} companies, about ") and 60 <= int(re.search(r"about (\d+)", lines[0]).group(1)) <= 180
    assert lines[1] == f"Read 20 of {n} companies" and len(lines) == 1 + (n - 1) // 20
    assert not said([{"ats": "lever", "board": f"mine{i}"} for i in range(20)])          # a short list of your own needs no lines


def test_a_remark_behind_the_name_stays_out_of_letters(tmp_path):
    """The list writes "Flex（租金支付）" to say which Flex it means. The name goes into letters, so the remark doesn't."""
    assert not [r["company"] for r in directory.load() if re.search(r"[（）\u4e00-\u9fff]", r["company"])]
    said = {"company": "Flex（租金支付）", "careers_url": "https://boards.greenhouse.io/flex", **OK}
    assert directory.entry(said)["company"] == "Flex" and directory.entry({**said, "company": "Allen Institute for AI (Ai2)"})["company"] == "Allen Institute for AI (Ai2)"
    # the same board under the plain name still means the Canadian company, which it isn't
    rows = [{"company": name, "careers_url": "https://jobs.ashbyhq.com/solace", **OK} for name in ("Solace", "Solace（医疗导航）")]
    assert [directory.merge([r], tmp_path / "c.json", dry_run=True)["added"] for r in rows] == [0, 1]
    assert [r["board"] for r in directory.load() if r["company"] == "Flex"] == ["flex", "flex"]          # two companies, one on Ashby and one on Greenhouse


@pytest.mark.parametrize("said,sure", [("确信（德州家居零售（Chip & Joanna），非CMS公司）", True), ("verified (their site (US) links here)", True), ("确信（官网链接（待验证））", False), ("确信（一）（二）", False), ("确信（一（二）", False)])
def test_brackets_inside_the_remark(said, sure):
    row = {"company": "Magnolia", "careers_url": "https://boards.greenhouse.io/magnolia", "confidence": said}
    if sure:
        assert directory.entry(row)["confidence"] == "verified"
    else:
        with pytest.raises(ValueError):
            directory.entry(row)
