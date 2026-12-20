"""Students-only jobs: filtered for graduates; only a reminder without a graduation date; wording that accepts graduates isn't hit."""
from datetime import date

from accuratejob.config import Settings
from accuratejob.filters import apply_filters, enrolled, student_only
from accuratejob.models import Job

INTERNS_ON = Settings({"filters": {"include_internships": True}})
GRAD = {"education": [{"degree": "BSc", "graduated": "2025-06"}], "relocation": {"rule": "all_canada"}}


def job(desc, title="2027 Summer Data Analyst (8 months)"):
    return Job(id="x", title=title, company="Example Bank", location="Toronto, ON", url="", site="indeed",
               description=desc)


def test_student_only_postings_are_filtered_for_graduates():
    for desc in ["Requirements:\n* Currently enrolled in a business, commerce or engineering program",
                 "* Working towards bachelor’s degree in business, finance, accounting, engineering",
                 "In order to be eligible for these student positions, you must either:\n* Be returning back to school after the work term end-date",
                 "Job Type: Student/Coop (Fixed Term)"]:
        r = apply_filters(job(desc), INTERNS_ON, GRAD)
        assert not r.passed, desc
        assert any("Students only" in x and "2025-06" in x for x in r.reasons)


def test_postings_that_accept_graduates_are_kept():
    for desc in ["Bachelor’s degree completed or currently pursuing a degree in Statistics.",
                 "Recent graduates or students currently enrolled in a related program are welcome.",
                 "You will mentor students and co-op hires on the team.",
                 "Bachelor's degree in Computer Science or equivalent experience."]:
        assert apply_filters(job(desc, "Data Analyst"), Settings({}), GRAD).passed, desc


def test_enrollment_comes_from_dates_or_an_explicit_flag():
    today = date(2026, 12, 18)
    assert enrolled(GRAD, today) == (False, "2025-06")
    assert enrolled({"education": [{"graduated": "2027-04"}]}, today) == (True, "2027-04")
    assert enrolled({"education": [{"degree": "BSc"}]}, today) == (None, "")
    assert enrolled({"education": [{"graduated": "2025-06"}], "target": {"currently_student": True}}, today)[0] is True
    # no graduation date: a reminder, not a filter
    r = apply_filters(job("* Currently enrolled in a business program"), INTERNS_ON,
                      {"education": [{"degree": "BSc"}], "relocation": {"rule": "all_canada"}})
    assert r.passed and any("Students only" in n for n in r.notes)
    assert student_only("Must be a full-time student in a post-secondary program.")


def test_internship_toggle_defaults_off_and_drops_intern_and_coop_jobs():
    student = {"education": [{"graduated": "2027-04"}], "relocation": {"rule": "all_canada"}, "target": {"currently_student": True}}
    for title, desc in [("Data Analyst Intern", "SQL and dashboards."),
                        ("Data Analyst, Co-op (Summer 2027)", "SQL and dashboards."),
                        ("2027 Summer Business Analyst (12 months)", "Job type: Student/Coop (Fixed Term)")]:
        off = apply_filters(job(desc, title), Settings({}), student)
        assert not off.passed and any("Internship / co-op" in r for r in off.reasons), title
        assert apply_filters(job(desc, title), INTERNS_ON, student).passed, title
    # no false hits: International, Internal, Interactive
    for title in ["International Data Analyst", "Internal Audit Analyst", "Interactive Analytics Engineer"]:
        assert apply_filters(job("SQL and dashboards.", title), Settings({}), student).passed, title


def test_ui_toggle_writes_only_that_line(tmp_path):
    import shutil
    from pathlib import Path
    import pytest
    from accuratejob.ui.api import ApiError, App
    root = Path(__file__).resolve().parents[1]
    (tmp_path / "config").mkdir()
    shutil.copy(root / "config/settings.yaml", tmp_path / "config/settings.yaml")
    shutil.copytree(root / "samples", tmp_path / "samples")
    before = (tmp_path / "config/settings.yaml").read_text(encoding="utf-8")
    app = App(tmp_path, probe_ollama=False)
    assert app.internships()["enabled"] is False
    assert app.set_internships({"enabled": True})["enabled"] is True
    after = (tmp_path / "config/settings.yaml").read_text(encoding="utf-8")
    assert app.internships()["enabled"] is True
    changed = [(a, b) for a, b in zip(before.splitlines(), after.splitlines()) if a != b]
    assert len(changed) == 1 and "include_internships: true" in changed[0][1] and "#" in changed[0][1]
    app.set_internships({"enabled": False})
    assert (tmp_path / "config/settings.yaml").read_text(encoding="utf-8") == before
    app.set_workspace("demo")
    with pytest.raises(ApiError):
        app.set_internships({"enabled": False})
