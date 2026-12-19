"""打分校准：用真实结果（interview / offer vs rejected）回看哪些分数段真正拿到面试。

数据：jobs 表里投递过的职位（applied / interview / offer / rejected）。
  正例 = interview 或 offer；反例 = rejected；
  applied 超过 ghost_days 天没有回音 → 视为反例（--ghost-days 0 表示不计入）。

输出 output/calibration/<日期>/
  report.md         人看：分数段命中率（Wilson 95% 区间）、各组成分 AUC、建议
  calibration.json  机器读：同样的数字 + 建议权重 / 阈值，Codex / Claude Code 可直接读取

建议只写进报告，不会自动改 settings.yaml；样本太少时明确写"数据不足"，不给出权重建议。
"""

from __future__ import annotations

import json
import math
import sqlite3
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
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    cols = {r[1] for r in conn.execute("PRAGMA table_info(jobs)")}
    comp_col = "components" if "components" in cols else "NULL AS components"
    rows = conn.execute(f"SELECT id, company, title, status, score, raw_score, {comp_col}, updated_at FROM jobs "
                        "WHERE status IN ('applied','interview','offer','rejected') AND score IS NOT NULL").fetchall()
    conn.close()
    cutoff = (today or datetime.now()) - timedelta(days=ghost_days)
    out = []
    for r in rows:
        if r["status"] in POSITIVE:
            label, why = 1, r["status"]
        elif r["status"] in NEGATIVE:
            label, why = 0, "rejected"
        elif ghost_days > 0 and r["updated_at"] and datetime.fromisoformat(r["updated_at"]) < cutoff:
            label, why = 0, f"applied >{ghost_days}d 无回音"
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
        # 每个组成分的区分度：AUC-0.5（低于 0.5 记 0）作为相对权重；与当前权重做 50/50 收缩，避免小样本过拟合
        usable = {c: max(0.0, (aucs[c] or 0.5) - 0.5) for c in COMPONENTS if c in current_weights}
        total = sum(usable.values())
        if total > 0:
            learned = {c: v / total for c, v in usable.items()}
            cur_total = sum(current_weights.get(c, 0) for c in usable) or 1
            suggestion["weights"] = {c: round(0.5 * learned[c] + 0.5 * current_weights.get(c, 0) / cur_total, 2)
                                     for c in usable}
        # 阈值：命中率区间下界 ≥ 整体命中率一半的最低分数段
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
    L = [f"# 打分校准 · {out_dir.name}", "",
         f"样本 {result['n']} 条：面试/offer {result['positives']}，拒绝/无回音 {result['negatives']}，整体面试率 "
         f"{result['overall_rate']:.0%}", "",
         "## 各分数段的面试率", "", "| 分数 | 投递 | 面试 | 面试率 | 95% 区间 |", "|---|---|---|---|---|"]
    for b in result["buckets"]:
        rate = "—" if b["rate"] is None else f"{b['rate']:.0%}"
        L.append(f"| {b['score']} | {b['n']} | {b['interviews']} | {rate} | {b['ci95'][0]:.0%}–{b['ci95'][1]:.0%} |")
    L += ["", "## 区分度（AUC：0.5 = 随机，1.0 = 完全分开）", "",
          *[f"- {k}: {'—' if v is None else v}" for k, v in result["auc"].items()], "",
          "## 建议", ""]
    if not s["enough_data"]:
        need = ", ".join(f"{k} 还差 {v}" for k, v in s["need"].items() if v)
        L.append(f"**数据不足，暂不建议调整权重**（{need}）。继续用 `accuratejob mark <id> interview|rejected` 记录结果。")
    else:
        if "weights" in s:
            L.append(f"- 权重：当前 {result['current']['weights']} → 建议 {s['weights']}（已与当前权重 50/50 收缩）")
        if "min_score_to_tailor" in s:
            L.append(f"- 阈值：当前 {result['current']['min_score_to_tailor']} → 建议 {s['min_score_to_tailor']}")
        L.append("- 建议不会自动生效；确认后手动改 config/settings.yaml 的 matching 段。")
    (out_dir / "report.md").write_text("\n".join(L) + "\n", encoding="utf-8")
    return out_dir / "report.md"


def run_calibration(settings, ghost_days: int = 30) -> tuple[Path, dict[str, Any]]:
    outcomes = load_outcomes(settings.db_path, ghost_days) if settings.db_path.exists() else []
    weights = dict(settings.get("matching.weights", {"skills": 0.35, "semantic": 0.25, "llm": 0.40}))
    result = calibrate(outcomes, weights, int(settings.get("routing.focus_min_score", settings.get("matching.min_score_to_tailor", 4))))
    path = write_report(settings.output_dir / "calibration" / date.today().isoformat(), result, outcomes)
    return path, result


def calibrate_semantic(conn, output_dir: Path) -> None:
    """每个职位只计一次，同一批打分结束后更新下一批使用的分位数。"""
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
