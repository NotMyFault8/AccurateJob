"""The Analysis charts: every number is counted from the job database, and a share of the score is only given when it leads to the saved score."""
import json
import re

import pytest

from accuratejob.analysis import LAST_STAGE, STAGES, score_parts, summary
from accuratejob.db import JobDB
from accuratejob.ui.server import STATIC


def _db(path):
    with JobDB(path) as db:
        def add(jid, status, score=None, rows=()):
            db.conn.execute("INSERT INTO jobs (id, title, company, status, score, raw_score, match_detail) VALUES (?,?,?,?,?,?,?)",
                            (jid, f"Title {jid}", f"Company {jid}", status, score, None, json.dumps({"skill_rows": [{"term": t, "tier": x} for t, x in rows]})))
        add("a", "tailored", 5, [("sql", "have"), ("dbt", "gap")])
        add("b", "rejected", 4, [("sql", "have"), ("spark", "related")])
        add("c", "applied", 4, [("dbt", "gap")])
        add("d", "scored", 2)
        add("e", "filtered_out")
        add("f", "new")
        db.conn.execute("INSERT INTO status_history (job_id, status, at, note, created) VALUES ('b', 'interview', '2026-12-01', '', '2026-12-01')")
        db.conn.execute("INSERT INTO status_history (job_id, status, at, note, created, undone) VALUES ('c', 'interview', '2026-12-01', '', '2026-12-01', 1)")
        db.conn.commit()


def test_summary_counts_what_is_in_the_database(tmp_path):
    _db(tmp_path / "jobs.sqlite")
    with JobDB(tmp_path / "jobs.sqlite") as db:
        d = summary(db.conn)
    assert d["scored"] == 4 and {r["score"]: r["n"] for r in d["scores"]} == {1: 0, 2: 1, 3: 0, 4: 2, 5: 1}
    assert {j["id"] for j in d["scores"][3]["jobs"]} == {"b", "c"}
    assert d["skills"] == {"have": [{"term": "sql", "jobs": 2}], "related": [{"term": "spark", "jobs": 1}], "gap": [{"term": "dbt", "jobs": 2}]}
    assert [(r["stage"], r["n"]) for r in d["stages"]] == [("In database", 6), ("Passed filters & scored", 4), ("Materials generated", 3), ("Applied", 2), ("Interview / offer", 1)]
    assert [j["id"] for j in d["stages"][-1]["jobs"]] == ["b"]               # rejected later, and a step taken back doesn't count
    assert all(r["n"] == len(r["jobs"]) for r in d["scores"] + d["stages"])


def test_empty_database_gives_no_numbers(tmp_path):
    with JobDB(tmp_path / "jobs.sqlite") as db:
        d = summary(db.conn)
    assert d["scored"] == 0 and not any(r["n"] for r in d["scores"] + d["stages"]) and not any(d["skills"].values())


@pytest.mark.parametrize(("comps", "raw", "shares"), [
    ({"skills": 0.9, "semantic": 0.259, "semantic_raw": 0.07, "title": 1.0, "experience_gap": 0}, 0.725, [0.4375, 0.3125, 0.25]),
    ({"skills": 0.8, "semantic": 0.4, "llm": 0.5, "evidence_rows": 5}, 0.58, [0.35, 0.25, 0.4]),
    ({"skills": 0.8, "semantic": 0.4, "llm": 0.5, "evidence_rows": 5}, 0.71, [None] * 3),       # scored with other weights
    ({"skills": 0.8, "semantic": 0.4}, None, [None] * 2),
    (None, None, []),
])
def test_shares_only_when_they_lead_to_the_saved_score(comps, raw, shares):
    parts = score_parts(comps, raw, {"skills": 0.35, "semantic": 0.25, "llm": 0.40})
    assert [p["share"] for p in parts] == shares
    assert all(p["value"] == comps[p["part"]] for p in parts)


def test_charts_are_always_in_sight_and_only_the_text_opens():
    source = (STATIC / "app.js").read_text(encoding="utf-8")
    code = source[source.index("function analysis(items)"):source.index("function columnChart(")]
    assert "hidden: true" in code and code.count("hidden") == 3 and "it.chart" in code          # the text box alone is hidden
    assert re.search(r"^    running \? null : searchAnalysis\(numbers\),$", source, re.M) and "    jobAnalysis(j, match)," in source
    assert len(STAGES) == 4 and LAST_STAGE == "Interview / offer"


def test_text_you_write_is_not_set_like_code():
    source, css = (STATIC / "app.js").read_text(encoding="utf-8"), (STATIC / "app.css").read_text(encoding="utf-8")
    assert len(re.findall(r'"textarea", \{ class: "code"', source)) == 1                         # the settings file
    assert 'class: "write", readOnly: j.readonly' in source
    write = re.search(r"textarea\.write \{([^}]*)\}", css).group(1)
    assert "mono" not in write and "mono" not in re.search(r"\npre \{([^}]*)\}", css).group(1)
