import json
import urllib.error
from datetime import datetime, timedelta

import pytest

from accuratejob import cancel
from accuratejob.db import JobDB
from accuratejob.models import Job
from accuratejob.postings import CLOSED, OPEN, UNKNOWN, check_posting, page_state, review

GH = "https://boards.greenhouse.io/acme/jobs/1234567"


class FakeHttp:
    def __init__(self, pages):
        self.pages, self.asked = pages, []

    def _get(self, url):
        self.asked.append(url)
        r = self.pages.get(url, 403)
        if isinstance(r, int):
            raise urllib.error.HTTPError(url, r, "x", {}, None)
        return url, r

    def open(self, url, **_):
        return self._get(url)

    page = _get


def ld(**kw):
    return '<script type="application/ld+json">' + json.dumps({"@type": "JobPosting", "title": "Analyst", **kw}) + "</script>"


def test_only_clear_signs_close_a_posting():
    assert page_state("<p>This job is no longer available.</p>")[0] == CLOSED
    assert page_state("<p>The position has been filled</p>")[0] == CLOSED
    assert page_state("<script>var m='This job is no longer available'</script><p>Apply</p>")[0] == UNKNOWN
    assert page_state(ld(validThrough="2020-01-01T00:00"))[0] == CLOSED
    assert page_state(ld(validThrough="2999-01-01") + "<p>other position has been filled</p>")[0] == OPEN
    assert page_state("<p>We closed our Boston office</p>")[0] == UNKNOWN


def test_ats_api_decides_and_a_refusal_does_not():
    api = "https://boards-api.greenhouse.io/v1/boards/acme/jobs/1234567"
    assert check_posting([GH], FakeHttp({api: 404}))[0] == CLOSED
    assert check_posting([GH], FakeHttp({api: "{}"}))[0] == OPEN
    for code in (403, 429, 500):
        assert check_posting([GH], FakeHttp({api: code}))[0] == UNKNOWN
    sr = "https://jobs.smartrecruiters.com/Acme/743999000"
    assert check_posting([sr], FakeHttp({"https://api.smartrecruiters.com/v1/companies/Acme/postings/743999000": '{"active": false}'}))[0] == CLOSED
    wd = "https://acme.wd3.myworkdayjobs.com/en-US/Careers/job/Toronto/Analyst_R123"
    http = FakeHttp({})
    check_posting([wd], http)
    assert http.asked == ["https://acme.wd3.myworkdayjobs.com/wday/cxs/acme/Careers/job/Toronto/Analyst_R123"]


def test_job_sites_are_never_asked():
    http = FakeHttp({})
    assert check_posting(["https://ca.indeed.com/viewjob?jk=1", "https://www.linkedin.com/jobs/view/1", "ftp://x"], http) == (UNKNOWN, "")
    assert not http.asked


def add(db, jid, url, status="new", age=10, site="greenhouse"):
    db.insert_new([Job(jid, f"Analyst {jid}", f"Co {jid}", "Toronto", url, "SQL " * 30, site=site)])
    db.update(jid, status=status, score=5)
    db.conn.execute("UPDATE jobs SET first_seen=?, last_seen=NULL WHERE id=?", ((datetime.now() - timedelta(days=age)).isoformat(), jid))
    db.conn.commit()


def test_review_closes_the_backlog_and_only_marks_ready_jobs(tmp_path):
    page = "https://acme.example/jobs/{}".format
    with JobDB(tmp_path / "j.sqlite") as db:
        add(db, "gone", page(1))
        add(db, "ready", page(2), "tailored")
        add(db, "open", page(3), "deferred", age=90)
        add(db, "fresh", page(4), age=1)
        add(db, "old", "https://ca.indeed.com/viewjob?jk=5", "deferred", age=45, site="indeed")
        add(db, "applied", page(6), "applied", age=90)
        http = FakeHttp({page(1): 404, page(2): 410, page(3): ld()})
        out = review(db, threshold=3, http=http)
        assert {k: [x["id"] for x in out[k]] for k in ("closed", "flagged", "expired")} == {"closed": ["gone"], "flagged": ["ready"], "expired": ["old"]}
        assert db.get("ready")["status"] == "tailored" and db.get("ready")["closed_at"]
        assert db.get("applied")["status"] == "applied" and page(4) not in http.asked
        assert {j.id for j in db.pending(3)} == {"open", "fresh"}
        http.asked.clear()
        review(db, threshold=3, http=http)
        assert not http.asked                       # just checked


def test_closed_jobs_open_again_when_the_employer_lists_them(tmp_path):
    with JobDB(tmp_path / "j.sqlite") as db:
        for site, url in (("greenhouse", GH), ("indeed", "https://ca.indeed.com/viewjob?jk=77")):
            add(db, site, url, site=site)
            db.close_posting(site, "The job page no longer exists")
            db.insert_new([Job(site, f"Analyst {site}", f"Co {site}", "Toronto", url, "SQL " * 30, site=site)])
        assert db.get("greenhouse")["status"] == "new" and not db.get("greenhouse")["closed_at"]
        assert db.get("indeed")["status"] == "closed"
        db.close_posting("greenhouse", "x")
        db.update("greenhouse", status="new")       # you reopen it: it isn't dropped again at once for its age
        db.conn.execute("UPDATE jobs SET first_seen='2020-01-01T00:00:00' WHERE id='greenhouse'")
        assert not review(db, threshold=3)["expired"]


def test_marking_an_applied_job_closed_keeps_its_history(tmp_path):
    with JobDB(tmp_path / "j.sqlite") as db:
        add(db, "a", GH, "applied")
        db.update("a", status="closed")
        assert [e["status"] for e in db.history("a")] == ["applied"]


def test_limit_and_stop(tmp_path):
    with JobDB(tmp_path / "j.sqlite") as db:
        for i in range(5):
            add(db, f"j{i}", f"https://acme.example/jobs/{i}")
        assert review(db, threshold=3, http=FakeHttp({}), limit=2)["checked"] == 2

        class Stop(FakeHttp):
            def page(self, url):
                raise cancel.Cancelled("stop")
        with pytest.raises(cancel.Cancelled):
            review(db, threshold=3, http=Stop({}))
