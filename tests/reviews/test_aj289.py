"""What the AJ-289 review of 79bba33 found: each case failed there, or guards what a repair must not break. No network, no model."""
import errno
import fcntl
import json
import os

import pytest
import test_aj258 as before
from test_aj200_app import letter_for
from test_aj207_sites import Clock, Transport
from test_aj212 import CHECKERS, P, holds
from test_aj227 import greenhouse, row
from test_aj249 import BOSTON, TORONTO, lever
from test_aj258 import GH, LEVER, SOLACE, SUPER, in_an_answer, one_run, table
from test_eligibility import experience, look

from accuratejob import ats, directory

# ---------------------------------------------------------------- years of experience: the 90 replays of the review
REPLAYS = [(r["id"], r["text"], r["acceptable"].split("|"), tuple(int(r[k]) if r[k] else None for k in ("required", "uncertain"))) for r in table("aj289_filters.csv")]


@pytest.mark.parametrize("n,text,fine,years", REPLAYS, ids=[r[0] for r in REPLAYS])
def test_the_replays_of_the_review(n, text, fine, years):
    assert len(REPLAYS) == 90 and look(text)[1] in fine and experience(text) == years


M = "Minimum 7 years of experience. "


@pytest.mark.parametrize("fine,text", [
    ('note', M + 'We welcome recent graduates to our co-op program. This role is part of that program at a different site.'),
    ('note', M + 'We welcome recent graduates to our co-op program. This role is part of that program, with another start date in May.'),
    ('drop', M + 'We welcome recent graduates to our co-op program. This role is part of a different program.'),
    ('drop', M + 'We welcome recent graduates to our co-op program. This role is in another program at the same site.'),
    ('drop', M + 'We welcome recent graduates to our co-op program. This role is part of the other rotation program.'),
    ('note', M + 'This minimum is waived for applicants with a strong GPA.'),
    ('drop', M + 'This minimum GPA is waived for strong applicants.'),
    ('drop', M + "This requirement is waived for the candidates' language test."),
    ('drop', M + 'This requirement is waived for virtually no one.'),
    ('drop', M + 'This requirement is waived for no external candidates.'),
    ('note', M + 'This requirement is waived for no one except graduates.'),
    ('note', M + 'New graduates may apply to this co-op position.'),
    ('drop', M + 'New graduates may apply to this separate co-op program.'),
    ('drop', M + 'New graduates may apply to that internship, not to this role.'),
    ('note', 'At least 5 years of experience with SQL and skills in Python and Excel would both be a plus.'),
    ('drop', 'At least 5 years of experience with SQL is required. Python and Excel would both be a plus.'),
    ('note', 'At least 5 years of experience with SQL and experience in sales and marketing would both be a plus.'),
    ('keep|note', 'Data Engineer I: 0-2 years of experience. Data Engineer II employees require 6+ years.'),
    ('keep|note', 'Analyst I: 1-2 yrs. Analyst III positions in Ottawa require 8+ years.'),
    ('drop', 'Analyst II: 6+ years of experience required.'),
    ('keep|note', 'Employees with at least 6 years of experience receive a pension top-up once permanently hired.'),
    ('keep|note', 'Staff with at least 6 years of experience get an extra week of vacation, only after they are hired.'),
    ('drop', 'Candidates with at least 6 years of experience will be considered for a seat on our team and receive a relocation bonus.'),
    ('drop', 'At least 6 years of experience is needed to qualify for part-time employment and receive a sign-on bonus.'),
    ('keep|note', 'Candidates with at least 6 years of experience qualify for a better spot on the pay scale and receive a bonus.'),
    ('keep|note', 'Candidates with at least 6 years of experience qualify for a higher salary and receive extra vacation.'),
    ('drop', 'You need at least 6 years of experience to qualify for this contract and get a signing bonus.'),
])
def test_the_same_in_other_words(fine, text):
    assert look(text)[1] in fine.split("|")


