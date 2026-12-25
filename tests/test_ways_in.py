"""AJ-139, Y1-Y4: other ways in on the next line, degrees by their abbreviation, education that isn't filled in, short forms of "years of experience"."""

from __future__ import annotations

import pytest

from accuratejob.config import Settings
from accuratejob.filters import apply_filters, experience
from accuratejob.models import Job
from test_eligibility import D, K, N, look

OR = ["{} or\n{}", "{}\nor {}", "{}\nor\n{}", "{}\nOR\n{}", "{} OR\n- {}", "- {}\n- or {}", "* {}\n* Or\n* {}", "• {}\nOr {}"]
YEARS = [("yrs.", "yr."), ("yrs", "yr"), ("Yrs.", "Yr."), ("years", "year")]


@pytest.mark.parametrize("line", OR)
@pytest.mark.parametrize("yrs,yr", YEARS)
@pytest.mark.parametrize("first,second,want", [
    ("Master's degree with 2 {s}", "Bachelor's degree with 5 {s} of experience", (2, 5)),
    ("5 {s} experience", "1 {o} with a Master's.", (1, 5)),
    ("5 {s} of experience", "equivalent education.", (None, 5)),
])
def test_another_way_in_counts_wherever_the_line_breaks(line, yrs, yr, first, second, want):
    text = line.format(first.format(s=yrs, o=yr), second.format(s=yrs, o=yr))
    assert experience(text) == want, text
    r, verdict = look(text)
    assert verdict == N and any("one of several ways in" in n for n in r.notes), text


def test_alternatively_names_another_way_in():
    text = "5 years of experience required. Alternatively, a Master's and 2 years of experience."
    assert experience(text) == (2, 5) and look(text)[1] == N


@pytest.mark.parametrize("text", [
    "5+ yrs. Python experience required.", "5+ yrs. Python experience required.\nStrong SQL or Excel skills.", "Minimum 5 yrs. of experience.\nOntario or Quebec",
    "PhD required.", "PhD required.\nOrganized and curious.", "5 yr. exp. required", "5 yrs. exp. required", "5 yoe required",
    "Minimum 5 years\nPreferred qualifications:\n- 3 years of SQL experience", "Minimum 5 years\nPreferred: 3 years in Python",
])
def test_a_plain_requirement_still_drops_the_job(text):
    assert look(text)[1] == D, text


@pytest.mark.parametrize("line", ["{}\nor {}", "{}.\nOr {}", "{} or {}", "{} or\n{}", "- {}\n- or {}"])
@pytest.mark.parametrize("first,second", [
    ("PhD required", "a Bachelor's degree with 2 years of experience."), ("PhD required", "equivalent experience."),
    ("Ph.D. required", "a Bachelor's degree with 2 years of experience."), ("PhD required", "B.Sc. with 2 years of experience."),
])
def test_something_instead_of_a_phd_is_a_note(line, first, second):
    r, verdict = look(line.format(first, second))
    assert verdict == N and any("PhD" in n for n in r.notes), (line, r)


@pytest.mark.parametrize("degree", ["BSc", "B.Sc.", "B.S.", "BS", "Bachelor's degree", "M.S.", "MS", "M.Sc.", "MSc", "Master's degree"])
def test_abbreviated_degrees_count_like_their_names(degree):
    alone, both = f"5 years of experience or a {degree}.", f"5 yrs. of experience or {degree} with 2 yrs. of experience."
    assert experience(alone) == (None, 5) and look(alone)[1] == N, alone
    assert experience(both) == (2, 5) and look(both)[1] == N, both


def test_ms_office_is_no_degree():
    assert experience("5 years of experience with SQL or MS Excel required") == (5, None)


MISSING = [{}, {"education": None}, {"education": []}, {"education": [{"degree": ""}]}, {"education": [{"degree": "  "}]}, {"education": [{"degree": None}]}, {"education": [{}]},
           {"education": [{"degree": "FILL_IN"}]}]


@pytest.mark.parametrize("education", MISSING)
def test_a_degree_that_is_not_filled_in_is_a_question(education):
    r = with_education("PhD required.", education)
    assert r.passed and any("names no degree" in n for n in r.notes)


def test_a_known_degree_decides_about_a_required_phd():
    assert not with_education("PhD required.", {"education": [{"degree": "BSc"}]}).passed
    assert not with_education("PhD required.", {"education": [{"degree": ""}, {"degree": "BSc"}]}).passed
    r = with_education("PhD required.", {"education": [{"degree": "PhD in Physics"}]})
    assert r.passed and not any("PhD" in n for n in r.notes)


def with_education(text, education):
    profile = {"basics": {"country": "Canada"}, "relocation": {"rule": "all_canada", "remote_ok": True}, "work_authorization": {"canada": "citizen", "us": "none"}, **education}
    return apply_filters(Job("1", "Data Analyst", "Acme", "Toronto, ON", "", text), Settings({"filters": {"max_years_required": 3}}), profile)


@pytest.mark.parametrize("text", ["5 yr exp", "5 yoe", "5 yrs exp", "5+ YOE"])
def test_ambiguous_shorthand_is_kept_with_a_note(text):
    assert experience(text) == (None, 5) and look(text)[1] == N


def test_preferred_years_alone_pass():
    assert look("5 yrs. of experience preferred.")[1] == K


# ------------------------------------------------------------ AJ-150: a dot after "yrs" before a capital letter, and a short second way in
@pytest.mark.parametrize("yrs", ["yrs.", "Yrs.", "YRS.", "yr."])
@pytest.mark.parametrize("skill", ["Python", "SQL", "Power BI", "AWS", "Java"])
@pytest.mark.parametrize("wish", ["experience preferred.", "experience is a plus.", "experience is an asset", "experience (nice to have)", "exp. preferred"])
def test_a_wish_is_a_wish_before_a_name_with_a_capital(yrs, skill, wish):
    text = f"5 {yrs} {skill} {wish}"
    assert experience(text)[0] is None and look(text)[1] != D, text


