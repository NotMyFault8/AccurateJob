import json
from pathlib import Path
import numpy as np
from accuratejob.checks.facts import literally_supported
from accuratejob.identity import WebResolver, identity_of
from accuratejob.models import Job
from accuratejob.db import JobDB
from accuratejob.report import pending_rows
from accuratejob.resume import tailor_resume


def test_fact_support_preserves_negation_and_sentence_boundaries():
    assert not literally_supported('I managed production systems', 'I did not manage production systems.')
    assert not literally_supported('I never managed production systems', 'I managed production systems.')
    assert not literally_supported('I built production systems', 'I built reports. I maintained production systems.')
    assert not literally_supported('Alice managed Bob', 'Bob managed Alice.')
    assert literally_supported('I built production systems', 'I built production systems.')


def test_web_only_accepts_application_or_matching_posting():
    job = Job('x', 'Analyst', 'Acme', 'Toronto', 'https://acme.com/job/12345', 'Short description')
    ident = identity_of(job)
    page = '<a href="https://boards.greenhouse.io/acme/jobs/99999">Related job</a>'
    page += '<script type="application/ld+json">' + json.dumps({'@graph': [
        {'@type': 'JobPosting', 'url': job.url, 'identifier': {'value': 'R11111'}},
        {'@type': 'JobPosting', 'url': 'https://acme.com/job/22222', 'identifier': {'value': 'R22222'}}
    ]}) + '</script>'
    WebResolver(fetch=lambda u: (u, page)).enrich(ident)
    assert not ident.ats
    assert 'R11111' in ident.reqs and 'R22222' not in ident.reqs


def test_queue_keeps_old_directory_and_materialless_backlog(tmp_path):
    old = tmp_path / 'queue/2020-01-01/old'
    old.mkdir(parents=True)
    (old / 'package.json').write_text('{"answers": []}')
    with JobDB(tmp_path / 'jobs.sqlite') as db:
        db.insert_new([Job(str(i), 'Analyst', str(i), 'Toronto', '', '') for i in range(3)])
        db.update('0', status='tailored', package_dir=str(old))
        db.update('1', status='deferred')
        db.update('2', status='applied')
        rows = pending_rows(db, tmp_path / 'queue/2026-12-15')
        assert {r['id'] for r in rows} == {'0', '1'}
        assert rows[0]['dir'] == '../2020-01-01/old'
        assert rows[1]['dir'] == ''
        assert db.get('0')['package_dir'] == str(old)


def test_projects_use_absolute_similarity():
    class Emb:
        def similarity(self, queries, texts):
            return np.array([[{'weak': .1, 'weaker': .01, 'strong': .9}[t] for t in texts]])
    profile = {'projects': [{'name': 'weak', 'bullets': ['weak', 'weaker']},
                            {'name': 'strong', 'bullets': ['strong']}]}
    result = tailor_resume(Job('x', 'Analyst', 'Acme', '', '', 'Analysis'), profile, Emb())
    assert [p['title'] for p in result['projects']] == ['strong', 'weak']


def _rewriter(tmp_path, answer, reply, qtype="other"):
    """A Rewriter whose fake model returns reply; the profile has no Spark."""
    from types import SimpleNamespace

    from accuratejob.config import ROOT, load_settings
    from accuratejob.model_profiles import with_overrides
    from accuratejob.tailoring.rewriter import Rewriter

    class LLM:
        writing_tier = "local"

        def complete(self, task, system, prompt, **kw):
            return reply, "fake"

    class Bank:
        answers = []

        def corpus(self):
            return []

        def stories_for(self, *a):
            return []

    s = with_overrides(load_settings(ROOT / "samples/demo_settings.yaml"),
                       {"paths.output_dir": str(tmp_path), "tailoring.llm_fact_check": False})
    pd = SimpleNamespace(profile={"skills": [["python"]], "experience": [], "projects": []}, stories=[], style={})
    base = {"id": "b", "question": "Why?", "question_type": qtype, "answer": answer}
    job = Job("1", "Spark Developer", "Northwind", "", "", "We run Spark.")
    return Rewriter(s, pd, LLM(), Bank()).tailor("Why?", qtype, job, "", base=base)


OWN = ("I am applying for the [role] position at [company]. I like careful work and I check every number twice before "
       "I share it with anyone else on the team.")
FILLED = OWN.replace("[role]", "Spark Developer").replace("[company]", "Northwind")


def test_a_job_title_filled_into_your_text_is_not_a_source_of_facts(tmp_path):
    bad = _rewriter(tmp_path, OWN, FILLED + " I used Spark to monitor reliability.")
    assert bad.needs_review and any("Skill without a source" in p and "spark" in p for p in bad.check.problems)
    good = _rewriter(tmp_path, OWN, FILLED)                    # the filled-in sentence itself is fine
    assert good.check.passed and not good.needs_review and good.check.metrics["retention"] == 1


def test_expanding_does_not_take_tools_from_the_filled_in_job_title():
    from accuratejob.tailoring.voice import expand_text, learn_habits

    class LLM:
        def complete(self, *a, **kw):
            return FILLED + " I would use Spark to compare daily files first.", "fake"
    sample = "I wrote the report. It took two days, and I learned a lot. Then I checked the totals again. " * 20
    r = expand_text(FILLED, own_text=OWN, facts=[], llm=LLM(), habits=learn_habits(sample), n=1)
    assert r.text == FILLED


def test_a_letter_adapted_from_your_own_keeps_about_its_length(tmp_path):
    """focus_letter_words (110–130) is the target for letters written from facts. Your own 250-word letter is not
    flagged for its length; a draft that cuts it in half is."""
    long_letter = ("Dear team at [company], I check every number twice before I share it with anyone else. " * 15).strip()
    same = _rewriter(tmp_path, long_letter, long_letter.replace("[company]", "Northwind"), qtype="cover_letter")
    assert not any("words" in p for p in same.check.problems), same.check.problems
    half = " ".join(long_letter.replace("[company]", "Northwind").split()[:120])
    cut = _rewriter(tmp_path, long_letter, half, qtype="cover_letter")
    assert any("too far from the base answer" in p for p in cut.check.problems)