# ---------------------------------------------------------------- the 150 file cases of the review, in the letter (Markdown, Word, PDF) and in an answer
FILES = [(r["id"], r["source"], r["sentence"], r["target"]) for r in table("aj289_files.csv")]


@pytest.mark.parametrize("mode", CHECKERS)
@pytest.mark.parametrize("n,source,sentence,target", FILES, ids=[r[0] for r in FILES])
def test_what_reaches_the_files(tmp_path, monkeypatch, n, source, sentence, target, mode):
    assert len(FILES) == 150
    monkeypatch.setattr(before, "FILES", range(80))           # the count the shared test expects of its own table
    before.test_what_reaches_the_files(tmp_path, monkeypatch, n, source, sentence, target, mode)


# ---------------------------------------------------------------- the same kinds of sentences in other words
TWISTED = [
    ('Audited shipping logs and customer feedback for separate reports.', ['I audited shipping logs for customer feedback.', 'I wrote customer feedback.']),
    ('Merged loan files with credit scores during a Snowflake migration.', ['I merged loan files in Snowflake.', 'I used Snowflake to merge loan files with credit scores.', 'I migrated loan files.']),
    ('Cleaned sensor data in Python and plotted energy use in Excel.', ['I cleaned sensor data in Excel.', 'I plotted energy use in Python.', 'I used Python to plot energy use.']),
    ('Collected survey answers for a study led by the health faculty.', ['I led a study.', 'I led a study for the health faculty.']),
    ('Checked delivery routes against traffic counts to cut fuel costs.', ['I checked fuel costs.', 'I checked fuel costs against traffic counts.']),
    ('Supported analysts who built churn models in Python.', ['I built churn models in Python.', 'I built churn models.', 'I supported churn models.']),
    ('Wrote documentation for a fraud detection model.', ['I wrote a fraud detection model.', 'I built a fraud detection model.']),
    ('Joined enrolment records with exam results in SQL, unlike the Python team.', ['I joined enrolment records with exam results in Python.', 'I joined enrolment records in Python.']),
    ('Validated vendor invoices, then archived tax forms.', ['I validated tax forms.', 'I archived vendor invoices.']),
    ('Extracted order data for finance and return data for logistics.', ['I extracted order data for logistics.', 'I extracted return data for finance.']),
    ('Tested checkout flows on behalf of the design team.', ['I designed checkout flows.', 'I tested the design team.']),
    ('Prepared a dataset that the vendor used to train a pricing model.', ['I trained a pricing model.', 'I prepared a pricing model.', 'I used a dataset to train a pricing model.']),
    ('Reviewed SQL queries written by interns.', ['I wrote SQL queries.', 'I used SQL to write queries.']),
    ('Mapped store visits by region with SQL outside a Python course.', ['I mapped store visits in Python.', 'I mapped store visits with Python.']),
    ('Summarized hotel bookings and refunds in weekly reports.', ['I summarized hotel bookings for refunds.', 'I summarized weekly reports.']),
    ('Moved patient records from Excel to Snowflake.', ['I moved patient records from Snowflake to Excel.', 'I moved patient records to Excel.']),
    ('Linked claims with policies to feed a risk model maintained by the actuaries.', ['I maintained a risk model.', 'I linked claims with a risk model.', 'I linked policies with a risk model.']),
    ('Taught a workshop on Snowflake using slides made in Excel.', ['I taught a workshop in Snowflake using Excel.', 'I made slides.']),
    ('Prepared training data for analysts to build churn models.', ['I built churn models.']),
    ('Wrote test plans for a billing service.', ['I wrote a billing service.', 'I built a billing service.', 'I tested a billing service.']),
    ('Created slides about a recommendation engine.', ['I created a recommendation engine.', 'I built a recommendation engine.']),
    ('Wrote Python scripts for weekly sales reports.', ['I wrote SQL scripts.']),
    ('Built a forecasting tool that planners used to set stock levels.', ['I set stock levels.']),
    ('Compared bids from vendors with internal estimates.', ['I estimated bids.']),
    ('Loaded files exported from Excel into Snowflake.', ['I loaded files into Excel.', 'I exported files into Snowflake.']),
    ('Used SQL to clean records and Python to plot them.', ['I used Python to clean records.', 'I cleaned records in Python.']),
    ('Wrote an article on how the agency built its risk score.', ['I built a risk score.']),
    ('Interviewed users before redesigning the intake form.', ['I interviewed users about the intake form.']),
    ('Tracked budgets by department in Excel, and trained two volunteers in SQL.', ['I tracked budgets in SQL.', 'I trained two volunteers in Excel.']),
    ('Converted paper surveys to digital records for a Python course project.', ['I converted paper surveys in Python.', 'I used Python to convert paper surveys.']),
    ('Designed a sampling plan for an audit run by the province.', ['I ran an audit.', 'I designed an audit.']),
    ('Reviewed grant applications and wrote summaries for the board.', ['I wrote grant applications.', 'I reviewed summaries.']),
    ('Built Excel templates from which clinics report vaccine stock.', ['I reported vaccine stock.']),
    ('Queried warehouse tables in Snowflake after learning Python basics.', ['I queried warehouse tables in Python.', 'I used Python to query warehouse tables.']),
    ('Helped a professor analyze air quality readings in Python.', ['I led air quality research.', 'I taught Python.']),
    ('Organized a hackathon where teams built chatbots.', ['I built chatbots.']),
    ('Matched addresses to postal codes with a Python library.', ['I built a Python library.', 'I matched postal codes to a Python library.']),
    ('Published a map of bike thefts based on police reports.', ['I published police reports.', 'I wrote police reports.']),
    ('Tested three pricing pages; the agency designed them.', ['I designed three pricing pages.']),
    ('Estimated water use from meter readings with Python instead of Excel.', ['I estimated water use with Excel.', 'I estimated meter readings.']),
    ('Sorted donor letters by amount and thanked the top 20 donors.', ['I sorted the top 20 donors.', 'I thanked 20 letters.']),
    ('Combined ticket exports with staff rosters, which managers used to plan shifts.', ['I planned shifts.', 'I combined ticket exports with shifts.']),
    ('Ran weekly checks on inventory files prepared in Excel.', ['I ran weekly checks in Excel.', 'I prepared inventory files.']),
    ('Proposed building a churn model.', ['I built a churn model.']),
    ('Planned to migrate reports to Snowflake.', ['I migrated reports to Snowflake.']),
    ('Was asked to design a churn dashboard.', ['I designed a churn dashboard.']),
    ('Tried to build a churn model.', ['I built a churn model.']),
    ('Recommended hiring two trained analysts.', ['I trained two analysts.']),
    ('Attended a workshop on building dashboards.', ['I built dashboards.']),
    ('Read a book about analyzing customer data.', ['I analyzed customer data.']),
    ('Took notes at meetings on launching a pricing tool.', ['I launched a pricing tool.']),
    ('Requested cleaned survey data from the agency.', ['I cleaned survey data.']),
    ('Asked the vendor for automated reports.', ['I automated reports.']),
    ('Compared the cost of automating reports.', ['I automated reports.']),
    ('Joined a team of 5 analysts.', ['I led a team of 5 analysts.']),
    ('Prepared slides that were presented to the board.', ['I presented to the board.']),
    ('Reviewed proposals to build a churn dashboard.', ['I built a churn dashboard.']),
    ("Tracked improved response times after the vendor's upgrade.", ['I improved response times.']),
    ('Charted sales raised by the new pricing.', ['I raised sales.']),
    ('Tested the app built for 40 users.', ['I tested the app with 40 users.']),
    ('Photographed teams that won an award.', ['I won an award.']),
    ('Cleaned data about a bank for a class.', ['I cleaned data for a bank.']),
    ('Reviewed contracts and studied in French.', ['I reviewed contracts in French.']),
    ('Wrote an estimate of churn for the board.', ['I estimated churn.']),
    ('Prepared notes on budget management.', ['I managed the budget.']),
    ('Presented a churn model to managers.', ['I modeled churn.']),
    ('Interviewed the sales team lead.', ['I led the sales team.']),
    ('Documented the database design.', ['I designed the database.']),
    ('Formatted a survey analysis report.', ['I analyzed the survey.']),
    ('Reported cost cuts of 20% to finance.', ['I cut costs by 20%.']),
    ('Checked the demand forecast.', ['I forecasted demand.']),
    ('Scheduled vendor audits.', ['I audited vendors.']),
]
SAME = [
    ('Audited shipping logs and customer feedback for separate reports.', ['I audited shipping logs.', 'I audited shipping logs and customer feedback.']),
    ('Merged loan files with credit scores during a Snowflake migration.', ['I merged loan files with credit scores.']),
    ('Cleaned sensor data in Python and plotted energy use in Excel.', ['I cleaned sensor data in Python.', 'I plotted energy use in Excel.', 'I used Python to clean sensor data.']),
    ('Collected survey answers for a study led by the health faculty.', ['I collected survey answers.', 'I collected survey answers for a study.']),
    ('Checked delivery routes against traffic counts to cut fuel costs.', ['I checked delivery routes against traffic counts.', 'I checked delivery routes to cut fuel costs.']),
    ('Supported analysts who built churn models in Python.', ['I supported analysts.', 'I supported analysts who built churn models in Python.']),
    ('Wrote documentation for a fraud detection model.', ['I wrote documentation.', 'I wrote documentation for a fraud detection model.']),
    ('Joined enrolment records with exam results in SQL, unlike the Python team.', ['I joined enrolment records with exam results in SQL.', 'I used SQL to join enrolment records with exam results.']),
    ('Validated vendor invoices, then archived tax forms.', ['I validated vendor invoices.', 'I archived tax forms.']),
    ('Extracted order data for finance and return data for logistics.', ['I extracted order data for finance.', 'I extracted return data for logistics.', 'I extracted order data.']),
    ('Tested checkout flows on behalf of the design team.', ['I tested checkout flows.', 'I tested checkout flows for the design team.']),
    ('Prepared a dataset that the vendor used to train a pricing model.', ['I prepared a dataset.']),
    ('Reviewed SQL queries written by interns.', ['I reviewed SQL queries.', 'I reviewed SQL queries written by interns.']),
    ('Mapped store visits by region with SQL outside a Python course.', ['I mapped store visits by region with SQL.', 'I mapped regional store visits with SQL.']),
    ('Summarized hotel bookings and refunds in weekly reports.', ['I summarized hotel bookings and refunds.', 'I summarized hotel bookings in weekly reports.']),
    ('Moved patient records from Excel to Snowflake.', ['I moved patient records to Snowflake.', 'I moved patient records from Excel to Snowflake.']),
    ('Linked claims with policies to feed a risk model maintained by the actuaries.', ['I linked claims with policies.', 'I linked claims with policies to feed a risk model.']),
    ('Taught a workshop on Snowflake using slides made in Excel.', ['I taught a workshop on Snowflake.']),
    ('Prepared training data for analysts to build churn models.', ['I prepared training data.', 'I prepared training data for analysts.']),
    ('Wrote test plans for a billing service.', ['I wrote test plans.', 'I wrote test plans for a billing service.']),
    ('Created slides about a recommendation engine.', ['I created slides about a recommendation engine.', 'I created slides.']),
    ('Wrote Python scripts for weekly sales reports.', ['I wrote Python scripts for weekly sales reports.', 'I wrote Python scripts.']),
    ('Built a forecasting tool that planners used to set stock levels.', ['I built a forecasting tool.', 'I built a forecasting tool that planners used to set stock levels.']),
    ('Compared bids from vendors with internal estimates.', ['I compared vendor bids with internal estimates.', 'I compared bids with internal estimates.']),
    ('Loaded files exported from Excel into Snowflake.', ['I loaded files into Snowflake.']),
    ('Used SQL to clean records and Python to plot them.', ['I used SQL to clean records.', 'I cleaned records in SQL.']),
    ('Wrote an article on how the agency built its risk score.', ['I wrote an article.']),
    ('Interviewed users before redesigning the intake form.', ['I interviewed users.', 'I redesigned the intake form.']),
    ('Tracked budgets by department in Excel, and trained two volunteers in SQL.', ['I tracked budgets in Excel.', 'I trained two volunteers in SQL.', 'I tracked department budgets in Excel.']),
    ('Converted paper surveys to digital records for a Python course project.', ['I converted paper surveys to digital records.']),
    ('Designed a sampling plan for an audit run by the province.', ['I designed a sampling plan.', 'I designed a sampling plan for an audit.']),
    ('Reviewed grant applications and wrote summaries for the board.', ['I reviewed grant applications.', 'I wrote summaries for the board.']),
    ('Built Excel templates from which clinics report vaccine stock.', ['I built Excel templates.']),
    ('Queried warehouse tables in Snowflake after learning Python basics.', ['I queried warehouse tables in Snowflake.', 'I used Snowflake to query warehouse tables.']),
    ('Helped a professor analyze air quality readings in Python.', ['I helped a professor analyze air quality readings.']),
    ('Organized a hackathon where teams built chatbots.', ['I organized a hackathon.']),
    ('Matched addresses to postal codes with a Python library.', ['I matched addresses to postal codes.', 'I matched addresses with postal codes in Python.']),
    ('Published a map of bike thefts based on police reports.', ['I published a map of bike thefts.', 'I published a bike theft map.']),
    ('Tested three pricing pages; the agency designed them.', ['I tested three pricing pages.']),
    ('Estimated water use from meter readings with Python instead of Excel.', ['I estimated water use with Python.', 'I estimated water use from meter readings.']),
    ('Sorted donor letters by amount and thanked the top 20 donors.', ['I sorted donor letters by amount.', 'I thanked the top 20 donors.']),
    ('Combined ticket exports with staff rosters, which managers used to plan shifts.', ['I combined ticket exports with staff rosters.']),
    ('Ran weekly checks on inventory files prepared in Excel.', ['I ran weekly checks on inventory files.', 'I ran weekly checks.']),
]


