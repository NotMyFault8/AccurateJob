"""AJ-099 (codex/b1-spec), section 7: how scores come out today, written down before anybody changes the formula. No number here is a target:
when Jimin decides on another formula, these rows show what moves. Until then a difference is a mistake."""
import json
from unittest.mock import Mock

import numpy as np
import pytest
import yaml

from accuratejob.config import ROOT, PersonalData, Settings, load_personal
from accuratejob.embeddings import Embedder
from accuratejob.llm import LLMRouter
from accuratejob.matching import score_job
from accuratejob.models import Job
from accuratejob.routing import route
from accuratejob.skill_evidence import coverage_score

# required, nice to have, weights, coverage with at least 3 and with at least 5 terms (section 3, column "Existing")
COVERAGE = [
    ([], [], (0.8, 0.2), 0.5, 0.5),
    ([1.0], [], (0.8, 0.2), 0.6667, 0.6),
    ([], [1.0], (0.8, 0.2), 0.6, 0.6),
    ([0.0], [], (0.8, 0.2), 0.3333, 0.4),
    ([], [0.0], (0.8, 0.2), 0.4, 0.4),
    ([1.0, 1.0, 1.0, 1.0], [], (0.8, 0.2), 1.0, 0.9),
    ([], [1.0, 1.0, 1.0, 1.0], (0.8, 0.2), 1.0, 0.6),
    ([], [1.0, 1.0, 1.0, 1.0, 1.0], (0.8, 0.2), 1.0, 1.0),
    ([1.0], [0.0], (0.8, 0.2), 0.6, 0.5),
    ([1.0, 1.0, 1.0], [0.0], (0.8, 0.2), 0.8, 0.7),
    ([0.0], [1.0, 1.0, 1.0, 1.0], (0.8, 0.2), 0.2, 0.2),
    ([1.0, 0.0, 0.5], [1.0, 0.5], (0.8, 0.2), 0.55, 0.55),
    ([1.0], [0.0], (1.0, 0.0), 0.75, 0.625),
    ([1.0], [0.0], (0.0, 1.0), 0.0, 0.0),
    ([1.0, 1.0, 1.0], [], (0.0, 1.0), 1.0, 0.8),
    ([], [1.0, 1.0, 1.0, 1.0], (1.0, 0.0), 1.0, 0.5),
    ([], [0.0], (1.0, 0.0), 0.5, 0.5),
    ([1.0, 1.0, 1.0], [0.0, 0.0, 0.0], (0.5, 0.5), 0.5, 0.5),
    ([1.0], [0.0], (0.4, 0.1), 0.6, 0.5),
]


@pytest.mark.parametrize("must,nice,weights,three,five", COVERAGE)
def test_skill_coverage(must, nice, weights, three, five):
    rows = [{"priority": "must", "coverage": c} for c in must] + [{"priority": "nice", "coverage": c} for c in nice]
    for order in (rows, rows[::-1]):
        for least, expected in ((3, three), (5, five)):
            assert coverage_score(order, least, dict(zip(("must", "nice"), weights))) == pytest.approx(expected, abs=5.1e-5)


SKILLS = ["SQL", "Python", "Excel", "Tableau", "Docker"]
PROOF = "Built weekly sales reports in SQL, Python and Excel"


def score(tmp_path, posting, checklist=()):
    s = Settings({"embeddings": {"backend": "tfidf"}, "paths": {"output_dir": str(tmp_path)}}, root=tmp_path)
    pd = PersonalData(profile={"skills": SKILLS, "experience": [{"title": "Analyst", "company": "N", "bullets": [PROOF]}]})
    emb = Mock(backend="tfidf", **{"similarity.side_effect": lambda q, d: np.full((len(q), len(d)), .11)})          # .11 is halfway between the default bounds
    llm = Mock(local=None, model="", **{"complete_json.return_value": {"requirements": list(checklist)}})
    job = Job("j", "Data Analyst", "Acme", "Toronto", "u", posting)
    m = score_job(job, pd, s, llm, emb)
    return m, route(job, m, s, pd, emb)["tier"]


