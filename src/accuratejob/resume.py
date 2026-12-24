"""Reorder resume bullets for each job (order only, never a changed word).

Relevance of a bullet = w_sem · semantic similarity (bullet vs JD) + w_skill · skill matches (skills in the bullet that the JD asks for)
                    + w_hl · whether it belongs to a role highlighted by scoring
- Roles stay in date order (recruiters read them that way); bullets are reordered only within a role
- Projects (profile.projects) can be sorted by relevance, since no date order is expected:
  relevance = highest semantic similarity in the project × (1 + 0.1 × tech stack matches with the JD, max 3)
- Skills: those in the JD come first, in JD order; the rest keep their order
- Count: the profile may merge several resume versions, with 5–10 bullets per role. Each role / project keeps only its most relevant
  ones (resume.max_bullets_per_role / max_bullets_per_project), and only the top max_projects projects are used;
  different wordings of one achievement (many shared content words, same numbers) count once. The rest are kept in the plan as alternates
- Text stays verbatim: facts come only from profile.yaml, and ordering adds nothing new
"""

from __future__ import annotations

import re
from typing import Any

from .embeddings import Embedder
from .matching import _mentions, skill_groups
from .negation import asserted, kept
from .models import Job

WEIGHTS = {"semantic": 0.6, "skills": 0.3, "highlight": 0.1}
TECH_BONUS, TECH_CAP = 0.1, 3          # tech stack bonus for project relevance: +10% per JD skill matched, max 3
LIMITS = {"max_bullets_per_role": 3, "max_projects": 3, "max_bullets_per_project": 3}

_STOP = set("the and with for from into over across using used use a an of to in on by as at was were that this "
            "these which while per via its their our we i".split())


def _words(s: str) -> set[str]:
    return {w for w in re.findall(r"[a-z0-9][a-z0-9.%+-]*", s.casefold()) if w not in _STOP and len(w) > 2}


def _numbers(s: str) -> set[str]:
    return set(re.findall(r"\d[\d,.]*\d|\d", s))


def same_fact(a: str, b: str) -> bool:
    """Are two bullets different wordings of the same achievement (from different resume versions)? Content word overlap ≥ 60%,
    or ≥ 40% with basically the same numbers (two wordings of '800K+ sensor readings')."""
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
    """Pick by relevance, skipping wordings that repeat a chosen one; returns chosen + alternates (order kept), each with keep."""
    kept: list[dict[str, Any]] = []
    for r in ranked:
        dup = next((x for x in kept if same_fact(r["text"], x["text"])), None)
        if dup is not None:
            if other_version(r["text"], dup["text"]):
                r["variant_of"] = dup["original_index"]
            r["keep"], r["why_not"] = False, f"Same achievement as original #{dup['original_index'] + 1}"
        elif len(kept) >= k:
            r["keep"], r["why_not"] = False, "Over the bullet limit"
        else:
            r["keep"] = True
            kept.append(r)
    return kept + [r for r in ranked if not r["keep"]]


def _aliases(profile: dict[str, Any]) -> list[list[str]]:
    return [([g] if isinstance(g, str) else list(g)) for g in profile.get("skills", []) or [] if g]


def _skill_hits(text: str, jd: str, groups: list[list[str]]) -> list[str]:
    return [g[0] for g in groups if any(_mentions(text, a) for a in g) and any(_mentions(jd, a) for a in g)]


def _rank(items: list[str], jd: str, emb: Embedder, groups: list[list[str]], boost: float = 0.0,
          wanted: str | None = None):
    if not items:
        return []
    shown = [kept(t, "own") for t in items]         # a bullet that only says what you have not done is relevant to nothing
    real = [t for t in shown if t]
    found = iter(emb.similarity([(kept(jd, "job") or jd)[:6000]], real)[0] if real else [])
    sims = [float(next(found)) if t else 0.0 for t in shown]
    lo, hi = min(sims), max(sims)
    out = []
    for i, (text, sim) in enumerate(zip(items, sims)):
        hits = _skill_hits(asserted(text, "own"), jd if wanted is None else wanted, groups)
        sem = (sim - lo) / (hi - lo) if hi > lo else 0.5 if shown[i] else 0.0     # relative within the role: only decides the order
        score = WEIGHTS["semantic"] * sem + WEIGHTS["skills"] * min(1.0, len(hits) / 2) + WEIGHTS["highlight"] * boost
        out.append({"text": text, "original_index": i, "score": round(score, 3), "similarity": round(sim, 3),
                    "skills": hits})
    return sorted(out, key=lambda r: (-r["score"], r["original_index"]))