@pytest.mark.parametrize("claim,source", [(c, s) for s, claims in TWISTED for c in claims])
def test_it_is_not_what_the_source_says(claim, source):
    assert not holds(claim, [source, P]) and not in_an_answer(claim, source)


@pytest.mark.parametrize("claim,source", [(c, s) for s, claims in SAME for c in claims])
def test_it_is_what_the_source_says(claim, source):
    assert holds(claim, [source, P]) and in_an_answer(claim, source)


# ---------------------------------------------------------------- places
@pytest.mark.parametrize("label", ["Hybrid - toronto", "Hybrid \u2013 toronto, on", "Hybrid - toronto, canada", "hybrid - toronto", "Hybrid \u2013 Toronto", "Hybrid-toronto", "Hybrid, toronto", "toronto (Hybrid)", "Hybrid / remote"])
def test_a_place_in_small_letters_is_a_place(label):
    assert greenhouse(label, [BOSTON]) == [label]


@pytest.mark.parametrize("label", ["Hybrid - boston", "Hybrid \u2013 new york", "Onsite - boston, ma", "Hybrid / boston", "boston (Hybrid)"])
def test_a_place_elsewhere_in_small_letters_counts_more_than_the_offices(label):
    assert greenhouse(label, [TORONTO]) == []


@pytest.mark.parametrize("label", ["Hybrid (Some Travel)", "Hybrid (some travel)", "Hybrid (3 Days Per Wk)", "Hybrid (Partially Onsite)", "Hybrid (Occasional Travel)", "Hybrid (No Travel)", "Hybrid (Up to 25% Travel)", "Hybrid (Travel Required)", "Hybrid - Flexible Hours",
                                   "Hybrid (Core Days Tue-Thu)", "Hybrid \u2013 2 Days Remote", "Hybrid (3 days in office, 2 days remote)", "Hybrid - team environment"])
