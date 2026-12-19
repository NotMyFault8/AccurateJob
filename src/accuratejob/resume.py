"""按职位调整简历 bullet 顺序（只排序，不改一个字）。

每条 bullet 的相关度 = w_sem · 语义相似度（bullet vs JD）+ w_skill · 技能命中（bullet 里出现、JD 也要求的技能）
                    + w_hl · 是否属于打分阶段"建议突出"的经历
- 经历之间保持时间顺序（招聘方默认按时间读），只在每段经历内部重排 bullet
- 项目（profile.projects）可整体按相关度排序，因为项目没有时间顺序的约定：
  相关度 = 项目内最高的语义相似度 ×（1 + 0.1 × 技术栈命中 JD 的个数，最多算 3 个）
- 技能列表：JD 命中的技能按 JD 中出现顺序排在前面，其余保持原顺序
- 条数：资料里可能合并了好几个简历版本，同一段经历有 5–10 条 bullet。每段经历 / 每个项目只选最相关的
  几条（resume.max_bullets_per_role / max_bullets_per_project），项目只选前 max_projects 个；
  同一件事的不同写法（实词重合多、数字相同）只选一条。没选上的标为备选，仍留在计划里，不会丢
- 文本逐字保留：事实只来自 profile.yaml，排序不会引入任何新内容
"""

from __future__ import annotations

import re
from typing import Any

from .embeddings import Embedder
from .matching import _mentions, skill_groups
from .models import Job

WEIGHTS = {"semantic": 0.6, "skills": 0.3, "highlight": 0.1}
TECH_BONUS, TECH_CAP = 0.1, 3          # 项目相关度的技术栈加成：每命中一个 JD 技能 +10%，最多 3 个
LIMITS = {"max_bullets_per_role": 3, "max_projects": 3, "max_bullets_per_project": 3}

_STOP = set("the and with for from into over across using used use a an of to in on by as at was were that this "
            "these which while per via its their our we i".split())


def _words(s: str) -> set[str]:
    return {w for w in re.findall(r"[a-z0-9][a-z0-9.%+-]*", s.casefold()) if w not in _STOP and len(w) > 2}


def _numbers(s: str) -> set[str]:
    return set(re.findall(r"\d[\d,.]*\d|\d", s))


def same_fact(a: str, b: str) -> bool:
    """两条 bullet 是不是同一件事的不同写法（来自不同简历版本）：实词重合 ≥ 60%，
    或者重合 ≥ 40% 且数字基本相同（'800K+ sensor readings' 两种写法）。"""
    wa, wb = _words(a), _words(b)
    if not wa or not wb:
        return False
    overlap = len(wa & wb) / min(len(wa), len(wb))
    na, nb = _numbers(a), _numbers(b)
    same_numbers = bool(na and nb) and len(na & nb) / min(len(na), len(nb)) >= 0.5
    return overlap >= 0.6 or (overlap >= 0.4 and same_numbers)


def other_version(a: str, b: str) -> bool:
    from .resume_parse import _near_dup
    return same_fact(a, b) and _near_dup(a, b, at=0.90)


def duplicate_groups(profile: dict) -> list[dict]:
    groups = []
    for key in ("experience", "projects"):
        for i, item in enumerate(profile.get(key) or []):
            buckets = []
            bullets = item.get("bullets") or []
            for j, text in enumerate(bullets):
                group = next((g for g in buckets if other_version(text, bullets[g[0]])), None)
                if group is None:
                    buckets.append([j])
                else:
                    group.append(j)
            groups.extend({"section": key, "index": i, "indices": g} for g in buckets if len(g) > 1)
    return groups


def _select(ranked: list[dict[str, Any]], k: int) -> list[dict[str, Any]]:
    """按相关度依次选，跳过与已选句子重复的写法；返回 已选 + 备选（顺序不变），每条带 keep。"""
    kept: list[dict[str, Any]] = []
    for r in ranked:
        dup = next((x for x in kept if same_fact(r["text"], x["text"])), None)
        if dup is not None:
            if other_version(r["text"], dup["text"]):
                r["variant_of"] = dup["original_index"]
            r["keep"], r["why_not"] = False, f"与原第 {dup['original_index'] + 1} 条是同一件事"
        elif len(kept) >= k:
            r["keep"], r["why_not"] = False, "超出条数上限"
        else:
            r["keep"] = True
            kept.append(r)
    return kept + [r for r in ranked if not r["keep"]]


