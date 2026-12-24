"""Hard filters reject on clear statements only; anything unclear passes with a note for a person. Real blockers are found in their usual wordings."""
import pytest

from accuratejob.config import Settings
from accuratejob.filters import apply_filters, internship, required_years
from accuratejob.models import Job
from accuratejob.profile_rules import can_relocate_to

PROFILE = {"basics": {"city": "Toronto", "country": "Canada"}, "education": [{"degree": "BSc", "graduated": "2025-06"}],
           "relocation": {"rule": "all_canada", "remote_ok": True}}


def result(desc, *, title="Data Analyst", location="Toronto, ON", remote=False, profile=PROFILE, **filters):
    job = Job("1", title, "Acme", location, "", desc, is_remote=remote)
    return apply_filters(job, Settings({"filters": filters}), profile)


# ---------------------------------------------------------------- the US
@pytest.mark.parametrize("desc", [
    "Must be authorized to work in the US or Canada.",
    "Candidates must be located in the United States or Canada.",
    "You must be legally authorized to work in Canada or the United States.",
    "You do not need to be located in the United States.",
    "You don't have to be based in the US.",
    "Applicants are not required to live in the U.S.",
    "Our customers are not only us and our friends.",
    "This position is open to US and Canadian residents only.",
])
@pytest.mark.parametrize("location,remote", [("Toronto, ON", False), ("Remote, Canada", True), ("Remote", True)])
def test_jobs_open_to_canadians_are_not_rejected(desc, location, remote):
    r = result(desc, location=location, remote=remote)
    assert r.passed, r.reasons
    assert not any("US" in n for n in r.notes), r.notes


@pytest.mark.parametrize("desc,location", [
    ("Must be based in the United States.", "Remote"), ("US only", "Remote"), ("Must be based in the United States", "Canada"),
    ("Candidates must reside in the U.S.", "Remote"), ("You must be authorized to work in the US.", "Remote, USA"),
    ("U.S. work authorization is required.", "Remote"), ("SQL and Python.", "Remote, USA"),
    ("Must be located in the US. Canada is not eligible.", "Remote"),
])
def test_remote_jobs_for_the_us_only_are_still_rejected(desc, location):
    assert "Remote role limited to the US" in result(desc, location=location, remote=True).reasons


@pytest.mark.parametrize("desc,location,remote", [
    ("Must be authorized to work in the US.", "Toronto, ON", False),                             # the location says otherwise
    ("Must be based in the United States. Candidates in Canada are welcome too.", "Remote", True),
    ("We hire in the US and Canada.", "Remote, USA", True),
    ("Due to ITAR, applicants must be a U.S. person.", "Toronto, ON", False), ("This position is based in the US.", "Remote", True),
    ("SQL.", "Remote, CA", True),                                                                # Canada or California
])
def test_contradictory_us_statements_go_to_a_person(desc, location, remote):
    r = result(desc, location=location, remote=remote)
    assert r.passed, r.reasons
    assert any("US" in n and "confirm" in n for n in r.notes), r.notes


# ---------------------------------------------------------------- citizenship, degree, clearance
@pytest.mark.parametrize("desc", [
    "US citizenship required", "U.S. Citizenship is required for this role.", "Must be a US citizen.", "Must be a U.S. citizen", "Applicants must be U.S. citizens.",
    "This role requires US citizenship due to government contracts.", "US citizens only", "Only U.S. citizens will be considered.",
    "Must have United States citizenship.", "US Citizen or Green Card holder required", "Candidates must hold U.S. citizenship",
])
def test_us_citizenship_is_found_in_its_usual_wordings(desc):
    assert "Requires US citizenship" in result(desc).reasons, desc
    citizen = {**PROFILE, "work_authorization": {"us": "citizen"}}
    assert "Requires US citizenship" not in result(desc, profile=citizen).reasons


@pytest.mark.parametrize("desc", [
    "US citizenship is not required.", "No US citizenship required", "Must be a US or Canadian citizen.", "US citizenship preferred.",
    "We consider everyone regardless of citizenship.", "You will report to citizens of the US.",
])
def test_other_mentions_of_citizenship_do_not_reject(desc):
    assert result(desc).passed, result(desc).reasons