def test_a_label_about_how_you_work_leaves_the_place_to_the_offices(label):
    assert greenhouse(label, [TORONTO]) == ["Toronto, ON, Canada"] and greenhouse(label, [BOSTON]) == []


def test_words_that_no_list_knows_hide_no_office():
    assert greenhouse("Hybrid (as settled)", [TORONTO]) == ["Hybrid (as settled); Toronto, ON, Canada"]
    assert greenhouse("Hybrid (guelph)", [TORONTO]) == ["Hybrid (guelph); Toronto, ON, Canada"]
    assert greenhouse("Hybrid (toronto)", [BOSTON]) == ["Hybrid (toronto)"]          # a city it knows needs no office


# ---------------------------------------------------------------- whose job it is
@pytest.mark.parametrize("says", ["Your employer will be WEBTOON. You will support Wattpad.", "Your employer will be WEBTOON. The project supports Wattpad.", "Your employer will be WEBTOON for this position.", "Your employer will be WEBTOON throughout the contract.",
                                  "Your employer: WEBTOON.", "You will be hired by WEBTOON to support Wattpad.", "You will be employed by WEBTOON on a full-time basis.", "WEBTOON will hire you. The project supports Wattpad.", "You will be working for WEBTOON from Toronto.",
                                  "Your legal employer is WEBTOON.", "WEBTOON will directly employ you.", "The employer is WEBTOON. Wattpad is our sister brand.", "You will be on the payroll of WEBTOON while you work with Wattpad.", "You are hired through WEBTOON for the Wattpad project.",
                                  "You will join WEBTOON as a Channel Manager.", "You will join WEBTOON as a member of the growth team.", "You will join WEBTOON as an administrator of the data platform."])
