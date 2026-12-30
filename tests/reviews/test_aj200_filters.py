"""AJ-208: the 81 postings of the AJ-200 review with the decision each should get, and other wordings of the same faults.
Losing a job you could get is the worst outcome, so what can be read two ways is only noted; a single clear minimum still drops the job."""
import pytest
from test_eligibility import D, K, N, look

from accuratejob.filters import experience

ANY = object()
CASES = [
    (1, 'We require you to maintain 7 years of financial records.', K, ANY),
    (2, 'We require access to 10 years of transaction data.', K, ANY),
    (3, 'We require a 5-year background check covering the past 5 years.', K, ANY),
    (4, 'Our team requires a commitment to retain audit logs for 7 years.', K, ANY),
    (5, 'We require applicants to have lived in Canada for the past 5 years.', K, ANY),
    (6, 'We require 5 years of Canadian address history for screening.', K, ANY),
    (7, 'We require that applicants provide references covering the last 5 years.', K, ANY),
    (8, 'We require 5 years of experience for senior roles only. Junior roles require 1 year.', N, (1, 5)),
    (9, 'We require either 5 years of experience or a relevant diploma.', N, ANY),
    (10, "We require either a bachelor's degree or 6 years of industry experience.", N, ANY),
    (11, 'We require 6 years of experience unless you have a degree.', N, (None, 6)),
    (12, '5+ yrs. Work experience preferred.', K, ANY),
    (13, '5+ yrs. Business Analysis experience preferred.', K, ANY),
    (14, '5+ yrs. Project management exp. (preferred).', K, ANY),
    (15, '5 years of experience (a nice-to-have, not a requirement).', K, ANY),
    (16, '6 years of experience (preferred but not necessary).', K, ANY),
    (17, '5+ years of experience (a bonus, not mandatory).', K, ANY),
    (18, '5 years of experience (preferred but optional).', K, ANY),
    (19, '5+ years of experience (preferred, not essential).', K, ANY),
    (20, "6 years of experience or 2 with a Master's degree.", N, (2, 6)),
    (21, "Minimum 6 years of experience or 2 with a master's degree.", N, (2, 6)),
    (22, '6 years of experience, or 2+ with an MSc.', N, (2, 6)),
    (23, 'Bachelor’s degree with 6 years of experience OR a master’s with 2.', N, ANY),
    (24, 'Bachelor’s degree plus 5 years of experience\nOR\n- a master’s degree plus 2 years of experience', N, ANY),
    (25, 'Data Analyst I: no experience required.\nData Analyst II: 6+ years of experience.', N, (0, 6)),
    (26, 'Data Analyst I: 1 year of experience. Data Analyst II: 5 years of experience.', N, (1, 5)),
    (27, 'Data Analyst I: 1 year of experience; Data Analyst II: 5 years of experience.', N, (1, 5)),
    (28, 'Data Analyst: 1 year of experience.\nSenior Data Analyst: 5 years of experience.', N, (1, 5)),
    (29, 'Analyst I: 1+ years of experience \nAnalyst II: 6+ years of experience required', N, (1, 6)),
    (30, '1 year of experience for Junior, 6 years for Senior.', N, (1, 6)),
    (31, '5+ years of experience for senior roles; 1+ for junior roles.', N, (1, 5)),
    (32, '5+ years of experience for senior roles only, no experience for junior roles.', N, (0, 5)),
    (33, 'Minimum 6 years of experience required for this position. New graduates are encouraged to apply for our internship program.', D, ANY),
    (34, 'We do not generally consider new graduates. This role requires at least 7 years of experience.', D, ANY),
    (35, 'Minimum 6 years of experience required. We welcome new graduates to our annual career fair.', D, ANY),
    (36, 'You must have 6 years of experience and bonus points for Python.', D, ANY),
    (37, 'Minimum 6 years of experience required, bonus points for SQL.', D, ANY),
    (38, 'Bonus points:\n• 6+ years of experience with Tableau.', K, ANY),
    (39, 'Even better if you have:\n- 6+ years of experience.', K, ANY),
    (40, 'Experience working with 7 years of transaction history.', K, ANY),
    (41, 'Experience processing 10 years of archived transaction logs.', K, ANY),
    (42, 'Experience with 7 years of historical data and SQL.', K, ANY),
    (43, 'We require 7 years of historical data analysis experience.', D, ANY),
    (44, 'Minimum 6 years of experience required. Recent graduates will not be considered.', D, ANY),
    (45, 'Minimum 6 years of experience required. New graduates are not welcome to apply.', D, ANY),
    (46, 'We require 8+ years of industry experience.', D, ANY),
    (47, 'At least 5 yrs. SQL experience preferred.', N, ANY),
    (48, 'Minimum 5 years of experience. Employers welcome new graduates elsewhere.', D, ANY),
    (49, "We require 5 years of experience or 2 with a master's.", N, (2, 5)),
    (50, 'We require 5 years of experience or 2 with a diploma.', N, (2, 5)),
    (51, 'We require 5 years of experience or 2 years with a diploma.', N, ANY),
    (52, 'We require 5 years of experience (preferred but not required).', K, ANY),
    (53, 'We require 5 years of experience from candidates without a degree. No experience required with a degree.', N, (None, 5)),
    (54, 'We require you to analyze 10 years of customer data.', K, ANY),
    (55, 'We require you to analyze 10 years of sales data using SQL.', K, ANY),
    (56, 'We require the ability to query 10 years of sales data.', K, ANY),
    (57, 'We require a portfolio showing your work over the last 5 years.', K, ANY),
    (58, "We require either 6 years of experience or 2 years with a Master's.", N, ANY),
    (59, 'You might have 5+ years, or you might be just starting out.', K, ANY),
    (60, 'Salary depends on experience: 5+ years of experience earns the top of the range.', K, ANY),
    (61, 'We require 6 years of experience, or an equivalent combination of training and education.', N, ANY),
    (62, '6 years of experience or fewer.', K, ANY),
    (63, '5 years of experience (preferred but not mandatory).', K, ANY),
    (64, '5 years of experience (strongly preferred but not essential).', K, ANY),
    (65, '5 years of experience preferred but not required.', K, ANY),
    (66, "Requirements:\n5 years of experience\nor\na Master's with 1 year.", N, ANY),
    (67, "Requirements:\n6 years of experience\nOR\n2 with a master's degree.", N, (2, 6)),
    (68, "Requirements:\n6 years of experience\nOR\n2 years with a master's degree.", N, ANY),
    (69, 'Experience with 5 years of historical market data.', K, ANY),
    (70, 'Minimum of 6 years of professional experience required and even better if you know SQL.', D, ANY),
    (71, 'Required: 5 years of experience and extra points for Excel.', D, ANY),
    (72, 'We do not typically consider recent graduates. Minimum 7 years of experience required.', D, ANY),
    (73, 'We require 5 years of experience for candidates without a degree or 2 years for those with a degree.', N, ANY),
    (74, 'Bachelor’s with 6 years of experience or master’s with 2 years of experience.', N, ANY),
    (75, '5 years of experience preferred (minimum 2 years).', N, ANY),
    (76, '6+ years of experience or a degree in lieu of experience.', N, ANY),
    (77, '2 years required, 5+ years preferred.', K, ANY),
    (78, '5+ years or equivalent training.', K, ANY),
    (79, 'Minimum 6 years of experience processing 10 years of historical data.', D, (6, None)),
    (80, 'Applicant must be at least 18 years old. New graduates are welcome.', K, ANY),
    (81, "We require 5+ years of experience unless you have a relevant master's degree.", N, (None, 5)),
]


