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