def test_citizenship_that_may_be_needed_goes_to_a_person():
    r = result("US citizenship may be required for some projects.")
    assert r.passed and any("citizenship" in n for n in r.notes)


@pytest.mark.parametrize("desc", [
    "Requires a PhD in Computer Science", "PhD in Statistics required", "A PhD in a quantitative field is required.", "You must have a PhD.",
    "Must hold a Ph.D. in physics", "Doctorate required", "Minimum: PhD in Economics", "PhD degree is mandatory",
    "PhD in Computer Science or a related field required", "We require a Ph.D. in biology",
])
def test_a_required_phd_is_found_in_its_usual_wordings(desc):
    assert "Requires a PhD" in result(desc).reasons, desc
    doctor = {**PROFILE, "education": [{"degree": "PhD in Physics", "graduated": "2024-06"}]}
    assert "Requires a PhD" not in result(desc, profile=doctor).reasons


@pytest.mark.parametrize("desc", [
    "Requires a Master's or PhD in Computer Science", "Requires a PhD or equivalent experience", "PhD or 5 years in industry is required", "PhD in Statistics preferred",
    "BS with 3 years, MS with 2 years, or PhD required", "Must have a PhD-level curiosity", "You must work with PhD researchers", "Requires a PhD or Master's degree",
    "Bachelor's degree required, PhD is a plus", "No PhD required", "Requires a Bachelor's degree. Many of us have a PhD.", "MSc/PhD in statistics is required",
])
def test_other_mentions_of_a_phd_do_not_reject(desc):
    assert "Requires a PhD" not in result(desc, max_years_required=9).reasons


def test_a_listed_phd_goes_to_a_person():
    assert not result("Preferred qualifications:\n- PhD in Computer Science").notes
    r = result("Qualifications:\n- PhD in Computer Science\n- SQL")
    assert r.passed and any("PhD" in n for n in r.notes)


@pytest.mark.parametrize("desc,outcome", [
    ("Must be able to obtain a security clearance.", "note"), ("You are able to obtain a security clearance", "note"),
    ("Eligible for a Secret clearance", "note"), ("Must have or be able to obtain a security clearance", "note"),
    ("Willingness to undergo a security clearance check is required", "note"),
    ("You will support the team that handles security clearance requests every day", "note"),
    ("Security clearance required", "reject"), ("Must hold an active Secret clearance", "reject"), ("Top secret clearance", "reject"),
    ("You have a valid security clearance", "reject"), ("No security clearance required", "none"), ("Security clearance is an asset", "none"),
    ("Secret clearance (or ability to obtain one) required", "note"), ("Nice to have:\n- Secret clearance", "none"),
    ("Able to obtain a security clearance. A secret clearance is required on day one.", "reject"),
])
def test_only_a_clearance_you_must_already_have_rejects(desc, outcome):
    r = result(desc)
    assert ("Needs security clearance" in r.reasons) is (outcome == "reject"), r.reasons
    assert any("security clearance" in n for n in r.notes) is (outcome == "note"), r.notes


# ---------------------------------------------------------------- students
@pytest.mark.parametrize("desc", [
    "We are currently pursuing growth in new markets.", "Our team is currently studying customer churn.", "We are currently registered in Ontario.",
    "The company is currently enrolled in a carbon offset program.", "You are currently pursuing new challenges.",
])
def test_what_the_company_is_doing_is_not_a_student_requirement(desc):
    r = result(desc)
    assert r.passed and not r.notes, (r.reasons, r.notes)


@pytest.mark.parametrize("desc", [
    "Currently enrolled in a business program", "Currently pursuing a degree in Statistics", "You are currently pursuing a Bachelor's or Master's degree",
    "Must be currently pursuing a post-secondary education in computer science",
])
def test_clear_student_requirements_still_reject_graduates(desc):
    assert not result(desc).passed
    assert any("Students only" in x for x in result(desc, include_internships=True).reasons)


