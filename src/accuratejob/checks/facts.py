"""事实核查：生成文本里"关于你"的硬事实，必须能在你的资料里找到出处。

规则层（总是运行）：
  - 数字 / 百分比 → 必须出现在 profile、故事库或基础回答里
  - 技术名词（Python、Spark…）→ 必须是你的技能或故事里出现过的
    （出现在 JD 里但你没有的技能，最容易被模型"顺手"写进回答，这是重点拦截对象）
LLM 层（可选）：本地模型逐条列出"无依据的关于候选人的断言"。
"""

from __future__ import annotations

import re
from typing import Any

from ..llm import LLMRouter
from ..matching import COMMON_SKILLS, _mentions

NUM_RE = re.compile(r"(?<!\w)[$€£]?\d+(?:,\d{3})*(?:\.\d+)?(?:\s*(?:%|×|percent(?:age points?)?\b|million\b|billion\b|[kmx]\b|times\b|years?\b|projects?\b|people\b|engineers?\b|teams?\b|clients?\b|users?\b|reports?\b|rows?\b|months?\b|weeks?\b|days?\b|hours?\b|minutes?\b|seconds?\b|ms\b|gb\b|tb\b|fold\b|\+))?", re.I)

CLAIM_SCHEMA = {
    "type": "object",
    "properties": {"unsupported": {"type": "array", "items": {"type": "string"}}},
    "required": ["unsupported"],
}
CLAIM_SYSTEM = (
    "You verify a job application answer. List every claim ABOUT THE CANDIDATE (their experience, "
    "skills, results, numbers, employers, tools used) that is NOT supported by the SOURCE FACTS. "
    "Statements about the employer or the job are fine and must not be listed. "
    "Return an empty list if everything is supported."
)


def _norm_num(s: str) -> str:
    return re.sub(r"[,\s]", "", s.lower())


def allowed_text(profile: dict[str, Any], stories: list[dict[str, Any]], base: str = "") -> str:
    import yaml

    profile = {k:profile[k] for k in ("education","experience","skills","projects") if k in profile}
    return (yaml.safe_dump(profile, allow_unicode=True, width=1000000) + "\n" +
            yaml.safe_dump(stories, allow_unicode=True, width=1000000) + "\n" + (base or "")).lower()


def rule_check(text: str, allowed: str, jd: str = "", *, number_text=None) -> list[str]:
    problems = []
    allowed_nums = {_norm_num(m) for m in NUM_RE.findall(allowed)}
    for m in NUM_RE.findall((text or "") if number_text is None else number_text):
        n = _norm_num(m)
        bare = re.sub(r"[^\d.]", "", n)
        if not bare or re.fullmatch(r"\d", n):
            continue
        if n not in allowed_nums:
            problems.append(f"数字无出处：{m.strip()}")

    t, jd_l = (text or "").lower(), (jd or "").lower()
    for s in COMMON_SKILLS:
        if _mentions(t, s) and not _mentions(allowed, s):
            src = "（来自 JD）" if _mentions(jd_l, s) else ""
            problems.append(f"技能无出处{src}：{s}")
    return problems


STOP = set("""a an the and or but of to in on at for with by from as is are was were be been being i i'm i've
my me we our you your it its this that these those than then so very really just about into over after before
up down out more most less do did does have has had will would can could should which who what when how""".split())


def tokens(text):
    return re.findall(r"[a-z0-9]+(?:['’-][a-z]+)*", text.lower())


def _stem(w: str) -> str:
    w = w.strip(".'-")
    return re.sub(r"(ing|ed|es|s)$", "", w) if len(w) > 4 else w


def literally_supported(claim: str, allowed: str, min_cover: float = 0.85) -> bool:
    """仅在一条来源句独立支持断言时消除告警，疑义保留。"""
    def neg(text):
        return {w for w in tokens(text) if w in {"not", "no", "never", "without", "neither", "nor"} or w.endswith(("n't", "n’t"))}
    def content(text):
        return [_stem(w) for w in tokens(text) if w not in STOP]
    wanted = content(claim)
    if not wanted:
        return False
    # YAML strings are kept unwrapped by allowed_text; split at sentence/field boundaries.
    for sentence in re.split(r"[\n;]+|(?<=[.!?])\s+", allowed):
        if neg(claim) != neg(sentence):
            continue
        if {_norm_num(n) for n in NUM_RE.findall(claim)} - {_norm_num(n) for n in NUM_RE.findall(sentence)}:
            continue
        source = content(sentence)
        # Keep word order and require complete coverage, avoiding bag-of-words role swaps.
        if any(source[i:i + len(wanted)] == wanted for i in range(len(source) - len(wanted) + 1)):
            return True
    return False


def llm_check(text: str, allowed: str, llm: LLMRouter, employer: str = "", *, include_literal=False) -> list[str]:
    res = llm.complete_json("fact_check", CLAIM_SYSTEM,
                            f"EMPLOYER CONTEXT (not evidence of personal experience, ignore employer details and proposed future work when checking claims):\n{employer[:1800]}\nSOURCE FACTS:\n{allowed[:7000]}\n\nANSWER:\n{text}", CLAIM_SCHEMA)
    if isinstance(res, dict):
        claims = [c for c in res.get("unsupported", []) if isinstance(c, str) and (include_literal or not literally_supported(c, allowed))]
        return [f"LLM 判定无依据：{c}" for c in claims][:5]
    return ["LLM 事实核查不可用，需人工确认"]