def test_another_company_that_hires_is_asked_about(tmp_path, says):
    found = lever(says + " You analyze data with SQL.")
    _, out = letter_for(tmp_path, found)
    assert found["employer_unsure"] == "WEBTOON" and out.needs_review and any("the employer may be WEBTOON" in p for p in out.check.problems)


@pytest.mark.parametrize("says", ["You will join Slack as a member of the project team channel.", "You will join Slack as an administrator of the project channel.", "We need you to join Slack as the project channel administrator.", "You will join GitHub as an admin of our workspace.",
                                  "You will join Teams as a guest in the client's channels.", "Your employer: Wattpad. WEBTOON is our parent.", "Your employer will be Wattpad.", "Your employer pays for Coursera.", "You will work for Fortune 500 clients."])
def test_what_names_no_other_employer_is_not_asked_about(says):
    assert "employer_unsure" not in lever(says + " You analyze data with SQL.")


# ---------------------------------------------------------------- companies of the same name
@pytest.mark.parametrize("company,url,ok", [
    *((n, SUPER, False) for n in ("Super.com+Canada", "Super.com&Canada", "Super.com+ Canada", "Super.com. (Canada)", "Super.com.", "Super.com+ (Canadian)", "Super.com +Canada", "Super.com Inc. (Canada)")),
    *((n, SOLACE, False) for n in ("Solace. (Canadian software)", "Solace+Canadian software", "Solace&Canadian Software", "Solace+加拿大")),
    ("Solace（医疗导航）", SOLACE, True), ("Super Technologies", SUPER, True), ("Super.com+Canada", "https://jobs.ashbyhq.com/supercom", True)])
