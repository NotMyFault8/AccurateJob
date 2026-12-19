"""早上看的东西：每个职位一个文件夹 + 当晚的队列总览。

output/queue/2026-12-16/
  README.md                       ← 总览：按分数排序，一行一个职位
  04_acme_data-analyst_ab12cd/
    report.md                     ← 匹配报告 + 推导字段 + 自检结果
    answers.md                    ← 开放题回答（直接在这里改，改完运行 accuratejob learn）
    cover_letter.md
    package.json                  ← 机器可读的完整记录（含生成草稿，用于 learn / 评估）
"""

from __future__ import annotations

import json
from hashlib import sha256
from tempfile import NamedTemporaryFile
from .routing import route_markdown, submission_channel
import re
from dataclasses import asdict
from datetime import date
from pathlib import Path
from typing import Any

from .models import ApplicationPackage, TailoredAnswer


def slug(s: str, n: int = 30) -> str:
    return re.sub(r"[^a-z0-9]+", "-", (s or "").lower()).strip("-")[:n] or "x"


def queue_dir(output_dir: Path, day: date | None = None) -> Path:
    d = output_dir / "queue" / (day or date.today()).isoformat()
    d.mkdir(parents=True, exist_ok=True)
    return d


def _check_line(a: TailoredAnswer) -> str:
    if not a.check:
        return "⚠️ 需人工" if a.needs_review else ""
    m = a.check.metrics
    status = "✅ 通过" if a.check.passed and not a.needs_review else "⚠️ 需人工"
    metric = (f"原稿陈述有出处 {m['grounded_claims']:.0%}" if "grounded_claims" in m else
              f"保留率 {m['retention']:.0%}" if "retention" in m else "待核对")
    line = (f"{status} · {metric} · 风格相似度 {m.get('style_similarity', 0):.2f}"
            f" · {int(m.get('words', 0))} 词 · 模型 {a.model} · 尝试 {a.attempts} 次")
    if "voice_score" in m:
        line += f" · 贴近你的写法 {m['voice_score']:.2f}"
    if m.get("habit_gaps"):
        line += f"\n  - 写法对比 · {m['habit_gaps']}"
    for row in a.check.grounding:
        if row["supported"]:
            line += f"\n  - 原稿陈述 · {row['sentence']}\n    - 资料出处 · {row['source']}"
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
        f"📍 {j.location}{' · Remote' if j.is_remote else ''} · 来源 {j.site} · 发布 {j.date_posted}",
        f"🔗 {j.url}",
        "",
        *route_markdown(pkg.route), "",
        f"## 匹配度 {m.score}/5（综合 {m.raw:.2f}）",
        "| 组成 | 分数 |", "|---|---|",
        *[f"| {k} | {v:.2f} |" for k, v in m.components.items()],
        "",
        f"**理由**：{m.rationale}",
        f"**命中技能**：{', '.join(m.matched_skills) or '—'}",
        f"**缺失技能**：{', '.join(m.missing_skills) or '—'}",
        f"**简历建议突出**：{', '.join(m.highlights) or '—'}",
        "",
        "## 数据溯源",
        f"- Bronze run: {j.extra.get('bronze_run_id', '—')}",
        f"- Raw record: {j.extra.get('primary_raw_record_id', '—')}",
        f"- Listing URL: {j.extra.get('listing_url', j.url)}",
        f"- Apply URL: {j.extra.get('apply_url') or '—'}",
        f"- Bronze path: {j.extra.get('bronze_run_path', '—')}",
        "",
        "## 推导字段（确认后填写）",
        *[f"- {k}: **{v}**" for k, v in pkg.derived_fields.items()],
    ]
    if m.requirements:
        kinds = {"years": "年限（按资料判断，不计入核对分）", "degree": "学历", "tool": "技能", "domain": "经验",
                 "soft": "软技能（不计分）"}
        rep += ["", "## 岗位要求核对表", "| 要求 | 优先级 | 类型 | 核对结果 | 资料原文 |", "|---|---|---|---|---|"]
        for row in m.requirements:
            cells = [" ".join(str(row.get(key, "")).split()).replace("|", r"\|") or "—"
                     for key in ("requirement", "priority", "kind", "status", "evidence")]
            cells[2] = kinds.get(cells[2], cells[2])
            rep.append("| " + " | ".join(cells) + " |")
    if pkg.resume:
        moved = [f"{s['company']}（第 {', '.join(str(b['original_index'] + 1) for b in s['bullets'])} 条）"
                 for s in pkg.resume.get("sections", []) if s.get("moved")]
        rep += ["", "## 简历 bullet 顺序", f"- 调整：{'; '.join(moved) or '无需调整'}",
                f"- 技能排序：{', '.join(pkg.resume.get('skills_order', [])[:12]) or '—'}",
                "- 完整版见 [resume.md](resume.md)（只排序，不改字）"]
    notes = pkg.filter.notes + pkg.warnings
    if notes:
        rep += ["", "## 注意", *[f"- {n}" for n in notes]]
    rep += ["", "## 定制结果自检"]
    for a in pkg.answers + ([pkg.cover_letter] if pkg.cover_letter else []):
        rep += [f"**{a.question}**（基于 `{a.base_answer_id}`）", _check_line(a) or "—",
                "参考原文 " + ", ".join(a.source_ids) + " · 故事 " + ", ".join(a.story_ids), ""]
        if a.hook:
            rep += [f"岗位依据 · {a.hook}", ""]
    files = {"report.md": "\n".join(rep)}

    ans_md = [f"# {j.title} — {j.company}",
              "<!-- 直接修改下面的回答。改完后运行：accuratejob learn <这个文件夹> -->", ""]
    for a in pkg.answers:
        flag = " ⚠️需人工" if a.needs_review else ""
        ans_md += [f"## Q: {a.question}{flag}",
                   f"<!-- type: {a.question_type} | base: {a.base_answer_id} -->",
                   a.text or "(预回答库里没有可用的同类回答，请手写)", ""]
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
                         needs_review=sum(bool(a.get("needs_review")) for a in old.get("answers", []))
                         + int(bool((old.get("cover_letter") or {}).get("needs_review"))) if old else 1))
    return rows


