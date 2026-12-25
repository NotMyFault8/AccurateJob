"""AJ-055: an adversarial second look at the hard filters (AJ-017 #2/#6/#7). A clear statement you don't meet drops the job (D), one that can be
read both ways, or a profile field you left empty, asks you (N), everything else passes in silence (K). A wrong D is the worst outcome: you never see the job."""
import pytest

from accuratejob.config import Settings
from accuratejob.db import JobDB
from accuratejob.eligibility import work_status
from accuratejob.filters import apply_filters, experience, only_upper_limit, required_years
from accuratejob.identity import is_job_site
from accuratejob.matching import title_match
from accuratejob.models import Job
from accuratejob.profile_rules import can_relocate_to, provinces_in

D, N, K = "drop", "note", "keep"


def look(text, *, canada="citizen", us="none", location="Toronto, ON", remote=False, title="Data Analyst", education=True, relocation=None, **filters):
    work = {"canada_requires_sponsorship": filters.pop("sponsor")} if "sponsor" in filters else {}
    profile = {"basics": {"country": "Canada"}, "relocation": relocation or {"rule": "all_canada", "remote_ok": True},
               "education": [{"degree": "BSc", "graduated": "2024-06"}] if education else [], "work_authorization": {"canada": canada, "us": us, **work}}
    r = apply_filters(Job("1", title, "Acme", location, "", text, is_remote=remote), Settings({"filters": {"max_years_required": 3, **filters}}), profile)
    return r, D if not r.passed else N if r.notes else K


# ---------------------------------------------------------------- citizen, permanent resident, permit
@pytest.mark.parametrize("said,country,status", [
    ("citizen", "us", "citizen"), ("US citizen", "us", "citizen"), ("green_card", "us", "permanent"), ("Green card holder", "us", "permanent"), ("permanent_resident", "canada", "permanent"),
    ("Canadian citizen", "canada", "citizen"), ("pgwp", "canada", "permit"), ("employer_specific", "canada", "employer"), ("none", "us", "none"),
    ("non-citizen", "us", ""), ("not a citizen", "us", ""), ("Canadian citizen, TN eligible", "us", ""), ("FILL_IN", "us", ""), ("", "us", ""), (None, "us", ""), ("citizenship pending", "us", ""),
])
def test_only_the_choices_of_the_form_count_as_a_status(said, country, status):
    assert work_status({"work_authorization": {country: said}}, country) == status


@pytest.mark.parametrize("text,us,want", [
    ("Must be a U.S. citizen.", "none", D), ("Must be a U.S. citizen.", "citizen", K), ("Must be a U.S. citizen.", "green_card", D),
    ("Must be a U.S. citizen or green card holder.", "green_card", K), ("Must be a U.S. citizen or lawful permanent resident.", "green_card", K),
    ("Must be a U.S. citizen or permanent resident.", "none", D), ("Green card holders and US citizens only.", "none", D),
    ("Must be a U.S. citizen.", "not a citizen", N), ("Must be a U.S. citizen.", "non-citizen", N), ("Must be a U.S. citizen.", "Canadian citizen", N),
    ("Must be a U.S. citizen.", "FILL_IN", N), ("Must be a U.S. citizen.", "", N),
    ("U.S. Person status required.", "none", N), ("U.S. Person status required.", "green_card", K),
    ("Non-U.S. citizens are welcome to apply.", "none", K), ("No US citizenship needed.", "none", K), ("U.S. citizenship is not required.", "none", K),
])
def test_us_citizens_green_cards_and_blanks(text, us, want):
    r, got = look(text, us=us)
    assert got == want, (r.reasons, r.notes)


