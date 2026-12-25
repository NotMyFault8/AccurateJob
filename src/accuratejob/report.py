"""What you read in the morning: one folder per job + an overview of the night's queue.

output/queue/2026-12-16/
  README.md                       ← overview: sorted by score, one line per job
  04_acme_data-analyst_ab12cd/
    report.md                     ← match report + derived fields + check results
    answers.md                    ← open question answers (edit here, then run accuratejob learn)
    cover_letter.md
    package.json                  ← complete machine-readable record (with generated drafts, for learn / evaluation)
"""

from __future__ import annotations

import json
from hashlib import sha256
from tempfile import NamedTemporaryFile
from .profile_rules import FIELD_LABELS
from .routing import route_markdown, submission_channel
import re
from dataclasses import asdict
from datetime import date
from pathlib import Path
from typing import Any

from .checks.finalize import gate
from .models import ApplicationPackage, TailoredAnswer


def slug(s: str, n: int = 30) -> str:
    return re.sub(r"[^a-z0-9]+", "-", (s or "").lower()).strip("-")[:n] or "x"


def queue_dir(output_dir: Path, day: date | None = None) -> Path:
    d = output_dir / "queue" / (day or date.today()).isoformat()
    d.mkdir(parents=True, exist_ok=True)
    return d


FACTS = {"VERIFIED_DRAFT": "every sentence confirmed from your materials", "ORIGINAL": "your own text", "EXTRACTIVE": "only what your own words prove",
         "NEEDS_INPUT": "nothing to hand over yet"}


def _check_line(a: TailoredAnswer) -> str:
    if not a.check:
        return "⚠️ Needs review" if a.needs_review else ""
    m = a.check.metrics
    status = "✅ Pass" if a.check.passed and not a.needs_review else "⚠️ Needs review"
    metric = (f"Claims sourced {m['grounded_claims']:.0%}" if "grounded_claims" in m else
              f"Retention {m['retention']:.0%}" if "retention" in m else "To check")
    line = (f"{status} · {metric} · Style similarity {m.get('style_similarity', 0):.2f} · {int(m.get('words', 0))} words · Model {a.model} · Attempts {a.attempts}")
    if a.delivery:
        line += f" · Facts: {FACTS[a.delivery['delivery_status']]}"
    if "voice_score" in m:
        line += f" · Close to your writing {m['voice_score']:.2f}"
    if m.get("habit_gaps"):
        line += f"\n  - Style comparison · {m['habit_gaps']}"
    for row in a.check.grounding:
        if row["supported"]:
            line += f"\n  - Claim in draft · {row['sentence']}\n    - Source in profile · {row['source']}"
    if a.check.problems:
        line += "\n" + "\n".join(f"  - {p}" for p in a.check.problems)
    return line


MATERIALS = {"report.md", "resume.md", "answers.md", "cover_letter.md"}


def _version_state(d: Path, old: dict) -> str:
    hashes = old.get("generated_sha256")
    if not isinstance(hashes, dict) or not hashes:
        return "legacy"
    if any((d / name).is_symlink() for name in MATERIALS):
        return "edited"
    current = {name: sha256((d / name).read_bytes()).hexdigest()
               for name in MATERIALS if (d / name).is_file()}
    return "unchanged" if hashes == current else "edited"


def _package_dir(pkg, qdir):
    j = pkg.job
    prefix = slug(j.id[:6])
    base = qdir / f"{pkg.match.score:02d}_{slug(j.company, 20)}_{slug(j.title, 25)}_{prefix}"
    edited, legacy, reusable = [], [], None
    for d in sorted(qdir.glob(f"*_{prefix}*")):
        meta = d / "package.json"
        if d.is_symlink() or meta.is_symlink() or not meta.is_file():
            continue
        try:
            old = json.loads(meta.read_text(encoding="utf-8"))
            if old["job"]["id"] != j.id:
                continue
            state = _version_state(d, old)
            if state == "unchanged":
                reusable = d
            elif state == "legacy":
                legacy.append(d.name)
            else:
                edited.append(d.name)
        except (OSError, ValueError, TypeError, KeyError):
            continue
    if pkg.route:
        pkg.route.update(edited_versions=edited, legacy_versions=legacy)
    if reusable:
        return reusable
    d, n = base, 2
    while d.exists() or d.is_symlink():
        d = base.with_name(f"{base.name}_{n}")
        n += 1
    d.mkdir(parents=True, exist_ok=False)
    return d


