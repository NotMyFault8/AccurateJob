"""Number spellings, long sources, polite visits, all Workday terms, and calibration details."""
import urllib.error

from accuratejob.ats import USER_AGENT, Board, Fetcher, Http
from accuratejob.checks.facts import _norm_num, relevant_source, rule_check
from accuratejob.identity import PageVisitor
from test_ui import root


def test_the_same_number_in_another_spelling_is_no_problem():
    for a, b in (("30 percent", "30%"), ("2 million", "2M"), ("4,000,000", "4M"), ("3 times", "3x"), ("10k", "10,000"), ("1 years", "1 year")):
        assert _norm_num(a) == _norm_num(b)
    assert not rule_check("I cut costs by 30 percent.", "Cut costs by 30%")
    for text in ("I cut costs by 30 percentage points.", "I cut costs by 31 percent.", "I cut 30 reports."):
        assert rule_check(text, "Cut costs by 30%")


def test_long_materials_keep_the_story_the_answer_uses():
    filler = "experience:\n" + "\n".join(f"- bullets:\n  - Handled invoices for branch {i} and filed the monthly paperwork on time\n  company: Shop {i}" for i in range(200))
    story = "- action: I rewrote the Airflow retry logic after the outage\n  title: Outage"
    allowed = f"{filler}\nstories:\n{story}\nMy own answer about the outage and retries."
    assert len(allowed) > 15000
    got = relevant_source("I rewrote the Airflow retry logic after the outage.", allowed)
    assert len(got) <= 9000 and "Airflow retry logic" in got and "My own answer about the outage" in got
    assert got.index("experience:") < got.index("stories:")
    assert relevant_source("x", "short") == "short"


def test_apply_links_are_visited_openly_and_politely():
    waits, now = [], [0.0]
    http = Http(min_interval_s=2.0, sleep=lambda s: (waits.append(s), now.__setitem__(0, now[0] + s)), clock=lambda: now[0], retries=0)
    asked = []

    def fake(url, **_):
        http._pace(url)
        asked.append(url)
        if "refuses" in url:
            raise urllib.error.HTTPError(url, 403, "no", {}, None)
        return url, "<html>"
    http.open = fake
    visit = PageVisitor(http)
    assert visit("https://a.example/1") and visit("https://a.example/2") and waits == [2.0]
    assert visit("https://refuses.example/1") is None and visit("https://refuses.example/2") is None
    assert visit("https://ca.linkedin.com/jobs/view/1") is None and visit("file:///etc/passwd") is None
    assert asked == ["https://a.example/1", "https://a.example/2", "https://refuses.example/1"]
    assert "Mozilla" not in USER_AGENT


def test_every_workday_search_term_is_used():
    terms = []

    class H:
        def json(self, url, body=None):
            terms.append(body["searchText"])
            return {"jobPostings": [], "total": 0}
    Fetcher(H(), title_ok=lambda t: True, search_terms=[f"t{i}" for i in range(8)]).fetch(Board("workday", url="https://a.wd1.myworkdayjobs.com/X"))
    assert terms == [f"t{i}" for i in range(8)]


def test_a_removed_interview_no_longer_counts(tmp_path):
    from accuratejob.calibration import load_outcomes
    from accuratejob.db import JobDB
    from accuratejob.models import Job
    path = tmp_path / "j.sqlite"
    with JobDB(path) as db:
        db.insert_new([Job("a", "Analyst", "Co", "Toronto", "https://x.example/1", "SQL")])
        db.update("a", status="interview", score=4)
        assert [o["label"] for o in load_outcomes(path)] == [1]
        db.edit_event("a", db.history("a")[-1]["id"], remove=True)
    assert load_outcomes(path) == []


def test_a_low_suggested_cutoff_can_be_used(root):
    import json
    from accuratejob.config import load_settings
    from accuratejob.ui.api import App
    app = App(root, probe_ollama=False)
    try:
        folder = app.settings().output_dir / "calibration" / "2026-01-01"
        folder.mkdir(parents=True)
        sug = {"enough_data": True, "min_score_to_tailor": 2}
        (folder / "calibration.json").write_text(json.dumps({"suggestion": sug, "current": {}}))
        app.apply_calibration({"suggestion": sug})
        s = load_settings(root / "config/settings.yaml")
        assert (s.get("routing.focus_min_score"), s.get("routing.quick_min_score")) == (2, 2)
    finally:
        app.tasks.close()
