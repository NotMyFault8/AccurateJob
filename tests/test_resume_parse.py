"""Resume parsing: regression tests for common real layouts (all offline).

Sam Example is fictional; the layout imitates PDFs exported from common single-column LaTeX / Word resumes:
company + dates on one line, title + location on the next; section names with qualifiers; link text after project names;
bullets broken over lines with continuations starting in capitals or digits; brackets in skills; dates in months 10–12.
"""

from __future__ import annotations

import pytest

from accuratejob.resume_parse import (_date_in, extract_text, normalize, parse_resume, rule_parse, split_skills,
                                   structure_warnings, verify, ym)
from test_ui import _pdf

LINES = [
    "SAM EXAMPLE",
    "Ottawa, ON 613 555 0199 sam.example@example.com linkedin.com/in/sam-example github.com/samexample",
    "SUMMARY",
    "Geography graduate seeking data engineering roles.",
    "EDUCATION",
    "Example University | Bachelor of Arts Sep 2018 - Jun 2022",
    "Major: Geography (Applied); Minor: Economics",
    "TECHNICAL SKILLS",
    "Languages: Python, SQL (PostgreSQL, Snowflake), R",
    "Deployment & MLOps: Docker, GitHub Actions (CI/CD), ETL/ELT, model versioning",
    "EXPERIENCE",
    "Northwind Analytics Nov 2025 - Present",
    "Data Engineering Intern Ottawa, ON",
    "- Migrated nightly jobs from cron to Apache Airflow with retries, alerting and documented backfills for the Finance",
    "Operations Dashboard.",
    "- Joined 700K+ readings across 4 station tables in Snowflake for the weekly energy review.",
    "Example Health Jan 2024 - Dec 2024",
    "Research Assistant Remote (Ottawa, ON)",
    "- Cleaned survey data in R and flagged duplicate respondent records for the study team.",
    "SELECTED ENGINEERING PROJECTS",
    "Library Loan Forecaster GitHub project",
    "Python, Apache Airflow, PostgreSQL, Docker",
    "- Built an Airflow pipeline that loads 90K loan records into PostgreSQL with nightly alerts, retries and",
    "nightly backup tests.",
    "- Digitized opening hours and holiday calendars from three public archives for every branch, producing a",
    "2,400-row table with weekday columns kept apart from holidays.",
    "- Compared seasonal averages against gradient boosting for each branch using mean absolute error on the last year",
    "Survey Quality Checker GitHub project",
    "Python, pandas",
    "- Flagged straight-lining and speeders in 3 survey waves.",
]
WRAPPED = [
    "Migrated nightly jobs from cron to Apache Airflow with retries, alerting and documented backfills for the Finance "
    "Operations Dashboard.",
    "Built an Airflow pipeline that loads 90K loan records into PostgreSQL with nightly alerts, retries and "
    "nightly backup tests.",
    "Digitized opening hours and holiday calendars from three public archives for every branch, producing a "
    "2,400-row table with weekday columns kept apart from holidays.",
]


def test_month_names_map_to_the_right_month():
    # The month table once had an extra 'sept', shifting months 10–12 by one: Oct → 11, Dec → '13' (which then raised re.error in the check)
    assert [ym(f"{m} 2025") for m in ("Sep", "Sept", "September", "Oct", "Nov", "Dec")] == \
           ["2025-09", "2025-09", "2025-09", "2025-10", "2025-11", "2025-12"]
    assert _date_in("2025-12", "Jan 2024 - Dec 2025") and not _date_in("2025-11", "Jan 2024 - Dec 2025")
    assert _date_in("2024-09", "Sept 2024 – May 2025") and not _date_in("2025-13", "Dec 2025")


def test_skills_split_respects_parentheses_and_short_acronyms():
    assert split_skills("Languages: Python, SQL (PostgreSQL, Snowflake), R") == ["Python", "SQL", "PostgreSQL", "Snowflake", "R"]
    assert split_skills("GitHub Actions (CI/CD), ETL/ELT, TCP/IP") == ["GitHub Actions", "CI/CD", "ETL", "ELT", "TCP/IP"]


