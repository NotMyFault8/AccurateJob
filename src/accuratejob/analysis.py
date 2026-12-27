"""The numbers behind the Analysis charts in the interface. Read from what a run saved in the job database; nothing is scored, estimated or filled in here."""
from __future__ import annotations

import json
import sqlite3
from typing import Any

TIERS = ("have", "related", "gap")
# Stage → the statuses that count as having reached it. An interview counts at any time, also when a rejection came later: it is looked up in the history.
STAGES: tuple[tuple[str, Any], ...] = (
    ("In database", lambda st: True),
    ("Passed filters & scored", lambda st: st not in ("filtered_out", "new")),
    ("Materials generated", lambda st: st in ("tailored", "applied", "interview", "offer", "rejected", "skipped")),
    ("Applied", lambda st: st in ("applied", "interview", "offer", "rejected")),
)
LAST_STAGE = "Interview / offer"
SHOWN = 20                                    # jobs named per group; n always says how many there are


def funnel(counts: dict[str, int], interviewed: int) -> list[dict[str, Any]]:
    return [{"stage": name, "n": sum(n for st, n in counts.items() if reached(st))} for name, reached in STAGES] + [{"stage": LAST_STAGE, "n": interviewed}]


def _detail(text: str | None) -> dict[str, Any]:
    try:
        data = json.loads(text or "{}")
    except ValueError:
        return {}
    return data if isinstance(data, dict) else {}


def summary(conn: sqlite3.Connection) -> dict[str, Any]:
    """Score distribution, skills asked for by the scored jobs, and how far applications got, each with the jobs behind it."""
    jobs = [dict(r) for r in conn.execute(
        "SELECT id, title, company, status, score, match_detail FROM jobs ORDER BY COALESCE(score, 0) DESC, COALESCE(raw_score, 0) DESC, company, id")]
    has_history = conn.execute("SELECT 1 FROM sqlite_master WHERE name='status_history'").fetchone()
    interviewed = {r[0] for r in conn.execute(
        "SELECT DISTINCT job_id FROM status_history WHERE undone=0 AND status IN ('interview', 'offer')")} if has_history else set()

    def group(rows: list[dict[str, Any]]) -> dict[str, Any]:
        return {"n": len(rows), "jobs": [{k: j[k] for k in ("id", "title", "company", "status", "score")} for j in rows[:SHOWN]]}

    scored = [j for j in jobs if j["score"] is not None]
    terms: dict[str, dict[str, Any]] = {}
    for j in scored:
        for row in _detail(j["match_detail"]).get("skill_rows") or []:
            term, tier = row.get("term"), row.get("tier")
            if term and tier in TIERS:
                seen = terms.setdefault(term, {"term": term, "tier": tier, "jobs": set()})
                seen["jobs"].add(j["id"])
                if TIERS.index(tier) < TIERS.index(seen["tier"]):         # you have it as soon as one job found evidence for it
                    seen["tier"] = tier
    ordered = sorted(terms.values(), key=lambda t: (-len(t["jobs"]), t["term"]))
    stages = [(name, [j for j in jobs if reached(j["status"])]) for name, reached in STAGES] + [(LAST_STAGE, [j for j in jobs if j["id"] in interviewed])]
    return {"scored": len(scored), "scores": [{"score": n, **group([j for j in scored if j["score"] == n])} for n in range(1, 6)],
            "skills": {tier: [{"term": t["term"], "jobs": len(t["jobs"])} for t in ordered if t["tier"] == tier] for tier in TIERS},
            "stages": [{"stage": name, **group(rows)} for name, rows in stages]}


def score_parts(components: Any, raw: float | None, weights: dict[str, float]) -> list[dict[str, Any]]:
    """What a saved score is made of: each part's value from 0 to 1 and its share of the total. The weights are not saved with a job, so the shares
    are given only when today's weights lead to the saved total; after a change of weights they would be made up."""
    comps = components if isinstance(components, dict) else {}
    w = {**({"title": 0.20} if "title" in comps else {}), **weights}
    active = {k: float(v) for k, v in w.items() if isinstance(comps.get(k), (int, float))}
    if "llm" in active and comps.get("evidence_rows", 3) < 3:
        active["llm"] *= comps["evidence_rows"] / 3
    total = sum(active.values())
    known = raw is not None and total > 0 and abs(sum(comps[k] * v for k, v in active.items()) / total - raw) < 0.002
    return [{"part": k, "value": comps[k], "share": round(active[k] / total, 4) if known else None}
            for k in ("skills", "semantic", "title", "llm") if isinstance(comps.get(k), (int, float))]
