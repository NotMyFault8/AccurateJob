import pytest
import yaml

from accuratejob import settings_form as F
from accuratejob.config import ROOT
from accuratejob.ui.api import ApiError, App
from test_ui import root

SHIPPED = (ROOT / "config/settings.yaml").read_text(encoding="utf-8")


def test_only_the_changed_values_change_in_the_file():
    new = F.apply(SHIPPED, {"searches": [{"term": "a: b", "remote": True}], "boards": [{"ats": "greenhouse", "board": "stripe"}],
                            "title_exclude": ["sr.", "#1"], "hours_old": 72})
    old_lines, lines = SHIPPED.splitlines(), new.splitlines()
    comments = [x.split("# ", 1)[1] for x in old_lines if "# " in x]
    assert all(c in new for c in comments)
    assert len(set(old_lines) - set(lines)) == 4 + 3 and yaml.safe_load(new)["discovery"]["searches"] == [{"term": "a: b", "remote": True}]
    again = F.apply(F.apply(new, {"boards": [], "searches": []}), {"boards": [{"ats": "lever", "board": "x"}]})
    assert yaml.safe_load(again)["ats"]["boards"] == [{"ats": "lever", "board": "x"}] and "Add your own, for example" in again


@pytest.mark.parametrize("text", [
    "discovery: {x: 1}\nats:\n  boards:\n  - {ats: lever, board: z}   # hi\n  # tail\n  enabled: true\n",
    "ats:\n  boards:\nfilters: {title_exclude: [a]}\n", "ats:\n  boards:   # n\n    - ats: lever\n      board: z\n",
    "ats: {boards: []}\n", "ats:\n  boards: []", "a: 1\n"])
@pytest.mark.parametrize("change", [{"boards": [{"ats": "lever", "board": "p"}, {"ats": "lever", "board": "q"}]}, {"boards": []},
                                    {"title_exclude": ["b"]}, {"hours_old": 5}, {"include_internships": True}])
def test_other_ways_to_write_the_file(text, change):
    data = yaml.safe_load(F.apply(text, change))
    (name, value), = change.items()
    (section, key), _ = F.FIELDS[name]
    assert data[section][key] == value


def test_a_file_it_cannot_change_safely_is_refused():
    with pytest.raises(F.FormError, match="Config files"):
        F.apply("x: &a [q]\nfilters:\n  title_exclude: *a\n", {"title_exclude": ["b"]})


@pytest.mark.parametrize("form", [
    {"searches": [{"term": " "}]}, {"searches": "x"}, {"sites": ["linkedin"]}, {"hours_old": 0}, {"hours_old": True}, {"max_years_required": None},
    {"title_exclude": "senior"}, {"title_exclude": ["x" * 121]}, {"boards": [{"link": "https://example.com/jobs"}]}, {"boards": [{"ats": "workday"}]},
    {"include_internships": "yes"}, {"paths": "x"}])
def test_bad_input_is_refused(form):
    with pytest.raises(F.FormError):
        F.check(form, {"sites": ["indeed"]})


def test_links_become_companies_and_options_are_kept():
    out = F.check({"boards": [{"link": "https://boards.greenhouse.io/acme/jobs/1"}, {"ats": "greenhouse", "board": "Acme"},
                              {"link": "https://jobs.eu.lever.co/zeta"}],
                   "searches": [{"term": " data  analyst ", "location": "", "remote": False, "results": 5}], "sites": ["linkedin"]},
                  {"sites": ["linkedin"]})
    assert out["boards"] == [{"ats": "greenhouse", "board": "acme"}, {"ats": "lever", "board": "zeta", "region": "eu"}]
    assert out["searches"] == [{"term": "data analyst", "results": 5}] and out["sites"] == ["linkedin"]


def test_interface_saves_the_form(root):
    (root / "config/settings.yaml").write_text(SHIPPED, encoding="utf-8")
    app = App(root, probe_ollama=False)
    try:
        assert app.search_form()["values"]["title_exclude"][0] == "senior"
        out = app.save_search_form({"changes": {"company_blocklist": ["Bad Co"], "max_years_required": 5}})
        assert out["values"]["company_blocklist"] == ["Bad Co"] and (root / out["backup"]).read_text(encoding="utf-8") == SHIPPED
        for bad in ({}, {"changes": {}}, {"changes": {"hours_old": -1}}):
            with pytest.raises(ApiError):
                app.save_search_form(bad)
    finally:
        app.tasks.close()
    demo = App(root, workspace="demo", probe_ollama=False)
    try:
        assert demo.search_form()["readonly"]
        with pytest.raises(ApiError):
            demo.save_search_form({"changes": {"hours_old": 5}})
    finally:
        demo.tasks.close()