def test_pdf_layout_rules_put_every_field_in_the_right_place():
    pytest.importorskip("pypdf")
    data = _pdf(LINES)
    text = extract_text(data, "resume.pdf")
    for b in WRAPPED:                                  # continuation lines starting with capitals / digits are rejoined too
        assert "- " + b in text.split("\n")
    res = parse_resume(data, "resume.pdf")
    d = res["draft"]
    assert res["summary"]["missing"] == 0 and res["warnings"] == []
    assert d["basics"]["first_name"] == "Sam" and d["basics"]["last_name"] == "Example"
    assert (d["basics"]["city"], d["basics"]["province"]) == ("Ottawa", "ON")
    assert d["education"] == [{"school": "Example University", "degree": "Bachelor of Arts",
                                "major": "Geography (Applied)", "graduated": "2022-06"}]
    exp = [(e["title"], e["company"], e["location"], e["start"], e["end"], len(e["bullets"])) for e in d["experience"]]
    assert exp == [("Data Engineering Intern", "Northwind Analytics", "Ottawa, ON", "2025-11", "present", 2),
                   ("Research Assistant", "Example Health", "Remote (Ottawa, ON)", "2024-01", "2024-12", 1)]
    # the heading 'SELECTED ENGINEERING PROJECTS' is recognized; the link text 'GitHub project' is removed;
    # a project name right after a long bullet without a period isn't merged into the bullet
    assert [(p["name"], len(p["bullets"])) for p in d["projects"]] == [("Library Loan Forecaster", 3),
                                                                       ("Survey Quality Checker", 1)]
    assert {"SQL", "PostgreSQL", "Snowflake", "R", "CI/CD", "ETL", "ELT"} <= set(d["skills"])


def test_txt_resume_does_not_merge_by_line_width():
    # each line of plain text / DOCX is a paragraph; joining by line width is only for PDF
    text = normalize("EXPERIENCE\n- " + "x" * 120 + " done\nNext Company Name Here", wrapped=False)
    assert text.split("\n")[-1] == "Next Company Name Here"


def test_model_output_is_normalized_and_gaps_filled_from_rules():
    pytest.importorskip("pypdf")

    class FakeLLM:                                     # imitates what the local model really outputs
        def complete_json(self, *a, **k):
            return {"basics": {"first_name": "SAM", "last_name": "EXAMPLE", "email": "sam.example@example.com",
                               "linkedin": "linkedin.com/in/sam-example"},
                    "education": [{"school": "Example University", "degree": "Bachelor of Arts",
                                   "graduated": "Jun 2022"}],
                    "experience": [{"title": "Data Engineering Intern", "company": "Northwind Analytics",
                                    "start": "Nov 2025", "end": "Present", "bullets": [WRAPPED[0]]},
                                   {"title": "Research Assistant", "company": "Example Health", "start": "Jan 2024",
                                    "end": "Dec 2024", "bullets": []}],
                    "projects": [{"name": "Library Loan Forecaster", "bullets": WRAPPED[1:]}],
                    "skills": ["Languages: Python, SQL (PostgreSQL, Snowflake), R", "Go"]}

    res = parse_resume(_pdf(LINES), "resume.pdf", FakeLLM())
    d = res["draft"]
    assert res["method"] == "local_model"
    assert (d["basics"]["first_name"], d["basics"]["last_name"]) == ("Sam", "Example")
    assert d["basics"]["linkedin"] == "https://linkedin.com/in/sam-example"
    assert d["education"][0]["graduated"] == "2022-06" and d["education"][0]["major"] == "Geography (Applied)"
    assert [(e["location"], e["end"]) for e in d["experience"]] == [("Ottawa, ON", "present"),
                                                                    ("Remote (Ottawa, ON)", "2024-12")]
    by = {c["path"]: c["status"] for c in res["checks"]}
    assert by["experience[1].end"] == "verbatim"       # Dec 2024 no longer becomes '2024-13'
    assert by["skills.R"] == "verbatim" and by["skills.Go"] == "missing"     # whole-word match: 'Go' can't pass because of "go" inside another word
    assert res["warnings"] == ["Role “Example Health” has no bullets"]


