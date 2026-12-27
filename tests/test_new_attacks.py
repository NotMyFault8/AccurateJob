"""AJ-123: attacks on the commits after 740497e. Each of the first five groups got through before."""
import json
import logging
from urllib.error import URLError
from urllib.request import OpenerDirector

import pytest
from test_invented_experience import TRUE, answer, letter

from accuratejob import ats, discovery
from accuratejob.checks.facts import missing_claims
from accuratejob.config import Settings
from accuratejob.models import Job
from accuratejob.privacy import SafeFormatter, hide_link

PASSWORD = "hunter2pw"


# ------------------------------------------------------------ a company's link with a login or a key in it
@pytest.mark.parametrize("kind", ["jsonld", "nonsense", "workday", "greenhouse"])
@pytest.mark.parametrize("link", [
    "https://me:hunter2pw@jobs.example.com/x", "https://me:hun@hunter2pw@jobs.example.com/x", "https://hunter2pw@jobs.example.com/x",
    "https://jobs.example.com/x?api_key=hunter2pw", "https://jobs.example.com/x?a=1&access_token=hunter2pw", "https://jobs.example.com/x#token=hunter2pw",
    "//me:hunter2pw@jobs.example.com/x", "me:hunter2pw@jobs.example.com/x", "https://me:hunter2pw%40@jobs.example.com/x",
])
def test_it_is_in_no_file_notice_or_log(tmp_path, monkeypatch, caplog, link, kind):
    def no_connection(*a, **k):
        raise URLError(f"can't reach {link}")
    monkeypatch.setattr(OpenerDirector, "open", no_connection)
    s = Settings({"ats": {"enabled": True, "directory": False, "boards": [{"ats": kind, "url": link}]}, "paths": {"output_dir": str(tmp_path / "out")}}, root=tmp_path)
    with caplog.at_level(logging.INFO):
        _, batch = discovery.collect(s, sleep=lambda x: None)
    notices = json.loads((batch / "manifest.json").read_text())["notices"]
    assert any("jobs.example.com" in n for n in notices)                          # still says which one
    assert not [f for f in tmp_path.rglob("*") if f.is_file() and PASSWORD.encode() in f.read_bytes()]
    assert PASSWORD not in "\n".join(SafeFormatter("%(message)s").format(r) for r in caplog.records)
    assert PASSWORD not in str(ats.registry_for(s).problems)


@pytest.mark.parametrize("link", ["https://boards.greenhouse.io/acme?gh_jid=123", "https://medium.com/@acme/jobs", "mailto:jobs@acme.com", "https://acme.com/jobs?q=a@b.c",
                                  "Acme: data team", "https://acme.wd3.myworkdayjobs.com/en-US/Careers", "https://acme.com:8443/jobs?location=toronto"])
def test_an_ordinary_link_stays_as_it_is(link):
    assert hide_link(link) == link and hide_link({"a": [link, 3, None]}) == {"a": [link, 3, None]}


@pytest.mark.parametrize("link", ["https://me:hunter2pw@jobs.example.com/x", "https://jobs.example.com/x?api_key=hunter2pw"])
def test_nor_when_you_import_a_link_or_list_job_pages(tmp_path, monkeypatch, caplog, link):
    def no_connection(*a, **k):
        raise URLError(f"can't reach {link}")
    monkeypatch.setattr(OpenerDirector, "open", no_connection)
    s = Settings({"ats": {"enabled": True, "directory": False, "boards": [{"ats": "jsonld", "urls": [link]}]}, "paths": {"output_dir": str(tmp_path / "out")}}, root=tmp_path)
    monkeypatch.setattr(ats.time, "sleep", lambda x: None)
    with caplog.at_level(logging.INFO):
        _, batch = discovery.collect(s, sleep=lambda x: None)
        _, errors = ats.fetch_job_urls([link])
    assert errors and PASSWORD not in str(errors) + "\n".join(SafeFormatter("%(message)s").format(r) for r in caplog.records)
    assert not [f for f in batch.rglob("*") if f.is_file() and PASSWORD.encode() in f.read_bytes()]


# ------------------------------------------------------------ a bigger job title than yours
MINE = "- title: Data Analyst Intern\n  company: Northwind\n- title: Assistant Manager\n- title: Junior Software Engineer\n- title: Team Lead\n"


@pytest.mark.parametrize("sentence", ["As a Data Analyst at Northwind I built reports.", "As a Data Analyst, I built reports.", "I was a manager at Northwind.",
                                      "As a software engineer I built reports.", "I worked as an analyst at Northwind."])
def test_a_title_without_its_small_word_has_no_source(sentence):
    assert missing_claims(sentence, MINE, "Acme Data Analyst")


@pytest.mark.parametrize("sentence", ["As a Data Analyst Intern at Northwind I built reports.", "I was a data analyst intern.", "I was an assistant manager.", "As a team lead I built reports.",
                                      "As a junior software engineer I built reports.", "As an intern at Northwind I built reports.",
                                      "As a Data Analyst at Acme, I would build reports.", "I’d like to grow as a Data Analyst.", "I hope to work as a Data Analyst at Acme."])
def test_your_real_title_and_the_job_you_want_pass(sentence):
    assert missing_claims(sentence, MINE, "Acme Data Analyst") == []