@pytest.mark.parametrize("text,canada,want", [
    ("Must be a Canadian citizen.", "citizen", K), ("Must be a Canadian citizen.", "permanent_resident", D), ("Must be a Canadian citizen.", "FILL_IN", N), ("Canadian citizenship is required.", "permanent_resident", D),
    ("Must be a Canadian citizen or permanent resident.", "permanent_resident", K), ("Must be a Canadian citizen or permanent resident.", "open_work_permit", D),
    ("Must hold Canadian citizenship (PR is not sufficient).", "permanent_resident", D), ("Must hold Canadian citizenship (PR is not sufficient).", "citizen", K),
    ("Must hold Canadian citizenship (PR is not sufficient).", "", N), ("Must be a Canadian citizen (permanent residents do not qualify).", "permanent_resident", D),
    ("Must be a Canadian citizen or permanent resident (a study permit is not sufficient).", "permanent_resident", K),
    ("Must be a Canadian citizen or PR (expired PR cards are not accepted).", "permanent_resident", K), ("Must be a Canadian citizen or permanent resident (pending PR status is not accepted).", "permanent_resident", K),
    ("Must be a Canadian citizen or permanent resident, and permanent residents will not be considered differently.", "permanent_resident", K),
    ("Must be a Canadian citizen or a permanent resident (applications for PR are not sufficient).", "permanent_resident", K),
    ("You must be eligible to work in Canada.", "", N), ("You must be eligible to work in Canada.", "FILL_IN", N), ("Must be authorized to work in Canada.", None, N),
    ("Must be authorized to work in Canada.", "pgwp", K), ("We are eligible for tax credits in Canada.", "", K),
    ("If you are not authorized to work in Canada, we will sponsor you.", "none", N), ("If you are not authorized to work in Canada, we will sponsor you.", "pgwp", K),
    ("Applicants must have Canadian citizenship or PR status.", "pgwp", D), ("Applicants must have Canadian citizenship or PR status.", "permanent_resident", K),
    ("This opportunity is only open to Canadian citizens and permanent residents.", "pgwp", D), ("Must be a citizen or permanent resident.", "pgwp", D),
    ("Must be a Canadian citizen, permanent resident, or hold a valid work permit.", "pgwp", K), ("Must be a Canadian citizen, permanent resident, or hold a valid work permit.", "employer_specific", N),
    ("Must be a Canadian citizen, permanent resident, or person authorized to work in Canada.", "pgwp", K), ("Must be a US or Canadian citizen.", "citizen", K), ("Must be a US or Canadian citizen.", "permanent_resident", D),
    ("Candidates must be legally entitled to work in Canada.", "open_work_permit", K), ("You must be eligible to work in Canada.", "none", D), ("You must be eligible to work in Canada.", "employer_specific", N),
    ("Canadian citizens and permanent residents will be given priority.", "pgwp", K), ("Preference will be given to Canadian citizens and permanent residents.", "pgwp", K),
    ("We value being good corporate citizens.", "pgwp", K), ("Must be a good citizen of the codebase.", "pgwp", K), ("You must have experience serving Canadian citizens.", "pgwp", K),
    ("We do not discriminate on the basis of citizenship.", "pgwp", K), ("Employment is not contingent on Canadian citizenship.", "pgwp", K),
])
def test_canadian_citizens_permanent_residents_and_permits(text, canada, want):
    r, got = look(text, canada=canada)
    assert got == want, (r.reasons, r.notes)


@pytest.mark.parametrize("text,need,want", [
    ("We are unable to sponsor work visas for this role.", True, D), ("Must be authorized to work in Canada without sponsorship.", True, D), ("We do not offer visa sponsorship.", True, D),
    ("We are unable to sponsor work visas for this role.", False, K), ("We are unable to sponsor work visas for this role.", None, K), ("Visa sponsorship is available.", True, K),
    ("You will not only manage events but also find sponsors.", True, K), ("We cannot sponsor visas for our US offices.", True, K),
])
def test_an_employer_that_does_not_sponsor(text, need, want):
    r, got = look(text, canada="employer_specific", sponsor=need)
    assert got == want, (r.reasons, r.notes)


