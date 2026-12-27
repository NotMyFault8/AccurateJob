"""Data structures that flow through the pipeline."""

from __future__ import annotations

import hashlib
import re
from dataclasses import asdict, dataclass, field
from typing import Any


# also the marks that turn the direction of writing around
_CONTROL = re.compile(r"[\x00-\x1f\x7f-\x9f\u2028\u2029\u202a-\u202e\u2066-\u2069]+")


def one_line(text: Any) -> str:
    return _CONTROL.sub(" ", str(text)).strip()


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

    def __post_init__(self) -> None:
        # A posting is somebody else's text: in its title a line break could forge a line of the log, and an escape code could steer the terminal
        self.title, self.company, self.location = (one_line(x) if isinstance(x, str) else x for x in (self.title, self.company, self.location))

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class FilterResult:
    passed: bool
    reasons: list[str] = field(default_factory=list)   # why it was filtered out
    notes: list[str] = field(default_factory=list)     # passed, but worth noting


@dataclass
class MatchReport:
    score: int                                  # 1–5
    raw: float                                  # overall score 0–1
    components: dict[str, float]                # skills / semantic / llm
    matched_skills: list[str]
    missing_skills: list[str]
    rationale: str = ""
    highlights: list[str] = field(default_factory=list)   # experience suggested for emphasis
    requirements: list[dict[str, str]] = field(default_factory=list)
    related_skills: list[str] = field(default_factory=list)   # 0.3–0.8 evidence: counts toward the score, never claimed in writing
    model_failed: bool = False                  # the model gave no usable answer: scored by rules, to be scored again
    skill_rows: list[dict[str, Any]] = field(default_factory=list)   # one row per JD skill with its evidence (skill_evidence.cover)


@dataclass
class CheckResult:
    passed: bool
    metrics: dict[str, float]
    problems: list[str] = field(default_factory=list)
    grounding: list[dict[str, Any]] = field(default_factory=list)
    facts: dict[str, Any] = field(default_factory=dict)            # summary of the sentence check, see checks.sentence_verifier


@dataclass
class TailoredAnswer:
    question: str
    question_type: str
    text: str
    base_answer_id: str | None
    hook: str = ""                              # specific detail about the company / job
    check: CheckResult | None = None
    attempts: int = 1
    model: str = ""
    needs_review: bool = False
    source_ids: list[str] = field(default_factory=list)
    story_ids: list[str] = field(default_factory=list)
    delivery: dict[str, Any] = field(default_factory=dict)         # how its facts were checked, see checks.finalize
    auto_signature: str | None = None           # the name the program added, "" when none, None when nobody can say: tailoring.signature


@dataclass
class ApplicationPackage:
    job: Job
    filter: FilterResult
    match: MatchReport
    answers: list[TailoredAnswer] = field(default_factory=list)
    cover_letter: TailoredAnswer | None = None
    derived_fields: dict[str, Any] = field(default_factory=dict)   # form answers derived by rules
    resume: dict[str, Any] = field(default_factory=dict)           # resume bullets ordered for the job (resume.py)
    warnings: list[str] = field(default_factory=list)
    route: dict[str, Any] = field(default_factory=dict)
    model_notice: str = ""              # set when the run fell back to rules (model_profiles.model_mode): shown at the top of the report