@pytest.mark.parametrize("case,text,decision,years", CASES, ids=[str(c[0]) for c in CASES])
def test_the_reviewed_postings(case, text, decision, years):
    assert look(text)[1] == decision, experience(text)
    assert years is ANY or experience(text) == years


# ---------------------------------------------------------------- P0-1: years of something else than work
@pytest.mark.parametrize("text", [
    "You will analyze 10 years' worth of sales data.", "Must be able to process 12 years of claims records with SQL.", "Minimum: migrate 8 years of invoices to Snowflake.",
    "We require access to 10 years of billing records and reports.", "Required: reconcile 7 years of bank statements.", "The candidate must review 10 years of trading data in Python.",
    "Pay is based on experience: 5+ years of experience is paid at the higher end.", "Compensation varies with experience; 6 years of experience earns more.",
])
def test_years_of_records_or_on_a_pay_scale_are_no_requirement(text):
    assert look(text)[1] == K, experience(text)


@pytest.mark.parametrize("text", [
    "Minimum 5 years of data analysis experience.", "Must have 5+ years of data engineering.", "We require 5 years of working with data.", "At least 6 years of big data and analytics experience.",
    "Minimum 5 years of experience with customer data.", "Must have 5 years of experience analyzing 10 years of sales data.", "5+ years of data warehouse experience required.",
    "We require 5 years of managing customer data.", "At least 5 years of sales data analysis experience.", "Salary depends on experience, and a minimum of 5 years of experience is required.",
    "Minimum 5 years of experience required to process claims data.",
])
def test_years_of_work_with_data_still_count(text):
    assert look(text)[1] == D, experience(text)


