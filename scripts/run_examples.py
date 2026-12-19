"""跑一组例子职位，生成给人和给 Codex / Claude Code 读的报告。

  .venv/bin/python scripts/run_examples.py --jobs samples/jobs.json --profile local

- 个人资料：虚构演示人物 Alex Demo（samples/demo_data）。填好 data/*.yaml 后加 --config config/settings.yaml 换成你自己
- 每次运行写到独立目录 output/examples/<时间>/（数据库、Bronze、队列都在里面，不碰正式库）
- 汇总固定写到 reports/examples/REPORT.md 和 report.json（覆盖上一次），方便 agent 直接读
"""

from __future__ import annotations

import argparse
import json
import shutil
import sqlite3
import sys
import time
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from accuratejob.config import load_personal, load_settings  # noqa: E402
from accuratejob.model_profiles import apply_profile, availability, with_overrides  # noqa: E402


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--jobs", default="samples/jobs.json")
    ap.add_argument("--config", default="samples/demo_settings.yaml")
    ap.add_argument("--profile", default="offline")
    ap.add_argument("--report-dir", default="reports/examples")
    args = ap.parse_args()

    stamp = datetime.now().strftime("%Y%m%dT%H%M%S")
    run_dir = Path("output/examples") / stamp
    base = load_settings(ROOT / args.config)
    ready = availability(base, args.profile)
    if not ready["ready"]:
        sys.exit(f"profile {args.profile} 不可用：{ready}")
    settings = with_overrides(apply_profile(base, args.profile), {
        "paths.output_dir": str(run_dir), "paths.db_path": str(run_dir / "jobs.sqlite"),
        "tailoring.max_jobs_per_night": 5})
    pd = load_personal(settings)

    import logging
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)-7s %(message)s", datefmt="%H:%M:%S")
    from accuratejob.llm import LLMRouter
    from accuratejob.pipeline import run

    if not (settings.data_dir / "style_profile.yaml").exists():
        from accuratejob.tailoring.style import build_style_profile
        build_style_profile(settings, pd, LLMRouter(settings))
    t0 = time.time()
    summary = run(settings, sample=ROOT / args.jobs, offline=args.profile == "offline")
    seconds = round(time.time() - t0, 1)
    report = collect(settings, summary, args, seconds, stamp)
    out = ROOT / args.report_dir
    out.mkdir(parents=True, exist_ok=True)
    (out / "report.json").write_text(json.dumps(report, ensure_ascii=False, indent=2, default=str).replace(f"{ROOT}/", ""), encoding="utf-8")
    (out / "REPORT.md").write_text(render(report).replace(f"{ROOT}/", ""), encoding="utf-8")
    shutil.copy(out / "REPORT.md", run_dir / "REPORT.md")
    shutil.copy(out / "report.json", run_dir / "report.json")
    print(f"\n报告：{out / 'REPORT.md'}\n机器可读：{out / 'report.json'}\n运行目录：{run_dir}")


def collect(settings, summary, args, seconds, stamp) -> dict:
    conn = sqlite3.connect(settings.db_path)
    conn.row_factory = sqlite3.Row
    rows = {r["id"]: dict(r) for r in conn.execute("SELECT id, company, title, location, url, site, status, score, "
                                                    "raw_score, components, notes, package_dir FROM jobs")}
    conn.close()
    jobs = []
    for jid, r in rows.items():
        item = {"id": jid, "company": r["company"], "title": r["title"], "location": r["location"], "url": r["url"],
                "source": r["site"], "status": r["status"], "score": r["score"], "raw_score": r["raw_score"],
                "components": json.loads(r["components"]) if r["components"] else None,
                "filter_reasons": (json.loads(r["notes"]).get("filter") if r["notes"] else None)}
        if r["package_dir"]:
            pdir = Path(r["package_dir"])
            pkg = json.loads((pdir / "package.json").read_text(encoding="utf-8"))
            m = pkg["match"]
            item["package_dir"] = str(pdir)
            item["files"] = sorted(p.name for p in pdir.iterdir())
            item["match"] = {k: m[k] for k in ("rationale", "matched_skills", "missing_skills", "highlights")}
            item["resume"] = {"moved": [s["company"] for s in pkg["resume"].get("sections", []) if s.get("moved")],
                              "order": {s["company"]: [b["text"] for b in s["bullets"]] for s in pkg["resume"].get("sections", [])},
                              "projects": [p["title"] for p in pkg["resume"].get("projects", [])],
                              "skills_order": pkg["resume"].get("skills_order", [])[:10]}
            item["answers"] = [{"question": a["question"], "type": a["question_type"], "text": a["text"],
                                "needs_review": a["needs_review"], "attempts": a["attempts"], "model": a["model"],
                                "base_answer_id": a["base_answer_id"], "hook": a["hook"],
                                "metrics": (a.get("check") or {}).get("metrics"),
                                "problems": (a.get("check") or {}).get("problems")}
                               for a in pkg["answers"] + ([pkg["cover_letter"]] if pkg.get("cover_letter") else [])]
            item["warnings"] = pkg.get("warnings", [])
        jobs.append(item)
    jobs.sort(key=lambda j: (-(j["score"] or 0), j["company"]))
    keep = {k: v for k, v in summary.items() if k not in ("merged", "possible_duplicates", "stale")}
    return {"generated": datetime.now().isoformat(timespec="seconds"), "run_id": stamp, "profile": args.profile,
            "config": args.config, "jobs_file": args.jobs, "seconds": seconds, "summary": keep,
            "persona": "Alex Demo（虚构演示人物，不代表用户）" if "demo" in args.config else "data/*.yaml",
            "jobs": jobs}


