"""What one read of 146 real job boards showed (AJ-067), rebuilt with made-up companies: no network here."""
import io
import json
import urllib.error

import pytest

from accuratejob.ats import Board, Fetcher, Http
from accuratejob.filters import apply_filters, us_place
from accuratejob.identity import norm_city
from accuratejob.models import Job
from accuratejob.config import Settings

PROFILE = {"basics": {"country": "Canada"}, "relocation": {"rule": "all_canada", "remote_ok": True}, "target": {"years_of_experience": 1},
           "work_authorization": {"canada": "citizen", "us": "none"}, "education": [{"degree": "BSc", "graduated": "2026-06"}]}
US = "Remote role limited to the US"


def judge(location, description="SQL and Python.", remote=True):
    job = Job(id="j", title="Data Analyst", company="Acme", location=location, url="https://jobs.example.com/1", description=description, is_remote=remote)
    return apply_filters(job, Settings({"filters": {"max_years_required": 3}}), PROFILE)


class Canned:
    def __init__(self, data):
        self.data = data

    def json(self, url, body=None, **_):
        return self.data


def rows(ats, data, **kw):
    return Fetcher(Canned(data), title_ok=lambda t: True, **kw).fetch(Board(ats, board="acme", company="Acme"))


def test_several_places_of_an_ashby_job_stay_apart():
    data = {"jobs": [{"id": "1", "title": "Data Analyst", "location": "Toronto, CAN", "secondaryLocations": [{"location": "Sunnyvale, CA"}, {"location": "Toronto, CAN"}],
                      "isRemote": True, "descriptionPlain": "SQL", "jobUrl": "https://jobs.ashbyhq.com/acme/1"}]}
    [r] = rows("ashby", data)
    assert r["location"] == "Toronto, CAN; Sunnyvale, CA" and norm_city(r["location"]) == norm_city("Toronto, CAN, Sunnyvale, CA") == "toronto"
    assert judge(r["location"]).passed


def test_a_lever_job_is_found_by_its_second_place():
    data = [{"id": "1", "text": "Data Analyst", "categories": {"location": "New York", "allLocations": ["New York", "Toronto, ON"]}, "hostedUrl": "https://jobs.lever.co/acme/1", "descriptionPlain": "SQL"}]
    [r] = rows("lever", data, locations_any=["toronto"])
    assert r["location"] == "New York; Toronto, ON" and judge(r["location"], remote=False).passed


@pytest.mark.parametrize("text", ["Only US ranges are shown for this role.", "The salary shown is for US residents only."])
def test_a_pay_range_for_the_us_is_no_limit_on_who_can_apply(text):
    assert US not in judge("Boston; London; Stockholm; New York City", text).reasons


@pytest.mark.parametrize("location", ["Remote - United States", "Remote - USA", "United States", "San Francisco, CA, US; Remote, US", "San Francisco, CA or Remote, US", "New York - Remote; United States - Remote"])
def test_one_country_in_any_spelling_is_judged_the_same(location):
    assert us_place(location) and US in judge(location).reasons


@pytest.mark.parametrize("location", ["United States; United Kingdom", "New York, NY; Remote", "Remote", "Canada; United States", "Toronto, CAN; Sunnyvale, CA", "London; New York, NY"])
def test_a_place_outside_the_us_or_a_bare_remote_leaves_it_open(location):
    assert US not in judge(location).reasons


def test_a_us_location_whose_text_takes_canadians_goes_to_you():
    r = judge("Remote - United States", "No worries: you can work remotely from anywhere in the US or Canada.")
    assert r.passed and any("Canada" in n for n in r.notes)


def test_a_limit_that_says_wait_zero_seconds_is_still_waited_for(monkeypatch):
    waits, answers = [], [429, 429, 200]

    class Opener:
        def open(self, req, timeout=None):
            code = answers.pop(0)
            if code != 200:
                raise urllib.error.HTTPError(req.full_url, code, "Too Many Requests", {"Retry-After": "0"}, None)
            reply = io.BytesIO(json.dumps({"jobs": []}).encode())
            reply.headers = type("H", (), {"get_content_charset": lambda self: "utf-8"})()
            reply.geturl = lambda: req.full_url
            return reply
    monkeypatch.setattr("accuratejob.ats.urllib.request.build_opener", lambda *a: Opener())
    http = Http(min_interval_s=0, retries=2, backoff_s=5, sleep=waits.append, clock=lambda: float(sum(waits)))
    assert http.json("https://jobs.example.com/api/v1/widget/accounts/acme") == {"jobs": []}
    assert [w for w in waits if w >= 1] == [5, 10]