# ---------------------------------------------------------------- allowed to work in the US, and living there
@pytest.mark.parametrize("text,us,location,want", [
    ("Must be authorized to work in the US.", "none", "Remote", D), ("Must be authorized to work in the US.", "", "Remote", N), ("Must be authorized to work in the US.", "citizen", "Remote", K),
    ("Must be based in the US.", "citizen", "Remote", D), ("US-based applicants only.", "none", "Remote", D), ("Must be authorized to work in the US or Canada.", "none", "Remote", K),
    ("Must be authorized to work in the country of employment.", "none", "Remote - Canada", K), ("Our US-based clients love us.", "none", "Remote - Canada", K),
])
def test_us_work_permits_are_not_us_addresses(text, us, location, want):
    r, got = look(text, us=us, location=location, remote=True)
    notes = [n for n in r.notes if not n.startswith("Rules can't judge location")]
    assert (D if not r.passed else N if notes else K) == want, (r.reasons, r.notes)


# ---------------------------------------------------------------- years
@pytest.mark.parametrize("text", [
    "Up to 5 years of experience.", "Less than 5 years of experience.", "Fewer than 5 years experience required.", "No more than 5 years of experience.", "Maximum of 5 years of experience.",
    "Not more than 6 years of experience", "under 5 years of experience", "5 years of experience or less.", "5 years or fewer of experience", "5 years of experience maximum.", "Entry level (max 5 years of experience).",
    "Experience: < 5 years", "Experience: <=5 years", "Experience ≤ 5 years",
    "不超过5年工作经验", "5年以下工作经验", "最多5年工作经验",
])
def test_an_upper_limit_is_no_minimum(text):
    assert experience(text) == (None, None) and only_upper_limit(text) and look(text)[1] == K


@pytest.mark.parametrize("text", [
    "Minimum 5 years of experience.", "No less than 5 years of experience.", "Not less than five years of experience", "No fewer than 5 years of experience", "More than 5 years of experience.",
    "Over 5 years of experience required", "至少5年工作经验", "不少于5年工作经验", "Experience: 5+ years", "Must have 5+ years of experience; Python preferred.", "5+ years of experience required, Python preferred.",
    "5+ years of experience required (SQL is an asset).", "5+ years of experience, preferably in banking.", "5+ years of experience (banking preferred).", "5+ years of experience, ideally in a startup.",
    "Requirements:\n- 5+ years in data analysis or a related field\n- SQL", "Work with SQL daily and bring 5+ years of experience.", "5+ years of experience in SQL or Python.",
    "Bachelor's degree with 5+ years of experience.", "Master's degree with 3 years of Python and 5 years of SQL experience.", "> 5 years of experience", "BSc and 5 years of experience; MSc and 2 years preferred.", "5+ yrs. Python experience required.", "5+ years of experience\nOrganized and careful",
    "Requirements:\n5+ years of experience\npython and sql",
    "Master's degree with 3 years of Python experience; 5 years of SQL experience.", "5 years of experience required; SQL or Python.",
    "Bachelor's degree; 5 years of experience; 2 years of SQL experience", "- Bachelor's degree and 5+ years of experience\n- 3+ years of SQL experience", "Bachelor's degree and 5+ years of experience.", "5+ years of experience and a bachelor's or master's degree.", "5+ years of experience with SQL and a degree in math or statistics.",
    "Minimum Qualifications:\n- 5+ years of experience\nPreferred Qualifications:\n- SQL", "Must-haves:\n- 5+ years of experience\nNice-to-haves:\n- Tableau",
    "Required skills:\n- 5+ years of Python\nPreferred skills:\n- 8+ years of SQL", "Nice to have\n- 9+ years of Python\nRequirements\n- 5+ years of experience",
])
def test_a_clear_minimum_still_drops_the_job(text):
    assert required_years(text) == 5 and look(text)[1] == D


@pytest.mark.parametrize("text", [
    "Preferred: 5+ years of experience.", "Ideally 5+ years of experience.", "Preferably 5+ years of experience.", "Qualifications (preferred):\n- 7+ years of experience", "What would make you stand out:\n- 7+ years of experience",
    "Bonus points if you have:\n- 5+ years of experience\nWhat you'll do:\n- Reports", "Our founders have 20 years of experience.", "Report to a manager with 10+ years of experience",
    "Work with a mentor who has 10 years of experience.", "You'll be mentored by engineers with 15 years of experience.",
])
def test_extras_and_other_peoples_years_ask_nothing(text):
    assert experience(text)[0] is None and look(text)[1] == K