def render(r: dict) -> str:
    s = r["summary"]
    L = [f"# 例子运行报告 · {r['run_id']}", "",
         f"<!-- 机器可读版本：report.json（同目录）。字段说明见文末。 -->", "",
         f"- 模型 profile：**{r['profile']}** · 调用 {s.get('llm_usage')} · embedding {s.get('embedding_backend')}",
         f"- 输入：`{r['jobs_file']}`（{s.get('scraped')} 个职位）",
         f"- 人物：{r['persona']}",
         f"- 漏斗：{s.get('scraped')} → 通过过滤 {s.get('passed_filter')} → 达到分数线 {s.get('above_threshold')} → 已定制 {s.get('tailored')}",
         f"- 总耗时 {r['seconds']} 秒", "",
         "| # | 公司 · 职位 | 地点 | 状态 | 分数 | skills / semantic / llm | 需人工 |", "|---|---|---|---|---|---|---|"]
    for i, j in enumerate(r["jobs"], 1):
        c = j["components"] or {}
        comp = " / ".join(f"{c[k]:.2f}" if k in c else "—" for k in ("skills", "semantic", "llm")) if c else "—"
        nr = sum(a["needs_review"] for a in j.get("answers", [])) if j.get("answers") else "—"
        L.append(f"| {i} | {j['company']} · {j['title']} | {j['location']} | {j['status']} | {j['score'] or '—'} | {comp} | {nr} |")
    for i, j in enumerate(r["jobs"], 1):
        L += ["", f"## {i}. {j['company']} · {j['title']}", "", f"- 链接：{j['url']}", f"- 状态：`{j['status']}`"]
        if j["filter_reasons"]:
            L.append(f"- 过滤原因：{'; '.join(j['filter_reasons'])}")
            continue
        if j.get("match"):
            m = j["match"]
            L += [f"- 打分理由：{m['rationale']}", f"- 命中技能：{', '.join(m['matched_skills']) or '—'}；缺失：{', '.join(m['missing_skills']) or '—'}",
                  f"- 简历：调整顺序的经历 {j['resume']['moved'] or '无'}；项目顺序 {j['resume']['projects']}；技能前列 {', '.join(j['resume']['skills_order'][:6])}",
                  f"- 材料：`{j['package_dir']}`（{', '.join(j['files'])}）"]
        for a in j.get("answers", []):
            mt = a["metrics"] or {}
            flag = "⚠️ 需人工" if a["needs_review"] else "✅"
            L += ["", f"### {a['question']}  {flag}",
                  f"保留率 {mt.get('retention', 0):.0%} · 风格相似度 {mt.get('style_similarity', 0):.2f} · {int(mt.get('words', 0))} 词 · "
                  f"模型 {a['model']} · 尝试 {a['attempts']} 次 · 基于 `{a['base_answer_id']}`"]
            if a["problems"]:
                L += [f"- 问题：{p}" for p in a["problems"]]
            if a["text"]:
                L += ["", "> " + a["text"].replace("\n", "\n> ")]
        if j.get("warnings"):
            L += ["", "注意：", *[f"- {w}" for w in j["warnings"]]]
    L += ["", "---", "", "## 给 agent 的字段说明（report.json）", "",
          "- `jobs[].status`：filtered_out（过滤掉，见 filter_reasons）/ scored（低于分数线）/ tailored（已生成材料）",
          "- `jobs[].components`：打分三项，0–1；`raw_score` 为加权综合，`score` = 1 + round(raw×4)",
          "- `jobs[].answers[].metrics`：retention（保留原话比例）、style_similarity（与本人风格相似度）、words",
          "- `jobs[].answers[].needs_review`：true 表示自检未通过或无模型，必须人工改",
          "- `jobs[].resume.order`：按职位排好的 bullet（逐字来自 profile.yaml）",
          "- 演示人物的经历是虚构的，不能用作真实申请材料。", ""]
    return "\n".join(L)


if __name__ == "__main__":
    main()
