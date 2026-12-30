"""Run a set of example jobs and write a report for people and for Codex / Claude Code.

  .venv/bin/python scripts/run_examples.py --jobs samples/jobs.json --profile local

- Profile: the fictional Alex Demo (samples/demo_data). After filling in data/*.yaml, add --config config/settings.yaml to use your own
- Each run writes to its own folder output/examples/<time>/ (database, Bronze and queue included), never the main database
- The summary of a demo run goes to reports/examples/REPORT.md and report.json (overwriting the last one), where agents can read it.
  With your own profile it stays in the folder of the run: reports/ is in Git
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
    ap.add_argument("--profile", default="baseline", help="model profile, or baseline (no model)")
    ap.add_argument("--report-dir", help="default: reports/examples for the demo; your own run is only kept in its folder")
    args = ap.parse_args()

    stamp = datetime.now().strftime("%Y%m%dT%H%M%S")
    run_dir = Path("output/examples") / stamp
    base = load_settings(ROOT / args.config)
    baseline = args.profile == "baseline"
    ready = {"ready": True} if baseline else availability(base, args.profile)
    if not ready["ready"]:
        sys.exit(f"profile {args.profile} unavailable: {ready}")
    settings = with_overrides(base if baseline else apply_profile(base, args.profile), {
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
    summary = run(settings, sample=ROOT / args.jobs, offline=baseline)
    seconds = round(time.time() - t0, 1)
    report = collect(settings, summary, args, seconds, stamp)
    out = ROOT / (args.report_dir or ("reports/examples" if is_demo(settings) else run_dir))
    out.mkdir(parents=True, exist_ok=True)
    (out / "report.json").write_text(json.dumps(report, ensure_ascii=False, indent=2, default=str).replace(f"{ROOT}/", ""), encoding="utf-8")
    (out / "REPORT.md").write_text(render(report).replace(f"{ROOT}/", ""), encoding="utf-8")
    for name in ("REPORT.md", "report.json"):
        if out.resolve() != run_dir.resolve():
            shutil.copy(out / name, run_dir / name)
    print(f"\nReport: {out / 'REPORT.md'}\nMachine-readable: {out / 'report.json'}\nRun folder: {run_dir}")


def is_demo(settings) -> bool:
    return settings.data_dir.resolve() == ROOT / "samples/demo_data"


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
            "persona": "Alex Demo (fictional demo persona, not the user)" if is_demo(settings) else "data/*.yaml",
            "jobs": jobs}


def render(r: dict) -> str:
    s = r["summary"]
    L = [f"# Example run report · {r['run_id']}", "",
         "<!-- Machine-readable version: report.json (same folder). Field notes are at the end. -->", "",
         f"- Model profile: **{r['profile']}** · Calls {s.get('llm_usage')} · embedding {s.get('embedding_backend')}",
         f"- Input: `{r['jobs_file']}` ({s.get('scraped')} jobs)",
         f"- Persona: {r['persona']}",
         f"- Funnel: {s.get('scraped')} → passed filters {s.get('passed_filter')} → above cutoff {s.get('above_threshold')} → tailored {s.get('tailored')}",
         f"- Total time {r['seconds']} s", "",
         "| # | Company · Job | Location | Status | Score | skills / semantic / llm | Needs review |", "|---|---|---|---|---|---|---|"]
    for i, j in enumerate(r["jobs"], 1):
        c = j["components"] or {}
        comp = " / ".join(f"{c[k]:.2f}" if k in c else "—" for k in ("skills", "semantic", "llm")) if c else "—"
        nr = sum(a["needs_review"] for a in j.get("answers", [])) if j.get("answers") else "—"
        L.append(f"| {i} | {j['company']} · {j['title']} | {j['location']} | {j['status']} | {j['score'] or '—'} | {comp} | {nr} |")
    for i, j in enumerate(r["jobs"], 1):
        L += ["", f"## {i}. {j['company']} · {j['title']}", "", f"- Link: {j['url']}", f"- Status: `{j['status']}`"]
        if j["filter_reasons"]:
            L.append(f"- Filtered because: {'; '.join(j['filter_reasons'])}")
            continue
        if j.get("match"):
            m = j["match"]
            L += [f"- Scoring reasons: {m['rationale']}", f"- Matched skills: {', '.join(m['matched_skills']) or '—'}; Missing: {', '.join(m['missing_skills']) or '—'}",
                  f"- Resume: reordered roles {j['resume']['moved'] or "None"}; Project order {j['resume']['projects']}; Top skills {', '.join(j['resume']['skills_order'][:6])}",
                  f"- Materials: `{j['package_dir']}` ({', '.join(j['files'])})"]
        for a in j.get("answers", []):
            mt = a["metrics"] or {}
            flag = "⚠️ Needs review" if a["needs_review"] else "✅"
            L += ["", f"### {a['question']}  {flag}",
                  f"Retention {mt.get('retention', 0):.0%} · Style similarity {mt.get('style_similarity', 0):.2f} · {int(mt.get('words', 0))} words · Model {a['model']} · Attempts {a['attempts']} · Based on `{a['base_answer_id']}`"]
            if a["problems"]:
                L += [f"- Issue: {p}" for p in a["problems"]]
            if a["text"]:
                L += ["", "> " + a["text"].replace("\n", "\n> ")]
        if j.get("warnings"):
            L += ["", "Notes:", *[f"- {w}" for w in j["warnings"]]]
    L += ["", "---", "", "## Field notes for agents (report.json)", "",
          "- `jobs[].status`: filtered_out (see filter_reasons) / scored (below cutoff) / tailored (materials generated)",
          "- `jobs[].components`: the three score components, 0–1;`raw_score` is the weighted total,`score` = 1 + round(raw×4)",
          "- `jobs[].answers[].metrics`: retention (share of original wording kept), style_similarity (to your own style), words",
          "- `jobs[].answers[].needs_review`: true means checks failed or no model was used; must be edited by hand",
          "- `jobs[].resume.order`: bullets ordered for the job (verbatim from profile.yaml)",
          "- The demo persona's experience is fictional and must not be used in real applications.", ""]
    return "\n".join(L)


if __name__ == "__main__":
    main()