@pytest.mark.parametrize("text,years", [
    ("Master's with 2 years of experience or Bachelor's with 5 years of experience.", (2, 5)), ("BSc + 5 years of experience or MSc + 2 years of experience.", (2, 5)),
    ("5+ years of experience, or a Master's degree and 2 years of experience.", (2, 5)), ("5 years of experience or a bachelor's degree.", (None, 5)), ("5+ years of experience or equivalent education.", (None, 5)),
    ("Bachelor's degree with 5+ yr. experience; Master's degree with 2+ yr. experience", (2, 5)), ("Bachelor's degree with 5+ yrs. experience or Master's degree with 2+ yrs. experience", (2, 5)),
    ("Bachelor's degree and 5 yrs\nMaster's degree and 2 yrs experience", (2, 5)), ("Bachelor's degree with 5\nyears of experience or Master's degree with 2 years of\nexperience", (2, 5)),
    ("Master's degree with 2 yrs. of experience\nor\nBachelor's degree with 5 years of experience", (2, 5)), ("- Bachelor's degree with 5 years of experience\n- or Master's degree with 2 yrs", (2, 5)),
    ("5+ years of experience.\nOr equivalent education.", (None, 5)),
    ("MSc and 2 years; BSc and 5 years of experience.", (2, 5)), ("PhD; or Master's with 3 years; or Bachelor's with 6 years of experience", (3, 6)),
    ("5 years of experience; or 2 years with a Master's.", (2, 5)), ("5 years of experience; or equivalent education.", (None, 5)),
    ("5 years of experience; or, for PhDs, 2 years of experience.", (2, 5)),
    ("- M.S. in Statistics, or another quantitative field with 4+ years of relevant industry experience; or a Ph.D. in a related field with 2+ years of relevant industry experience.", (2, 4)),
    ("PhD, or Master's with 3 years, or Bachelor's with 6 years of experience.", (3, 6)), ("Master's with 2 years or Bachelor's with 5 years of experience.", (2, 5)),
    ("- PhD with 3+ years, MS or MA with 6+ years, or BS or BA with 8+ years of data science experience", (3, 8)),
    ("One of:\n- Bachelor's degree and 5+ years of experience\n- Master's degree and 2+ years of experience", (2, 5)),
    ("5+ years with a Bachelor's, 2+ years with a Master's (relevant experience).", (2, 5)), ("5 years' experience with a BSc, 2 years with an MSc.", (2, 5)),
    ("Master's degree and 2 years, or Bachelor's degree and at least 5 years of related experience.", (2, 5)),
    ("PhD required or 5 years of equivalent experience.", (None, 5)), ("Senior: 6+ years of experience. Junior: 1+ years of experience.", (1, 6)), ("Level I: 0-2 years of experience\nLevel II: 5+ years of experience", (0, 5)),
])
def test_one_of_several_ways_in_goes_to_you(text, years):
    assert experience(text) == years
    r, got = look(text)
    assert got == N and any(f"names {years[1]} years" in n for n in r.notes), (r.reasons, r.notes)


def test_a_range_counts_from_its_lower_end():
    assert [required_years(t) for t in ("You have between 1 and 5 years of experience.", "1-5 years of experience.", "1 to 5 years experience")] == [1, 1, 1]


# ---------------------------------------------------------------- students and registrations
@pytest.mark.parametrize("text,want", [
    ("Must be registered as a full-time student.", D), ("Must be enrolled full-time in a post-secondary program.", D), ("Must be registered in a co-op program.", D), ("Currently registered at a Canadian university.", D),
    ("Must be currently registered with the Professional Engineers of Ontario.", K), ("Must be registered with the College of Nurses.", K), ("Must be registered in good standing with CPA Ontario.", K),
    ("Must be currently registered with FINTRAC.", K), ("Must be enrolled in the company benefits plan.", K), ("Must be currently enrolled in CFA Level II or willing to enrol.", K),
])
def test_a_professional_register_is_no_school(text, want):
    r, got = look(text)
    assert got == want, (r.reasons, r.notes)


