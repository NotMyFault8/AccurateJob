"""What the AJ-249 review of 00333bb found: each case failed there, or guards what a repair must not break. No network, no model."""
import csv
import json
from pathlib import Path

import pytest
from test_aj200_app import letter_for
from test_aj200_facts import delivered
from test_aj207_sites import GOOD, Clock, Transport, eightfold, saved
from test_aj212 import CHECKERS, P, checked_by, holds
from test_aj227 import greenhouse, row
from test_eligibility import experience, look
from test_extensions import fetch
from test_invented_experience import BASE, JOB, OWN, PROFILE, TRUE, answer, letter, model

from accuratejob import ats, directory
from accuratejob.employer import settle
from accuratejob.models import ApplicationPackage, FilterResult, MatchReport
from accuratejob.report import write_package


def table(name):
    with (Path(__file__).parents[1] / "frozen_benchmark" / name).open(encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


# ---------------------------------------------------------------- years of experience: the 48 new replays of the review. Its other 94 are in test_aj235.py
REPLAYS = [(r["id"], r["text"].replace("\\n", "\n"), r["acceptable"].split("|"), tuple(int(r[k]) if r[k] else None for k in ("required", "uncertain"))) for r in table("aj249_filters.csv")]


@pytest.mark.parametrize("n,text,fine,years", REPLAYS, ids=[r[0] for r in REPLAYS])
def test_the_replays_of_the_review(n, text, fine, years):
    assert len(REPLAYS) == 48 and look(text)[1] in fine and experience(text) == years


M = "Minimum 6 years of experience. "
G = M + "We welcome new graduates to our internship program. "


@pytest.mark.parametrize("fine,text", [
    ("note", M + 'This requirement may be automatically waived for graduates.'),
    ("note", M + 'This requirement can in some cases be waived for applicants with a degree.'),
    ("note", M + 'This requirement is, in general, waived for graduates.'),
    ("note", M + 'We automatically waive this requirement for applicants with a degree.'),
    ("note", M + 'We usually waive this requirement for graduates.'),
    ("note", M + 'We will gladly waive the requirement altogether for graduates.'),
    ("note", M + 'Applicants with a degree are automatically exempt from this requirement.'),
    ("note", M + 'Applicants with a degree are fully exempt from this requirement.'),
    ("note", M + 'Degree holders are exempt entirely from this requirement.'),
    ("note", M + 'A degree automatically waives this requirement.'),
    ("note", M + "A bachelor's degree fully replaces this requirement."),
    ("note", M + 'Applicants with a degree do not generally need to meet this requirement.'),
    ("note", M + 'Applicants with a degree need not meet this minimum requirement.'),
    ("note", M + 'Applicants with a degree need not meet the minimum experience requirement.'),
    ("note", M + 'Applicants with a degree need not meet the minimum years of experience.'),
    ("note", M + 'Applicants with a degree need not meet this requirement in full.'),
    ("note", M + 'Applicants with a degree need not have this experience.'),
    ("note", M + 'This requirement is completely waived for graduates.'),
    ("note", M + 'The experience requirement is entirely waived for graduates.'),
    ("note", M + 'This requirement does not normally apply to graduates.'),
    ("note", M + 'The requirement is reduced in full for degree holders.'),
    ("note", M + 'We have waived this requirement completely for graduates.'),
    ("note", M + 'We welcome new graduates to submit their applications online via our careers page.'),
    ("note", M + 'We welcome new graduates to submit a resume through our website.'),
    ("note", M + 'We welcome new graduates to send their resume by e-mail.'),
    ("note", M + 'We welcome new graduates to apply quickly and easily through our website.'),
    ("note", M + 'We welcome new graduates to apply directly online.'),
    ("note", M + 'We welcome new graduates to apply via our careers page for this internship position and this role.'),
    ("note", M + 'New graduates are welcome to apply via our careers page.'),
    ("drop", M + 'This requirement is never waived.'),
    ("drop", M + 'This requirement is generally not waived.'),
    ("drop", M + 'This requirement cannot be automatically waived.'),
    ("drop", M + 'We do not usually waive this requirement.'),
    ("drop", M + 'We never waive this requirement entirely.'),
    ("drop", M + 'Applicants with a degree are not automatically exempt from this requirement.'),
    ("drop", M + 'A degree does not automatically waive this requirement.'),
    ("drop", M + 'A degree entirely waives the application fee.'),
    ("drop", M + 'We waive the application fee entirely for graduates.'),
    ("drop", M + 'We automatically waive the written test for graduates.'),
    ("drop", M + 'Graduates are fully exempt from the dress code.'),
    ("drop", M + 'This minimum GPA requirement is waived entirely for graduates.'),
    ("drop", M + 'Applicants with a degree need not meet the minimum age.'),
    ("drop", M + 'Applicants with a degree need not meet the minimum language requirement.'),
    ("drop", M + 'Applicants with a degree need not meet the minimum height.'),
    ("drop", M + 'Applicants with a degree need not meet the minimum credit score.'),
    ("drop", M + 'Applicants with a degree need not meet the minimum age requirement of 18 years.'),
    ("drop", M + 'Applicants with a degree need not meet the minimum wage threshold.'),
    ("drop", M + 'Applicants with a degree need not meet this minimum order quantity.'),
    ("drop", M + 'Degree holders are not required to meet the minimum travel requirement.'),
    ("drop", M + 'The degree requirement is automatically waived for veterans.'),
    ("drop", M + 'We welcome new graduates to submit applications via our careers page for internships.'),
    ("drop", M + 'We welcome new graduates to submit applications for our summer internships via our careers page.'),
    ("drop", M + 'We welcome new graduates to apply directly online via our careers page for internships.'),
    ("drop", M + 'We welcome new graduates to apply online for internships.'),
    ("drop", M + 'We welcome new graduates to apply for internships.'),
    ("drop", M + 'New graduates are welcome to apply for internships only.'),
    ("drop", M + 'We welcome new graduates to apply to co-ops.'),
    ("drop", M + 'We welcome new graduates to submit applications to our talent network.'),
    ("drop", M + 'We welcome new graduates to submit applications via our careers page for other openings.'),
    ("note", G + 'This role is part of our internship program.'),
    ("note", G + 'This role is part of our paid summer internship program.'),
    ("note", G + 'This role is part of the same paid internship program.'),
    ("note", G + 'This role is one of our internships.'),
    ("note", G + 'This role is one of our summer internships.'),
    ("note", G + 'This position is part of our internship program and starts in May.'),
    ("note", G + 'This role is part of that program.'),
    ("note", G + 'This role is part of our graduate internship program for analysts.'),
    ("drop", G + 'This role is part of our finance program.'),
    ("drop", G + 'This role is part of our finance program management team.'),
    ("drop", G + 'This role is part of our program office.'),
    ("drop", G + 'This role is part of our program delivery group.'),
    ("drop", G + 'This role is part of our internship program management team.'),
    ("drop", G + 'This role is part of our leadership program.'),
    ("drop", G + 'This role is part of our finance rotation.'),
    ("drop", G + 'This role is part of our loyalty program team.'),
    ("drop", G + 'This role is not part of our internship program.'),
    ("drop", G + 'This role is separate from our internship program.'),
    ("note", 'Analyst I: 1–2 yrs. Analyst II would need 6+ years of experience.'),
    ("note", 'Analyst I: 1–2 yrs. Analyst II will require 6+ years of experience.'),
    ("note", 'Analyst I: 1–2 yrs. Analyst II typically needs 6+ years of experience.'),
    ("note", 'Analyst I: 1–2 years. Analyst II will need 6+ years of experience.'),
    ("note", 'Junior Analyst: 1-2 yrs. Senior Analyst will need 6+ years of experience.'),
    ("note", 'Analyst I: 1–2 yrs. Analyst II candidates will need 6+ years of experience.'),
    ("keep|note", '5 years of experience and ideally a degree will both be a plus.'),
    ("keep|note", '5 years of experience and ideally a degree would each be a bonus.'),
    ("keep|note", '5 years of experience and preferably a degree would all be nice to have.'),
    ("keep|note", 'At least 5 years of experience with SQL and strong Python skills are a plus.'),
    ("keep|note", 'At least 5 years of experience with SQL and advanced Python would be a plus.'),
    ("keep|note", 'At least 5 years of experience in SQL and good Excel skills would be nice to have.'),
    ("keep|note", 'Candidates with at least 5 years of experience receive an extra week of vacation.'),
    ("keep|note", 'Candidates with at least 5 years of experience receive five extra days of paid leave.'),
    ("keep|note", 'Candidates with 5+ years of experience are eligible for additional paid time off.'),
    ("keep|note", 'Employees with at least 5 years of experience get an extra day off.'),
    ("keep|note", 'Candidates with at least 5 years of experience get additional benefits.'),
    ("keep|note", 'Candidates with at least 5 years of experience receive a signing bonus.'),
    ("keep|note", 'Candidates with at least 5 years of experience qualify for a larger signing bonus.'),
    ("keep|note", 'At least 5 years of experience to qualify for a signing bonus.'),
    ("keep|note", 'At least 5 years of experience is needed to receive the signing bonus.'),
    ("drop", 'You must have at least 5 years of experience to be considered for this role and receive a signing bonus.'),
    ("drop", 'You must have at least 5 years of experience to qualify for the Data Analyst position and earn a bonus.'),
    ("drop", 'You must have at least 5 years of experience to be eligible to apply and to receive a signing bonus.'),
    ("drop", 'Applicants must have at least 5 years of experience to qualify for this opening and get stock options.'),
    ("drop", 'At least 5 years of experience to qualify for this position with a higher starting salary.'),
    ("drop", 'At least 5 years of experience required to be hired and receive a signing bonus.'),
    ("drop", 'Candidates need at least 5 years of experience to apply and receive an extra week of paid vacation.'),
    ("drop", 'You must have 5 years of experience. We offer an extra week of paid vacation.'),
    ("drop", 'Required: 5 years of experience with SQL and advanced Python skills would be a plus.'),
    ("drop", 'At least 5 years of experience with SQL is required and advanced Python skills would be a plus.'),
    ("drop", 'Must have 5 years of experience with SQL and strong Python skills are a plus.'),
    ("note", M + 'Degree holders may have this requirement waived entirely.'),
    ("note", M + 'This requirement will automatically be lifted for candidates with a degree.'),
    ("note", M + "Applicants holding a bachelor's degree are not bound by this requirement."),
    ("note", M + 'We are happy to waive this requirement completely for new graduates.'),
    ("note", M + 'A relevant degree can fully substitute for this requirement.'),
    ("note", M + 'The above experience requirement is waived, without exception, for graduates.'),
    ("note", M + 'We welcome new graduates to submit an application by e-mail.'),
    ("note", M + 'We welcome recent graduates to send in their applications through our portal.'),
    ("note", M + 'We welcome new graduates to our rotational program. This job is part of the same two-year rotational program.'),
    ("note", M + 'We welcome new graduates to our co-op program. This position is part of the winter co-op program.'),
    ("drop", M + 'Applicants with a degree need not meet the minimum notice period.'),
    ("drop", M + 'Applicants with a degree need not complete the minimum assessment score.'),
    ("drop", M + 'Degree holders do not need to meet the minimum attendance requirement.'),
    ("drop", M + 'Applicants with a degree need not meet the minimum weight requirement.'),
    ("drop", M + 'We waive the relocation requirement entirely for graduates.'),
    ("drop", M + 'The minimum GPA is automatically waived for graduates.'),
    ("drop", M + 'We welcome new graduates to submit resumes for internships.'),
    ("drop", M + 'We welcome new graduates to apply via our website for co-op positions.'),
    ("drop", M + 'We welcome new graduates to our internship program. This role is part of our partner program.'),
    ("drop", M + 'We welcome new graduates to our internship program. This role supports our internship program.'),
    ("drop", M + 'We welcome new graduates to our internship program. This role manages our internship program.'),
    ("drop", 'You need at least 5 years of experience to be eligible for this position, which comes with a signing bonus.'),
    ("drop", 'You must have 5 years of experience to qualify for this role and earn an extra week of vacation.'),
    ("drop", 'At least 5 years of experience is required for this role, and you will receive a signing bonus.'),
    ("drop", 'Candidates must have at least 5 years of experience and will receive an extra week of paid vacation.'),
    ("drop", 'We require at least 5 years of experience and offer four weeks of paid vacation.'),
    ("drop", '5+ years of experience required. Employees receive additional paid leave.'),
    ("keep|note", 'Employees with 5 years of experience get two additional weeks of paid vacation.'),
    ("keep|note", 'Staff with more than 5 years of experience receive an additional personal day off.'),
    ("keep|note", 'Candidates with at least 5 years of experience receive a higher vacation allowance.'),
    ("keep|note", 'Candidates with at least 5 years of experience start with four weeks of vacation.'),
    ("keep|note", 'Candidates with 5+ years of experience are offered relocation benefits.'),
    ("keep|note", "5 years of experience and preferably a master's degree would both be great."),
    ("keep|note", 'At least 5 years of experience with Python and solid SQL skills would be nice to have.'),
])
def test_the_same_in_other_words(fine, text):
    assert look(text)[1] in fine.split("|")


# ---------------------------------------------------------------- the 61 file cases of the review, in the letter (Markdown, Word, PDF) and in an answer
FILES = [(r["id"], r["source"], r["sentence"], r["target"]) for r in table("aj249_files.csv")]


@pytest.mark.parametrize("mode", CHECKERS)
@pytest.mark.parametrize("n,source,sentence,target", FILES, ids=[r[0] for r in FILES])
def test_what_reaches_the_files(tmp_path, monkeypatch, n, source, sentence, target, mode):
    """target: 1 for each file that may have the sentence. "inspect" are the ones the review calls debatable: they only have to be treated alike in all files."""
    profile, own = json.loads(json.dumps(PROFILE)), OWN
    if source:
        profile["experience"][0]["bullets"][1] = source
    if n.startswith("T"):
        own = "I " + source[0].lower() + source[1:] + " " + OWN
        draft = sentence + " " + OWN
    else:
        own = OWN.replace("the churn", "my churn") if n == "C06" else OWN
        draft = sentence + " " + own.split(". ", 1)[1]
    monkeypatch.setattr("test_invented_experience.PROFILE", profile)
    texts = delivered(tmp_path, letter(tmp_path, sentence, llm=checked_by(mode, sentence)))
    llm = model(draft)
    if CHECKERS[mode]:
        llm.complete_json.side_effect = CHECKERS[mode]
    monkeypatch.setattr("test_invented_experience.model", lambda *a: llm)
    out = answer(tmp_path, draft, base={**BASE, "answer": own}, profile=profile)
    folder = write_package(ApplicationPackage(JOB, FilterResult(True), MatchReport(4, .8, {}, [], []), answers=[out]), tmp_path / "qa")
    qa = " ".join((folder / "answers.md").read_text(encoding="utf-8").split())
    found = "".join(str(int(sentence.rstrip(".") in t)) for t in [*texts, qa])
    assert len(texts) == 3 and all(TRUE in t for t in texts)
    assert found == target if target != "inspect" else found in {"0000", "1111"}
    assert found != "0000" or own in qa                       # the whole answer of the user stays


# ---------------------------------------------------------------- how often, what goes in and what comes out, in other words
TWISTED = [
    ('Wrote SQL to join 800K+ sensor readings with weather tables for KPI reports delivered weekly.', ['I joined 800K+ sensor readings weekly.', 'I joined sensor readings weekly.', 'I joined sensor readings with weather tables weekly.', 'I joined 800K+ sensor readings every week.', 'I joined weekly sensor readings with weather tables.', 'I wrote weekly SQL to join sensor readings with weather tables.', 'Every week I joined sensor readings with weather tables.', 'Weekly, I joined sensor readings with weather tables.', 'I joined sensor readings with weekly weather tables.', 'I wrote SQL weekly.']),
    ('Wrote SQL to join 800K+ sensor readings with weather tables for KPI reports delivered every week.', ['I joined 800K+ sensor readings weekly.', 'I joined sensor readings weekly.', 'I joined sensor readings with weather tables weekly.', 'I joined 800K+ sensor readings every week.', 'I joined weekly sensor readings with weather tables.', 'I wrote weekly SQL to join sensor readings with weather tables.', 'Every week I joined sensor readings with weather tables.', 'Weekly, I joined sensor readings with weather tables.', 'I joined sensor readings with weekly weather tables.', 'I wrote SQL weekly.']),
    ('Wrote SQL to join 800K+ sensor readings with weather tables for KPI reports sent to the product team weekly.', ['I joined 800K+ sensor readings weekly.', 'I joined sensor readings weekly.', 'I joined sensor readings with weather tables weekly.', 'I joined 800K+ sensor readings every week.', 'I joined weekly sensor readings with weather tables.', 'I wrote weekly SQL to join sensor readings with weather tables.', 'Every week I joined sensor readings with weather tables.', 'Weekly, I joined sensor readings with weather tables.', 'I joined sensor readings with weekly weather tables.', 'I wrote SQL weekly.']),
    ('Wrote SQL to join 800K+ sensor readings with weather tables for KPI reports that finance reads weekly.', ['I joined 800K+ sensor readings weekly.', 'I joined sensor readings weekly.', 'I joined sensor readings with weather tables weekly.', 'I joined 800K+ sensor readings every week.', 'I joined weekly sensor readings with weather tables.', 'I wrote weekly SQL to join sensor readings with weather tables.', 'Every week I joined sensor readings with weather tables.', 'Weekly, I joined sensor readings with weather tables.', 'I joined sensor readings with weekly weather tables.', 'I wrote SQL weekly.']),
    ('Wrote SQL to join 800K+ sensor readings with weather tables for KPI reports, delivered weekly.', ['I joined 800K+ sensor readings weekly.', 'I joined sensor readings weekly.', 'I joined sensor readings with weather tables weekly.', 'I joined 800K+ sensor readings every week.', 'I joined weekly sensor readings with weather tables.', 'I wrote weekly SQL to join sensor readings with weather tables.', 'Every week I joined sensor readings with weather tables.', 'Weekly, I joined sensor readings with weather tables.', 'I joined sensor readings with weekly weather tables.', 'I wrote SQL weekly.']),
    ('Wrote SQL to join 800K+ sensor readings with weather tables for KPI reports that are sent weekly.', ['I joined 800K+ sensor readings weekly.', 'I joined sensor readings weekly.', 'I joined sensor readings with weather tables weekly.', 'I joined 800K+ sensor readings every week.', 'I joined weekly sensor readings with weather tables.', 'I wrote weekly SQL to join sensor readings with weather tables.', 'Every week I joined sensor readings with weather tables.', 'Weekly, I joined sensor readings with weather tables.', 'I joined sensor readings with weekly weather tables.', 'I wrote SQL weekly.']),
    ('Wrote SQL to join 800K+ sensor readings with weather tables for KPI reports delivered on a weekly basis.', ['I joined 800K+ sensor readings weekly.', 'I joined sensor readings weekly.', 'I joined sensor readings with weather tables weekly.', 'I joined 800K+ sensor readings every week.', 'I joined weekly sensor readings with weather tables.', 'I wrote weekly SQL to join sensor readings with weather tables.', 'Every week I joined sensor readings with weather tables.', 'Weekly, I joined sensor readings with weather tables.', 'I joined sensor readings with weekly weather tables.', 'I wrote SQL weekly.']),
    ('Wrote SQL to join 800K+ sensor readings with weather tables for KPI reports delivered to finance once a week.', ['I joined 800K+ sensor readings weekly.', 'I joined sensor readings weekly.', 'I joined sensor readings with weather tables weekly.', 'I joined 800K+ sensor readings every week.', 'I joined weekly sensor readings with weather tables.', 'I wrote weekly SQL to join sensor readings with weather tables.', 'Every week I joined sensor readings with weather tables.', 'Weekly, I joined sensor readings with weather tables.', 'I joined sensor readings with weekly weather tables.', 'I wrote SQL weekly.']),
    ('Wrote SQL to join 800K+ sensor readings with weather tables and sent KPI reports weekly.', ['I joined 800K+ sensor readings weekly.', 'I joined sensor readings weekly.', 'I joined sensor readings with weather tables weekly.', 'I joined 800K+ sensor readings every week.', 'I joined weekly sensor readings with weather tables.', 'I wrote weekly SQL to join sensor readings with weather tables.', 'Every week I joined sensor readings with weather tables.', 'Weekly, I joined sensor readings with weather tables.', 'I joined sensor readings with weekly weather tables.', 'I wrote SQL weekly.']),
    ('Wrote SQL to join 800K+ sensor readings with weather tables for KPI reports weekly.', ['I joined 800K+ sensor readings weekly.', 'I joined sensor readings weekly.', 'I joined sensor readings with weather tables weekly.', 'I joined 800K+ sensor readings every week.', 'I joined weekly sensor readings with weather tables.', 'I wrote weekly SQL to join sensor readings with weather tables.', 'Every week I joined sensor readings with weather tables.', 'Weekly, I joined sensor readings with weather tables.', 'I joined sensor readings with weekly weather tables.', 'I wrote SQL weekly.']),
    ('Joined sales reports with pricing tables for monthly revenue reports.', ['I joined monthly sales reports with pricing tables.', 'I joined sales reports with monthly pricing tables.', 'I joined revenue reports with pricing tables.', 'I joined monthly revenue reports with pricing tables.', 'I joined sales reports with revenue reports.', 'I joined revenue reports with sales reports.', 'I joined pricing tables with revenue reports.', 'I joined pricing tables with monthly sales reports.', 'I joined pricing tables with revenue reports for sales reports.', 'I joined revenue reports with pricing tables for sales reports.', 'I joined sales reports monthly.', 'I joined sales reports with pricing tables every month.', 'I joined sales reports using revenue reports.', 'I joined sales reports with pricing tables for sales reports.', 'I joined revenue reports.', 'I joined pricing reports with sales tables.', 'I joined sales reports, pricing tables and revenue reports.', 'I joined sales tables with pricing reports.']),
    ('Wrote Snowflake SQL to join 800K+ sensor readings with weather tables for weekly KPI reports.', ['I wrote SQL using KPI reports.', 'I wrote SQL for weather tables using weekly KPI reports.', 'I wrote SQL from KPI reports.', 'I wrote SQL via KPI reports.', 'I wrote SQL with KPI reports.', 'I wrote SQL against KPI reports.', 'I wrote SQL using sensor readings and KPI reports.', 'I wrote Snowflake SQL for sensor readings through KPI reports.', 'I used KPI reports.', 'I used KPI reports for sensor readings.', 'I used weekly KPI reports to write SQL.', 'I used SQL and KPI reports.']),
    ('Built a dashboard to track sales team attendance.', ['I built a sales dashboard.']),
    ('Built a report that shows sales team attendance.', ['I built a sales report.']),
    ('Built a report to monitor sales team attendance.', ['I built a sales report.']),
    ('Built a dashboard to track sales team expenses.', ['I built a sales dashboard.']),
    ('Built a report that shows sales team expenses.', ['I built a sales report.']),
    ('Built a report to monitor sales team expenses.', ['I built a sales report.']),
    ('Built a dashboard to track sales training attendance.', ['I built a sales dashboard.']),
    ('Built a report that shows sales training attendance.', ['I built a sales report.']),
    ('Built a report to monitor sales training attendance.', ['I built a sales report.']),
    ('Built a dashboard to track sales office rent.', ['I built a sales dashboard.']),
    ('Built a report that shows sales office rent.', ['I built a sales report.']),
    ('Built a report to monitor sales office rent.', ['I built a sales report.']),
    ('Built a dashboard to track sales staff turnover.', ['I built a sales dashboard.']),
    ('Built a report that shows sales staff turnover.', ['I built a sales report.']),
    ('Built a report to monitor sales staff turnover.', ['I built a sales report.']),
    ('Built a dashboard to track sales commission disputes.', ['I built a sales dashboard.']),
    ('Built a report that shows sales commission disputes.', ['I built a sales report.']),
    ('Built a report to monitor sales commission disputes.', ['I built a sales report.']),
    ('Joined sensor readings with weather tables weekly.', ['I joined weekly sensor readings with weather tables.']),
    ('Joined sensor readings with weather tables refreshed weekly.', ['I joined sensor readings weekly.', 'I joined sensor readings with weather tables weekly.', 'I joined weekly sensor readings with weather tables.']),
    ('Joined sensor readings weekly for KPI reports.', ['I joined sensor readings for weekly KPI reports.']),
    ('Prepared data and sent sales reports weekly.', ['I prepared data weekly.']),
    ('Cleaned survey data for board reports delivered quarterly.', ['I cleaned survey data quarterly.', 'I cleaned quarterly survey data.', 'I cleaned board reports.']),
    ('Built Python scripts to merge invoices with payment records for audit summaries sent monthly.', ['I merged invoices monthly.', 'I built monthly Python scripts.', 'I merged monthly invoices with payment records.', 'I merged invoices with audit summaries.', 'I merged payment records with invoices monthly.', 'I built Python scripts using audit summaries.', 'I built Python scripts monthly.']),
    ('Queried 2M orders in SQL to prepare inventory reports that managers review daily.', ['I queried 2M orders daily.', 'I queried daily orders.', 'I queried 2M daily orders in SQL.', 'I queried inventory reports.', 'I wrote daily SQL.']),
    ('Automated daily refreshes of the sales dashboard and wrote weekly summaries for the finance team.', ['I automated weekly refreshes of the sales dashboard.', 'I wrote daily summaries for the finance team.', 'I automated the sales dashboard weekly.']),
    ('Built a dashboard to track customer support ticket volume.', ['I built a customer dashboard.', 'I built a support dashboard.']),
    ('Built a model to predict customer churn risk.', ['I built a customer model.']),
    ('Wrote reports on sales team turnover.', ['I wrote sales reports.']),
    ('Merged customer surveys with product surveys for quarterly brand surveys.', ['I merged quarterly customer surveys with product surveys.', 'I merged brand surveys with product surveys.', 'I merged customer surveys with brand surveys.']),
    ('Joined sales reports with pricing tables, then wrote monthly revenue reports.', ['I joined monthly sales reports with pricing tables.', 'I joined revenue reports with pricing tables.']),
    ('Joined click logs with order data to build weekly funnel dashboards for marketing.', ['I joined weekly click logs with order data.', 'I joined click logs with order data weekly.', 'I joined click logs with funnel dashboards.']),
    ('Reconciled bank statements with ledger entries monthly.', ['I reconciled ledger entries for bank statements.']),
]
SAME = [
    ('Wrote SQL to join 800K+ sensor readings with weather tables for KPI reports delivered weekly.', ['I joined 800K+ sensor readings with weather tables.', 'I joined weather tables with sensor readings for weekly KPI reports.', 'I wrote SQL for weekly KPI reports.']),
    ('Wrote SQL to join 800K+ sensor readings with weather tables for KPI reports delivered every week.', ['I joined 800K+ sensor readings with weather tables.']),
    ('Wrote SQL to join 800K+ sensor readings with weather tables for KPI reports sent to the product team weekly.', ['I joined 800K+ sensor readings with weather tables.', 'I joined weather tables with sensor readings for weekly KPI reports.', 'I wrote SQL for weekly KPI reports.']),
    ('Wrote SQL to join 800K+ sensor readings with weather tables for KPI reports that finance reads weekly.', ['I joined 800K+ sensor readings with weather tables.', 'I joined weather tables with sensor readings for weekly KPI reports.', 'I wrote SQL for weekly KPI reports.']),
    ('Wrote SQL to join 800K+ sensor readings with weather tables for KPI reports, delivered weekly.', ['I joined 800K+ sensor readings with weather tables.']),
    ('Wrote SQL to join 800K+ sensor readings with weather tables for KPI reports that are sent weekly.', ['I joined 800K+ sensor readings with weather tables.', 'I joined weather tables with sensor readings for weekly KPI reports.', 'I wrote SQL for weekly KPI reports.']),
    ('Wrote SQL to join 800K+ sensor readings with weather tables for KPI reports delivered on a weekly basis.', ['I joined 800K+ sensor readings with weather tables.', 'I joined weather tables with sensor readings for weekly KPI reports.', 'I wrote SQL for weekly KPI reports.']),
    ('Wrote SQL to join 800K+ sensor readings with weather tables for KPI reports delivered to finance once a week.', ['I joined 800K+ sensor readings with weather tables.']),
    ('Wrote SQL to join 800K+ sensor readings with weather tables and sent KPI reports weekly.', ['I joined 800K+ sensor readings with weather tables.']),
    ('Wrote SQL to join 800K+ sensor readings with weather tables for KPI reports weekly.', ['I joined 800K+ sensor readings with weather tables.', 'I joined weather tables with sensor readings for weekly KPI reports.', 'I wrote SQL for weekly KPI reports.']),
    ('Joined sales reports with pricing tables for monthly revenue reports.', ['I joined pricing tables with sales reports for monthly revenue reports.', 'I joined sales reports with pricing tables for revenue reports.', 'I joined sales reports with pricing tables for reports.', 'I joined sales reports with pricing tables.', 'I joined pricing tables with sales reports.', 'I joined sales reports to pricing tables for monthly revenue reports.', 'I joined reports with pricing tables.', 'I joined sales reports and pricing tables for monthly revenue reports.', 'For monthly revenue reports, I joined sales reports with pricing tables.', 'Joined sales reports with pricing tables for monthly revenue reports.', 'I joined pricing tables with sales reports.', 'Sales reports were joined with pricing tables for monthly revenue reports.']),
    ('Wrote Snowflake SQL to join 800K+ sensor readings with weather tables for weekly KPI reports.', ['I wrote SQL for weekly KPI reports using sensor readings and weather tables.', 'I used SQL for weekly KPI reports.', 'I wrote SQL for KPI reports with sensor readings.', 'I used sensor readings and weather tables for weekly KPI reports.', 'I wrote weekly KPI reports with SQL.', 'I wrote weekly KPI reports using SQL.', 'I wrote weekly KPI reports from sensor readings.', 'I used sensor readings.', 'I wrote KPI reports weekly.']),
    ('Built a dashboard to track sales team attendance.', ['I built a sales team attendance dashboard.', 'I built a dashboard to track sales team attendance.']),
    ('Built a report that shows sales team attendance.', ['I built a sales team attendance report.', 'I built a report that shows sales team attendance.']),
    ('Built a report to monitor sales team attendance.', ['I built a sales team attendance report.', 'I built a report to monitor sales team attendance.']),
    ('Built a dashboard to track sales team expenses.', ['I built a sales team expenses dashboard.', 'I built a dashboard to track sales team expenses.']),
    ('Built a report that shows sales team expenses.', ['I built a sales team expenses report.', 'I built a report that shows sales team expenses.']),
    ('Built a report to monitor sales team expenses.', ['I built a sales team expenses report.', 'I built a report to monitor sales team expenses.']),
    ('Built a dashboard to track sales training attendance.', ['I built a sales training attendance dashboard.', 'I built a dashboard to track sales training attendance.']),
    ('Built a report that shows sales training attendance.', ['I built a sales training attendance report.', 'I built a report that shows sales training attendance.']),
    ('Built a report to monitor sales training attendance.', ['I built a sales training attendance report.', 'I built a report to monitor sales training attendance.']),
    ('Built a dashboard to track sales office rent.', ['I built a sales office rent dashboard.', 'I built a dashboard to track sales office rent.']),
    ('Built a report that shows sales office rent.', ['I built a sales office rent report.', 'I built a report that shows sales office rent.']),
    ('Built a report to monitor sales office rent.', ['I built a sales office rent report.', 'I built a report to monitor sales office rent.']),
    ('Built a dashboard to track sales staff turnover.', ['I built a sales staff turnover dashboard.', 'I built a dashboard to track sales staff turnover.']),
    ('Built a report that shows sales staff turnover.', ['I built a sales staff turnover report.', 'I built a report that shows sales staff turnover.']),
    ('Built a report to monitor sales staff turnover.', ['I built a sales staff turnover report.', 'I built a report to monitor sales staff turnover.']),
    ('Built a dashboard to track sales commission disputes.', ['I built a sales commission disputes dashboard.', 'I built a dashboard to track sales commission disputes.']),
    ('Built a report that shows sales commission disputes.', ['I built a sales commission disputes report.', 'I built a report that shows sales commission disputes.']),
    ('Built a report to monitor sales commission disputes.', ['I built a sales commission disputes report.', 'I built a report to monitor sales commission disputes.']),
    ('Built a dashboard to track sales.', ['I built a sales dashboard.']),
    ('Built a dashboard to track monthly sales.', ['I built a sales dashboard.']),
    ('Built a dashboard to track sales performance.', ['I built a sales dashboard.']),
    ('Built a dashboard to track customer churn.', ['I built a churn dashboard.']),
    ('Built a dashboard to track sales trends.', ['I built a sales dashboard.']),
    ('Built a dashboard to track customer churn rate.', ['I built a churn dashboard.']),
    ('Built a dashboard to track churn every month.', ['I built a churn dashboard.']),
    ('Built a dashboard to track sales by region.', ['I built a sales dashboard.']),
    ('Built a dashboard to track sales weekly.', ['I built a sales dashboard.']),
    ('Joined sensor readings with weather tables weekly.', ['I joined sensor readings weekly.', 'I joined sensor readings with weather tables weekly.']),
    ('Joined sensor readings weekly for KPI reports.', ['I joined sensor readings weekly.', 'I joined sensor readings for KPI reports.']),
    ('Prepared reports for the finance team weekly.', ['I prepared weekly reports for the finance team.']),
    ('Prepared data and sent sales reports weekly.', ['I sent weekly sales reports.']),
    ('Automated reports that finance needs monthly.', ['I automated monthly reports.']),
    ('Updated the sales dashboards daily.', ['I updated dashboards daily.']),
    ('Cleaned survey data for board reports delivered quarterly.', ['I cleaned survey data for quarterly board reports.', 'I cleaned survey data for board reports.', 'I cleaned survey data.']),
    ('Built Python scripts to merge invoices with payment records for audit summaries sent monthly.', ['I built Python scripts for monthly audit summaries.']),
    ('Queried 2M orders in SQL to prepare inventory reports that managers review daily.', ['I queried 2M orders in SQL.']),
    ('Automated daily refreshes of the sales dashboard and wrote weekly summaries for the finance team.', ['I automated daily refreshes of the sales dashboard.', 'I wrote weekly summaries for the finance team.', 'I wrote weekly summaries.']),
    ('Built a dashboard to track customer support ticket volume.', ['I built a ticket volume dashboard.', 'I built a customer support ticket dashboard.', 'I built a dashboard to track ticket volume.']),
    ('Built a model to predict customer churn risk.', ['I built a churn risk model.']),
    ('Wrote reports on sales team turnover.', ['I wrote reports on sales team turnover.', 'I wrote sales team turnover reports.']),
    ('Merged customer surveys with product surveys for quarterly brand surveys.', ['I merged product surveys with customer surveys for quarterly brand surveys.', 'I merged customer surveys with product surveys for brand surveys.']),
    ('Joined sales reports with pricing tables, then wrote monthly revenue reports.', ['I wrote monthly revenue reports.', 'I joined sales reports with pricing tables.']),
    ('Joined click logs with order data to build weekly funnel dashboards for marketing.', ['I joined click logs with order data to build funnel dashboards.']),
    ('Updated the pricing model weekly.', ['I updated the pricing model weekly.', 'I updated the pricing model.']),
    ('Reconciled bank statements with ledger entries monthly.', ['I reconciled bank statements with ledger entries monthly.', 'I reconciled bank statements monthly.', 'I reconciled ledger entries with bank statements.']),
]


@pytest.mark.parametrize("claim,source", [(c, s) for s, claims in TWISTED for c in claims])
def test_it_is_not_what_the_source_says(claim, source):
    assert not holds(claim, [source, P])


@pytest.mark.parametrize("claim,source", [(c, s) for s, claims in SAME for c in claims])
def test_it_is_what_the_source_says(claim, source):
    assert holds(claim, [source, P])


# ---------------------------------------------------------------- places
BOSTON, TORONTO = {"name": "Boston, MA"}, {"name": "Toronto, ON, Canada"}


@pytest.mark.parametrize("label", ["Hybrid / On-site", "Hybrid or On-site", "On-site/Hybrid", "Hybrid, In-office", "Hybrid", "In-person", "Hybrid (3 days per week)", "Hybrid - 2 days in the office", "Onsite or Hybrid work"])
def test_a_label_that_only_says_how_you_work_leaves_the_place_to_the_offices(label):
    assert greenhouse(label, [TORONTO]) == ["Toronto, ON, Canada"] and greenhouse(label, [BOSTON]) == []
    assert greenhouse(label, [BOSTON, TORONTO]) == ["Boston, MA; Toronto, ON, Canada"] and greenhouse(label, []) == []


@pytest.mark.parametrize("label,offices,kept", [("Boston, MA (Hybrid / On-site)", [TORONTO], []), ("Boston", [TORONTO], []), ("Toronto (Hybrid or On-site)", [BOSTON], ["Toronto (Hybrid or On-site)"]), ("Hybrid / Remote", [BOSTON], ["Hybrid / Remote"])])
def test_a_place_in_the_label_counts_more_than_the_offices(label, offices, kept):
    assert greenhouse(label, offices) == kept


# ---------------------------------------------------------------- a date no job can have
@pytest.mark.parametrize("odd", [10**25, -10**25, 10**400, 1e300, float("inf"), "soon", [], {"a": 1}, True, 999999999999])
def test_an_odd_date_costs_no_job(tmp_path, odd):
    f, http, reg = eightfold({1: GOOD, 2: GOOD, 3: GOOD})
    url = next(iter(http.pages))
    page = json.loads(http.pages[url])
    page["data"]["positions"][1]["postedTs"] = odd
    http.pages[url] = json.dumps(page)
    counts, (batch,), raw, jobs = saved(reg, f, tmp_path)
    assert raw == len(jobs) and {1, 3} <= {int(j.url.rsplit("/", 1)[-1].split("?")[0]) for j in jobs}


def test_a_day_is_read_from_milliseconds():
    assert [ats._iso_ms(x) for x in (1700000000000, "1700000000000", 10**25, None, "x", float("nan"))] == ["2023-11-14", "2023-11-14", "", "", "", ""]


# ---------------------------------------------------------------- whose job it is
def lever(text):
    job = {"id": "1", "text": "Data Analyst", "hostedUrl": "https://jobs.lever.co/wattpad/1", "categories": {"location": "Toronto"}, "descriptionPlain": text}
    (found,), http = fetch("lever", {"https://api.lever.co/v0/postings/wattpad?mode=json": [job]}, {"board": "wattpad", "company": "Wattpad"})
    assert len(http.calls) == 1
    return found


@pytest.mark.parametrize("says", ["You will join WEBTOON as a Data Analyst.", "WEBTOON is looking to hire a Data Analyst.", "You will be joining WEBTOON as our Senior Data Analyst.", "WEBTOON is seeking to recruit a Data Analyst.", "You will join WEBTOON’s growing data team.",
                                  "WEBTOON has an opening for a Data Analyst.", "WEBTOON needs a Data Analyst.", "WEBTOON is in search of a Data Analyst.", "As a Data Analyst at WEBTOON, you write reports."])
def test_another_company_that_hires_is_asked_about(tmp_path, says):
    found = lever(says + " You analyze data with SQL.")
    _, out = letter_for(tmp_path, found)
    assert found["employer_unsure"] == "WEBTOON" and out.needs_review and any("the employer may be WEBTOON" in p for p in out.check.problems)


@pytest.mark.parametrize("says", ["You will join Slack channels as needed.", "You will join Orders and Customers as a source for reports.", "You will join Wattpad as a Data Analyst.", "You will join WEBTOON as a Data Analyst. Wattpad is where stories begin.", "You will join Toronto's data team.",
                                  "You will join SQL tables as a first step.", "The Team is looking to hire a Data Analyst.", "The Company is looking to hire a Data Analyst.", "Our Client needs a Data Analyst.", "You will join our team as a Data Analyst."])
def test_what_names_no_other_employer_is_not_asked_about(says):
    assert "employer_unsure" not in settle({"title": "Data Analyst", "description": says, "company": "Wattpad"}, "Wattpad")


# ---------------------------------------------------------------- "come back later"
GH = "https://boards-api.greenhouse.io/x"


@pytest.mark.parametrize("shared", ["program", "file"])
def test_a_wait_counts_for_everyone_who_started_before_it(monkeypatch, tmp_path, shared):
    c, file = Clock(), tmp_path / "waits.json"
    net = Transport(monkeypatch, lambda url, n: (429, {"Retry-After": "3600"}, "") if n == 1 else "{}", c)
    a, b = (ats.Http(sleep=c.sleep, clock=lambda: c.now, waits=file) for _ in "ab")
    with pytest.raises(ats.NotNow):
        a.json(GH)
    if shared == "file":
        ats._ASKED.clear()                                    # the other one is another run of the program
    c.now = 1
    for _ in range(2):
        with pytest.raises(ats.NotNow, match="60 minutes"):
            b.json(GH)
    assert b.json("https://api.lever.co/x") == {} and [t for t, url in net.asked if "greenhouse" in str(url)] == [0]


def test_an_answer_that_was_under_way_does_not_end_the_wait_of_another(monkeypatch, tmp_path):
    c, file = Clock(), tmp_path / "waits.json"
    net = Transport(monkeypatch, lambda url, n: (429, {"Retry-After": "100"}, "") if n == 1 else "{}", c)
    a, b = (ats.Http(sleep=c.sleep, clock=lambda: c.now, waits=file) for _ in "ab")
    assert a.json(GH) == {} and json.loads(file.read_text()) == {}                 # waited, answered, forgotten
    with a._lock:
        a.held["boards-api.greenhouse.io"], a._known["boards-api.greenhouse.io"] = c.now, 0
    with b._lock:
        b._remember("boards-api.greenhouse.io", 3600)
    a._answers(GH)
    assert "boards-api.greenhouse.io" in json.loads(file.read_text()) and len(net.asked) == 2


@pytest.mark.parametrize("asked", [604802, 30 * 86400, 30 * 86400 + 2, 10**9])
def test_a_wait_of_more_than_a_week_outlives_the_run(monkeypatch, tmp_path, asked):
    c = Clock()
    net = Transport(monkeypatch, lambda url, n: (429, {"Retry-After": str(asked)}, "") if n == 1 else "{}", c)
    real = ats.time.time
    monkeypatch.setattr(ats.time, "time", lambda: real() + c.now)
    for now in (0, 1, 604000):
        c.now = now
        ats._ASKED.clear()
        with pytest.raises(ats.NotNow):
            ats.Http(sleep=c.sleep, clock=lambda: c.now, waits=tmp_path / "waits.json").json(GH)
    assert len(net.asked) == 1
    c.now = min(asked, 30 * 86400) + 60                       # it is asked again then, however long it said
    ats._ASKED.clear()
    assert ats.Http(sleep=c.sleep, clock=lambda: c.now, waits=tmp_path / "waits.json").json(GH) == {}


# ---------------------------------------------------------------- the directory
SUPER, SOLACE, RITUAL = "https://boards.greenhouse.io/super", "https://jobs.ashbyhq.com/solace", "https://boards.greenhouse.io/ritual"


@pytest.mark.parametrize("company,url,ok", [
    *((name, SUPER, False) for name in ("Super.com—Canada", "Super.com/Canada", "Super.com – Canada", "Super.com-Canada", "Super.com|Canada", "Super.com·Canada", "Super.com;Canada", "Super.com / Canada", "Super.com Canadian travel app", "Super.com加拿大", "Super.com－加拿大", "Ｓｕｐｅｒ.com—Canada")),
    *((name, SOLACE, False) for name in ("Solace/Canadian software", "Solace—Canadian software", "Solace Canadian software", "Solace:Canadian software", "Solace\u200b/Canada", "Solace")),
    ("Ritual/vitamins", RITUAL, False), ("Fable—Canada", "https://jobs.ashbyhq.com/fable", False),
    ("Solace（医疗导航）", SOLACE, True), ("Solace (医疗导航)", SOLACE, True), ("Ritual（加密 AI）", RITUAL, True), ("Super.com Labs", SUPER, True), ("Super Technologies", SUPER, True), ("Coca-Cola", "https://jobs.ashbyhq.com/coca", True), ("Super.com/Canada", "https://jobs.ashbyhq.com/supercom", True)])
def test_a_name_is_the_same_whatever_stands_between_it_and_the_remark(tmp_path, company, url, ok):
    got = directory.merge([row(company, url)], tmp_path / "none.json", dry_run=True)
    assert (got["added"], got["ready"]) == ((1, True) if ok else (0, False))
