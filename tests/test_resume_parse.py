"""简历解析：真实简历常见排版的回归测试（全部离线）。

人物 Sam Example 是虚构的；排版仿照常见的单栏 LaTeX / Word 简历导出的 PDF：
公司 + 日期一行、职位 + 地点一行；节标题带限定词；项目名后跟链接文字；
bullet 被 PDF 断成多行且续行以大写或数字开头；技能里有括号；日期在 10–12 月。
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
    # 以前月份表里多了 'sept'，10–12 月整体错一位：Oct → 11，Dec → '13'（随后在核对里抛 re.error）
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
    for b in WRAPPED:                                  # 大写 / 数字开头的续行也接回去了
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
    # 节标题 'SELECTED ENGINEERING PROJECTS' 被认出来；链接文字 'GitHub project' 去掉；
    # 没有句号的长 bullet 后面紧跟项目名，项目名不会被并进 bullet
    assert [(p["name"], len(p["bullets"])) for p in d["projects"]] == [("Library Loan Forecaster", 3),
                                                                       ("Survey Quality Checker", 1)]
    assert {"SQL", "PostgreSQL", "Snowflake", "R", "CI/CD", "ETL", "ELT"} <= set(d["skills"])


def test_txt_resume_does_not_merge_by_line_width():
    # 纯文本 / DOCX 的每一行就是一段，按行宽拼接只用于 PDF
    text = normalize("EXPERIENCE\n- " + "x" * 120 + " done\nNext Company Name Here", wrapped=False)
    assert text.split("\n")[-1] == "Next Company Name Here"


def test_model_output_is_normalized_and_gaps_filled_from_rules():
    pytest.importorskip("pypdf")

    class FakeLLM:                                     # 模拟本地模型的真实输出习惯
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
    assert by["experience[1].end"] == "verbatim"       # Dec 2024 不再变成 '2024-13'
    assert by["skills.R"] == "verbatim" and by["skills.Go"] == "missing"     # 整词匹配：'Go' 不能靠别的词里的 go 过关
    assert res["warnings"] == ["经历「Example Health」没有 bullet"]


def test_structure_warnings_flag_misplaced_fields():
    bad = {"experience": [{"title": "Northwind Analytics", "company": "Data Analyst Intern", "start": "2026-05",
                           "bullets": ["x"]},
                          {"title": "SELECTED ENGINEERING PROJECTS", "company": "Some Project", "bullets": ["y"]}],
           "projects": [{"name": "2,400-row table with weekday columns kept apart from holidays.", "bullets": ["z"]}],
           "education": [{"school": "Bachelor of Arts", "graduated": "2022-06"}], "skills": ["Python"]}
    w = structure_warnings(bad)
    assert any("填反" in x for x in w) and any("节标题" in x for x in w)
    assert any("断行" in x for x in w) and any("像学位" in x for x in w)
    assert structure_warnings(rule_parse(normalize("\n".join(LINES), wrapped=True))) == []


def test_verify_never_crashes_on_odd_model_dates():
    d, checks = verify({"basics": {}, "experience": [{"title": "A", "company": "B", "start": "2025-13", "end": "Smarch 2025",
                                                       "bullets": []}], "education": [], "projects": [], "skills": []},
                       "A B 2025")
    by = {c["path"]: c["status"] for c in checks}
    assert d["experience"][0]["start"] == "2025"          # 无效月份退回到年份，不抛异常
    assert by["experience[0].start"] == "verbatim" and by["experience[0].end"] == "missing"   # 原文里没有 3 月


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