def test_students_only_without_a_graduation_date_asks_you():
    r, got = look("You must be currently enrolled in a university program.", education=False)
    assert got == N and any("no graduation date" in n for n in r.notes)
    assert look("SQL", title="Data Analyst Intern", education=False)[1] == D             # the title is clear, and internships are off


# ---------------------------------------------------------------- places
def test_a_job_in_several_places_needs_one_that_suits_you():
    assert provinces_in("Vancouver, BC or Toronto, ON") == {"BC", "ON"} and provinces_in("Toronto, ON; New York, NY") == {"ON"} and provinces_in("Newfoundland and Labrador") == {"NL"}
    ontario, cities = {"relocation": {"rule": "provinces", "provinces": ["ON"]}}, {"relocation": {"rule": "cities", "cities": ["York"]}}
    assert can_relocate_to(ontario, "Vancouver, BC or Toronto, ON") is True and can_relocate_to(ontario, "Vancouver, BC") is False
    assert can_relocate_to({"relocation": {"rule": "all_canada"}}, "New York, NY; Toronto, ON") is True
    assert can_relocate_to(cities, "New York, NY") is False and can_relocate_to(cities, "York, ON") is True
    assert look("SQL", location="Vancouver, BC / Toronto, ON", remote=True, relocation={"rule": "provinces", "provinces": ["ON"], "remote_ok": True})[1] == K
    assert look("SQL", location="Toronto, CA")[1] == K and look("SQL", location="")[1] == N and look("SQL", location="San Francisco, CA")[1] == N


# ---------------------------------------------------------------- job sites, titles, second chances
@pytest.mark.parametrize("url", ["https://linkedin。com/jobs", "https://ｌinkedin.com/", "https://user@www.linkedin.com/x", "https://LINKEDIN.COM:443/", "https://www.indeed.com./", "https://www.linked%69n.com/", "//ca.indeed.com/viewjob"])
def test_no_spelling_of_a_job_site_gets_through(url):
    assert is_job_site(url)
    from accuratejob.ats import Http
    with pytest.raises(Exception, match="(?i)job site|never"):
        Http().text(url if url.startswith("https") else "https:" + url)


def test_companies_with_similar_names_are_no_job_sites():
    assert not any(map(is_job_site, ["https://www.monsterenergy.com", "https://indeedflex.com", "https://linkedin.com.example.org"]))


@pytest.mark.parametrize("title,role,want", [
    ("Data Analysts", "Data Analyst", 1), ("ML Engineer", "Machine Learning Engineer", 1), ("Machine Learning Engineer", "ML Engineer", 1), ("BI Analyst", "Business Intelligence Analyst", 1),
    ("高级数据分析师", "数据分析师", 1), ("Policy Analyst", "Data Analyst", 0.25), ("Business Analyst", "Data Analyst", 0.25), ("Nurse", "Data Analyst", 0),
])
def test_titles_match_in_their_usual_spellings(title, role, want):
    assert title_match(title, [role]) == want


def test_a_short_keyword_is_a_word_not_a_part_of_one():
    assert look("SQL", title="Maintenance Planner", title_include_any=["AI"])[1] == D and look("SQL", title="AI Engineer", title_include_any=["AI"])[1] == K
    assert look("SQL", title="Data Analytics Lead", title_include_any=["analy"])[1] == K


def test_a_job_the_filters_left_out_returns_when_your_profile_changes(tmp_path):
    with JobDB(tmp_path / "jobs.db") as db:
        for i, text in enumerate(("Must be a Canadian citizen.", "Requires 9+ years of experience.")):
            db.insert_new([Job(f"j{i}", f"Analyst {i}", "Acme", "Toronto, ON", f"https://acme.example/{i}", text)])
            db.update(f"j{i}", status="filtered_out", notes={"filter": ["x"]})
        assert db.reopen_filtered(lambda job: look(job.description, canada="permanent_resident")[1] != D) == 0
        assert db.reopen_filtered(lambda job: look(job.description, canada="citizen")[1] != D) == 1
        assert [j.id for j in db.pending()] == ["j0"] and db.get("j1")["status"] == "filtered_out"