def write_package(pkg: ApplicationPackage, qdir: Path) -> Path:
    j, m = pkg.job, pkg.match
    rep = [
        f"# {j.title} — {j.company}",
        f"📍 {j.location}{' · Remote' if j.is_remote else ''} · Source {j.site} · Posted {j.date_posted}",
        f"🔗 {j.url}",
        "",
        *([f"> ⚠️ {pkg.model_notice}", ""] if pkg.model_notice else []),
        *route_markdown(pkg.route), "",
        f"## Match {m.score}/5 (overall {m.raw:.2f})",
        "| Component | Score |", "|---|---|",
        *[f"| {k} | {v:.2f} |" for k, v in m.components.items()],
        "",
        f"**Reasons**: {m.rationale}",
        f"**Matched skills**: {', '.join(m.matched_skills) or '—'}",
        *([f"**Related skills** (score only, never claimed in writing): {', '.join(m.related_skills)}"] if m.related_skills else []),
        f"**Missing skills**: {', '.join(m.missing_skills) or '—'}",
        f"**Highlight on resume**: {', '.join(m.highlights) or '—'}",
        "",
        "## Data provenance",
        f"- Bronze run: {j.extra.get('bronze_run_id', '—')}",
        f"- Raw record: {j.extra.get('primary_raw_record_id', '—')}",
        f"- Listing URL: {j.extra.get('listing_url', j.url)}",
        f"- Apply URL: {j.extra.get('apply_url') or '—'}",
        f"- Bronze path: {j.extra.get('bronze_run_path', '—')}",
        "",
        "## Derived fields (confirm before using)",
        *[f"- {FIELD_LABELS.get(k, k)}: **{v}**" for k, v in pkg.derived_fields.items()],
    ]
    if m.skill_rows:
        from .skill_evidence import trace
        rep += ["", "## Skill coverage",
                "Each JD skill takes the highest weight among the skills you show (never a sum): "
                "✓ have ≥ 0.80 · ~ related 0.30–0.80 (score only, never claimed in writing) · ✗ gap < 0.30"]
        for row in m.skill_rows:
            extra = [x for x in ("nice to have" if row.get("priority") == "nice" else "",
                                 f"weights: {row['weights_from']}" if row.get("weights_from") else "") if x]
            rep.append(f"- {trace(row)}" + (f" · {' · '.join(extra)}" if extra else ""))
    if m.requirements:
        kinds = {"years": "Years (from profile, not scored)", "degree": "Education", "tool": "Skills", "domain": "Experience",
                 "soft": "Soft skills (not scored)"}
        rep += ["", "## Requirements checklist", "| Requirement | Priority | Type | Result | Profile source |", "|---|---|---|---|---|"]
        for row in m.requirements:
            cells = [" ".join(str(row.get(key, "")).split()).replace("|", r"\|") or "—"
                     for key in ("requirement", "priority", "kind", "status", "evidence")]
            cells[2] = kinds.get(cells[2], cells[2])
            if row.get("via"):          # met / partly met through expansion: show which skill and weight carried it
                cells[4] += " · " + str(row["via"]).replace("|", r"\|")
            rep.append("| " + " | ".join(cells) + " |")
    if pkg.resume:
        moved = [f"{s['company']} (bullets {', '.join(str(b['original_index'] + 1) for b in s['bullets'])})"
                 for s in pkg.resume.get("sections", []) if s.get("moved")]
        rep += ["", "## Resume bullet order", f"- Reordered: {'; '.join(moved) or "No change needed"}",
                f"- Skill order: {', '.join(pkg.resume.get('skills_order', [])[:12]) or '—'}",
                "- Full version in [resume.md](resume.md) (reordered only, no wording changes)"]
    notes = pkg.filter.notes + pkg.warnings
    if notes:
        rep += ["", "## Notes", *[f"- {n}" for n in notes]]
    for a in pkg.answers + ([pkg.cover_letter] if pkg.cover_letter else []):
        gate(a)
    rep += ["", "## Checks on tailored materials"]
    for a in pkg.answers + ([pkg.cover_letter] if pkg.cover_letter else []):
        rep += [f"**{a.question}** (based on `{a.base_answer_id}`)", _check_line(a) or "—",
                "Source texts " + ", ".join(a.source_ids) + " · Stories " + ", ".join(a.story_ids), ""]
        if a.hook:
            rep += [f"From the job post · {a.hook}", ""]
    files = {"report.md": "\n".join(rep)}

    ans_md = [f"# {j.title} — {j.company}",
              "<!-- Edit the answers below directly. When done, run: accuratejob learn <this folder> -->", ""]
    for a in pkg.answers:
        flag = " ⚠️ Needs review" if a.needs_review else ""
        ans_md += [f"## Q: {a.question}{flag}",
                   f"<!-- type: {a.question_type} | base: {a.base_answer_id} -->",
                   a.text or "(No matching answer in the answer bank; please write this one)", ""]
    if pkg.route.get("tier") != "quick":
        files["answers.md"] = "\n".join(ans_md)
    if pkg.resume:
        from .resume import resume_markdown
        files["resume.md"] = resume_markdown(j, pkg.resume)
    if pkg.cover_letter and pkg.cover_letter.text:
        files["cover_letter.md"] = pkg.cover_letter.text

    d = _package_dir(pkg, qdir)
    metadata = asdict(pkg)
    metadata["generated_sha256"] = {k: sha256(v.encode()).hexdigest() for k, v in files.items()}
    for obsolete in MATERIALS - files.keys():
        (d / obsolete).unlink(missing_ok=True)
    files["package.json"] = json.dumps(metadata, ensure_ascii=False, indent=2, default=str)
    for name, content in files.items():
        with NamedTemporaryFile("w", dir=d, encoding="utf-8", delete=False) as tmp:
            tmp.write(content)
        Path(tmp.name).replace(d / name)
    return d


