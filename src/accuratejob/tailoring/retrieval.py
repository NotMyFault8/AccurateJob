"""KNN retrieval: find your own text closest to a new question in the answer bank, and related stories in the story bank."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from ..embeddings import Embedder


@dataclass
class Retrieved:
    item: dict[str, Any]
    score: float


def is_placeholder(text: str | None) -> bool:
    """Placeholders from the example files ("(write it in your own words...)" / "...") don't count as answers."""
    t = (text or "").strip()
    return not t or t.startswith(("(", "...", "（"))


def original(a):
    return (a.get("approved") is True and a.get("id") and a.get("question")
            and not a.get("learned_job_id") and not str(a.get("source", "")).startswith("learned")
            and not is_placeholder(a.get("answer")))


class AnswerBank:
    def __init__(self, answers: list[dict[str, Any]], stories: list[dict[str, Any]], embedder: Embedder):
        self.answers = [a for a in answers
                        if original(a)]
        self.stories = stories
        self.embedder = embedder
        self.used_leads = set()

    def knn(self, question: str, k: int = 3, question_type: str | None = None,
            exclude_types: tuple[str, ...] = ("cover_letter",)) -> list[Retrieved]:
        pool = [a for a in self.answers if a.get("question_type") not in (*exclude_types, "letter_opening")]
        if not pool:
            return []
        sims = self.embedder.similarity([question], [f"{a['question']}\n{a['answer'][:400]}" for a in pool])[0]
        ranked = []
        for a, s in zip(pool, sims):
            bonus = 0.15 if question_type and a.get("question_type") == question_type else 0.0
            ranked.append(Retrieved(a, float(s) + bonus))
        ranked.sort(key=lambda r: r.score, reverse=True)
        return ranked[:k]

    def by_type(self, question_type: str) -> list[dict[str, Any]]:
        return [a for a in self.answers if a.get("question_type") == question_type]

    def stories_for(self, answer: dict[str, Any] | None, job_text: str, k: int = 2) -> list[dict[str, Any]]:
        """Stories linked to the base answer + the stories most relevant to the JD."""
        chosen: list[dict[str, Any]] = []
        ids = set((answer or {}).get("story_ids", []) or [])
        chosen += [s for s in self.stories if s.get("id") in ids]
        rest = [s for s in self.stories if s.get("id") not in ids]
        if rest and len(chosen) < k:
            texts = [f"{s.get('title')} {s.get('action', '')} {' '.join(s.get('tags', []))}" for s in rest]
            sims = self.embedder.similarity([job_text[:4000]], texts)[0]
            for i in sims.argsort()[::-1][: k - len(chosen)]:
                chosen.append(rest[int(i)])
        return chosen

    def corpus(self, extra: list[str] | None = None) -> list[str]:
        return [a["answer"] for a in self.answers] + (extra or [])
