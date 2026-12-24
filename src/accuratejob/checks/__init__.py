"""4. Self-check: fact check + style check combined into one CheckResult."""

from __future__ import annotations

from typing import Any

from ..llm import LLMRouter
from ..models import CheckResult
from . import facts, style_metrics


def run_checks(text: str, *, base: str, corpus: list[str], profile: dict[str, Any],
               stories: list[dict[str, Any]], jd: str, banned: list[str], min_retention: float,
               llm: LLMRouter | None = None, min_style: float = 0.55, expand: bool = False, employer: str = "", number_text=None,
               extra_allowed="", own_text: str | None = None) -> CheckResult:
    """own_text: the base as the applicant wrote it, when base has the job's names filled in. The names come from the
    posting, so only own_text counts as a source of facts; base is still what retention and length are measured against."""
    source = base if own_text is None else own_text
    allowed = facts.allowed_text(profile, stories, "\n".join(x for x in (source, extra_allowed) if x))
    checked = text
    if source != base:          # the applicant's own sentences with the names filled in need no source; everything else does
        own = set(style_metrics.sentences(base))
        checked = "\n".join(s for s in style_metrics.sentences(text) if s not in own)
        number_text = None if number_text is None else "\n".join(
            s for s in style_metrics.sentences(number_text) if s not in own)
    problems = facts.rule_check(checked, allowed, jd, number_text=number_text, names=employer.partition("\n")[0])
    if not text.strip():
        problems.append("Answer is empty")
    if llm is not None:
        problems += facts.llm_check(text, allowed, llm, employer)

    ret = style_metrics.retention(base, text) if base else 1.0
    sim = style_metrics.style_similarity(text, corpus) if corpus else 1.0
    hits = style_metrics.banned_hits(text, banned)
    if base and ret < min_retention:
        problems.append(f"Retention {ret:.0%} below {min_retention:.0%} (over-rewritten)")
    if corpus and sim < min_style:
        problems.append(f"Style similarity {sim:.2f} is low")
    if hits:
        problems.append("Clichés found: " + ", ".join(hits))

    base_len = len(style_metrics.words(base)) if base else 0
    new_len = len(style_metrics.words(text))
    upper = max(280, 1.35 * base_len) if expand else 1.35 * base_len
    if base_len and not (0.75 * base_len <= new_len <= upper):
        problems.append(f"Length {new_len} words, too far from the base answer's {base_len} words")

    return CheckResult(
        passed=not problems,
        metrics={"retention": ret, "style_similarity": sim, "banned_hits": float(len(hits)),
                 "words": float(new_len)},
        problems=problems,
    )