def pending_rows(db, qdir: Path, *, inside=None) -> list[dict]:
    """Read all pending applications, retaining their original material paths."""
    import os
    rows = []
    for row in db.by_status("tailored") + db.by_status("deferred"):
        directory = row["package_dir"]
        old = {}
        if directory:
            try:
                path = Path(directory) / "package.json"
                if inside:
                    path = inside(path, qdir)
                old = json.loads(path.read_text(encoding="utf-8"))
            except (OSError, ValueError):
                pass
        try:
            detail = json.loads(row["match_detail"] or "{}")
        except ValueError:
            detail = {}
        plan = ((detail.get("route") if row["status"] == "deferred" else None)
                or old.get("route") or detail.get("route") or {})
        rows.append(dict(tier=plan.get("tier"), resume_file=(plan.get("resume_file") or {}).get("file", ""),
                         legacy_versions=plan.get("legacy_versions", []),
                         edited_versions=plan.get("edited_versions", []), raw=row["raw_score"] or 0, id=row["id"], score=row["score"] or 0, company=row["company"],
                         title=row["title"], location=row["location"], url=row["url"],
                         dir=os.path.relpath(directory, qdir) if directory else "",
                         closed=(row["closed_why"] or "") if row["closed_at"] else "",
                         needs_review=sum(bool(a.get("needs_review")) for a in old.get("answers", []))
                         + int(bool((old.get("cover_letter") or {}).get("needs_review"))) if old else 1))
    return rows


