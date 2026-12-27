"""Tailoring: style profile (like Claude's custom Styles, but measurable).

style_profile.yaml stores
  1. stats       : measurable writing habits (sentence length, punctuation, first person, contractions...) → used in checks
  2. description : optional description by a local model
  3. signature_phrases / banned_phrases : phrases you use often / clichés that must never appear
  4. habits      : statistics for the habits card and offline scoring, including the sample's limits
"""

from __future__ import annotations

import hashlib
from datetime import date
from pathlib import Path
from typing import Any

from ..checks import style_metrics
from ..config import PersonalData, Settings, save_yaml
from ..llm import LLMRouter
from .voice import habit_card, learn_habits, prepare_sample

DESCRIBE_SYSTEM = (
    "You are a stylometry expert. From the writing samples, describe THIS PERSON'S writing voice so "
    "another writer could imitate it. Cover: sentence rhythm and length, how they open and close, "
    "level of formality, how they explain technical things, hedging vs. directness, humor, typical "
    "transitions, what they never do. Be concrete; quote short phrases from the samples as evidence. "
    "Do NOT praise. 120-200 words, bullet points."
)


def load_corpus(settings: Settings, pd: PersonalData) -> list[str]:
    samples_dir = settings.data_dir / "writing_samples"
    docs = []
    if samples_dir.exists() and not samples_dir.is_symlink():
        for p in sorted(samples_dir.glob("*")):
            if p.is_file() and not p.is_symlink() and p.suffix.lower() in {".txt", ".md"} and p.name.lower() != "readme.md":
                docs.append(p.read_text(encoding="utf-8"))
    from .retrieval import original

    docs += [a["answer"] for a in pd.answers
             if original(a)]
    return [d for d in (prepare_sample(t)["text"] for t in docs) if len(style_metrics.words(d)) >= 20]


def job_texts(settings: Settings, limit=400) -> list[str]:
    """Background corpus of job postings: JDs in the database plus samples/jobs.json. Only used to decide which words aren't sample topics."""
    import json
    import sqlite3

    docs = []
    db = settings.db_path
    if db.exists():
        try:
            with sqlite3.connect(f"file:{db}?mode=ro", uri=True) as conn:
                docs += [r[0] for r in conn.execute(
                    "SELECT description FROM jobs WHERE description != '' ORDER BY rowid DESC LIMIT ?", (limit,))]
        except sqlite3.Error:
            pass
    sample = settings.root / "samples" / "jobs.json"
    if sample.exists():
        try:
            docs += [j.get("description", "") for j in json.loads(sample.read_text(encoding="utf-8"))]
        except (ValueError, AttributeError):
            pass
    return [d for d in docs if d]


def build_style_profile(settings: Settings, pd: PersonalData, llm: LLMRouter,
                        extra_banned: list[str] | None = None, *, save=True) -> dict[str, Any]:
    corpus = load_corpus(settings, pd)
    if not corpus:
        raise SystemExit("No usable writing samples: add your own text to data/writing_samples/ or answer_bank.yaml first.")
    joined = "\n\n".join(corpus)
    fingerprint = hashlib.sha256(joined.encode()).hexdigest()
    name = f"{settings.get('llm.local.backend', 'ollama')}:{settings.get('llm.local.model', '')}"        # as complete() names it
    # statistics are recomputed every time (cheap, and they follow code updates); only the model's description is reused while the samples are unchanged.
    habits = learn_habits(joined, background=job_texts(settings))
    stats = style_metrics.features(joined.replace("[quote]", ""))
    if (pd.style.get("corpus_sha256") == fingerprint and pd.style.get("description")
            and pd.style.get("description_model") == name):
        description, model = pd.style["description"], pd.style["description_model"]
    else:
        description, model = llm.complete(
            "style_describe", DESCRIBE_SYSTEM, "WRITING SAMPLES:\n\n" + joined[:12000], temperature=0.2
        )
    old = pd.style or {}
    banned = sorted(set(style_metrics.DEFAULT_BANNED) | set(old.get("banned_phrases_custom", []) or [])
                    | set(extra_banned or []))
    profile = {
        "built_on": date.today().isoformat(),
        "corpus_docs": len(corpus),
        "corpus_sha256": fingerprint,
        "corpus_words": int(stats["words"]),
        "description": (description or (old.get("description") if old.get("corpus_sha256") == fingerprint
                                        and not str(old.get("description", "")).startswith("(No LLM") else None) or "").strip(),
        "description_model": model,
        "stats": stats,
        "habits": habits,
        "signature_phrases": habits["signature_phrases"],
        "banned_phrases_custom": old.get("banned_phrases_custom", []) or [],
        "banned_phrases": banned,
    }
    if stats["words"] < 1500:
        profile["warning"] = f"Only {int(stats['words'])} words of samples; 1,500+ words give more stable style statistics."
    if save:
        save_yaml(settings.data_dir / "style_profile.yaml", profile)
    return profile


def private_style(style: dict[str, Any]) -> bool:
    """A profile learned from your writing samples stays on this computer, so only the local model may write with it."""
    return bool(style and (style.get("habits") or style.get("stats") or style.get("description") or style.get("signature_phrases") or style.get("incomplete")))


def style_notes(style: dict[str, Any]) -> str:
    """Condense the style profile into a section for the prompt."""
    if not style:
        return ""
    if style.get("habits"):
        return habit_card(style["habits"])
    s = style.get("stats", {})
    lines = [
        style.get("description", ""),
        f"- Average sentence length ≈ {s.get('sent_len_mean', '?')} words "
        f"(std {s.get('sent_len_std', '?')}); contractions per 100 words ≈ {s.get('contraction_rate', '?')}.",
    ]
    if style.get("signature_phrases"):
        lines.append("- Phrases this person actually uses (reuse naturally, don't force): "
                     + "; ".join(style["signature_phrases"][:10]))
    return "\n".join(x for x in lines if x)


def banned_list(style: dict[str, Any]) -> list[str]:
    return style.get("banned_phrases") or list(style_metrics.DEFAULT_BANNED)


def append_banned(settings: Settings, phrases: list[str]) -> Path:
    from ..config import _load_yaml

    path = settings.data_dir / "style_profile.yaml"
    data = _load_yaml(path)
    data["banned_phrases_custom"] = sorted(set(data.get("banned_phrases_custom", []) or []) | set(phrases))
    data["banned_phrases"] = sorted(set(style_metrics.DEFAULT_BANNED) | set(data.get("banned_phrases", []) or []) | set(phrases))
    save_yaml(path, data)
    return path
