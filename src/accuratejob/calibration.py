"""Score calibration: use real outcomes (interview / offer vs rejected) to see which scores actually led to interviews.

Data: jobs that were applied to, with every step they went through (status_history).
  Positive = reached an interview or offer at any time, also when a rejection came later;
  negative = rejected without one; applied with no reply ghost_days after the application date
  counts as negative (--ghost-days 0 leaves these out).

Output goes to output/calibration/<date>/
  report.md         for people: hit rate by score (Wilson 95% interval), AUC per component, suggestions
  calibration.json  for machines: the same numbers + suggested weights / cutoff, readable by Codex / Claude Code

Suggestions only go into the report; settings.yaml is never changed. With too few samples it says so and suggests nothing.
"""

from __future__ import annotations

import json
import math
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Any

POSITIVE = {"interview", "offer"}
NEGATIVE = {"rejected"}
COMPONENTS = ("skills", "semantic", "llm")
MIN_FOR_WEIGHTS = {"n": 20, "pos": 3, "neg": 3}


def wilson(k: int, n: int, z: float = 1.96) -> tuple[float, float]:
    if n == 0:
        return 0.0, 0.0
    p = k / n
    d = 1 + z * z / n
    c = p + z * z / (2 * n)
    r = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n))
    return max(0.0, (c - r) / d), min(1.0, (c + r) / d)


def auc(scores: list[float], labels: list[int]) -> float | None:
    pos = [s for s, y in zip(scores, labels) if y]
    neg = [s for s, y in zip(scores, labels) if not y]
    if not pos or not neg:
        return None
    wins = sum((p > q) + 0.5 * (p == q) for p in pos for q in neg)
    return round(wins / (len(pos) * len(neg)), 3)


def load_outcomes(db_path: Path, ghost_days: int = 30, today: datetime | None = None) -> list[dict[str, Any]]:
    from .db import JobDB

    with JobDB(db_path) as db:            # also adds the history table to an older database
        rows = db.conn.execute("SELECT id, company, title, status, score, raw_score, components, updated_at FROM jobs "
                               "WHERE status IN ('applied','interview','offer','rejected','skipped') AND score IS NOT NULL").fetchall()
        steps: dict[str, dict[str, str]] = {}
        for e in db.conn.execute("SELECT job_id, status, at FROM status_history WHERE undone=0 AND status IS NOT NULL ORDER BY substr(at, 1, 10), id"):
            steps.setdefault(e["job_id"], {})[e["status"]] = e["at"]
    cutoff = (today or datetime.now()) - timedelta(days=ghost_days)
    out = []
    for r in rows:
        seen = steps.get(r["id"], {})
        reached = [s for s in ("offer", "interview") if s in seen]       # an entry you removed no longer counts
        applied_at = seen.get("applied")
        if reached:
            label, why = 1, reached[0] + (f", then {r['status']}" if r["status"] not in POSITIVE else "")
        elif r["status"] in NEGATIVE and set(seen) & set(NEGATIVE):
            label, why = 0, "rejected"
        elif r["status"] == "applied" and ghost_days > 0 and applied_at and datetime.fromisoformat(applied_at) < cutoff:
            label, why = 0, f"applied >{ghost_days}d, no reply"
        else:
            continue
        comps = json.loads(r["components"]) if r["components"] else {}
        out.append({"id": r["id"], "company": r["company"], "title": r["title"], "score": int(r["score"]),
                    "raw": float(r["raw_score"] or 0), "components": comps, "label": label, "why": why})
    return out


def calibrate(outcomes: list[dict[str, Any]], current_weights: dict[str, float], threshold: int) -> dict[str, Any]:
    n = len(outcomes)
    pos = sum(o["label"] for o in outcomes)
    overall = pos / n if n else 0.0
    buckets = []
    for s in range(1, 6):
        grp = [o for o in outcomes if o["score"] == s]
        k = sum(o["label"] for o in grp)
        lo, hi = wilson(k, len(grp))
        buckets.append({"score": s, "n": len(grp), "interviews": k, "rate": round(k / len(grp), 3) if grp else None,
                        "ci95": [round(lo, 3), round(hi, 3)]})
    labels = [o["label"] for o in outcomes]
    aucs = {"raw": auc([o["raw"] for o in outcomes], labels)}
    for c in COMPONENTS:
        have = [o for o in outcomes if c in o["components"]]
        aucs[c] = auc([o["components"][c] for o in have], [o["label"] for o in have]) if have else None
    enough = n >= MIN_FOR_WEIGHTS["n"] and pos >= MIN_FOR_WEIGHTS["pos"] and n - pos >= MIN_FOR_WEIGHTS["neg"]
    suggestion: dict[str, Any] = {"enough_data": enough,
                                  "need": {k: max(0, v - got) for (k, v), got in
                                           zip(MIN_FOR_WEIGHTS.items(), (n, pos, n - pos))}}
    if enough:
        # Discrimination per component: AUC-0.5 (below 0.5 counts as 0) as a relative weight, shrunk 50/50 towards the current weights to avoid overfitting small samples
        usable = {c: max(0.0, (aucs[c] or 0.5) - 0.5) for c in COMPONENTS if c in current_weights}
        total = sum(usable.values())
        if total > 0:
            learned = {c: v / total for c, v in usable.items()}
            cur_total = sum(current_weights.get(c, 0) for c in usable) or 1
            suggestion["weights"] = {c: round(0.5 * learned[c] + 0.5 * current_weights.get(c, 0) / cur_total, 2)
                                     for c in usable}
        # Cutoff: the lowest score whose interval lower bound is at least half the overall hit rate
        ok = [b["score"] for b in buckets if b["n"] >= 3 and b["ci95"][0] >= overall / 2]
        if ok:
            suggestion["min_score_to_tailor"] = min(ok)
    return {"n": n, "positives": pos, "negatives": n - pos, "overall_rate": round(overall, 3),
            "current": {"weights": current_weights, "min_score_to_tailor": threshold},
            "buckets": buckets, "auc": aucs, "suggestion": suggestion}


