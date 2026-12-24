"""Throttling, ATS direct, resume ordering, score calibration, model profiles, experiments. All offline (fake network)."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from accuratejob import ats as A
from accuratejob.calibration import auc, calibrate, load_outcomes, wilson
from accuratejob.config import Settings, load_personal, load_settings
from accuratejob.db import JobDB
from accuratejob.embeddings import Embedder
from accuratejob.filters import title_has
from accuratejob.model_profiles import apply_profile, profiles, with_overrides
from accuratejob.models import Job
from accuratejob.resume import resume_markdown, tailor_resume
from accuratejob.throttle import Pacer, is_rate_limited

ROOT = Path(__file__).resolve().parents[1]


# ---------------------------------------------------------------- throttling
class Clock:
    def __init__(self):
        self.t = 1000.0
        self.slept = []

    def now(self):
        return self.t

    def sleep(self, s):
        self.slept.append(s)
        self.t += s


def pacer(tmp_path, cfg=None, clock=None):
    clock = clock or Clock()
    import random
    return Pacer(cfg or {}, tmp_path / "rl.json", sleep=clock.sleep, clock=clock.now, rng=random.Random(0)), clock


def test_rate_limit_detection():
    assert is_rate_limited({"linkedin": "response status code 429 (blocked: use a proxy)"})
    assert is_rate_limited("unexpected page with no jobs (blocked?)")
    assert not is_rate_limited({}, {"indeed": "no jobs found"})


def test_pacer_spacing_and_search_cap(tmp_path):
    p, clock = pacer(tmp_path, {"indeed": {"min_interval_s": 10, "jitter_s": 0, "max_searches": 2}})
    ok = lambda: ([{"x": 1}], {}, {})
    assert p.call("indeed", ok)[3] == "ok"
    assert p.call("indeed", ok)[3] == "ok"
    assert clock.slept == [10]                       # waits the full minimum interval before the second search
    assert "cap" in p.skip_reason("indeed")


def test_pacer_backoff_trip_and_cooldown(tmp_path):
    p, clock = pacer(tmp_path, {"linkedin": {"retries": 1, "backoff_s": 100, "cooldown_hours": 12, "min_interval_s": 0, "jitter_s": 0}})
    calls = []

    def limited():
        calls.append(1)
        return [], {"linkedin": "response status code 429"}, {}
    rows, errors, _, status, attempts = p.call("linkedin", limited)
    assert status == "rate_limited" and attempts == 2 and len(calls) == 2
    assert 100 <= clock.slept[0] <= 130               # exponential backoff + jitter
    assert "ripped" in p.skip_reason("linkedin")
    state = json.loads((tmp_path / "rl.json").read_text())
    assert state["linkedin"]["cooldown_until"] == pytest.approx(clock.t + 12 * 3600, abs=1)
    p2, _ = pacer(tmp_path, clock=clock)              # next run: skipped during the cooldown
    assert "Cooling down" in p2.skip_reason("linkedin")
    clock.t += 13 * 3600
    assert p2.skip_reason("linkedin") is None
    p2.call("linkedin", lambda: ([{"x": 1}], {}, {}))
    assert "linkedin" not in json.loads((tmp_path / "rl.json").read_text())   # the cooldown is cleared after a success


def test_collect_records_throttle_skips(tmp_path, monkeypatch):
    import pandas as pd
    import jobspy

    def fake_scrape(**kw):
        if kw["site_name"] == "linkedin":
            df = pd.DataFrame([])
            df.attrs = {"errors": {"linkedin": "response status code 429"}}
            return df
        df = pd.DataFrame([{"site": "indeed", "job_url": f"https://ca.indeed.com/viewjob?jk={kw['search_term'][:3]}1",
                            "title": "Data Analyst", "company": "Acme", "location": "Toronto, ON",
                            "description": "SQL and Python reporting for the operations team. " * 5}])
        df.attrs = {}
        return df
    monkeypatch.setattr(jobspy, "scrape_jobs", fake_scrape)
    from accuratejob.discovery import collect
    s = Settings(raw={"discovery": {"sites": ["linkedin", "indeed"],
                                    "searches": [{"term": "data analyst"}, {"term": "bi analyst"}],
                                    "rate_limit": {"linkedin": {"retries": 0, "min_interval_s": 0, "jitter_s": 0, "page_delay_s": None,
                                                                "detail_delay_s": None},
                                                   "indeed": {"min_interval_s": 0, "jitter_s": 0}}},
                      "paths": {"output_dir": "out"}}, root=tmp_path)
    jobs, path = collect(s, sleep=lambda _: None)
    searches = [json.loads(l) for l in (path / "raw/searches.jsonl").read_text().splitlines()]
    assert [x["status"] for x in searches if x["source"] == "linkedin"] == ["rate_limited", "skipped"]
    assert {x["status"] for x in searches if x["source"] == "indeed"} == {"ok"}
    manifest = json.loads((path / "manifest.json").read_text())
    assert manifest["status"] == "partial" and len(jobs) == 2


def test_title_exclusion_optional_dot():
    assert title_has("Sr Analytics Developer", "sr.") and title_has("Sr. Analyst", "sr.")
    assert not title_has("Srinivasan Data Analyst", "sr.") and not title_has("Data Analyst", "senior")


# ---------------------------------------------------------------- ATS
class FakeHttp:
    def __init__(self, routes):
        self.routes, self.calls = routes, []

    def _get(self, url, body=None):
        self.calls.append((url, body))
        v = self.routes[url]
        return v(body) if callable(v) else v

    def json(self, url, body=None):
        return self._get(url, body)

    def text(self, url):
        return self._get(url)


JD_HTML = "<p>You will write <strong>SQL</strong> against Snowflake.</p><ul><li>Python</li><li>dbt</li></ul>"
ok_all = A.title_matcher([], [])


def fetch(ats, routes, board=None, **kw):
    http = FakeHttp(routes)
    rows = A.Fetcher(http, title_ok=kw.pop("title_ok", ok_all), **kw).fetch(A.Board.from_cfg({"ats": ats, **(board or {})}))
    return rows, http


def test_html_to_text_keeps_lists_and_unescapes():
    t = A.html_to_text("&lt;p&gt;Hello &amp;amp; welcome&lt;/p&gt;&lt;ul&gt;&lt;li&gt;SQL&lt;/li&gt;&lt;/ul&gt;")
    assert t == "Hello & welcome\n\n- SQL"


def test_greenhouse_connector():
    rows, _ = fetch("greenhouse", {"https://boards-api.greenhouse.io/v1/boards/acme/jobs?content=true": {"jobs": [
        {"id": 123, "title": "Data Analyst", "location": {"name": "Toronto, ON"}, "absolute_url": "https://boards.greenhouse.io/acme/jobs/123",
         "content": JD_HTML.replace("<", "&lt;").replace(">", "&gt;"), "updated_at": "2026-12-01T00:00:00Z", "company_name": "Acme"},
        {"id": 124, "title": "Senior Data Analyst", "location": {"name": "Remote"}, "absolute_url": "x", "content": ""}]}},
        {"board": "acme"}, title_ok=A.title_matcher(["data"], ["senior"]))
    assert len(rows) == 1
    r = rows[0]
    assert (r["site"], r["company"], r["title"], r["location"], r["ats_job_id"]) == ("greenhouse", "Acme", "Data Analyst", "Toronto, ON", "123")
    assert "- Python" in r["description"] and r["date_posted"] == "2026-12-01"


def test_lever_ashby_workable_recruitee_connectors():
    rows, _ = fetch("lever", {"https://api.eu.lever.co/v0/postings/acme?mode=json": [
        {"id": "u1", "text": "Data Engineer", "categories": {"location": "Berlin", "commitment": "Full-time"},
         "hostedUrl": "https://jobs.eu.lever.co/acme/u1", "applyUrl": "https://jobs.eu.lever.co/acme/u1/apply",
         "createdAt": 1764547200000, "descriptionPlain": "Build pipelines.", "lists": [{"text": "You have", "content": "<li>Python</li>"}],
         "workplaceType": "remote"}]}, {"board": "acme", "region": "eu"})
    assert rows[0]["is_remote"] is True and "You have\n- Python" in rows[0]["description"] and rows[0]["date_posted"] == "2025-12-01"
    rows, _ = fetch("ashby", {"https://api.ashbyhq.com/posting-api/job-board/acme?includeCompensation=true": {"jobs": [
        {"id": "a1", "title": "Analytics Engineer", "location": "Toronto", "secondaryLocations": [{"location": "Remote (Canada)"}],
         "isRemote": True, "descriptionPlain": "dbt", "jobUrl": "https://jobs.ashbyhq.com/acme/a1", "publishedAt": "2026-11-02T00:00:00Z"},
        {"id": "a2", "title": "Hidden", "isListed": False}]}}, {"board": "acme"})
    assert len(rows) == 1 and rows[0]["location"] == "Toronto, Remote (Canada)"
    rows, _ = fetch("workable", {"https://apply.workable.com/api/v1/widget/accounts/acme?details=true": {"name": "Acme Inc", "jobs": [
        {"title": "BI Analyst", "shortcode": "AB12", "city": "Montreal", "state": "QC", "country": "Canada",
         "url": "https://apply.workable.com/j/AB12", "description": JD_HTML, "published_on": "2026-12-03", "telecommuting": False}]}},
        {"board": "acme"})
    assert rows[0]["company"] == "Acme Inc" and rows[0]["location"] == "Montreal, QC, Canada" and rows[0]["is_remote"] is False
    rows, _ = fetch("recruitee", {"https://acme.recruitee.com/api/offers/": {"offers": [
        {"id": 9, "title": "Data Analyst", "location": "Vancouver, BC", "careers_url": "https://acme.recruitee.com/o/da",
         "description": "<p>Desc</p>", "requirements": "<p>Req</p>", "published_at": "2026-12-04 10:00:00 UTC"}]}}, {"board": "acme"})
    assert rows[0]["description"] == "Desc\n\nReq"


def test_smartrecruiters_workday_bamboohr_personio_connectors():
    base = "https://api.smartrecruiters.com/v1/companies/acme/postings"
    rows, http = fetch("smartrecruiters", {f"{base}?limit=100": {"content": [
        {"id": "77", "name": "Data Analyst", "location": {"city": "Toronto", "region": "ON", "country": "ca"}, "releasedDate": "2026-12-01T00:00:00Z"}]},
        f"{base}/77": {"postingUrl": "https://jobs.smartrecruiters.com/acme/77", "jobAd": {"sections": {
            "jobDescription": {"title": "Role", "text": "<p>SQL</p>"}}}}}, {"board": "acme"})
    assert rows[0]["location"] == "Toronto, ON, CA" and "Role\nSQL" in rows[0]["description"] and len(http.calls) == 2
    api = "https://acme.wd3.myworkdayjobs.com/wday/cxs/acme/External"
    pages = {0: {"total": 21, "jobPostings": [{"title": f"Data Analyst {i}", "externalPath": f"/job/x_{i}"} for i in range(20)]},
             20: {"total": 21, "jobPostings": [{"title": "Data Analyst 20", "externalPath": "/job/x_20"}]}}
    routes = {f"{api}/jobs": lambda body: pages[body["offset"]]}
    routes.update({f"{api}/job/x_{i}": {"jobPostingInfo": {"title": f"Data Analyst {i}", "jobDescription": "<p>Hi</p>", "location": "Toronto",
                                                            "jobReqId": f"R{i}", "externalUrl": f"https://acme.wd3.myworkdayjobs.com/External/job/x_{i}"},
                                         "hiringOrganization": {"name": "1000 Acme Corp"}} for i in range(21)})
    rows, http = fetch("workday", routes, {"url": "https://acme.wd3.myworkdayjobs.com/en-US/External"}, max_jobs=3, search_terms=["data"])
    assert len(rows) == 3 and rows[0]["company"] == "Acme Corp" and rows[0]["requisition_id"] == "R0"
    assert [c[1]["searchText"] for c in http.calls if c[1]] == ["data", "data"]        # total is used up after two pages
    bb = "https://acme.bamboohr.com/careers"
    rows, _ = fetch("bamboohr", {f"{bb}/list": {"result": [{"id": "5", "jobOpeningName": "Data Analyst",
                                                           "location": {"city": "Toronto", "state": "Ontario"}}]},
                                 f"{bb}/5/detail": {"result": {"jobOpening": {"description": "<p>Desc</p>", "datePosted": "2026-12-02"}}}},
                    {"board": "acme"})
    assert rows[0]["description"] == "Desc" and rows[0]["job_url"] == f"{bb}/5"
    xml = ("<workzag-jobs><position><id>42</id><office>Berlin</office><name>Data Analyst</name><createdAt>2026-12-01T00:00:00+00:00</createdAt>"
           "<jobDescriptions><jobDescription><name>Tasks</name><value>&lt;p&gt;SQL&lt;/p&gt;</value></jobDescription></jobDescriptions>"
           "</position></workzag-jobs>")
    rows, _ = fetch("personio", {"https://acme.jobs.personio.de/xml": xml}, {"board": "acme"})
    assert rows[0]["description"] == "Tasks\nSQL" and rows[0]["job_url"] == "https://acme.jobs.personio.de/job/42"


def test_jsonld_generic_connector_follows_listing_links():
    ld = {"@context": "https://schema.org", "@type": "JobPosting", "title": "Data Analyst", "description": JD_HTML,
          "datePosted": "2026-12-05", "hiringOrganization": {"name": "Acme"}, "identifier": {"value": "REQ-9"},
          "jobLocation": {"address": {"addressLocality": "Toronto", "addressRegion": "ON", "addressCountry": "CA"}}}
    page = f'<script type="application/ld+json">{json.dumps({"@graph": [ld]})}</script>'
    listing = '<a href="/jobs/1">DA</a><a href="/about">x</a>'
    rows, _ = fetch("jsonld", {"https://careers.acme.com/search": listing, "https://careers.acme.com/jobs/1": page},
                    {"url": "https://careers.acme.com/search"})
    assert len(rows) == 1 and rows[0]["company"] == "Acme" and rows[0]["location"] == "Toronto, ON, CA"
    assert rows[0]["ats_job_id"] == "REQ-9" and rows[0]["job_url"] == "https://careers.acme.com/jobs/1"


@pytest.mark.parametrize("url,ats,board", [
    ("https://boards.greenhouse.io/stripe/jobs/123?gh_src=x", "greenhouse", "stripe"),
    ("https://job-boards.greenhouse.io/affirm/jobs/8033261003", "greenhouse", "affirm"),
    ("https://jobs.lever.co/palantir/6ed76ce8-4156-4b60-b120-403538bd66cd", "lever", "palantir"),
    ("https://jobs.ashbyhq.com/ramp/34413f8d-26bf-4bbc-8ade-eb309a0e2245/application", "ashby", "ramp"),
    ("https://jobs.smartrecruiters.com/Acme1/744000164793960-data", "smartrecruiters", "Acme1"),
    ("https://apply.workable.com/huggingface/j/81B46579FE/", "workable", "huggingface"),
    ("https://bunq.recruitee.com/o/data-analyst", "recruitee", "bunq"),
    ("https://acme.bamboohr.com/careers/5", "bamboohr", "acme"),
    ("https://acme.jobs.personio.de/job/42", "personio", "acme"),
])
def test_board_from_url(url, ats, board):
    b = A.board_from_url(url)
    assert (b.ats, b.board) == (ats, board)


def test_board_from_url_workday_and_unknown():
    b = A.board_from_url("https://nvidia.wd5.myworkdayjobs.com/en-US/NVIDIAExternalCareerSite/job/US-CA/X_JR1")
    assert b.ats == "workday" and b.url == "https://nvidia.wd5.myworkdayjobs.com/en-US/NVIDIAExternalCareerSite"
    assert A.board_from_url("https://www.linkedin.com/jobs/view/123") is None
    with pytest.raises(ValueError):
        A.Board.from_cfg({"ats": "taleo", "board": "x"})


def test_registry_learns_and_persists(tmp_path):
    state = tmp_path / "boards.json"
    reg = A.BoardRegistry([{"ats": "greenhouse", "board": "stripe"}], state)
    reg.learn_from_rows([{"job_url_direct": "https://boards.greenhouse.io/stripe/jobs/1", "company": "Stripe"},
                         {"job_url_direct": "https://jobs.lever.co/acme/6ed76ce8-4156-4b60-b120-403538bd66cd", "company": "Acme"},
                         {"job_url": "https://www.linkedin.com/jobs/view/1"}])
    assert reg.added == ["lever:acme"]
    reg.save()
    again = A.BoardRegistry([], state)
    assert set(again.boards) == {"lever:acme"} and again.boards["lever:acme"].company == "Acme"


def test_crawl_filters_location_and_records_errors():
    captured = []

    class F:
        def fetch(self, b):
            if b.board == "bad":
                raise RuntimeError("HTTP 500")
            return [{"location": "Toronto, ON", "is_remote": False}, {"location": "Austin, TX", "is_remote": False},
                    {"location": "US", "is_remote": True}]
    reg = A.BoardRegistry([{"ats": "greenhouse", "board": "good"}, {"ats": "lever", "board": "bad"}], Path("/nonexistent"), auto_discover=False)
    counts = A.crawl(reg, F(), ["toronto", "remote"], lambda *a, **k: captured.append((a, k)))
    assert counts == {"greenhouse:good": 2, "lever:bad": -1}
    assert captured[1][1]["status"] == "error"


# ---------------------------------------------------------------- resume ordering
def test_resume_reorders_within_section_without_changing_text():
    s = load_settings(ROOT / "samples/demo_settings.yaml")
    pd = load_personal(s)
    emb = Embedder(s, force_offline=True)
    job = Job("j", "Data Engineer", "Acme", "Toronto", "u",
              "You will own Airflow DAGs that schedule data refresh jobs and maintain Docker images for pipelines.")
    plan = tailor_resume(job, pd.profile, emb)
    exp = plan["sections"][0]
    original = pd.profile["experience"][0]["bullets"]
    assert sorted(b["text"] for b in exp["bullets"]) == sorted(original)        # kept word for word
    assert "Airflow" in exp["bullets"][0]["text"] and exp["moved"]
    assert plan["skills_order"][:2] == ["airflow", "docker"]
    md = resume_markdown(job, plan)
    assert "Only order and selection change" in md and "originally #4" in md


# ---------------------------------------------------------------- calibration
def test_wilson_and_auc():
    lo, hi = wilson(3, 10)
    assert 0.10 < lo < 0.12 and 0.60 < hi < 0.62
    assert auc([0.9, 0.8, 0.2, 0.1], [1, 1, 0, 0]) == 1.0 and auc([1, 2], [1, 1]) is None


def _outcomes(n_per=6):
    out = []
    for score in range(1, 6):
        for i in range(n_per):
            label = int(i < score - 1)                # higher scores get more interviews
            out.append({"score": score, "raw": score / 5 + i / 100, "label": label,
                        "components": {"skills": score / 5, "semantic": 0.5, "llm": (score - 1) / 4}})
    return out


def test_calibrate_suggests_weights_and_threshold():
    res = calibrate(_outcomes(), {"skills": 0.35, "semantic": 0.25, "llm": 0.40}, 4)
    assert res["n"] == 30 and res["buckets"][4]["rate"] == pytest.approx(4 / 6, abs=1e-3)
    assert res["auc"]["semantic"] == 0.5 and res["auc"]["skills"] >= 0.8
    sug = res["suggestion"]
    assert sug["enough_data"] and sug["weights"]["semantic"] < 0.25 and "min_score_to_tailor" in sug


def test_calibrate_insufficient_data():
    res = calibrate(_outcomes(1), {"skills": 0.5, "semantic": 0.5}, 4)
    assert not res["suggestion"]["enough_data"] and "weights" not in res["suggestion"]


def test_load_outcomes_from_db(tmp_path):
    db_path = tmp_path / "jobs.sqlite"
    with JobDB(db_path) as db:
        jobs = [Job(f"id{i}", "Data Analyst", f"Co{i}", "Toronto", f"https://x.com/{i}", "SQL " * 30) for i in range(4)]
        db.insert_new(jobs)
        for j, st in zip(jobs, ["interview", "rejected", "applied", "scored"]):
            db.update(j.id, status=st, score=4, raw_score=0.7, components={"skills": 0.6})
        db.conn.execute("UPDATE status_history SET at='2020-01-01T00:00:00' WHERE job_id='id2'")
        db.conn.commit()
        assert db.get("id0")["outcome_at"]
    out = load_outcomes(db_path, ghost_days=30)
    assert {o["id"]: o["label"] for o in out} == {"id0": 1, "id1": 0, "id2": 0}
    assert load_outcomes(db_path, ghost_days=0)[0]["components"] == {"skills": 0.6}
    assert len(load_outcomes(db_path, ghost_days=0)) == 2


# ---------------------------------------------------------------- model profiles + experiments
def test_model_profiles_apply_and_override():
    s = Settings(raw={"llm": {"writing_tier": "cloud"}, "model_profiles": {"local": {"llm": {"local": {"model": "qwen3:14b"}}},
                                                                          "tiny": {"description": "x", "llm": {"local": {"backend": "none"}}}}})
    assert {"local", "hybrid", "cloud", "tiny"} <= set(profiles(s)) and "offline" not in profiles(s)
    loc = apply_profile(s, "local")
    assert loc.get("llm.local.model") == "qwen3:14b" and loc.get("llm.local.backend") == "ollama"
    assert loc.get("llm.writing_tier") == "local" and s.get("llm.writing_tier") == "cloud"     # the original object is unchanged
    assert apply_profile(s, None) is s
    with pytest.raises(ValueError):
        apply_profile(s, "nope")
    assert with_overrides(s, {"tailoring.min_retention": 0.8}).get("tailoring.min_retention") == 0.8


def test_baseline_experiment_grid(tmp_path):
    from accuratejob.experiments import load_jobs, run_experiment
    s = with_overrides(load_settings(ROOT / "samples/demo_settings.yaml"), {"paths.output_dir": str(tmp_path)})
    out = run_experiment(s, load_jobs(ROOT / "samples/jobs.json"), ["baseline"], [0.6, 0.8], out_root=tmp_path)
    res = json.loads((out / "results.json").read_text())
    assert [r["min_retention"] for r in res["runs"]] == [None]          # the limit has nothing to act on without a model
    assert all(r["mean_retention"] == 1.0 and r["needs_review_rate"] == 1.0 for r in res["runs"])
    assert res["jobs_passed_filter"] == 4 and len(res["filtered"]) == 2
    assert (out / "report.md").read_text().count("| baseline | any |") == 1 and (out / "results.csv").exists()
    assert list((out / "drafts").glob("*.json"))


# ---------------------------------------------------------------- false alarms in the fact check
def test_literal_support_filters_checker_false_positives_only():
    from accuratejob.checks.facts import literally_supported
    allowed = ("stories: built a bike rental model on about 2 million rows; switched to a time-ordered split; "
               "rmse about 14.6 on unseen months. skills: python, sql, docker").lower()
    assert literally_supported("built a bike rental model on about 2 million rows", allowed)
    assert not literally_supported("The RMSE on unseen months was about 14.6", allowed)  # ambiguous paraphrase remains flagged
    assert not literally_supported("I managed their datasets for seven years at Stripe", allowed)
    assert not literally_supported("trained on about 9 million rows", allowed)          # new number
    assert not literally_supported("I built Spark streaming pipelines", allowed)       # new skill


def test_search_terms_rotate_across_runs_and_hold_when_rate_limited(tmp_path):
    """Each run makes only 2 LinkedIn searches: the next starts at the first term not done; if none finished (rate-limited), it doesn't advance."""
    from accuratejob.discovery import advance_searches, rotate_searches
    terms = [{"term": t} for t in ("a", "b", "c", "d")]
    path = tmp_path / "rot.json"
    run1 = rotate_searches(terms, path)
    assert [s["term"] for s in run1] == ["a", "b", "c", "d"]
    advance_searches(path, 2, 4, run1)
    run2 = rotate_searches(terms, path)
    assert [s["term"] for s in run2][:2] == ["c", "d"]
    advance_searches(path, 0, 4, run2)                      # rate-limited: next time starts at c again
    assert [s["term"] for s in rotate_searches(terms, path)][:2] == ["c", "d"]
    advance_searches(path, 2, 4, run2)
    assert [s["term"] for s in rotate_searches(terms, path)][:2] == ["a", "b"]


def test_default_linkedin_volume_is_small():
    from accuratejob.throttle import DEFAULT_POLICIES
    li = DEFAULT_POLICIES["linkedin"]
    assert li.results_per_search * li.max_searches <= 16