# ---------------------------------------------------------------- P0-2: another way in
@pytest.mark.parametrize("text,years", [
    ("Minimum 5 years of experience (2 with a master's degree).", (2, 5)), ("At least 6 years of experience; 3 with a Master's.", (3, 6)), ("2 with a Master's degree or 5 years of experience required.", (2, 5)),
    ("We require 6 years of experience, or 2 if you have a degree.", (2, 6)), ("Requirements:\n- 6+ years of experience\nor\n- 2+ with a master's degree", (2, 6)),
    ("Minimum 5 years of experience, waived for candidates with a degree.", (None, 5)), ("Candidates without a degree must have 6 years of experience.", (None, 6)),
    ("At least 6 years of experience if you do not have a degree.", (None, 6)), ("Minimum 5 years of experience required. No experience needed if you have a bachelor's degree.", (None, 5)),
])
def test_the_easier_way_in_counts(text, years):
    assert experience(text) == years and look(text)[1] == N


@pytest.mark.parametrize("text", ["Minimum 6 years of experience with a master's degree.", "Minimum 5 years of experience required unless otherwise noted.", "At least 5 years of experience and 2 with SQL.",
                                  "Minimum 5 years of experience. No experience with Tableau required.", "A degree and at least 6 years of experience are required."])
def test_one_clear_minimum_still_drops(text):
    assert look(text)[1] == D, experience(text)


# ---------------------------------------------------------------- P0-3: one posting, several levels
@pytest.mark.parametrize("text,years", [
    ("Senior roles require 6 years of experience. No experience is required for junior roles.", (0, 6)), ("Jr. Analyst: 1 year of experience. Sr. Analyst: 5 years of experience.", (1, 5)),
    ("Senior: 5+ years of experience. Junior: 1+.", (1, 5)), ("For senior roles, 6 years of experience are required; for junior roles, 1 year.", (1, 6)), ("Level 1: 1 year of experience\nLevel 3: 7 years of experience", (1, 7)),
    ("5+ years of experience (Senior), 1+ years (Junior).", (1, 5)), ("Data Analyst, Junior: no experience needed.\nData Analyst, Senior: 6 years of experience.", (0, 6)),
    ("Intermediate analysts need 2 years of experience. Senior analysts must have 6 years of experience.", (2, 6)),
])
def test_the_lowest_level_counts(text, years):
    assert experience(text) == years and look(text)[1] == N


@pytest.mark.parametrize("text", ["Senior Data Analyst: 6 years of experience required.", "This senior role requires 6 years of experience.", "Minimum 6 years of experience. You will mentor junior analysts.",
                                  "Minimum 6 years of experience presenting to senior leadership. 1 year of experience mentoring junior staff.", "Senior roles require 6 years of experience.",
                                  "Senior analysts need 7 years of experience. Junior analysts need 5 years of experience."])
def test_a_single_senior_job_still_drops(text):
    assert look(text)[1] == D, experience(text)


# ---------------------------------------------------------------- P0-4, P1-2: what a wish or a bonus is about
@pytest.mark.parametrize("text", ["5+ years of experience (nice to have, but not essential).", "6 years of experience (highly desirable, not strictly necessary).", "5 years of experience - preferred, not essential.",
                                  "5 years of experience [optional].", "6 years of SQL experience (preferred; not needed).", "5+ years of experience. Preferred, not required."])
def test_a_wish_in_any_wording_is_no_requirement(text):
    assert look(text)[1] == K, experience(text)


@pytest.mark.parametrize("text", ["Minimum 6 years of experience (banking preferred).", "Minimum 6 years of experience (not optional).", "At least 6 years of experience required (preferred in banking, but not necessary).",
                                  "Must have 6 years of experience plus bonus points for Excel.", "Minimum 6 years of experience required and a plus if you know SQL.", "6 years of experience (required, not just preferred)."])
def test_a_wish_about_something_else_changes_nothing(text):
    assert look(text)[1] == D, experience(text)


# ---------------------------------------------------------------- P1-1: new graduates, for this job
@pytest.mark.parametrize("text", ["Minimum 6 years of experience required. New graduates are invited to attend our campus event.", "Minimum 6 years of experience. We rarely consider new graduates.",
                                  "Minimum 6 years of experience. New graduates are welcome to apply for our other roles.", "At least 6 years of experience. We don't normally encourage recent graduates to apply."])
def test_a_welcome_to_something_else_is_none(text):
    assert look(text)[1] == D, experience(text)


@pytest.mark.parametrize("text", ["Minimum 6 years of experience. New graduates are welcome to apply.", "Minimum 6 years of experience. New graduates with internship experience are encouraged to apply.",
                                  "Minimum 6 years of experience. We welcome new graduates to this role and to our internship program."])
def test_a_welcome_to_this_job_counts(text):
    assert look(text)[1] == N, experience(text)
