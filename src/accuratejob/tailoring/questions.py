"""Predict open questions that may appear on the form.

Start with a few that are almost always asked, then let the local model add 1–2 based on the JD.
Each question gets a question_type, so similar answers of yours can be found in the answer bank.
"""

from __future__ import annotations

from ..llm import LLMRouter
from ..models import Job

STANDARD = [
    ("Why are you interested in this role at {company}?", "why_role"),
    ("Tell us about a project you are proud of.", "project"),
    ("Describe a time you solved a difficult technical problem.", "challenge"),
]

QTYPES = ["why_role", "why_company", "project", "challenge", "teamwork", "learning",
          "failure", "strength", "other"]

SCHEMA = {
    "type": "object",
    "properties": {"questions": {"type": "array", "items": {
        "type": "object",
        "properties": {"question": {"type": "string"}, "question_type": {"type": "string", "enum": QTYPES}},
        "required": ["question", "question_type"]}}},
    "required": ["questions"],
}
SYSTEM = ("Given a job posting, predict 2 open-ended application questions this specific employer is "
          "likely to ask (beyond 'why this role'), based on what the posting emphasizes. "
          "Short, realistic questions only.")


def predict_questions(job: Job, llm: LLMRouter, n: int = 4) -> list[tuple[str, str]]:
    qs = [(q.format(company=job.company or "our company"), t) for q, t in STANDARD]
    if n <= len(qs):
        return qs[:max(n, 0)]
    res = llm.complete_json("predict_questions", SYSTEM,
                            f"{job.title} at {job.company}\n\n{job.description[:5000]}", SCHEMA)
    if isinstance(res, dict):
        for item in res.get("questions", []):
            q, t = " ".join(item.get("question", "").split()), item.get("question_type", "other")
            if q and q.lower() not in {x[0].lower() for x in qs}:
                qs.append((q, t if t in QTYPES else "other"))
    return qs[:n]
