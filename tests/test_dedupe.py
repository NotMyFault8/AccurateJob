"""Dedupe rules (identity.py + JobDB.insert_new). All offline; page visits use a fake fetcher."""

from __future__ import annotations

import pytest

from accuratejob.db import JobDB
from accuratejob.identity import (DIFFERENT, MAYBE, SAME, WebResolver, ats_ids, compare, identity_of,
                               norm_city, req_ids, specific_url, canonical_url)
from accuratejob.models import Job

ROLE = """We are hiring a Data Analyst to join the pricing analytics team. You will build delay and fare
models from GPS trip data covering millions of shipments, write SQL against Snowflake, and build features in
Python with pandas. You will evaluate models with time-based validation so we do not leak the future into
training, explain model errors to operations managers, and maintain weekly dashboards that the dispatch team
uses to plan capacity. Requirements: one or more years with Python and SQL, familiarity with scikit-learn or
XGBoost, and the ability to explain why a model is wrong before trying a bigger one."""
OTHER_ROLE = """We are hiring a Data Analyst for the customer marketing team. You will own campaign reporting,
run A/B tests on email and in-app promotions, maintain Tableau dashboards for the growth team, and partner with
product managers to size new loyalty features. Requirements: experience with SQL and Excel, strong
communication with non-technical stakeholders, comfort presenting results to leadership every month, and
curiosity about customer behaviour across our retail stores and the mobile app."""
EEO = """\n\nAcme is an equal opportunity employer. We provide accommodations for applicants with
disabilities throughout the recruitment process under the AODA. Our benefits include dental, vision, a pension
plan with matching, flexible hours and a learning budget for every employee across Canada."""


def job(id, *, title="Data Analyst", company="Acme Logistics Inc.", location="Toronto, ON", desc=ROLE,
        url="", site="linkedin", apply_url="", listing_url="", source_key="", job_type="", is_remote=False):
    return Job(id=id, title=title, company=company, location=location, url=url or apply_url or listing_url
               or f"https://example.org/{id}", description=desc, site=site, is_remote=is_remote,
               extra={"apply_url": apply_url, "listing_url": listing_url, "source_key": source_key,
                      "job_type": job_type})


def verdict(a, b):
    return compare(identity_of(a), identity_of(b))


# ---------------------------------------------------------------- layer 1: strong IDs
def test_same_ats_job_on_two_boards_merges_even_if_text_differs():
    li = job("li", site="linkedin", listing_url="https://www.linkedin.com/jobs/view/4012345678",
             apply_url="https://boards.greenhouse.io/acme/jobs/7654321?gh_src=linkedin", desc=ROLE[:300])
    ind = job("in", site="indeed", title="Data Analyst, Pricing (Hybrid)", company="Acme Logistics",
              listing_url="https://ca.indeed.com/viewjob?jk=ab12cd34ef",
              apply_url="https://acme.com/careers/job?gh_jid=7654321&utm_source=indeed", desc=OTHER_ROLE)
    d = verdict(li, ind)
    assert d.verdict == SAME and "greenhouse" in d.reason


def test_requisition_number_in_jd_merges_across_formats():
    a = job("a", desc=ROLE + "\n\nJob ID: R-0012345")
    b = job("b", site="indeed", title="Pricing Data Analyst", desc="**Requisition ID:** R0012345\n\n" + OTHER_ROLE)
    assert verdict(a, b).verdict == SAME


def test_workday_url_req_matches_jd_req_text():
    a = job("a", apply_url="https://acme.wd3.myworkdayjobs.com/en-US/Acme_Careers/job/Toronto-ON/Data-Analyst_JR-0045678")
    b = job("b", site="indeed", desc=ROLE + "\nJob Requisition ID: JR0045678")
    assert verdict(a, b).verdict == SAME


def test_same_platform_post_seen_again():
    a = job("a", source_key="linkedin:4012345678", desc=ROLE)
    b = job("b", source_key="linkedin:4012345678", desc=OTHER_ROLE, title="Analyst")
    assert verdict(a, b).verdict == SAME


# ---------------------------------------------------------------- layer 2: conflicting evidence is a veto
def test_different_req_numbers_never_merge_even_with_identical_jd():
    a = job("a", desc=ROLE + "\nReq #: 104411")
    b = job("b", desc=ROLE + "\nReq #: 104412")
    d = verdict(a, b)
    assert d.verdict == DIFFERENT and "Different requisition numbers" in d.reason


def test_different_ats_ids_never_merge():
    a = job("a", apply_url="https://jobs.lever.co/acme/11111111-2222-3333-4444-555555555555")
    b = job("b", apply_url="https://jobs.lever.co/acme/99999999-2222-3333-4444-555555555555")
    assert verdict(a, b).verdict == DIFFERENT


@pytest.mark.parametrize("t2,why", [("Senior Data Analyst", "Different levels"), ("Data Analyst II", "Different levels"),
                                     ("Data Analyst Intern", "Different levels"), ("Data Analyst (12-month contract)", "Different employment types")])