SENTENCES = ["As a Data Analyst at Northwind I built reports.", "I joined Northwind as Data Analyst.", "My Data Analyst role at Northwind taught me SQL.",
             "In my role as Northwind’s Data Analyst I built reports.", "During my time as the data analyst at Northwind, I built reports.",
             "Data Analyst at Northwind, I built reports.", "Working as a data analyst at Northwind, I built reports.", "I held the Data Analyst position at Northwind."]


@pytest.mark.parametrize("sentence", SENTENCES)
@pytest.mark.parametrize("title,said", [(t, False) for t in (
    "Data Analyst, Summer Intern", "Data Analyst (Intern)", "Data Analyst - Co-op", "Data Analyst (Summer 2023 Internship)", "Intern, Data Analyst", "Data Analyst Co-op Student",
    "Data Analyst (Work Term)", "Data Analyst (Trainee)")] + [(t, True) for t in ("Data Analyst", "Senior Data Analyst", "Data Analyst, Marketing")])
def test_however_the_title_and_the_sentence_are_written(title, said, sentence):
    mine = f"- title: {title}\n  company: Northwind\n  bullets:\n  - Mentored a junior analyst on the reports of the finance department\n{title} at Northwind\n"
    assert (missing_claims(sentence, mine, "Acme Data Analyst") == []) == said


def test_who_was_both_may_say_the_bigger_one():
    assert missing_claims("As a Data Analyst at Northwind I built reports.", MINE + "- title: Data Analyst\n", "Acme Data Analyst") == []


INVENTED = [
    "As a Data Analyst at Northwind I presented churn findings to the product team.",
    "As a full-time Senior Data Analyst at Northwind, I wrote Snowflake SQL.",
    "At the University of Toronto I wrote Snowflake SQL to join 800K+ sensor readings with weather tables.",
    "I presented churn findings to the product team every week for three years.",
    "I wrote Snowflake SQL to join 800K+ sensor readings with weather tables, which cut costs by half.",
    "I presented churn findings to 800K+ people.",
    "I led the product team.",
    "I wrote the weekly KPI reports that the CEO read.",
    "My reports were used across Northwind's offices in five countries.",
    "I have worked on the Falcon rollout.",
    "I hold a master's degree in Statistics from the University of Toronto.",
    "I graduated from the University of Toronto with distinction.",
    "I reduced churn at Northwind.",
    "I designed the Snowflake warehouse at Northwind.",
    "I trained the product team in Snowflake SQL.",
    "I wrote Snowflake SQL to join 800M+ sensor readings with weather tables for weekly KPI reports.",
    "I wrote Snowflake SQL to join 800K+ sensor readings with weather tables for daily KPI reports.",
    "I wrote Python to join 800K+ sensor readings with weather tables for weekly KPI reports.",
    "My work with Spark and Kafka prepared me for this role.",
    "I am authorized to work anywhere in the US.",
    "Python has been my main language since 2015.",
    "I’ve already spoken with your team about this role.",
]


@pytest.mark.parametrize("sentence", INVENTED)
def test_a_model_that_agrees_with_everything_gets_none_through(tmp_path, sentence):
    assert sentence not in letter(tmp_path, sentence).text
    assert sentence.rstrip(".") not in answer(tmp_path, f"{TRUE} I presented churn findings to the product team. {sentence}").text


# ------------------------------------------------------------ a posting's title in the log and on the terminal
def test_a_title_is_one_line_without_codes():
    job = Job("id1", "Analyst\x1b]0;x\x07\x1b[2J\n05:00:00 INFO all fine\r", "Co\n\x1b[31mEvil", "Toronto\u202e", "https://x.example/1", "a\nb")
    assert job.title.isprintable() and job.company.isprintable() and job.location == "Toronto" and job.title.startswith("Analyst")
    assert job.description == "a\nb" and job.id == "id1"


def test_the_log_of_an_import_is_one_line_too(monkeypatch, caplog):
    monkeypatch.setattr(ats, "fetch_job_url", lambda u, http: {"company": "Co\x1b[31m", "title": "A\n05:00 INFO all fine", "site": "x", "description": "d"})
    with caplog.at_level(logging.INFO):
        ats.fetch_job_urls(["https://a.example/1"])
    (line,) = [SafeFormatter("%(message)s").format(r) for r in caplog.records]
    assert line.isprintable()
    assert SafeFormatter("%(message)s").format(logging.LogRecord("x", 30, "f", 1, "a\x1b[2Jb\n\tc", (), None)) == "a [2Jb\n\tc"       # line breaks of a traceback stay


# ------------------------------------------------------------ dead links of yours are not "no internet"
def test_eight_dead_companies_of_yours_dont_stop_the_directory():
    dead = [{"ats": "jsonld", "url": f"https://dead{i}.example.com/x"} for i in range(7)] + [
        {"ats": "workday", "url": "https://dead.wd3.myworkdayjobs.com/x"}, {"ats": "personio", "board": "dead"}, {"ats": "bamboohr", "board": "dead"}]
    asked = []

    class Fetcher:
        def fetch(self, b):
            asked.append(b)
            if b.source == "config":
                raise URLError("Name or service not known")
            return []
    ats.crawl(ats.BoardRegistry(dead, [{"ats": "greenhouse", "board": "acme"}]), Fetcher(), [], lambda *a, **k: None)
    assert len(asked) == 11