def render_index(qdir: Path, rows: list[dict[str, Any]], summary: dict[str, Any]) -> str:
    rows = sorted(rows, key=lambda r: (-r["score"], -r.get("raw", 0), r["company"]))
    def cell(v):
        return str(v).replace("|", r"\|").replace("\n", " ").replace("\r", " ")
    lines = [
        f"# Review queue · {qdir.name}",
        "",
        f"Fetched {summary.get('scraped', 0)} → new {summary.get('new', 0)} → passed filters {summary.get('passed_filter', 0)} → above cutoff {summary.get('above_threshold', 0)} → tailored {summary.get('tailored', 0)}",
        f"Model calls: {summary.get('llm_usage', {})}",
        f"Dedupe: merged {len(summary.get('merged') or [])} duplicate sources · {len(summary.get('possible_duplicates') or [])} possible duplicates · visited {summary.get('web_fetches', 0)} apply links",
        "",
    ]
    gone = summary.get("postings") or {}
    if gone.get("closed") or gone.get("expired"):
        lines[-1:] = [f"Left the queue: {len(gone['closed'])} closed postings · {len(gone['expired'])} not seen for a long time (Jobs → Closed)", ""]
    if not summary:
        lines = [lines[0], ""]
    if summary.get("unscored"):
        lines.insert(2, f"> ⚠️ {unscored_notice(summary['unscored'])}\n")
    if summary.get("discovery_error"):
        lines.insert(2, "⚠️ This fetch returned no usable records; only the backlog was processed.")
    if summary.get("discovery_notice"):
        lines.insert(2, f"> ⚠️ {summary['discovery_notice']}\n")
    if (summary.get("models") or {}).get("notice"):
        lines.insert(2, f"> ⚠️ {summary['models']['notice']}\n")
    for tier, title in (("focus", "Focus (review each one)"), ("quick", "Quick (confirm, then submit)"), (None, "Untiered or older materials")):
        group = [r for r in rows if r.get("tier") == tier]
        if tier is None and not group:
            continue
        lines += ["", "## " + title, "", "| Score | id | Company | Job | Location | Resume to send | Needs review | Materials | Link |",
                  "|---|---|---|---|---|---|---|---|---|"]
        for r in group:
            material = f"[{r['dir']}]({r['dir']}/report.md)" if r["dir"] else "No materials yet"
            if r.get("closed"):
                material = "⚠️ Looks closed: " + cell(r["closed"]) + " · " + material
            if r.get("legacy_versions"):
                material += " · old version without checksums, kept at " + cell(", ".join(r["legacy_versions"]))
            if r.get("edited_versions"):
                material += " · old version edited by hand, kept at " + cell(", ".join(r["edited_versions"]))
            lines.append(f"| {r['score']} | `{r['id']}` | {cell(r['company'])} | {cell(r['title'])} | {cell(r['location'])} | {cell(r.get('resume_file') or "To choose")} | {r['needs_review']} | {material} | [Open]({r['url']}) |")
    if summary.get("possible_duplicates"):
        lines += ["", "## Possible duplicates (not merged, please check)",
                  "The rules can't tell whether these are the same opening, so both are kept. If they are, skip one of them: `accuratejob mark <id> skipped`",
                  "", "| New job | Possible earlier duplicate | Earlier job's status | Reason |", "|---|---|---|---|"]
        for d in summary["possible_duplicates"]:
            lines.append(f"| `{d['job_id']}` {cell(d['company'])} · {cell(d['title'])} · {cell(d['location'])} "
                         f"| `{d['other_id']}` {cell(d['other_title'])} · {cell(d['other_location'])} "
                         f"| {d['other_status']} | {cell(d['reason'])} |")
    merged_into_done = [m for m in summary.get("merged") or [] if m.get("into_status") in {"applied", "interview", "offer", "rejected", "skipped"}]
    if merged_into_done:
        lines += ["", "## Jobs already handled that appeared again (merged, not queued twice)",
                  *[f"- {cell(m['company'])} · {cell(m['title'])} ({m['site']}) → `{m['into']}` status {m['into_status']}: {cell(m['reason'])}"
                    for m in merged_into_done]]
    if summary.get("homogeneity"):
        lines += ["", "## Homogeneity check (highest similarity between answers to the same question type at different companies)",
                  "The closer to 1, the more you should check that the text is specific to each job.",
                  *[f"- {k}: {v:.2f}" for k, v in summary["homogeneity"].items()]]
    if summary.get("stale"):
        lines += ["", "## ⚠️ Profile info to update", *[f"- {s}" for s in summary["stale"]]]
    if summary.get("homogeneity", {}).get("cover_letter", 0) > 0.9:
        lines.append("⚠️ Cover letter similarity is above 0.90; check the job details and motivation in each letter.")
    lines += ["", "How to apply · " + submission_channel()["how"]]
    return "\n".join(lines)


def unscored_notice(n: int) -> str:
    return f"The model gave no usable answer for {n} job(s). They were scored by rules for now and are scored again on the next run with a model."


def write_index(qdir: Path, rows: list[dict[str, Any]], summary: dict[str, Any]) -> Path:
    p = qdir / "README.md"
    with NamedTemporaryFile("w", dir=qdir, encoding="utf-8", delete=False) as tmp:
        tmp.write(render_index(qdir, rows, summary))
    Path(tmp.name).replace(p)
    return p