def _aliases(profile: dict[str, Any]) -> list[list[str]]:
    return [([g] if isinstance(g, str) else list(g)) for g in profile.get("skills", []) or [] if g]


def _skill_hits(text: str, jd: str, groups: list[list[str]]) -> list[str]:
    return [g[0] for g in groups if any(_mentions(text, a) for a in g) and any(_mentions(jd, a) for a in g)]


def _rank(items: list[str], jd: str, emb: Embedder, groups: list[list[str]], boost: float = 0.0):
    if not items:
        return []
    sims = emb.similarity([jd[:6000]], items)[0]
    lo, hi = float(min(sims)), float(max(sims))
    out = []
    for i, (text, sim) in enumerate(zip(items, sims)):
        hits = _skill_hits(text, jd, groups)
        sem = (float(sim) - lo) / (hi - lo) if hi > lo else 0.5     # 段内相对值：只决定顺序
        score = WEIGHTS["semantic"] * sem + WEIGHTS["skills"] * min(1.0, len(hits) / 2) + WEIGHTS["highlight"] * boost
        out.append({"text": text, "original_index": i, "score": round(score, 3), "similarity": round(float(sim), 3),
                    "skills": hits})
    return sorted(out, key=lambda r: (-r["score"], r["original_index"]))


def tailor_resume(job: Job, profile: dict[str, Any], emb: Embedder, highlights: list[str] | None = None,
                  limits: dict[str, Any] | None = None) -> dict[str, Any]:
    lim = {**LIMITS, **{k: int(v) for k, v in (limits or {}).items() if k in LIMITS and v}}
    jd = f"{job.title}\n{job.description}"
    groups = skill_groups(profile)          # bullet 命中：技能节 + 项目技术栈
    hl = " ".join(highlights or []).casefold()
    sections = []
    for e in profile.get("experience", []) or []:
        bullets = [b for b in e.get("bullets", []) or [] if isinstance(b, str) and b.strip() and b.strip() not in {"...", "…"}]
        boost = 1.0 if hl and (str(e.get("company", "")).casefold() in hl or str(e.get("title", "")).casefold() in hl) else 0.0
        ranked = _select(_rank(bullets, jd, emb, groups, boost), lim["max_bullets_per_role"])
        sections.append({"kind": "experience", "title": e.get("title", ""), "company": e.get("company", ""),
                         "dates": f"{e.get('start', '')} – {e.get('end', '')}".strip(" –"),
                         "bullets": ranked, "moved": [r["original_index"] for r in ranked] != list(range(len(ranked)))})
    projects = []
    for p in profile.get("projects", []) or []:
        bullets = [b for b in p.get("bullets", []) or [] if isinstance(b, str) and b.strip() and b.strip() not in {"...", "…"}]
        ranked = _select(_rank(bullets, jd, emb, groups), lim["max_bullets_per_project"])
        sim = max((r["similarity"] for r in ranked), default=0.0)
        tech = [str(t) for t in p.get("tech") or [] if str(t).strip()]
        tech_hits = [t for t in tech if _mentions(jd, t)]
        rel = round(sim * (1 + TECH_BONUS * min(len(tech_hits), TECH_CAP)), 3)
        projects.append({"kind": "project", "title": p.get("name") or p.get("title", ""), "bullets": ranked,
                         "tech": tech, "tech_hits": tech_hits, "similarity": sim, "relevance": rel,
                         "moved": [r["original_index"] for r in ranked] != list(range(len(ranked)))})
    projects.sort(key=lambda p: -p["relevance"])
    for i, p in enumerate(projects):
        p["selected"] = i < lim["max_projects"]
    jd_l = jd.casefold()
    groups = _aliases(profile)              # 技能行只排技能节自己的词：不往简历的技能行里加字
    hit = [(min((m.start() for a in g if (m := re.search(rf"(?<![\w+]){re.escape(a.casefold())}(?![\w+])", jd_l))), default=len(jd_l)), g[0])
           for g in groups if any(_mentions(jd, a) for a in g)]
    skills = [s for _, s in sorted(hit)] + [g[0] for g in groups if g[0] not in {s for _, s in hit}]
    return {"sections": sections, "projects": projects, "skills_order": skills,
            "jd_skills": [s for _, s in sorted(hit)], "weights": WEIGHTS, "limits": lim}


