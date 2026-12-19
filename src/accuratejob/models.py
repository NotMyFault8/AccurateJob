"""流水线里流转的数据结构。"""

from __future__ import annotations

import hashlib
from dataclasses import asdict, dataclass, field
from typing import Any


def job_id_for(url: str, company: str = "", title: str = "") -> str:
    key = (url or f"{company}|{title}").strip().lower()
    return hashlib.sha1(key.encode()).hexdigest()[:12]


@dataclass
class Job:
    id: str
    title: str
    company: str
    location: str
    url: str
    description: str
    site: str = ""
    date_posted: str = ""
    is_remote: bool = False
    extra: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class FilterResult:
    passed: bool
    reasons: list[str] = field(default_factory=list)   # 被过滤的原因
    notes: list[str] = field(default_factory=list)     # 通过但需要注意的点


@dataclass
class MatchReport:
    score: int                                  # 1–5
    raw: float                                  # 0–1 综合分
    components: dict[str, float]                # skills / semantic / llm
    matched_skills: list[str]
    missing_skills: list[str]
    rationale: str = ""
    highlights: list[str] = field(default_factory=list)   # 建议突出的经历
    requirements: list[dict[str, str]] = field(default_factory=list)


@dataclass
class CheckResult:
    passed: bool
    metrics: dict[str, float]
    problems: list[str] = field(default_factory=list)
    grounding: list[dict[str, Any]] = field(default_factory=list)


@dataclass
class TailoredAnswer:
    question: str
    question_type: str
    text: str
    base_answer_id: str | None
    hook: str = ""                              # 公司/职位相关的具体细节
    check: CheckResult | None = None
    attempts: int = 1
    model: str = ""
    needs_review: bool = False
    source_ids: list[str] = field(default_factory=list)
    story_ids: list[str] = field(default_factory=list)


@dataclass
class ApplicationPackage:
    job: Job
    filter: FilterResult
    match: MatchReport
    answers: list[TailoredAnswer] = field(default_factory=list)
    cover_letter: TailoredAnswer | None = None
    derived_fields: dict[str, Any] = field(default_factory=dict)   # 规则推导出的表单答案
    resume: dict[str, Any] = field(default_factory=dict)           # 按职位排序的简历 bullet（resume.py）
    warnings: list[str] = field(default_factory=list)
    route: dict[str, Any] = field(default_factory=dict)