@pytest.mark.parametrize("desc", ["If you are currently enrolled in a university program, tell us your schedule.",
                                  "Currently pursuing a Master's degree is an asset.", "Students currently enrolled in a program are welcome to apply."])
def test_unclear_student_statements_go_to_a_person_or_pass(desc):
    r = result(desc)
    assert r.passed, r.reasons
    assert "asset" in desc or any("students" in n for n in r.notes)


@pytest.mark.parametrize("title,clear", [
    ("Student Success Data Analyst", False), ("Data Analyst, Student Affairs", False), ("Student Information Systems Analyst", False), ("Data Analyst - Student Services", False),
    ("Product Placement Analyst", False), ("Placement Specialist", False), ("Internship Program Manager", False), ("Student Data Analyst", False),
    ("Data Analyst Intern", True), ("Data Analyst (Student)", True), ("Student Analyst", True), ("Summer Student - Analytics", True), ("Data Analyst, Co-op", True),
    ("Data Analyst Internship", True), ("Work Placement - Data", True), ("Student, Data Analytics", True), ("Analytics Student Position", True),
])
def test_only_titles_of_student_jobs_count_as_internships(title, clear):
    assert bool(internship(Job("1", title, "Acme", "Toronto, ON", "", "SQL"))) is clear
    r = result("SQL", title=title)
    assert r.passed is not clear, r.reasons


# ---------------------------------------------------------------- years
@pytest.mark.parametrize("text,years", [
    ("five (5) years of experience", 5), ("Minimum of five (5) years of relevant experience", 5), ("5 (five) years of experience in analytics", 5),
    ("At least three (3) to five (5) years of experience", 3), ("Twelve years of experience required", 12),
    ("至少3年工作经验", 3), ("3年以上数据分析经验", 3), ("具有五年以上相关工作经验", 5), ("3-5年工作经验", 3), ("要求：\n1. 本科学历\n2. 两年及以上SQL经验", 2),
    ("5 years of contract management experience", 5), ("5年以上经验", 5),
    ("Bachelor's degree or 5+ years of relevant experience", None), ("Bachelor's degree and 5+ years of relevant experience", 5), ("Master's or Bachelor's degree with 5 years of experience", 5),
    ("Must provide 7 years of address history", None), ("Background check needs 5 years of employment history", None), ("Must have lived in Canada for at least 5 years", None),
    ("You must have used Python in the last 3 years", None), ("Must commit to at least 2 years", None), ("Must be available for at least 1 year", None),
    ("Join a team with over 10 years of combined experience", None), ("A driver's licence held for at least 3 years is required", None),
    ("公司成立于2010年，拥有10年行业经验", None), ("我们有20年的历史", None), ("3年经验优先", None), ("不要求3年工作经验", None), ("2024年毕业，经验不限", None),
])
def test_year_requirements_in_both_directions(text, years):
    assert required_years(text) == years


# ---------------------------------------------------------------- location
@pytest.mark.parametrize("rule", [{"rule": "cities", "cities": ["Ottawa"]}, {"rule": "none"}])
@pytest.mark.parametrize("location,expected", [
    ("Remote", None), ("Ontario, Canada", None), ("Canada", None), ("Hybrid", None), ("Multiple Locations", None), ("Remote - North America", None),
    ("Vancouver, BC", False), ("New York, NY", False), ("Toronto, ON", True),
])
def test_a_location_that_names_no_city_is_not_out_of_range(rule, location, expected):
    profile = {"basics": {"city": "Toronto"}, "relocation": {**rule, "remote_ok": None}}
    assert can_relocate_to(profile, location) is expected


def test_without_a_home_city_nothing_is_out_of_range():
    assert can_relocate_to({"relocation": {"rule": "none"}}, "Toronto, ON") is None


def test_a_remote_job_without_a_place_goes_to_a_person():
    profile = {**PROFILE, "relocation": {"rule": "cities", "cities": ["Toronto"], "remote_ok": True}}
    r = result("SQL", location="Remote", remote=True, profile=profile)
    assert r.passed and any("Remote" in n for n in r.notes)