def test_a_sign_or_a_dot_before_the_remark_opens_no_board(tmp_path, company, url, ok):
    got = directory.merge([row(company, url)], tmp_path / "none.json", dry_run=True)
    assert (got["added"], got["ready"]) == ((1, True) if ok else (0, False))


# ---------------------------------------------------------------- "come back later"
@pytest.mark.parametrize("short", [900, 300])
def test_a_shorter_wait_for_a_request_under_way_doesnt_end_the_longer_one(tmp_path, monkeypatch, short):
    file, c = tmp_path / "waits.json", Clock()

    def answers(url, n):
        if n == 1:                                            # while this request is under way, another run is told to wait an hour
            file.write_text(json.dumps({"boards-api.greenhouse.io": 3600.75}))
            return 429, {"Retry-After": str(short)}, ""
        return "{}"
    monkeypatch.setattr(ats.time, "time", lambda: c.now + .75)
    net = Transport(monkeypatch, answers, c)
    ats._ASKED.clear()
    http = ats.Http(sleep=c.sleep, clock=lambda: c.now, waits=file)
    for now in (0, short + 1, 2900):
        c.now = now
        with pytest.raises(ats.NotNow):
            http.json(GH)
    assert len(net.asked) == 1 and json.loads(file.read_text()) == {"boards-api.greenhouse.io": 3600.75}
    ats._ASKED.clear()
    assert one_run(file, GH, None, short + 2) == 0
    c.now = 3601
    assert http.json(GH) == {} and len(net.asked) == 2
    ats._ASKED.clear()