def test_level_and_employment_type_split(t2, why):
    d = verdict(job("a", job_type="fulltime"), job("b", title=t2))
    assert d.verdict == DIFFERENT and why in d.reason


def test_different_cities_split_but_remote_or_region_is_compatible():
    assert verdict(job("a"), job("b", location="Vancouver, BC")).verdict == DIFFERENT
    assert verdict(job("a"), job("b", location="Greater Toronto Area, Canada")).verdict == SAME
    assert verdict(job("a"), job("b", location="Canada", is_remote=True)).verdict == SAME


# ---------------------------------------------------------------- layer 3: similar content
def test_same_post_on_two_boards_without_ids_merges_despite_formatting_and_eeo():
    li = job("li", title="Data Analyst - Toronto (Hybrid)", desc=ROLE)
    ind = job("in", site="indeed", location="Toronto, ON M5V", desc="## About the role\n\n" + ROLE.replace("\n", " ") + EEO)
    d = verdict(li, ind)
    assert d.verdict == SAME, d.reason


def test_same_title_different_team_is_not_merged():
    assert verdict(job("a", desc=ROLE + EEO), job("b", desc=OTHER_ROLE + EEO)).verdict == DIFFERENT


def test_partial_overlap_is_uncertain_not_merged():
    half = ROLE.split(". ")
    mixed = ". ".join(half[:3]) + ". " + OTHER_ROLE
    assert verdict(job("a"), job("b", desc=mixed)).verdict == MAYBE


def test_short_jd_is_uncertain():
    assert verdict(job("a", desc="Data analyst. SQL."), job("b", desc="Data analyst. SQL and Python.")).verdict == MAYBE


def test_different_company_never_fuzzy_merges():
    assert verdict(job("a"), job("b", company="Maple Freight")).verdict == DIFFERENT


# ---------------------------------------------------------------- layer 4: visiting the apply link
def test_web_resolution_settles_uncertain_pair():
    a = job("a", desc="Data analyst. SQL.", apply_url="https://acme.com/careers/apply?id=55501")
    b = job("b", desc="Data analyst. SQL and Python.", site="indeed",
            listing_url="https://ca.indeed.com/viewjob?jk=zz99")
    pages = {
        "https://acme.com/careers/apply?id=55501":
            ("https://acme.wd3.myworkdayjobs.com/Acme/job/Toronto/Data-Analyst_R-77001", "<h1>Data Analyst</h1>"),
        "https://ca.indeed.com/viewjob?jk=zz99":
            ("https://ca.indeed.com/viewjob?jk=zz99",
             '<a href="https://acme.wd3.myworkdayjobs.com/Acme/job/Toronto/Data-Analyst_R-77001">Apply</a>'),
    }
    from accuratejob.identity import decide
    r = WebResolver(fetch=lambda u: pages.get(u))
    d = decide(identity_of(a), identity_of(b), r)
    assert d.verdict == SAME and "apply link" in d.reason and r.fetched == 2


def test_web_resolution_ignores_aggregator_pages_with_many_ats_links():
    b = job("b", desc="Data analyst. SQL.", listing_url="https://ca.indeed.com/viewjob?jk=zz99")
    page = ('<a href="https://boards.greenhouse.io/x/jobs/111">similar</a>'
            '<a href="https://boards.greenhouse.io/y/jobs/222">similar</a>')
    ident = identity_of(b)
    WebResolver(fetch=lambda u: (u, page)).enrich(ident)
    assert not ident.ats


# ---------------------------------------------------------------- the extraction rules themselves
@pytest.mark.parametrize("text,expected", [
    ("Job ID: R-12345", {"R12345", "#12345"}),
    ("Req #: 4521", {"4521"}),
    ("Competition No. 25-0193", {"250193", "#250193"}),
    ("Job Requisition ID: JR0012345", {"JR0012345", "#12345"}),
    ("Position: 2 openings, minimum 3+ years", set()),
    ("Posting date: 2026-12-01. Reference: 2026", set()),
])
def test_req_extraction(text, expected):
    assert req_ids(text) == expected


def test_ats_and_url_rules():
    assert ("greenhouse", "", "4012345") in ats_ids("https://job-boards.greenhouse.io/acme/jobs/4012345")
    assert canonical_url("https://www.Acme.com/jobs/123/?utm_source=x&id=9") == "https://acme.com/jobs/123?id=9"
    assert not specific_url(canonical_url("https://acme.com/careers"))          # a general careers page can't serve as identity
    assert not specific_url(canonical_url("https://www.linkedin.com/jobs/search?keywords=2024"))
    assert norm_city("Montréal, QC") == "montreal"


