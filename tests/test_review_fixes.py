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