@pytest.mark.parametrize("text", ["5 yrs. Python preferred.", "Minimum 5 yrs. Python experience preferred.", "At least 5 yrs. Strong SQL skills preferred.", "Junior - 5 yr exp"])
def test_what_may_be_one_sentence_or_two_is_a_note(text):
    assert experience(text) == (None, 5) and look(text)[1] == N


@pytest.mark.parametrize("text", [
    "5 yrs. Python", "5 yrs. Python required.", "5+ yrs. Python experience.", "5 yrs. SQL required. Python preferred.", "Minimum 5 yrs. We prefer Python.", "5 yrs. of experience. Bachelor's degree preferred.",
    "Minimum 5 yrs. Bachelor's degree preferred.", "At least 5 yrs. BSc preferred.", "At least 5 yrs.\nPython preferred.", "Minimum 5 yoe", "At least 5 yrs exp", "5 years of experience required. 2 yr exp in SQL."])
def test_a_requirement_before_a_wish_still_drops_the_job(text):
    assert experience(text) == (5, None) and look(text)[1] == D, text


@pytest.mark.parametrize("short", ["2 yr exp", "2 yrs exp", "2 yr. exp.", "2 yrs. exp", "2 yoe", "2 YOE", "2+ yrs of exp"])
@pytest.mark.parametrize("line", ["5 years of experience, or {} with a Master's degree", "5+ years of experience or\n{} with an MSc.", "Requires 5 years of experience or {} with a Master's.",
                                  "Master's with {} or Bachelor's with 5 years of experience", "{} with a Master's; 5 years of experience with a Bachelor's", "Bachelor's and 5 years of experience\nor\nMaster's and {}"])
def test_a_shorter_way_in_counts_in_its_short_form(line, short):
    text = line.format(short)
    assert experience(text) == (2, 5) and look(text)[1] == N, text


def test_a_way_in_with_its_dot_before_a_capital():
    assert experience("5 yrs. Python experience or a Master's degree.") == (None, 5)
    assert experience("5 yrs. Python with a Bachelor's or 2 yrs. Python with a Master's")[0] == 2


@pytest.mark.parametrize("wish", ["preferred", "nice to have", "a plus", "strongly preferred", "preferred, not required", "an asset", "optional"])
@pytest.mark.parametrize("what", ["5+ years of experience", "5 years of Python experience", "5 yrs. Python experience", "Bachelor's degree and 5 years of experience"])
def test_a_wish_in_brackets_is_about_the_years(what, wish):
    assert look(f"{what} ({wish})")[1] != D and look(f"Requirements:\n- {what} ({wish})\n- SQL")[1] != D


@pytest.mark.parametrize("text", ["5 years of experience (banking preferred)", "5 years of experience required (Python preferred)", "5 years of experience, ideally in banking"])
def test_a_wish_about_the_field_leaves_the_years_required(text):
    assert look(text)[1] == D


# ---------------------------------------------------------------- AJ-180: own sentences, tried on f0b3c6e
@pytest.mark.parametrize("text", [
    "Bonus points if you have 6+ years of experience in consulting!", "Bonus: 5+ years of experience in retail.", "Bonus points for 5+ years of experience in retail.",
    "Extra points for 5+ years of experience with SAP.", "Even better if you have 5+ years of experience.", "Even better: 5+ years of experience.",
    "Experience with 10+ years of historical data is common here.", "Experience in cleaning 8 years of archived sales records.",
])
def test_a_bonus_and_the_age_of_the_data_ask_nothing(text):
    r, verdict = look(text)
    assert verdict == K and experience(text) == (None, None), (text, r)


@pytest.mark.parametrize("text,want", [
    ("7+ years of experience for the Senior level, 1+ years for the Intermediate level.", (None, 7)),
    ("5+ years of experience for a senior analyst, 1+ for a junior analyst.", (None, 5)),
    ("Analyst I: 1+ years of experience.\nAnalyst II: 5+ years of experience.", (1, 5)),
    ("Data Analyst 1: 0-2 years of experience\nData Analyst 2: 5+ years of experience", (0, 5)), ("Data Engineer II - 2+ years of experience\nData Engineer III - 5+ years of experience", (2, 5)),
    ("Typically 5+ years of experience; new graduates are welcome to apply.", (None, 5)),
    ("5+ years of experience. New grads are encouraged to apply as well.", (None, 5)),
    ("We welcome recent graduates. 5+ years of experience.", (None, 5)),
])
def test_several_levels_and_welcome_graduates_are_yours_to_read(text, want):
    r, verdict = look(text)
    assert experience(text) == want and verdict == N, (text, r)


@pytest.mark.parametrize("text", [
    "We require 8+ years of experience.", "Our team requires 6+ years of experience.",
    "At least 5 years of experience as a senior analyst. Bonus if you know dbt.", "5+ years of experience with historical data.", "5+ years of data analysis experience working with historical data.",
    "Must have 5+ years of experience for the senior level.", "5+ years of experience mentoring junior analysts for senior leaders.", "Analyst II: 5+ years of experience.", "Requirement 1: 5+ years of experience.\nRequirement 2: 2 years of SQL experience.",
    "5+ years of experience required. New graduates will not be considered.", "5+ years of experience required. Annual bonus and benefits.", "Must have 5+ years of historical research experience.",
])
def test_and_plain_requirements_near_such_words_still_drop_the_job(text):
    assert look(text)[1] == D, text
