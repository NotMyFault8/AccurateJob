"""What the AJ-258 review of 67d3491 found: each case failed there, or guards what a repair must not break. No network, no model."""
import csv
import fcntl
import json
import multiprocessing
import os
from pathlib import Path

import pytest
from test_aj200_app import letter_for
from test_aj200_facts import delivered
from test_aj207_sites import Clock, Transport
from test_aj212 import CHECKERS, P, checked_by, holds
from test_aj227 import greenhouse, row
from test_aj249 import BOSTON, TORONTO, lever
from test_eligibility import experience, look
from test_invented_experience import BASE, JOB, OWN, PROFILE, TRUE, answer, letter, model

from accuratejob import ats, directory
from accuratejob.checks.grounding import ground_sentences
from accuratejob.models import ApplicationPackage, FilterResult, MatchReport
from accuratejob.report import write_package


def table(name):
    with (Path(__file__).parent / name).open(encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


# ---------------------------------------------------------------- years of experience: the 123 replays of the review
REPLAYS = [(r["id"], r["text"], r["acceptable"].split("|"), tuple(int(r[k]) if r[k] else None for k in ("required", "uncertain"))) for r in table("aj258_filters.csv")]


@pytest.mark.parametrize("n,text,fine,years", REPLAYS, ids=[r[0] for r in REPLAYS])
def test_the_replays_of_the_review(n, text, fine, years):
    assert len(REPLAYS) == 123 and look(text)[1] in fine and experience(text) == years


M = "Minimum 6 years of experience. "
G = M + "We welcome new graduates to our internship program. "
S = M + "We welcome new graduates to our summer internship program only. "
C = "Candidates with at least 5 years of experience "
Q = "You must have at least 5 years of experience to qualify for "


@pytest.mark.parametrize("fine,text", [
    ('note', G + 'This role is part of that same program hosted in Vancouver.'),
    ('note', G + 'This role is part of that same program, which is run by our Toronto team.'),
    ('note', G + 'This role is part of that program led by our data team.'),
    ('note', G + 'This role is part of the same program each winter.'),
    ('note', G + 'This position is part of that same program with a start date in May.'),
    ('note', G + 'This role is part of that same program under our Toronto office.'),
    ('note', G + 'This role is part of our internship program based in Toronto.'),
    ('note', G + 'This role is part of our 2027 internship program.'),
    ('note', G + 'This role is part of our graduate internship program.'),
    ('note', G + 'This role is part of our annual internship program.'),
    ('note', G + 'This role belongs to that same program next year.'),
    ('drop', G + 'This role is part of that same program management team.'),
    ('drop', G + 'This role is part of that program office.'),
    ('drop', G + 'This role is part of that program marketing team.'),
    ('drop', G + 'This role is part of a different internship program.'),
    ('drop', G + 'This role is part of our engineering program.'),
    ('drop', G + 'This role is part of another program.'),
    ('drop', S + 'This role is part of our summer leadership program.'),
    ('drop', S + 'This role is part of the summer analyst program.'),
    ('drop', S + 'This role is part of our summer sales program.'),
    ('drop', S + 'This role is part of our fall internship program.'),
    ('drop', S + 'This role is part of our summer program for managers, not the internship.'),
    ('note', S + 'This role is part of our summer internship program.'),
    ('note', S + 'This role is part of our internship program.'),
    ('drop', M + 'We welcome new graduates to our graduate program. This role is part of our leadership program.'),
    ('note', M + 'We welcome new graduates to our graduate program. This role is part of our graduate program.'),
    ('note', M + 'We welcome recent graduates to our rotational program. This role is part of our rotational program.'),
    ('keep|note', "At least 5 years of experience with SQL and a master's degree would both be nice to have."),
    ('keep|note', 'At least 5 years of experience in finance and fluency in French would both be an asset.'),
    ('keep|note', 'Minimum 5 years of experience with SQL and knowledge of Python are both a plus.'),
    ('keep|note', 'At least 5 years of experience with SQL plus a degree in statistics would each be a bonus.'),
    ('keep|note', 'At least 5 years of SQL experience and hands-on work with cloud platforms would both be preferred.'),
    ('drop', 'At least 5 years of experience with SQL, and Python and Excel would both be a plus.'),
    ('drop', 'At least 5 years of experience with SQL is required, and knowledge of Python and Excel would both be a plus.'),
    ('drop', 'At least 5 years of experience with SQL. Knowledge of Python and Excel would both be a plus.'),
    ('drop', 'At least 5 years of experience with SQL is mandatory and a degree would be a plus.'),
    ('note', M + 'We only waive this requirement for applicants with a degree.'),
    ('note', M + 'We waive this requirement on a case-by-case basis.'),
    ('note', M + 'We may waive this requirement in exceptional cases.'),
    ('note', M + 'For recent graduates, we waive this requirement.'),
    ('note', M + 'For applicants with a degree, the minimum does not apply.'),
    ('note', M + 'If you have a degree, this requirement is waived.'),
    ('note', M + 'With a degree, this requirement is waived.'),
    ('note', M + 'In certain cases this requirement can be waived.'),
    ('note', M + 'Upon request, we can waive this requirement.'),
    ('note', M + 'Graduates need not meet this minimum to apply.'),
    ('note', M + 'Graduates need not meet this minimum at the time of application.'),
    ('note', M + 'Graduates are exempt from this requirement as long as they hold a degree.'),
    ('note', M + 'Graduates are exempt from this requirement on request.'),
    ('note', M + 'Degree holders are exempt from this requirement in all cases.'),
    ('note', M + 'This requirement is waived for no one but graduates.'),
    ('note', M + 'We waive this requirement for strong candidates.'),
    ('note', M + 'We waive this requirement for those with a high GPA.'),
    ('note', M + 'We waive this requirement for graduates with a GPA above 3.5.'),
    ('note', M + 'This requirement is waived for candidates who pass our test.'),
    ('drop', M + 'This requirement is waived for nobody.'),
    ('drop', M + 'We waive this requirement under no circumstances.'),
    ('drop', M + 'This requirement is waived in no case.'),
    ('drop', M + 'We waive this requirement for no applicants.'),
    ('drop', M + 'For graduates, this requirement is not waived.'),
    ('drop', M + 'For graduates, the application fee is waived.'),
    ('drop', M + 'Applicants with a degree need not meet this minimum for language skills.'),
    ('drop', M + 'Applicants with a degree need not meet the minimum in typing.'),
    ('drop', M + 'We waive this requirement for the written test.'),
    ('drop', M + 'Graduates are exempt from this requirement for travel.'),
    ('note', M + 'We welcome new graduates to send us their resume, cover letter and transcript by email.'),
    ('note', M + 'We welcome new graduates to submit a cover letter via our portal.'),
    ('note', M + 'We welcome new graduates to apply for this co-op.'),
    ('note', M + 'We welcome new graduates to apply for this summer internship.'),
    ('drop', M + 'We welcome new graduates to submit their cover letter and resume for our internships.'),
    ('drop', M + 'We welcome new graduates to apply for the internship position.'),
    ('drop', M + 'We welcome new graduates to apply as interns.'),
    ('drop', M + 'We welcome new graduates to apply, but only as interns.'),
    ('drop', M + 'We welcome new graduates to join as interns.'),
    ('drop', M + 'We welcome new graduates to apply for trainee roles only.'),
    ('drop', M + 'We welcome new graduates to apply for our internship, not for this role.'),
    ('note', M + 'We welcome new graduates who worked as interns to apply.'),
    ('note', M + 'We welcome new graduates, including former interns, to apply.'),
    ('note', M + 'New graduates and students are welcome to apply.'),
    ('note', 'Analyst I: 1–2 yrs. Analyst II sometimes requires 6+ years of experience.'),
    ('note', 'Analyst I: 1–2 yrs. Analyst II would typically need 6+ years of experience.'),
    ('note', 'Analyst I: 1–2 yrs. Analyst II staff need 6+ years of experience.'),
    ('note', 'Analyst I: 1–2 yrs. Analyst II can require 6+ years of experience.'),
    ('note', 'Analyst I: 1–2 yrs. Analyst II wants 6+ years of experience.'),
    ('note', 'Junior Analyst: 1–2 yrs. Senior Analyst also requires 6+ years of experience.'),
    ('note', 'Analyst I: 1–2 years. Analyst II also requires 6+ years of experience.'),
    ('note', 'Analyst I requires 1–2 yrs. Analyst II employees need 6+ years of experience.'),
    ('keep|note', C + 'receive an extra week of vacation once hired.'),
    ('keep|note', C + 'get additional vacation after they are hired.'),
    ('keep|note', C + 'receive an extra week of vacation upon hiring.'),
    ('keep|note', C + 'receive a signing bonus if hired.'),
    ('keep|note', C + 'receive a signing bonus if they are selected for this role.'),
    ('keep|note', 'If hired, candidates with at least 5 years of experience receive an extra week of vacation.'),
    ('keep|note', C + 'receive an extra week of vacation if they get the job.'),
    ('drop', C + 'will be considered and receive an extra week of vacation if hired.'),
    ('drop', 'Only candidates with at least 5 years of experience are hired and receive extra vacation.'),
    ('drop', 'Candidates must have at least 5 years of experience and receive an extra week of vacation if hired.'),
    ('drop', Q + 'any position and receive an extra week of vacation.'),
    ('drop', Q + 'both roles and receive a signing bonus.'),
    ('drop', Q + 'our full-time positions and receive a signing bonus.'),
    ('drop', Q + 'a full-time role and receive a signing bonus.'),
    ('drop', Q + 'part-time employment and receive a signing bonus.'),
    ('drop', Q + 'permanent employment and receive a signing bonus.'),
    ('drop', Q + 'a job offer and receive a signing bonus.'),
    ('drop', Q + 'hiring and receive a signing bonus.'),
    ('drop', Q + 'an analyst position and receive a signing bonus.'),
    ('drop', Q + 'selection and receive a signing bonus.'),
    ('drop', Q + 'this contract and receive a signing bonus.'),
    ('drop', Q + 'the team and receive a signing bonus.'),
    ('drop', 'You must have at least 5 years of experience to get this job and receive a signing bonus.'),
    ('drop', 'You need at least 5 years of experience to join us and receive a signing bonus.'),
    ('keep|note', 'At least 5 years of experience to qualify for an extra week of vacation.'),
    ('keep|note', 'You need at least 5 years of experience to qualify for a signing bonus.'),
    ('keep|note', C + 'qualify for a signing bonus in this role.'),
    ('keep|note', 'You must have at least 5 years of experience to qualify for the job bonus.'),
    ('note', M + 'Recent graduates are welcome to join our co-op program. This position is part of that program in our Ottawa office.'),
    ('drop', M + 'Students may apply to our apprenticeship program. This role reports to the program management office.'),
    ('drop', M + 'New graduates are invited to our winter internship program. This role supports our mentorship program.'),
    ('note', "5+ years of experience in Spark and a master's degree would both be an asset."),
    ('note', 'At least 5 years of experience with Java and familiarity with Go would both be nice to have.'),
    ('drop', 'At least 5 years of experience with Java is required and familiarity with Go would be a plus.'),
    ('note', M + 'This requirement can be waived on request.'),
    ('note', M + 'For recent graduates, this requirement is waived.'),
    ('drop', M + 'This requirement is waived for nobody.'),
    ('drop', M + 'The degree requirement can be waived on request.'),
    ('drop', M + 'Interns only need a typing speed of 40 words per minute.'),
    ('drop', M + 'To apply for this role, send a resume and cover letter.'),
    ('drop', 'You need at least 6 years of experience to be considered for this permanent position and receive three weeks of vacation.'),
    ('drop', 'At least 6 years of experience is needed to be hired and get a signing bonus.'),
    ('keep', 'Employees with at least 6 years of experience receive three weeks of vacation.'),
    ('keep', 'Staff with 10+ years of service get an additional week of vacation.'),
    ('note', 'Junior: 1+ yrs. Senior: 6+ yrs. of experience.'),
    ('note', 'Level I: 1 yr. of experience. Level II: 5 yrs. of experience.'),
    ('drop', '5+ yrs. of experience with SQL. 1+ yr. of experience with dbt.'),
    ('drop', M + 'If hired, you get 4 weeks of vacation.'),
    ('note|drop', M + 'New grads: see our new grad program.'),
    ('drop', 'Must have 8+ years of professional experience, no exceptions.'),
    ('drop', M + 'No exceptions will be made for graduates.'),
    ('note', M + 'New graduates may apply to our apprenticeship program. This role sits within the same program, starting in May.'),
    ('note', M + 'We welcome new graduates to our internship program. This role comes under that program.'),
    ('drop', M + 'We welcome new graduates to our internship program. This role runs our data platform.'),
    ('drop', M + 'We welcome new graduates to our internship program. This role sits within the finance department.'),
    ('drop', M + 'We welcome new graduates to our placement program. This role falls under our leadership track.'),
    ('drop', 'You must have 6+ years of experience to be eligible for this contract and earn a completion bonus.'),
    ('keep', 'Associates with 6+ years of experience are eligible for a sabbatical.'),
    ('drop', M + 'The travel requirement may be waived in some cases.'),
    ('note', M + 'In some cases, this requirement may be waived.'),
    ('drop', M + 'This is not waived for new graduates.'),
    ('note|drop', M + 'New graduates will be considered case by case.'),
    ('drop', '7+ years of experience required. A PhD would be a plus.'),
    ('note', '7+ years of experience or a PhD.'),
    ('keep', '7+ years of experience would be an advantage.'),
    ('note', 'Analyst I (0-2 years of experience), Analyst III (6+ years of experience).'),
    ('drop', '6+ years of experience, including 2 years with Spark.'),
    ('note', M + 'New graduates may apply.'),
    ('note', M + 'New graduates can also apply to this role.'),
    ('drop', M + 'New graduates may apply to our internship program.'),
])
def test_the_same_in_other_words(fine, text):
    assert look(text)[1] in fine.split("|")


# ---------------------------------------------------------------- the 80 file cases of the review, in the letter (Markdown, Word, PDF) and in an answer
FILES = [(r["id"], r["source"], r["sentence"], r["target"]) for r in table("aj258_files.csv")]


@pytest.mark.parametrize("mode", CHECKERS)
@pytest.mark.parametrize("n,source,sentence,target", FILES, ids=[r[0] for r in FILES])
def test_what_reaches_the_files(tmp_path, monkeypatch, n, source, sentence, target, mode):
    profile, own = json.loads(json.dumps(PROFILE)), "I " + source[0].lower() + source[1:] + " " + OWN
    profile["experience"][0]["bullets"][1] = source
    monkeypatch.setattr("test_invented_experience.PROFILE", profile)
    texts = delivered(tmp_path, letter(tmp_path, sentence, llm=checked_by(mode, sentence)))
    llm = model(sentence + " " + OWN)
    if CHECKERS[mode]:
        llm.complete_json.side_effect = CHECKERS[mode]
    monkeypatch.setattr("test_invented_experience.model", lambda *a: llm)
    out = answer(tmp_path, sentence + " " + OWN, base={**BASE, "answer": own}, profile=profile)
    folder = write_package(ApplicationPackage(JOB, FilterResult(True), MatchReport(4, .8, {}, [], []), answers=[out]), tmp_path / "qa")
    qa = " ".join((folder / "answers.md").read_text(encoding="utf-8").split())
    assert len(FILES) == 80 and len(texts) == 3 and all(TRUE in t for t in texts)
    assert "".join(str(int(sentence.rstrip(".") in t)) for t in [*texts, qa]) == target
    assert target != "0000" or own in qa                      # the whole answer of the user stays


# ---------------------------------------------------------------- which tool, whose work, what goes in and what comes out, in other words
TWISTED = [
    ('Joined survey responses with customer records for training in Python.', ['I joined survey responses with customer records using Python.', 'I joined survey responses with customer records in Python.']),
    ('Joined survey responses with customer records for a Python workshop.', ['I joined survey responses with customer records in Python.', 'I used Python to join survey responses with customer records.', 'I joined survey responses with customer records with Python.']),
    ('Joined survey responses with customer records to support Python training.', ['I joined survey responses with customer records using Python.']),
    ('Joined survey responses with customer records in SQL for Power BI dashboards.', ['I joined survey responses with customer records using Power BI.']),
    ('Joined survey responses with customer records in SQL and built Tableau dashboards.', ['I joined survey responses with customer records using Tableau.']),
    ('Cleaned survey data in SQL for Python training.', ['I cleaned survey data using Python.', 'I cleaned survey data in Python.', 'I used Python to clean survey data.']),
    ('Cleaned survey data for reports built in Tableau.', ['I cleaned survey data in Tableau.', 'I cleaned survey data using Tableau.']),
    ('Built dashboards for Python training.', ['I built dashboards using Python.', 'I built dashboards in Python.']),
    ('Analyzed survey data in Excel for an R course.', ['I analyzed survey data in R.']),
    ('Wrote SQL queries to feed Tableau dashboards.', ['I wrote SQL queries using Tableau.', 'I wrote queries in Tableau.']),
    ('Joined survey responses with customer records in SQL while the team wrote Python scripts.', ['I joined survey responses with customer records in Python.', 'I wrote Python scripts.']),
    ('Joined survey responses with customer records. Taught Python training.', ['I joined survey responses with customer records using Python.']),
    ('Joined 800K+ sensor readings with weather tables as finance sent KPI reports weekly.', ['I joined 800K+ sensor readings weekly.']),
    ('Joined 800K+ sensor readings with weather tables, while my manager delivered the KPI reports weekly.', ['I joined 800K+ sensor readings weekly.', 'I joined sensor readings with weather tables weekly.', 'I delivered the KPI reports weekly.']),
    ('Joined 800K+ sensor readings with weather tables and colleagues at Northwind sent KPI reports weekly.', ['I joined 800K+ sensor readings weekly.', 'I sent KPI reports weekly.']),
    ('Joined 800K+ sensor readings with weather tables while finance delivered KPI reports weekly.', ['I delivered KPI reports weekly.', 'I delivered KPI reports.']),
    ('Joined 800K+ sensor readings with weather tables and finance delivered KPI reports weekly.', ['I delivered KPI reports weekly.', 'I delivered KPI reports.']),
    ('Joined 800K+ sensor readings with weather tables while the team delivers KPI reports weekly.', ['I joined 800K+ sensor readings weekly.']),
    ('Joined 800K+ sensor readings with weather tables, and the finance team reviewed KPI reports every week.', ['I joined 800K+ sensor readings weekly.', 'I reviewed KPI reports weekly.']),
    ('Joined 800K+ sensor readings with weather tables so finance could send KPI reports weekly.', ['I joined 800K+ sensor readings weekly.']),
    ('Joined 800K+ sensor readings with weather tables because the board needed KPI reports weekly.', ['I joined 800K+ sensor readings weekly.']),
    ('Joined 800K+ sensor readings with weather tables to compile KPI reports weekly.', ['I joined 800K+ sensor readings weekly.']),
    ('Audited survey data for the board reports.', ['I audited the board reports.']),
    ('Audited and summarized survey data for board reports.', ['I audited board reports.', 'I summarized board reports.', 'I audited and summarized board reports.']),
    ('Carefully audited survey data for board reports.', ['I carefully audited board reports.', 'I audited board reports.']),
    ('Audited survey data to support board reports.', ['I audited board reports.']),
    ('Audited survey data to compile board reports.', ['I audited board reports.']),
    ('Audited survey data used in board reports.', ['I audited board reports.']),
    ('Audited survey data that fed board reports.', ['I audited board reports.']),
    ('Audited survey data behind board reports.', ['I audited board reports.']),
    ('Audited survey data ahead of board reports.', ['I audited board reports.']),
    ('Audited survey data as input for board reports.', ['I audited board reports.']),
    ('Audited survey data feeding board reports.', ['I audited board reports.']),
    ('Scored survey data for board reports.', ['I scored board reports.']),
    ('Fixed survey data for board reports.', ['I fixed board reports.']),
    ('Used SQL to audit survey data for board reports.', ['I audited board reports.', 'I used SQL to audit board reports.']),
    ('Joined sales reports with pricing reports in order to compile monthly revenue reports.', ['I joined revenue reports with sales reports.']),
    ('Joined sales reports with pricing reports to help compile monthly revenue reports.', ['I joined revenue reports with sales reports.']),
    ('Joined sales reports with pricing reports and compiled monthly revenue reports.', ['I joined revenue reports with sales reports.']),
    ('Joined sales reports with pricing reports before publishing monthly revenue reports.', ['I joined revenue reports with sales reports.']),
    ('Joined sales reports with pricing reports to put together monthly revenue reports.', ['I joined revenue reports with sales reports.']),
    ('Joined sales reports with pricing reports to finish monthly revenue reports.', ['I joined revenue reports with sales reports.', 'I joined pricing reports with revenue reports.']),
    ('Built a dashboard to track sales team growth.', ['I built a sales dashboard.']),
    ('Built a dashboard to track sales team activity.', ['I built a sales dashboard.']),
    ('Built a dashboard to track sales training progress.', ['I built a sales dashboard.']),
    ('Built a dashboard to track sales office activity.', ['I built a sales dashboard.']),
    ('Built a dashboard to track sales tax changes.', ['I built a sales dashboard.']),
    ('Loaded customer records into Snowflake for Tableau dashboards.', ['I loaded customer records using Tableau.', 'I loaded Tableau dashboards into Snowflake.']),
    ('Taught Excel to interns and cleaned survey data in SQL.', ['I cleaned survey data in Excel.', 'I cleaned survey data using Excel.']),
    ('Cleaned survey data in SQL; the Python training covered pandas.', ['I cleaned survey data in Python.']),
    ('Modeled churn risk for pricing reviews.', ['I modeled pricing reviews.']),
    ('Reviewed pricing data to prepare board decks.', ['I reviewed board decks.']),
    ('Collected feedback for quarterly planning documents.', ['I collected planning documents.', 'I collected quarterly feedback.']),
    ('Tagged support tickets for training datasets.', ['I tagged training datasets.']),
    ('Merged click logs with order data to refresh the funnel dashboard.', ['I merged click logs with the funnel dashboard.', 'I merged the funnel dashboard with order data.']),
    ('Merged click logs with order data for a Looker dashboard.', ['I merged click logs with order data in Looker.']),
    ('Validated survey data for board reports and cleaned customer records.', ['I validated board reports.', 'I validated customer records.', 'I cleaned board reports.', 'I cleaned survey data.']),
    ('Joined customer records with survey data. Audited vendor invoices for tax filings.', ['I audited tax filings.', 'I joined customer records with vendor invoices.', 'I audited customer records.']),
    ('Tested the pricing model for quarterly forecasts.', ['I tested quarterly forecasts.', 'I tested the pricing model quarterly.']),
    ('Joined 2M orders with refunds, and marketing sent campaign reports daily.', ['I joined 2M orders daily.', 'I sent campaign reports daily.', 'I sent campaign reports.']),
    ('Joined 2M orders with refunds; finance reviewed results monthly.', ['I joined 2M orders monthly.', 'I reviewed results monthly.']),
    ('Joined 2M orders with refunds, which finance used in monthly reports.', ['I joined 2M orders monthly.']),
    ('Joined 2M orders with refunds while helping finance deliver reports monthly.', ['I joined 2M orders monthly.']),
    ('Built a dashboard to monitor marketing team conversions.', ['I built a marketing dashboard.']),
    ('Built a report on sales training activity.', ['I built a sales report.']),
    ('Merged order logs with product tables in SQL for a course on Python.', ['I merged order logs with product tables in Python.', 'Using Python, I merged order logs with product tables.']),
    ('Reviewed support tickets for quarterly service reports.', ['I reviewed quarterly service reports.', 'I reviewed service reports.', 'I wrote service reports.']),
    ('Labeled product photos for a classification model.', ['I labeled a classification model.', 'I built a classification model.', 'I trained a classification model.']),
    ('Scraped rental listings to compare neighbourhood prices.', ['I scraped neighbourhood prices.']),
    ('Cleaned claims data in SQL while a colleague built dashboards in Python.', ['I built dashboards in Python.', 'I cleaned claims data in Python.', 'I built dashboards.']),
    ('Reconciled 1,200 invoices before finance published the ledger monthly.', ['I reconciled 1,200 invoices monthly.', 'I published the ledger monthly.', 'I reconciled the ledger.']),
    ('Combined census files with rental listings to produce monthly rent summaries.', ['I combined monthly rent summaries with rental listings.', 'I combined census files with rent summaries.', 'I combined census files with rental listings monthly.']),
    ('Translated survey questions for the French report.', ['I translated the French report.']),
    ('Wrote SQL queries to monitor daily order volume.', ['I wrote daily SQL queries.', 'I wrote Python queries.']),
    ('Presented Snowflake cost findings prepared by the platform team.', ['I prepared Snowflake cost findings.']),
    ('Tagged emails in Excel ahead of Python lessons.', ['I tagged emails in Python.', 'I tagged emails using Python.']),
    ('Mapped store locations against census tracts for expansion plans.', ['I mapped expansion plans.', 'I mapped expansion plans against census tracts.']),
    ('Sampled call recordings; the QA lead scored agents weekly.', ['I scored agents weekly.', 'I sampled call recordings weekly.']),
    ('Flagged duplicate accounts before the billing team sent statements.', ['I sent statements.', 'I flagged statements.']),
    ('Rewrote slow SQL queries after customers reported timeouts.', ['I reported timeouts.']),
    ('Analyzed survey responses collected by the research team.', ['I collected survey responses.']),
    ('Wrote Python scripts so analysts saved five hours a week.', ['I saved five hours a week.']),
    ('Matched bank records against invoices to find missing payments.', ['I matched missing payments against invoices.']),
    ('Compared supplier quotes with past orders for the annual budget.', ['I compared the annual budget with past orders.', 'I prepared the annual budget.']),
    ('Using SQL, joined trip logs with weather data for a Snowflake webinar.', ['Using Snowflake, I joined trip logs with weather data.', 'I joined trip logs with weather data in Snowflake.']),
    ('Drafted test cases for the payments API.', ['I drafted the payments API.', 'I built the payments API.']),
    ('Forecasted store demand with Python and presented results to managers.', ['I presented Python results.', 'I presented store demand to managers.']),
    ('Documented data pipelines between Snowflake and Tableau.', ['I built data pipelines.']),
    ('Automated weekly inventory reports in Python.', ['I automated inventory reports in SQL.']),
    ('Queried order tables in SQL to answer marketing questions about Python courses.', ['I queried order tables in Python.']),
    ('Tutored classmates in Python while finishing a statistics degree.', ['I tutored classmates in statistics.']),
    ('Since the vendor changed formats, rebuilt the import script.', ['I changed formats.']),
]

SAME = [
    ('Joined survey responses with customer records in SQL for Python training.', ['I joined survey responses with customer records using SQL.', 'I joined survey responses with customer records for Python training.', 'I joined customer records with survey responses in SQL.']),
    ('Used Python to join survey responses with customer records for board reports.', ['I joined survey responses with customer records using Python.', 'I used Python to join survey responses with customer records.']),
    ('Built Python scripts to join survey responses with customer records.', ['I joined survey responses with customer records using Python.', 'I built Python scripts.']),
    ('Wrote Snowflake SQL to join survey responses with customer records for Tableau dashboards.', ['I joined survey responses with customer records using SQL.', 'I joined survey responses with customer records in Snowflake SQL.']),
    ('Cleaned survey data in Python for Python training.', ['I cleaned survey data in Python.']),
    ('Cleaned survey data for Excel reports with Python.', ['I cleaned survey data for Excel reports.']),
    ('Audited survey data for board reports.', ['I audited survey data.', 'I audited survey data for board reports.']),
    ('Audited and summarized survey data for board reports.', ['I audited survey data.', 'I summarized survey data for board reports.']),
    ('Audited board reports and survey data.', ['I audited board reports.', 'I audited survey data.']),
    ('Audited survey data and board reports.', ['I audited board reports.']),
    ('Reviewed contracts for the legal team.', ['I reviewed contracts.']),
    ('Prepared board reports from survey data.', ['I prepared board reports.', 'I prepared board reports from survey data.']),
    ('Audited survey data and compiled board reports.', ['I compiled board reports.']),
    ('Joined sensor readings with weather tables while the team delivered KPI reports weekly.', ['I joined sensor readings with weather tables.']),
    ('Joined sensor readings with weather tables weekly while the team delivered KPI reports.', ['I joined sensor readings with weather tables weekly.', 'I joined sensor readings weekly.']),
    ('Joined sensor readings with weather tables and sent KPI reports weekly.', ['I sent KPI reports weekly.', 'I joined sensor readings with weather tables.']),
    ('Joined sales reports with pricing reports in order to compile monthly revenue reports.', ['I joined pricing reports with sales reports for revenue reports.', 'I joined sales reports with pricing reports.']),
    ('Built a dashboard to track sales conversion rates.', ['I built a sales dashboard.']),
    ('Built a dashboard to track sales growth by region.', ['I built a sales dashboard.']),
    ('Built a dashboard to track quarterly sales revenue.', ['I built a sales dashboard.']),
    ('Built a dashboard to track sales pipeline.', ['I built a sales dashboard.']),
    ('Taught Python to new analysts.', ['I taught Python.']),
    ('Presented survey findings to the board weekly.', ['I presented survey findings weekly.', 'I presented findings to the board.']),
    ('Migrated customer records to Snowflake.', ['I migrated customer records to Snowflake.']),
    ('Migrated customer records from Excel to Snowflake.', ['I migrated customer records from Excel.']),
    ('Trained a churn model in Python on customer records.', ['I trained a churn model in Python.', 'I trained a churn model on customer records.']),
    ('Reduced report run time by 40% using SQL.', ['I reduced report run time by 40%.']),
    ('Compared survey data with sales data for board reports.', ['I compared sales data with survey data.', 'I compared survey data.']),
    ('Automated weekly KPI reports in Python for the finance team.', ['I automated KPI reports in Python.', 'I automated weekly KPI reports for the finance team.']),
    ('Loaded customer records into Snowflake for Tableau dashboards.', ['I loaded customer records into Snowflake.', 'I loaded customer records for Tableau dashboards.']),
    ('Validated survey data for board reports and cleaned customer records.', ['I validated survey data.', 'I cleaned customer records.', 'I validated survey data for board reports.']),
    ('Joined 2M orders with refunds daily.', ['I joined 2M orders daily.', 'I joined 2M orders with refunds daily.']),
    ('Joined 2M orders with refunds and sent campaign reports daily.', ['I sent campaign reports daily.']),
    ('Reviewed pull requests on GitHub.', ['I reviewed pull requests.', 'I reviewed pull requests on GitHub.']),
    ('Reported churn trends to the board.', ['I reported churn trends.']),
    ('Maintained dashboards for sales and marketing.', ['I maintained dashboards.']),
    ('Managed vendor contracts for the operations team.', ['I managed vendor contracts.']),
    ('Interviewed customers about pricing.', ['I interviewed customers.', 'I interviewed customers about pricing.']),
    ('Processed invoices from vendors in SAP.', ['I processed invoices.', 'I processed vendor invoices in SAP.', 'I processed invoices in SAP.']),
    ('Used SQL and Python to forecast demand for stores.', ['I used SQL and Python.', 'I used Python to forecast demand.']),
    ('Developed a Python pipeline to load sensor data into Snowflake.', ['I developed a pipeline in Python.', 'I developed a Python pipeline.']),
    ('Analyzed survey data in R and presented findings to the board.', ['I analyzed survey data in R.', 'I analyzed survey data and presented findings to the board.']),
    ('Merged click logs with order data for a Looker dashboard.', ['I merged order data with click logs.', 'I merged click logs with order data for a dashboard.']),
    ("Built a churn model with Python as the team's only analyst.", ['I built a churn model with Python.']),
    ('Cleaned data as part of the reporting project.', ['I cleaned data.']),
    ('Tested and deployed models for fraud detection.', ['I deployed models.', 'I tested models for fraud detection.']),
    ('Merged order logs with product tables in SQL for a course on Python.', ['I merged order logs with product tables in SQL.', 'Using SQL, I merged order logs with product tables.']),
    ('Reviewed support tickets for quarterly service reports.', ['I reviewed support tickets.', 'I reviewed support tickets for service reports.']),
    ('Labeled product photos for a classification model.', ['I labeled product photos.', 'I labeled product photos for a model.']),
    ('Scraped rental listings to compare neighbourhood prices.', ['I scraped rental listings.']),
    ('Cleaned claims data in SQL while a colleague built dashboards in Python.', ['I cleaned claims data in SQL.']),
    ('Reconciled 1,200 invoices before finance published the ledger monthly.', ['I reconciled 1,200 invoices.']),
    ('Combined census files with rental listings to produce monthly rent summaries.', ['I combined census files with rental listings.', 'I combined rental listings with census files.']),
    ('Translated survey questions for the French report.', ['I translated survey questions.']),
    ('Built a revenue dashboard tracking customer churn.', ['I built a dashboard tracking customer churn.', 'I built a revenue dashboard.']),
    ('Wrote SQL queries to monitor daily order volume.', ['I wrote SQL queries.', 'I wrote SQL to monitor daily order volume.']),
    ('Presented Snowflake cost findings prepared by the platform team.', ['I presented Snowflake cost findings.']),
    ('Tagged emails in Excel ahead of Python lessons.', ['I tagged emails in Excel.']),
    ('Mapped store locations against census tracts for expansion plans.', ['I mapped store locations against census tracts.', 'I mapped store locations for expansion plans.']),
    ('Sampled call recordings; the QA lead scored agents weekly.', ['I sampled call recordings.']),
    ('Flagged duplicate accounts before the billing team sent statements.', ['I flagged duplicate accounts.', 'I flagged duplicate accounts before the billing team sent statements.']),
    ('Rewrote slow SQL queries after customers reported timeouts.', ['I rewrote slow SQL queries.', 'I rewrote slow SQL queries after customers reported timeouts.']),
    ('Analyzed survey responses collected by the research team.', ['I analyzed survey responses.', 'I analyzed survey responses collected by the research team.']),
    ('Built a Python tool used by the finance team.', ['I built a Python tool.', 'I built a Python tool for the finance team.', 'I built a tool in Python.']),
    ('Wrote Python scripts so analysts saved five hours a week.', ['I wrote Python scripts.', 'I wrote Python scripts so analysts saved five hours a week.']),
    ('Matched bank records against invoices to find missing payments.', ['I matched bank records against invoices.', 'I matched invoices against bank records.', 'I matched bank records with invoices.']),
    ('Compared supplier quotes with past orders for the annual budget.', ['I compared supplier quotes with past orders.']),
    ('Using SQL, joined trip logs with weather data for a Snowflake webinar.', ['Using SQL, I joined trip logs with weather data.']),
    ('Drafted test cases for the payments API.', ['I drafted test cases.', 'I drafted test cases for the payments API.']),
    ('Forecasted store demand with Python and presented results to managers.', ['I forecasted store demand with Python.', 'I presented results to managers.']),
    ('Documented data pipelines between Snowflake and Tableau.', ['I documented data pipelines.', 'I documented data pipelines between Snowflake and Tableau.']),
    ('Automated weekly inventory reports in Python.', ['I automated weekly inventory reports.', 'I automated inventory reports in Python.', 'I automated weekly inventory reports using Python.']),
    ('Queried order tables in SQL to answer marketing questions about Python courses.', ['I queried order tables in SQL.']),
    ('Tutored classmates in Python while finishing a statistics degree.', ['I tutored classmates in Python.']),
    ('Since the vendor changed formats, rebuilt the import script.', ['I rebuilt the import script.']),
]


def in_an_answer(claim, source):
    """The same source as the first of two neighbouring sentences of an answer, of which the second one joins something."""
    own = ["I " + source[0].lower() + source[1:], "I joined customer records with survey data."]
    rows = ground_sentences(claim, [*own, " ".join(own)], "Acme", skills=["SQL", "Python", "Snowflake"], title="Data Analyst")
    return all(r["supported"] for r in rows)


@pytest.mark.parametrize("claim,source", [(c, s) for s, claims in TWISTED for c in claims])
def test_it_is_not_what_the_source_says(claim, source):
    assert not holds(claim, [source, P]) and not in_an_answer(claim, source)


@pytest.mark.parametrize("claim,source", [(c, s) for s, claims in SAME for c in claims])
def test_it_is_what_the_source_says(claim, source):
    assert holds(claim, [source, P]) and in_an_answer(claim, source)


# ---------------------------------------------------------------- places
@pytest.mark.parametrize("label", ["Hybrid / On-site", "Hybrid / On-site only", "On-site only", "ON-SITE ONLY", "On Site", "Hybrid / On\u2011site", "Hybrid or In\u2011person", "Hybrid \u2013 3 days in the office, 2 days from home", "Hybrid (3 days in office required)",
                                   "Hybrid (3x/week)", "Hybrid work environment", "Hybrid Work Environment", "Hybrid / On-site (preferred)", "Hybrid (2 days onsite, 3 WFH)", "Hybrid (3 days per week in office, 2 from home)", "Hybrid (3 days per week on campus)",
                                   "In office only", "Hybrid - Tue/Wed/Thu", "In-Office (Mon-Thu)", "Hybrid (some travel)", "hybrid only", "Hybrid (50% in office)"])
def test_a_label_about_how_you_work_leaves_the_place_to_the_offices(label):
    assert greenhouse(label, [TORONTO]) == ["Toronto, ON, Canada"] and greenhouse(label, [BOSTON]) == []
    assert greenhouse(label, [BOSTON, TORONTO]) == ["Boston, MA; Toronto, ON, Canada"]


@pytest.mark.parametrize("label", ["Boston, MA (Hybrid / On-site)", "Hybrid Boston", "hybrid - boston", "HYBRID - BOSTON", "Boston (hybrid, 3x/week)", "On-site only in New York", "Hybrid (Boston office preferred)"])
def test_a_place_in_the_label_counts_more_than_the_offices(label):
    assert greenhouse(label, [TORONTO]) == []


# ---------------------------------------------------------------- whose job it is
@pytest.mark.parametrize("says", ["You will join WEBTOON as a Data Analyst.", "You will join WEBTOON as Data Analyst.", "You will join WEBTOON in the role of Data Analyst.", "You will join WEBTOON full-time as a Data Analyst.", "Your employer will be WEBTOON.",
                                  "The employer for this role is WEBTOON.", "You will be employed by WEBTOON.", "WEBTOON will hire a Data Analyst.", "WEBTOON plans to hire a Data Analyst.", "WEBTOON is looking to hire a Data Analyst for its Wattpad integration.",
                                  "WEBTOON is hiring a Data Analyst for the Wattpad team.", "You will join WEBTOON as a member of the data team."])
def test_another_company_that_hires_is_asked_about(tmp_path, says):
    found = lever(says + " You analyze data with SQL.")
    _, out = letter_for(tmp_path, found)
    assert found["employer_unsure"] == "WEBTOON" and out.needs_review and any("the employer may be WEBTOON" in p for p in out.check.problems)


@pytest.mark.parametrize("says", ["We need you to join Slack as a member of the project channel.", "You will join Slack channels as needed.", "You will join Slack as a guest.", "Your employer will be Wattpad.", "Wattpad will hire a Data Analyst.",
                                  "Your manager will hire a Data Analyst.", "You will join WEBTOON as Data Analyst. Wattpad is where stories begin.", "WEBTOON is hiring a Data Analyst. At Wattpad, you write SQL."])
def test_what_names_no_other_employer_is_not_asked_about(says):
    assert "employer_unsure" not in lever(says + " You analyze data with SQL.")


# ---------------------------------------------------------------- companies of the same name
SUPER, SOLACE = "https://boards.greenhouse.io/super", "https://jobs.ashbyhq.com/solace"


@pytest.mark.parametrize("company,url,ok", [
    *((n, SUPER, False) for n in ("Super.com @ Canada", "Super.com \u2027 Canada", "Super.com \u2219 Canada", "Super.com » Canada", "Super.com™ Canada", "Super.com & Canada", "Super.com + Canada", "Super.com in Canada", "Super.com's Canadian office", "“Super.com” Canada", "Super.com 🇨🇦", "Super.com ⇒ Canada")),
    *((n, SOLACE, False) for n in ("Solace \u2027 Canadian software", "Solace〈加拿大软件〉", "Solace『加拿大软件』", "Solace.Canada", "Solace（加拿大软件）（加拿大）")),
    ("Solace（医疗导航）", SOLACE, True), ("Ritual（加密 AI）", "https://boards.greenhouse.io/ritual", True), ("Super.com Labs", SUPER, True), ("Super Technologies", SUPER, True), ("Super.com @ Canada", "https://jobs.ashbyhq.com/supercom", True)])
def test_any_sign_may_stand_between_a_name_and_the_remark(tmp_path, company, url, ok):
    got = directory.merge([row(company, url)], tmp_path / "none.json", dry_run=True)
    assert (got["added"], got["ready"]) == ((1, True) if ok else (0, False))


# ---------------------------------------------------------------- "come back later", said to two runs at the same moment
GH, LEVER = "https://boards-api.greenhouse.io/x", "https://api.lever.co/x"


def one_run(file, url, wait, now=0, inside=None, tried=None, first=True):
    """A run of its own, which shares only the file with the others. inside, tried: the first one stays in the middle of its writing until the other one has tried to write, too."""
    with pytest.MonkeyPatch.context() as patch:
        c = Clock()
        c.now = now
        patch.setattr(ats.time, "time", lambda: c.now + .75)
        net = Transport(patch, lambda u, n: (429, {"Retry-After": str(wait)}, "") if wait else "{}", c)
        if inside and first:
            replace = os.replace

            def slowly(src, dst):
                inside.set()
                tried.wait(3)
                replace(src, dst)
            patch.setattr(os, "replace", slowly)
        elif inside:
            assert inside.wait(30)
            flock = fcntl.flock

            def watched(*a):
                try:
                    flock(*a)
                except BlockingIOError:
                    tried.set()
                    raise
            patch.setattr(fcntl, "flock", watched)
        try:
            ats.Http(sleep=c.sleep, clock=lambda: c.now, waits=file).json(url)
        except ats.NotNow:
            pass
        return len(net.asked)


@pytest.mark.parametrize("other,wait,at", [(LEVER, 3600, 1), (GH, 900, 901), (GH, 3600, 2900)])
def test_two_runs_that_write_at_the_same_moment_lose_no_wait(tmp_path, other, wait, at):
    ctx, file = multiprocessing.get_context("spawn"), tmp_path / "waits.json"
    inside, tried = ctx.Event(), ctx.Event()
    runs = [ctx.Process(target=one_run, args=(file, url, w, 0, inside, tried, first)) for url, w, first in ((GH, 3600, True), (other, wait, False))]
    for p in runs:
        p.start()
    for p in runs:
        p.join(60)
        assert p.exitcode == 0
    ats._ASKED.clear()
    kept = json.loads(file.read_text())
    assert kept == {"boards-api.greenhouse.io": 3600.75} | ({"api.lever.co": 3600.75} if other == LEVER else {})
    assert one_run(file, GH, None, at) == 0 and one_run(file, GH, None, 3601) == 1
    assert [p.name for p in tmp_path.iterdir() if p.suffix == ".tmp"] == []


def test_many_runs_at_once_keep_every_wait(tmp_path):
    ctx, file = multiprocessing.get_context("spawn"), tmp_path / "waits.json"
    runs = [ctx.Process(target=one_run, args=(file, f"https://jobs{i}.example.org/x", 3600 + i)) for i in range(6)]
    for p in runs:
        p.start()
    for p in runs:
        p.join(60)
        assert p.exitcode == 0
    assert json.loads(file.read_text()) == {f"jobs{i}.example.org": 3600.75 + i for i in range(6)}


def test_a_run_that_is_stuck_while_writing_stops_no_other(tmp_path, monkeypatch, caplog):
    c, file = Clock(), tmp_path / "waits.json"
    net = Transport(monkeypatch, lambda url, n: (429, {"Retry-After": "3600"}, ""), c)
    ats._ASKED.clear()
    a, b = (ats.Http(sleep=c.sleep, clock=lambda: c.now, waits=file) for _ in "ab")
    monkeypatch.setattr(ats.time, "sleep", lambda s: None)
    with (tmp_path / ".waits.json.lock").open("a") as held:
        fcntl.flock(held, fcntl.LOCK_EX)
        for http in (a, b):                                    # this program still knows it, only the file doesn't
            with pytest.raises(ats.NotNow):
                http.json(GH)
    assert len(net.asked) == 1 and not file.exists() and "Couldn't note" in caplog.text
    ats._ASKED.clear()
