"""A job the model couldn't read is never dropped for good: it is marked, counted, and scored again on the next run that has a model."""
import json
from pathlib import Path

import pytest

from accuratejob.db import JobDB
from accuratejob.llm import LLMRouter
from accuratejob.pipeline import run
from accuratejob.report import write_index
from test_core import demo  # noqa: F401

SAMPLE = Path(__file__).resolve().parents[1] / "samples/jobs.json"


class Model:
    """Stands in for the local model: answers "score", or fails."""
    def __init__(self, monkeypatch, *, answers):
        self.answers, self.asked = answers, 0
        monkeypatch.setattr(LLMRouter, "has", lambda router, task: True)
        monkeypatch.setattr(LLMRouter, "complete_json", self.complete_json)

    def complete_json(self, task, system, prompt, schema):
        if task != "score":
            return None
        self.asked += 1
        return {"requirements": []} if self.answers else None


def rows(settings):
    with JobDB(settings.db_path) as db:
        return {r["id"]: dict(r) for r in db.conn.execute("SELECT * FROM jobs")}


def left_out(settings):
    return {i for i, r in rows(settings).items() if r["status"] == "scored"}


@pytest.fixture
def strict(demo):  # noqa: F811
    demo.raw["routing"] = {**(demo.raw.get("routing") or {}), "focus_min_score": 5, "quick_min_score": 5}      # so that jobs are left out
    return demo


def test_a_failed_job_is_scored_again_on_the_next_run(strict, monkeypatch):
    Model(monkeypatch, answers=False)
    first = run(strict, sample=SAMPLE, tailor=False)
    failed = left_out(strict)
    assert failed and first["unscored"] == first["passed_filter"] >= len(failed)
    detail = json.loads(rows(strict)[next(iter(failed))]["match_detail"])
    assert detail["model_failed"] is True and "scored again on the next run" in detail["rationale"]

    model = Model(monkeypatch, answers=True)
    second = run(strict, sample=SAMPLE, tailor=False)
    assert model.asked >= len(failed) and second["unscored"] == 0
    assert all(json.loads(r["match_detail"])["model_failed"] is False for i, r in rows(strict).items() if i in failed)

    waiting = sum(r["status"] == "deferred" for r in rows(strict).values())
    model = Model(monkeypatch, answers=True)                     # the model has answered: settled now
    run(strict, sample=SAMPLE, tailor=False)
    assert left_out(strict) and model.asked == waiting


def test_without_a_model_nothing_is_retried(strict, monkeypatch):
    run(strict, sample=SAMPLE, tailor=False, offline=True)
    again = run(strict, sample=SAMPLE, tailor=False, offline=True)
    assert again["pending"] == 0
    model = Model(monkeypatch, answers=True)                     # a model was set up since
    run(strict, sample=SAMPLE, tailor=False)
    assert model.asked


def test_jobs_dropped_by_an_earlier_version_get_another_try(strict, monkeypatch):
    run(strict, sample=SAMPLE, tailor=False, offline=True)
    with JobDB(strict.db_path) as db:
        for r in db.conn.execute("SELECT id, match_detail FROM jobs WHERE status='scored'").fetchall():
            old = json.loads(r["match_detail"])
            del old["model_failed"]
            old["rationale"] = "No verifiable model checklist; scored on skills and semantics"
            db.conn.execute("UPDATE jobs SET match_detail=? WHERE id=?", (json.dumps(old), r["id"]))
        db.conn.execute("UPDATE jobs SET match_detail='broken' WHERE id=(SELECT id FROM jobs WHERE status='filtered_out' LIMIT 1)")
        db.conn.commit()
        waiting = {j.id for j in db.pending(5, retry=True)}
        assert waiting == left_out(strict) and not db.pending(5)
        assert waiting <= {r["id"] for r in db.waiting(5)}       # and their postings are still checked


def test_the_count_is_shown(tmp_path):
    text = write_index(tmp_path, [], {"unscored": 3}).read_text(encoding="utf-8")
    assert "The model gave no usable answer for 3 job(s)" in text and "scored again" in text
    assert "no usable answer" not in write_index(tmp_path, [], {"unscored": 0}).read_text(encoding="utf-8")
