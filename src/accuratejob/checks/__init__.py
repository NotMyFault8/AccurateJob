"""④ 自检：事实核查 + 风格核查，合成一个 CheckResult。"""

from __future__ import annotations

from typing import Any

from ..llm import LLMRouter
from ..models import CheckResult
from . import facts, style_metrics


def run_checks(text: str, *, base: str, corpus: list[str], profile: dict[str, Any],
               stories: list[dict[str, Any]], jd: str, banned: list[str], min_retention: float,
               llm: LLMRouter | None = None, min_style: float = 0.55, expand: bool = False, employer: str = "", number_text=None,
               extra_allowed="") -> CheckResult:
    allowed = facts.allowed_text(profile, stories, "\n".join(x for x in (base, extra_allowed) if x))
    problems = facts.rule_check(text, allowed, jd, number_text=number_text)
    if not text.strip():
        problems.append("回答为空")
    if llm is not None:
        problems += facts.llm_check(text, allowed, llm, employer)

    ret = style_metrics.retention(base, text) if base else 1.0
    sim = style_metrics.style_similarity(text, corpus) if corpus else 1.0
    hits = style_metrics.banned_hits(text, banned)
    if base and ret < min_retention:
        problems.append(f"保留率 {ret:.0%} 低于 {min_retention:.0%}（改写过度）")
    if corpus and sim < min_style:
        problems.append(f"风格相似度 {sim:.2f} 偏低")
    if hits:
        problems.append("出现套话：" + ", ".join(hits))

    base_len = len(style_metrics.words(base)) if base else 0
    new_len = len(style_metrics.words(text))
    upper = max(280, 1.35 * base_len) if expand else 1.35 * base_len
    if base_len and not (0.75 * base_len <= new_len <= upper):
        problems.append(f"长度 {new_len} 词，偏离基础回答 {base_len} 词过多")

    return CheckResult(
        passed=not problems,
        metrics={"retention": ret, "style_similarity": sim, "banned_hits": float(len(hits)),
                 "words": float(new_len)},
        problems=problems,
    )