# ---------------------------------------------------------------- database: across nights, merging, possible duplicates
def test_db_merges_cross_platform_and_keeps_all_sources(tmp_path):
    li = job("li", listing_url="https://www.linkedin.com/jobs/view/1", source_key="linkedin:1", desc=ROLE)
    ind = job("in", site="indeed", desc="Job ID: R-5550001\n\n" + ROLE + EEO,
              listing_url="https://ca.indeed.com/viewjob?jk=aa", source_key="indeed:aa")
    later = job("in2", site="indeed", title="Pricing Analyst", desc="Requisition ID: R5550001\n" + OTHER_ROLE,
                listing_url="https://ca.indeed.com/viewjob?jk=bb", source_key="indeed:bb")
    with JobDB(tmp_path / "j.sqlite") as db:
        assert db.insert_new([li, ind]) == [li]          # same night: merged by similar content; the job ID from Indeed goes to li
        db.update("li", status="applied")
    with JobDB(tmp_path / "j.sqlite") as db:
        assert db.insert_new([later]) == []              # second night: new title and content, but the same job ID
        assert db.canonical["in2"] == "li" and db.merges[0]["into_status"] == "applied"
        n = db.conn.execute("SELECT count(*) FROM observations WHERE job_id='li'").fetchone()[0]
        assert n == 3


def test_db_records_possible_duplicate_without_merging(tmp_path):
    with JobDB(tmp_path / "j.sqlite") as db:
        db.insert_new([job("a", desc="Data analyst. SQL.")])
        assert [j.id for j in db.insert_new([job("b", desc="Data analyst. SQL and Python.")])] == ["b"]
        assert db.possible_dups and db.possible_dups[0]["other_id"] == "a"


def test_db_does_not_chain_merge_across_conflicts(tmp_path):
    a = job("a", desc=ROLE + "\nReq #: 104411")
    b = job("b", desc=ROLE)                      # no ID, same content as a → merged into a
    c = job("c", desc=ROLE + "\nReq #: 104412")  # same content as b, but its ID conflicts with a's → must be a new job
    with JobDB(tmp_path / "j.sqlite") as db:
        fresh = db.insert_new([a, b, c])
    assert [j.id for j in fresh] == ["a", "c"]
    with JobDB(tmp_path / "k.sqlite") as db:                # the other way round: b is stored first and a's ID is merged into b
        fresh = db.insert_new([b, a, c])
    assert [j.id for j in fresh] == ["b", "c"]


def test_generic_careers_url_does_not_merge_different_jobs(tmp_path):
    a = job("a", apply_url="https://acme.com/careers", desc=ROLE)
    b = job("b", apply_url="https://acme.com/careers", title="Data Engineer", desc=OTHER_ROLE)
    with JobDB(tmp_path / "j.sqlite") as db:
        assert len(db.insert_new([a, b])) == 2


def test_database_is_free_during_page_visits(tmp_path):
    """While an apply link loads, the interface can still change a job; the fetched page then decides the merge."""
    import sqlite3
    path = tmp_path / "j.sqlite"
    page = '<a href="https://acme.wd3.myworkdayjobs.com/Acme/job/Toronto/Data-Analyst_R-77001">Apply</a>'
    visits = []

    def fetch(url):
        other = sqlite3.connect(path, timeout=0.1)
        other.execute("UPDATE jobs SET status='applied' WHERE id='a'")         # raised "database is locked" before
        other.commit()
        other.close()
        visits.append(url)
        return url, page
    a = job("a", desc="Data analyst. SQL.", listing_url="https://ca.indeed.com/viewjob?jk=aa11")
    b = job("b", desc="Data analyst. SQL and Python.", site="indeed", listing_url="https://ca.indeed.com/viewjob?jk=zz99")
    c = job("c", company="Other", desc="Data analyst. SQL.")
    r = WebResolver(fetch=fetch)
    with JobDB(path) as db:
        assert [j.id for j in db.insert_new([a, b, c], resolver=r)] == ["a", "c"]
        assert db.canonical["b"] == "a" and "apply link" in db.merges[0]["reason"]
        assert db.get("a")["status"] == "applied" and not db.conn.in_transaction
    assert len(visits) == len(set(visits)) == r.fetched


def test_visit_budget_still_holds(tmp_path):
    r = WebResolver(max_fetches=1, fetch=lambda u: (u, ""))
    with JobDB(tmp_path / "j.sqlite") as db:
        db.insert_new([job("a", desc="Data analyst. SQL.", listing_url="https://ca.indeed.com/viewjob?jk=aa11"),
                       job("b", desc="Data analyst. SQL and Python.", listing_url="https://ca.indeed.com/viewjob?jk=zz99")], resolver=r)
        assert r.fetched == 1 and len(db.possible_dups) == 1


def test_stopping_during_a_visit_keeps_earlier_jobs(tmp_path):
    from accuratejob.cancel import Cancelled

    def stop(url):
        raise Cancelled
    with JobDB(tmp_path / "j.sqlite") as db:
        with pytest.raises(Cancelled):
            db.insert_new([job("a", desc="Data analyst. SQL.", listing_url="https://ca.indeed.com/viewjob?jk=aa11"),
                           job("b", desc="Data analyst. SQL and Python.", listing_url="https://ca.indeed.com/viewjob?jk=zz99")],
                          resolver=WebResolver(fetch=stop))
    with JobDB(tmp_path / "j.sqlite") as db:
        assert [j.id for j in db.pending()] == ["a"]