def beside(folder):
    return sorted(p.name for p in folder.iterdir() if p.suffix in {".note", ".tmp"})


@pytest.mark.parametrize("why", [errno.ENOTSUP, errno.ENOLCK, errno.EWOULDBLOCK])
def test_a_folder_without_locks_keeps_every_wait(tmp_path, monkeypatch, caplog, why):
    file = tmp_path / "waits.json"

    def no_lock(*a):
        raise (BlockingIOError if why == errno.EWOULDBLOCK else OSError)(why, "no lock here")
    with monkeypatch.context() as patch:
        patch.setattr(fcntl, "flock", no_lock)
        patch.setattr(ats.time, "sleep", lambda s: None)
        for url in (GH, LEVER):                               # two runs, neither of which knows of the other
            ats._ASKED.clear()
            assert one_run(file, url, 3600) == 1
        for url in (GH, LEVER):
            ats._ASKED.clear()
            assert one_run(file, url, None, 2) == 0
        assert not file.exists() and len(beside(tmp_path)) == 2 and "Couldn't note" not in caplog.text
    ats._ASKED.clear()
    assert one_run(file, "https://jobs.example.org/x", 3600, 10) == 1          # the next run that has the lock takes them over
    assert json.loads(file.read_text()) == {"boards-api.greenhouse.io": 3600.75, "api.lever.co": 3600.75, "jobs.example.org": 3610.75} and beside(tmp_path) == []
    ats._ASKED.clear()
    assert one_run(file, GH, None, 2900) == 0 and one_run(file, GH, None, 3601) == 1
    ats._ASKED.clear()


def test_notes_that_are_over_or_damaged_dont_pile_up(tmp_path, monkeypatch):
    file = tmp_path / "waits.json"
    (tmp_path / ".waits.json.a.note").write_text('{"boards-api.greenhouse.io": 5}')
    (tmp_path / ".waits.json.b.note").write_text('{"boards-api')
    monkeypatch.setattr(fcntl, "flock", lambda *a: (_ for _ in ()).throw(OSError(errno.ENOTSUP, "no locks")))
    ats._ASKED.clear()
    assert one_run(file, GH, 3600, 100) == 1
    (note,) = beside(tmp_path)
    assert json.loads((tmp_path / note).read_text()) == {"boards-api.greenhouse.io": 3700.75}
    ats._ASKED.clear()


def test_a_folder_that_takes_no_file_is_said(tmp_path, monkeypatch, caplog):
    monkeypatch.setattr(os, "replace", lambda *a: (_ for _ in ()).throw(OSError(errno.EROFS, "read-only")))
    ats._ASKED.clear()
    assert one_run(tmp_path / "waits.json", GH, 3600) == 1 and "Couldn't note" in caplog.text and beside(tmp_path) == []
    ats._ASKED.clear()