def write_report(out_dir: Path, result: dict[str, Any], outcomes: list[dict[str, Any]]) -> Path:
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "calibration.json").write_text(json.dumps({**result, "outcomes": outcomes}, ensure_ascii=False, indent=2),
                                              encoding="utf-8")
    s = result["suggestion"]
    L = [f"# Score calibration · {out_dir.name}", "",
         f"{result['n']} samples: interview/offer {result['positives']}, rejected/no reply {result['negatives']}, overall interview rate {result['overall_rate']:.0%}", "",
         "## Interview rate by score", "", "| Score | Applied | Interview | Interview rate | 95% interval |", "|---|---|---|---|---|"]
    for b in result["buckets"]:
        rate = "—" if b["rate"] is None else f"{b['rate']:.0%}"
        L.append(f"| {b['score']} | {b['n']} | {b['interviews']} | {rate} | {b['ci95'][0]:.0%}–{b['ci95'][1]:.0%} |")
    L += ["", "## Discrimination (AUC: 0.5 = random, 1.0 = perfect)", "",
          *[f"- {k}: {'—' if v is None else v}" for k, v in result["auc"].items()], "",
          "## Suggestions", ""]
    if not s["enough_data"]:
        need = ", ".join(f"{k} needs {v} more" for k, v in s["need"].items() if v)
        L.append(f"**Not enough data to suggest new weights** ({need}). Keep recording outcomes with `accuratejob mark <id> interview|rejected`.")
    else:
        if "weights" in s:
            L.append(f"- Weights: current {result['current']['weights']} → suggested {s['weights']} (shrunk 50/50 towards the current weights)")
        if "min_score_to_tailor" in s:
            L.append(f"- Cutoff: current {result['current']['min_score_to_tailor']} → suggested {s['min_score_to_tailor']}")
        L.append("- Suggestions are not applied automatically. Once you agree, press “Use these values” under Reports & experiments → Score calibration, or edit matching.weights and routing.focus_min_score in config/settings.yaml.")
    (out_dir / "report.md").write_text("\n".join(L) + "\n", encoding="utf-8")
    return out_dir / "report.md"


def run_calibration(settings, ghost_days: int = 30) -> tuple[Path, dict[str, Any]]:
    outcomes = load_outcomes(settings.db_path, ghost_days) if settings.db_path.exists() else []
    weights = dict(settings.get("matching.weights", {"skills": 0.35, "semantic": 0.25, "llm": 0.40}))
    result = calibrate(outcomes, weights, int(settings.get("routing.focus_min_score", settings.get("matching.min_score_to_tailor", 4))))
    path = write_report(settings.output_dir / "calibration" / date.today().isoformat(), result, outcomes)
    return path, result


def calibrate_semantic(conn, output_dir: Path) -> None:
    """Count each job once; quantiles for the next batch are updated after this batch is scored."""
    from collections import defaultdict
    from tempfile import NamedTemporaryFile
    import numpy as np

    samples = defaultdict(list)
    for (raw,) in conn.execute("SELECT match_detail FROM jobs WHERE match_detail IS NOT NULL"):
        match = json.loads(raw)
        value = match["components"].get("semantic_raw")
        if value is not None and math.isfinite(value):
            samples[match["backend"]].append(value)
    bounds = {}
    for key, values in samples.items():
        if len(values) < 10:
            continue
        lo, hi = np.quantile(values, [0.1, 0.9])
        if hi - lo >= 0.01:
            bounds[key] = {"n": len(values), "lo": float(lo), "hi": float(hi)}
    path = output_dir / "calibration" / "semantic.json"
    if not bounds and not path.exists():
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    with NamedTemporaryFile("w", dir=path.parent, encoding="utf-8", delete=False) as f:
        json.dump(bounds, f, indent=2)
    Path(f.name).replace(path)