def render_index(qdir: Path, rows: list[dict[str, Any]], summary: dict[str, Any]) -> str:
    rows = sorted(rows, key=lambda r: (-r["score"], -r.get("raw", 0), r["company"]))
    def cell(v):
        return str(v).replace("|", r"\|").replace("\n", " ").replace("\r", " ")
    lines = [
        f"# 待投递队列 · {qdir.name}",
        "",
        f"抓取 {summary.get('scraped', 0)} → 新职位 {summary.get('new', 0)} → 通过过滤 "
        f"{summary.get('passed_filter', 0)} → 达到分数线 {summary.get('above_threshold', 0)} → "
        f"已定制 {summary.get('tailored', 0)}",
        f"模型调用：{summary.get('llm_usage', {})}",
        f"去重：合并 {len(summary.get('merged') or [])} 条重复来源 · 疑似重复 {len(summary.get('possible_duplicates') or [])} 条"
        f" · 访问申请链接 {summary.get('web_fetches', 0)} 次",
        "",
    ]
    if not summary:
        lines = [lines[0], ""]
    if summary.get("discovery_error"):
        lines.insert(2, "⚠️ 本次采集未取得可用记录，仅处理积压职位。")
    for tier, title in (("focus", "精投（逐份审查）"), ("quick", "快投（确认后提交）"), (None, "待分档或历史材料")):
        group = [r for r in rows if r.get("tier") == tier]
        if tier is None and not group:
            continue
        lines += ["", "## " + title, "", "| 分数 | id | 公司 | 职位 | 地点 | 投哪份简历 | 需人工 | 材料 | 链接 |",
                  "|---|---|---|---|---|---|---|---|---|"]
        for r in group:
            material = f"[{r['dir']}]({r['dir']}/report.md)" if r["dir"] else "尚未生成材料"
            if r.get("legacy_versions"):
                material += " · 旧版无校验记录，已保留 " + cell("、".join(r["legacy_versions"]))
            if r.get("edited_versions"):
                material += " · 旧版有手改，已保留 " + cell("、".join(r["edited_versions"]))
            lines.append(f"| {r['score']} | `{r['id']}` | {cell(r['company'])} | {cell(r['title'])} | {cell(r['location'])} | "
                         f"{cell(r.get('resume_file') or '待选择')} | {r['needs_review']} | {material} | [打开]({r['url']}) |")
    if summary.get("possible_duplicates"):
        lines += ["", "## 疑似重复（没有合并，请人工确认）",
                  "规则无法确定是不是同一个招聘需求，所以两条都保留。确认是同一个的话，跳过其中一条即可：`accuratejob mark <id> skipped`",
                  "", "| 新职位 | 可能重复的旧职位 | 旧职位状态 | 原因 |", "|---|---|---|---|"]
        for d in summary["possible_duplicates"]:
            lines.append(f"| `{d['job_id']}` {cell(d['company'])} · {cell(d['title'])} · {cell(d['location'])} "
                         f"| `{d['other_id']}` {cell(d['other_title'])} · {cell(d['other_location'])} "
                         f"| {d['other_status']} | {cell(d['reason'])} |")
    merged_into_done = [m for m in summary.get("merged") or [] if m.get("into_status") in {"applied", "interview", "offer", "rejected", "skipped"}]
    if merged_into_done:
        lines += ["", "## 已处理过的职位再次出现（已合并，不会重复投递）",
                  *[f"- {cell(m['company'])} · {cell(m['title'])}（{m['site']}）→ `{m['into']}` 状态 {m['into_status']}：{cell(m['reason'])}"
                    for m in merged_into_done]]
    if summary.get("homogeneity"):
        lines += ["", "## 同质化检查（同类题在不同公司的回答之间的最大相似度）",
                  "数值越接近 1，越需要核实内容是否针对具体岗位。",
                  *[f"- {k}: {v:.2f}" for k, v in summary["homogeneity"].items()]]
    if summary.get("stale"):
        lines += ["", "## ⚠️ 需要更新的资料", *[f"- {s}" for s in summary["stale"]]]
    if summary.get("homogeneity", {}).get("cover_letter", 0) > 0.9:
        lines.append("⚠️ 求职信相似度超过 0.90，请逐封核实岗位细节和动机。")
    lines += ["", "投递方式 · " + submission_channel()["how"]]
    return "\n".join(lines)


def write_index(qdir: Path, rows: list[dict[str, Any]], summary: dict[str, Any]) -> Path:
    p = qdir / "README.md"
    with NamedTemporaryFile("w", dir=qdir, encoding="utf-8", delete=False) as tmp:
        tmp.write(render_index(qdir, rows, summary))
    Path(tmp.name).replace(p)
    return p