def tailor_resume(job: Job, profile: dict[str, Any], emb: Embedder, highlights: list[str] | None = None,
                  limits: dict[str, Any] | None = None) -> dict[str, Any]:
    lim = {**LIMITS, **{k: int(v) for k, v in (limits or {}).items() if k in LIMITS and v}}
    jd = f"{job.title}\n{job.description}"
    groups = skill_groups(profile)          # bullet matches: skills section + project tech
    wanted = asserted(jd, "job", [a for g in groups for a in g])       # without skills the posting says it does not need
    hl = " ".join(highlights or []).casefold()
    sections = []
    for e in profile.get("experience", []) or []:
        bullets = [b for b in e.get("bullets", []) or [] if isinstance(b, str) and b.strip() and b.strip() not in {"...", "…"}]
        boost = 1.0 if hl and (str(e.get("company", "")).casefold() in hl or str(e.get("title", "")).casefold() in hl) else 0.0
        ranked = _select(_rank(bullets, jd, emb, groups, boost, wanted), lim["max_bullets_per_role"])
        sections.append({"kind": "experience", "title": e.get("title", ""), "company": e.get("company", ""),
                         "dates": f"{e.get('start', '')} – {e.get('end', '')}".strip(" –"),
                         "bullets": ranked, "moved": [r["original_index"] for r in ranked] != list(range(len(ranked)))})
    projects = []
    for p in profile.get("projects", []) or []:
        bullets = [b for b in p.get("bullets", []) or [] if isinstance(b, str) and b.strip() and b.strip() not in {"...", "…"}]
        ranked = _select(_rank(bullets, jd, emb, groups, wanted=wanted), lim["max_bullets_per_project"])
        sim = max((r["similarity"] for r in ranked), default=0.0)
        tech = [str(t) for t in p.get("tech") or [] if str(t).strip()]
        tech_hits = [t for t in tech if _mentions(wanted, t)]
        rel = round(sim * (1 + TECH_BONUS * min(len(tech_hits), TECH_CAP)), 3)
        projects.append({"kind": "project", "title": p.get("name") or p.get("title", ""), "bullets": ranked,
                         "tech": tech, "tech_hits": tech_hits, "similarity": sim, "relevance": rel,
                         "moved": [r["original_index"] for r in ranked] != list(range(len(ranked)))})
    projects.sort(key=lambda p: -p["relevance"])
    for i, p in enumerate(projects):
        p["selected"] = i < lim["max_projects"]
    jd_l = wanted.casefold()
    groups = _aliases(profile)              # the skills line only sorts the skills section's own words: nothing is added to the resume
    hit = [(min((m.start() for a in g if (m := re.search(rf"(?<![\w+]){re.escape(a.casefold())}(?![\w+])", jd_l))), default=len(jd_l)), g[0])
           for g in groups if any(_mentions(wanted, a) for a in g)]
    skills = [s for _, s in sorted(hit)] + [g[0] for g in groups if g[0] not in {s for _, s in hit}]
    return {"sections": sections, "projects": projects, "skills_order": skills,
            "jd_skills": [s for _, s in sorted(hit)], "weights": WEIGHTS, "limits": lim}


def resume_markdown(job: Job, plan: dict[str, Any]) -> str:
    lim = plan.get("limits") or LIMITS
    lines = [f"# Resume bullet order · {job.title} — {job.company}", "",
             "> Only order and selection change; wording matches profile.yaml exactly. Roles stay in date order; bullets are reordered within each role.",
             f"> At most {lim['max_bullets_per_role']} bullets per role and {lim['max_projects']} projects ({lim['max_bullets_per_project']} bullets each); only one wording per achievement is used, the rest are listed as alternates.",
             "> Ranking basis is in brackets: relevance · semantic similarity to the JD · JD skills matched.", ""]

    def why(b):
        return f"{b['score']:.2f} · sim {b['similarity']:.2f}" + (f" · {', '.join(b['skills'])}" if b["skills"] else "")

    def spare(bullets):
        out = []
        for chosen in bullets:
            versions = [b for b in bullets if b.get("variant_of") == chosen["original_index"]]
            if versions:
                out += [f"<details><summary>Other wordings of this bullet ({len(versions)}) · originally #{chosen['original_index'] + 1}</summary>", ""]
                out += [f"- {b['text']}" for b in versions] + ["", "</details>", ""]
        rest = [b for b in bullets if not b.get("keep", True) and "variant_of" not in b]
        if rest:
            out += [f"<details><summary>{len(rest)} alternate(s)</summary>", ""]
            out += [f"- {b['text']}  <!-- {b.get('why_not', '')} · {why(b)} -->" for b in rest] + ["", "</details>", ""]
        return out

    for s in plan["sections"]:
        lines += [f"## {s['title']} — {s['company']}  {s['dates']}" + ("  (reordered)" if s["moved"] else ""), ""]
        for b in s["bullets"]:
            if b.get("keep", True):
                lines.append(f"- {b['text']}  <!-- originally #{b['original_index'] + 1} · {why(b)} -->")
        lines.append("")
        lines += spare(s["bullets"])
    if plan["projects"]:
        lines += ["## Projects (by relevance)", "",
                  "> Relevance = highest semantic similarity × (1 + 0.1 × number of tech-stack matches with the JD, max 3)", ""]
        for p in plan["projects"]:
            if not p.get("selected", True):
                continue
            lines.append(f"### {p['title']}  (relevance {p['relevance']:.2f})")
            if p.get("tech"):
                hits = p.get("tech_hits") or []
                lines.append(f"*{', '.join(p['tech'])}*" + (f"  <!-- JD matches: {', '.join(hits)} -->" if hits else ""))
            lines += [f"- {b['text']}" for b in p["bullets"] if b.get("keep", True)]
            lines.append("")
            lines += spare(p["bullets"])
        rest = [p for p in plan["projects"] if not p.get("selected", True)]
        if rest:
            lines += ["Projects not selected: " + "; ".join(f"{p['title']} (relevance {p['relevance']:.2f})" for p in rest), ""]
    hits = plan.get("jd_skills") or []
    others = [x for x in plan["skills_order"] if x not in set(hits)]
    lines += ["## Skills (JD matches first)", "", ", ".join(plan["skills_order"]) or "—", ""]
    if hits:
        lines += [f"> {len(hits)} JD matches: {', '.join(hits)}; the other {len(others)} follow profile order.", ""]
    return "\n".join(lines)