def test_structure_warnings_flag_misplaced_fields():
    bad = {"experience": [{"title": "Northwind Analytics", "company": "Data Analyst Intern", "start": "2026-05",
                           "bullets": ["x"]},
                          {"title": "SELECTED ENGINEERING PROJECTS", "company": "Some Project", "bullets": ["y"]}],
           "projects": [{"name": "2,400-row table with weekday columns kept apart from holidays.", "bullets": ["z"]}],
           "education": [{"school": "Bachelor of Arts", "graduated": "2022-06"}], "skills": ["Python"]}
    w = structure_warnings(bad)
    assert any("swapped" in x for x in w) and any("section heading" in x for x in w)
    assert any("line break" in x for x in w) and any("looks like a degree" in x for x in w)
    assert structure_warnings(rule_parse(normalize("\n".join(LINES), wrapped=True))) == []


def test_verify_never_crashes_on_odd_model_dates():
    d, checks = verify({"basics": {}, "experience": [{"title": "A", "company": "B", "start": "2025-13", "end": "Smarch 2025",
                                                       "bullets": []}], "education": [], "projects": [], "skills": []},
                       "A B 2025")
    by = {c["path"]: c["status"] for c in checks}
    assert d["experience"][0]["start"] == "2025"          # an invalid month falls back to the year without raising
    assert by["experience[0].start"] == "verbatim" and by["experience[0].end"] == "missing"   # March isn't in the source


def test_date_checks_reject_partial_words_and_long_numbers():
    assert not _date_in("2024-03", "Marketing 2024")
    assert not _date_in("2024", "120241")
    assert _date_in("2024-03", "March 2024")


def test_same_employer_multiple_roles_keep_separate_dates():
    from accuratejob.resume_parse import _fill_from_rules
    rules = {"experience": [{"company": "Acme", "title": "Intern", "start": "2023"},
                            {"company": "Acme", "title": "Analyst", "start": "2024"}]}
    draft = {"experience": [{"company": "Acme", "title": "Analyst"}, {"company": "Acme"}]}
    _fill_from_rules(draft, rules)
    assert draft["experience"][0]["start"] == "2024"
    assert "start" not in draft["experience"][1]


def test_chinese_and_english_section_headings():
    from accuratejob.resume_parse import _is_heading
    for name, headings in {"education": ["Education", "Academic Background", "教育", "学历", "教育背景："],
                           "skills": ["Skills", "Technical Skills", "技能"], "projects": ["Projects", "项目", "项目经历"],
                           "experience": ["Work Experience", "工作经历", "实习经历"]}.items():
        assert [_is_heading(h) for h in headings] == [name] * len(headings)


def test_resume_with_chinese_headings_keeps_education_and_skills():
    from accuratejob.resume_parse import parse_resume
    text = ("Sam Example\nsam@example.com\n\n教育\nUniversity of Toronto\nBSc Statistics, 2025\n\n"
            "工作经历\nData Analyst, Acme\nJan 2024 - Present\n- Built weekly SQL reports for the sales team\n\n技能\nPython, SQL, Tableau\n")
    d = parse_resume(text.encode(), "cv.txt")["draft"]
    assert "Toronto" in d["education"][0]["school"] and len(d["skills"]) == 3


def test_docx_tabs_and_hyphens_between_runs_are_kept():
    import io
    import zipfile
    from accuratejob.resume_parse import extract_text
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        z.writestr("word/document.xml", "<w:document><w:p><w:r><w:t>Acme Analytics Incorporated</w:t><w:tab/><w:t>2024</w:t></w:r></w:p>"
                   "<w:p><w:r><w:t>A co</w:t><w:noBreakHyphen/><w:t>op placement</w:t></w:r></w:p></w:document>")
    assert extract_text(buf.getvalue(), "cv.docx") == "Acme Analytics Incorporated 2024\nA co-op placement"