@pytest.mark.parametrize("n,coverage,raw,stars,tier", [(1, .6, .558, 3, "quick"), (4, .6, .558, 3, "quick"), (5, 1.0, .792, 4, "focus")])
def test_skills_that_are_only_nice_to_have(tmp_path, n, coverage, raw, stars, tier):
    """Section 1: the step from four to five is real, and it isn't changed without a decision. The reasons say where the number comes from."""
    m, got = score(tmp_path, "Nice to have:\n" + "\n".join(f"- {x}" for x in SKILLS[:n]))
    assert (m.components["skills"], m.components["semantic"], m.raw, m.score, got) == (coverage, .5, raw, stars, tier)


ASKED = ["SQL", "Python", "Excel"]
# by hand: (.35 * skills + .25 * .5 + .4 * n/3 * 1) / (.6 + .4 * n/3)
COUNTED = {0: (.8, .675, 4), 1: (1.0, .83, 4), 2: (1.0, .856, 4), 3: (1.0, .875, 5)}


@pytest.mark.parametrize("n", COUNTED)
def test_a_short_checklist_counts_less(tmp_path, n):
    """Under three checked requirements the model's list has less weight; without one the rules apply, with a longer list of skills."""
    rows = [{"requirement": f"{x} is required", "priority": "must", "kind": "skill", "status": "met", "evidence": PROOF} for x in ASKED[:n]]
    m, _ = score(tmp_path, "\n".join(f"{x} is required" for x in ASKED), rows)
    assert m.components.get("evidence_rows", 0) == n and (m.components["skills"], m.raw, m.score) == COUNTED[n], m


@pytest.mark.parametrize("posting,says", [
    ("Nice to have:\n- SQL", "Only 1 known skill(s) found in the posting, filled up to 5 with required ones that count as half covered"),
    ("We are a friendly team.", "No known skill found in the posting, so skill coverage is a neutral 0.50"),
    ("Required: Rust, Scala, Kafka, Spark, Kubernetes", "Skill coverage is below 0.40; max 2"),
])
def test_the_reasons_say_how_the_number_came_about(tmp_path, posting, says):
    m, _ = score(tmp_path, posting)
    assert says in m.rationale and (m.components["skills"] < .4 or m.components["skills"] in (.5, .6))


def test_enough_skills_need_no_explanation(tmp_path):
    assert "known skill" not in score(tmp_path, "Required: SQL, Python, Excel, Tableau, Docker")[0].rationale


# the sample jobs with the demo profile and no model: stars, raw score, skill coverage, similarity, title
DEMO = {"Data Analyst": (4, .725, .9, .259, 1.0), "Senior Data Engineer": (2, .32, .1, .084, 1.0), "Analytics Engineer": (4, .627, .8, .085, 1.0),
        "Machine Learning Engineer": (2, .185, .28, 0.0, .25), "Junior Data Engineer": (3, .546, .642, .049, 1.0), "Data Analyst, Demand Forecasting": (4, .767, .926, .359, 1.0)}


def test_the_sample_jobs(tmp_path):
    raw = yaml.safe_load((ROOT / "samples/demo_settings.yaml").read_text(encoding="utf-8"))
    raw.update(llm={}, embeddings={"backend": "tfidf"}, paths={"data_dir": str(ROOT / "samples/demo_data"), "output_dir": str(tmp_path)})
    s = Settings(raw, root=ROOT)
    pd, llm, emb = load_personal(s), LLMRouter(s), Embedder(s)
    seen = {}
    for j in json.loads((ROOT / "samples/jobs.json").read_text(encoding="utf-8")):
        m = score_job(Job(j["title"], j["title"], j["company"], j.get("location", ""), "u", j["description"]), pd, s, llm, emb)
        seen[j["title"]] = (m.score, m.raw, *(m.components[k] for k in ("skills", "semantic", "title")))
    assert {k: v[0] for k, v in seen.items()} == {k: v[0] for k, v in DEMO.items()}
    for title, row in DEMO.items():
        assert seen[title] == pytest.approx(row, abs=.002), title
