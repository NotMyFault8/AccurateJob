import pytest
import yaml

from accuratejob import settings_form as F
from accuratejob.config import ROOT
from accuratejob.ui.api import ApiError, App
from test_ui import root

SHIPPED = (ROOT / "config/settings.yaml").read_text(encoding="utf-8")


def test_only_the_changed_values_change_in_the_file():
    new = F.apply(SHIPPED, {"title_keywords": ["a: b"], "boards": [{"ats": "greenhouse", "board": "stripe"}],
                            "title_exclude": ["sr.", "#1"], "max_years_required": 7})
    old_lines, lines = SHIPPED.splitlines(), new.splitlines()
    comments = [x.split("# ", 1)[1] for x in old_lines if "# " in x]
    assert all(c in new for c in comments)
    assert len(set(old_lines) - set(lines)) == 4 and yaml.safe_load(new)["ats"]["title_keywords"] == ["a: b"]
    again = F.apply(F.apply(new, {"boards": []}), {"boards": [{"ats": "lever", "board": "x"}]})
    assert yaml.safe_load(again)["ats"]["boards"] == [{"ats": "lever", "board": "x"}] and "Add your own, for example" in again


@pytest.mark.parametrize("text", [
    "discovery: {x: 1}\nats:\n  boards:\n  - {ats: lever, board: z}   # hi\n  # tail\n  enabled: true\n",
    "ats:\n  boards:\nfilters: {title_exclude: [a]}\n", "ats:\n  boards:   # n\n    - ats: lever\n      board: z\n",
    "ats: {boards: []}\n", "ats:\n  boards: []", "a: 1\n"])
@pytest.mark.parametrize("change", [{"boards": [{"ats": "lever", "board": "p"}, {"ats": "lever", "board": "q"}]}, {"boards": []},
                                    {"title_exclude": ["b"]}, {"max_years_required": 5}, {"include_internships": True}])
def test_other_ways_to_write_the_file(text, change):
    data = yaml.safe_load(F.apply(text, change))
    (name, value), = change.items()
    (section, key), _ = F.FIELDS[name]
    assert data[section][key] == value


def test_a_file_it_cannot_change_safely_is_refused():
    with pytest.raises(F.FormError, match="Config files"):
        F.apply("x: &a [q]\nfilters:\n  title_exclude: *a\n", {"title_exclude": ["b"]})


@pytest.mark.parametrize("form", [
    {"searches": [{"term": "x"}]}, {"sites": ["linkedin"]}, {"max_years_required": -1}, {"max_years_required": True}, {"max_years_required": None},
    {"boards": [{"ats": "jsonld", "url": "https://www.linkedin.com/jobs"}]}, {"boards": [{"link": "https://ca.indeed.com/viewjob?jk=1"}]},
    {"title_exclude": "senior"}, {"title_exclude": ["x" * 121]}, {"boards": [{"link": "https://example.com/jobs"}]}, {"boards": [{"ats": "workday"}]},
    {"include_internships": "yes"}, {"paths": "x"}])
def test_bad_input_is_refused(form):
    with pytest.raises(F.FormError):
        F.check(form)


def test_links_become_companies_and_options_are_kept():
    out = F.check({"boards": [{"link": "https://boards.greenhouse.io/acme/jobs/1"}, {"ats": "greenhouse", "board": "Acme"},
                              {"link": "https://jobs.eu.lever.co/zeta"}], "title_keywords": [" data  analyst ", ""]})
    assert out["boards"] == [{"ats": "greenhouse", "board": "acme"}, {"ats": "lever", "board": "zeta", "region": "eu"}]
    assert out["title_keywords"] == ["data analyst"]


def test_interface_saves_the_form(root):
    (root / "config/settings.yaml").write_text(SHIPPED, encoding="utf-8")
    app = App(root, probe_ollama=False)
    try:
        assert app.search_form()["values"]["title_exclude"][0] == "senior"
        out = app.save_search_form({"changes": {"company_blocklist": ["Bad Co"], "max_years_required": 5}})
        assert out["values"]["company_blocklist"] == ["Bad Co"] and (root / out["backup"]).read_text(encoding="utf-8") == SHIPPED
        for bad in ({}, {"changes": {}}, {"changes": {"max_years_required": -1}}):
            with pytest.raises(ApiError):
                app.save_search_form(bad)
    finally:
        app.tasks.close()
    demo = App(root, workspace="demo", probe_ollama=False)
    try:
        assert demo.search_form()["readonly"]
        with pytest.raises(ApiError):
            demo.save_search_form({"changes": {"max_years_required": 5}})
    finally:
        demo.tasks.close()