def resume_markdown(job: Job, plan: dict[str, Any]) -> str:
    lim = plan.get("limits") or LIMITS
    lines = [f"# 简历 bullet 顺序 · {job.title} — {job.company}", "",
             "> 只调整顺序和取舍，文字与 profile.yaml 逐字一致。经历之间保持时间顺序，只在每段内部重排。",
             f"> 每段经历最多 {lim['max_bullets_per_role']} 条、项目最多 {lim['max_projects']} 个（各 "
             f"{lim['max_bullets_per_project']} 条）；同一件事的不同写法只选一条，其余列在“备选”里。",
             "> 括号里是排序依据：相关度 · 与 JD 的语义相似度 · 命中的 JD 技能。", ""]

    def why(b):
        return f"{b['score']:.2f} · sim {b['similarity']:.2f}" + (f" · {', '.join(b['skills'])}" if b["skills"] else "")

    def spare(bullets):
        out = []
        for chosen in bullets:
            versions = [b for b in bullets if b.get("variant_of") == chosen["original_index"]]
            if versions:
                out += [f"<details><summary>同一句的其他版本（{len(versions)}） · 原第 {chosen['original_index'] + 1} 条</summary>", ""]
                out += [f"- {b['text']}" for b in versions] + ["", "</details>", ""]
        rest = [b for b in bullets if not b.get("keep", True) and "variant_of" not in b]
        if rest:
            out += [f"<details><summary>备选 {len(rest)} 条</summary>", ""]
            out += [f"- {b['text']}  <!-- {b.get('why_not', '')} · {why(b)} -->" for b in rest] + ["", "</details>", ""]
        return out

    for s in plan["sections"]:
        lines += [f"## {s['title']} — {s['company']}  {s['dates']}" + ("  （顺序已调整）" if s["moved"] else ""), ""]
        for b in s["bullets"]:
            if b.get("keep", True):
                lines.append(f"- {b['text']}  <!-- 原第 {b['original_index'] + 1} 条 · {why(b)} -->")
        lines.append("")
        lines += spare(s["bullets"])
    if plan["projects"]:
        lines += ["## 项目（按相关度排序）", "",
                  "> 相关度 = 最高语义相似度 ×（1 + 0.1 × 技术栈命中 JD 的个数，最多 3 个）", ""]
        for p in plan["projects"]:
            if not p.get("selected", True):
                continue
            lines.append(f"### {p['title']}  （相关度 {p['relevance']:.2f}）")
            if p.get("tech"):
                hits = p.get("tech_hits") or []
                lines.append(f"*{', '.join(p['tech'])}*" + (f"  <!-- JD 命中：{', '.join(hits)} -->" if hits else ""))
            lines += [f"- {b['text']}" for b in p["bullets"] if b.get("keep", True)]
            lines.append("")
            lines += spare(p["bullets"])
        rest = [p for p in plan["projects"] if not p.get("selected", True)]
        if rest:
            lines += ["未选的项目：" + "；".join(f"{p['title']}（相关度 {p['relevance']:.2f}）" for p in rest), ""]
    hits = plan.get("jd_skills") or []
    others = [x for x in plan["skills_order"] if x not in set(hits)]
    lines += ["## 技能（JD 命中的排前面）", "", ", ".join(plan["skills_order"]) or "—", ""]
    if hits:
        lines += [f"> JD 命中 {len(hits)} 个：{', '.join(hits)}；其余 {len(others)} 个按资料顺序。", ""]
    return "\n".join(lines)
