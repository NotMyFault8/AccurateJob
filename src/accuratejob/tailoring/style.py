"""专属定制 · 风格档案（类似 Claude 的自定义 Styles，但可量化、可评估）。

style_profile.yaml 保存以下内容
  1. stats       : 可量化的写作习惯（句长、标点、第一人称、缩写……）→ 自检用
  2. description : 可选的本机模型描述
  3. signature_phrases / banned_phrases : 你常用的短语 / 绝不能出现的套话
  4. habits      : 习惯卡和离线评分所需的统计量，含样本局限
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
    """招聘文本背景语料：数据库里的 JD 加 samples/jobs.json。只用来判断哪些词不算样本话题。"""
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
        raise SystemExit("没有可用的写作样本：先在 data/writing_samples/ 或 answer_bank.yaml 里放入你的原文。")
    joined = "\n\n".join(corpus)
    fingerprint = hashlib.sha256(joined.encode()).hexdigest()
    name = settings.get("llm.local.model", "qwen3:8b")
    # 统计每次重算（便宜，且随代码更新）；样本没变时只复用模型写的描述。
    habits = learn_habits(joined, background=job_texts(settings))
    stats = style_metrics.features(joined.replace("[quote]", ""))
    if (pd.style.get("corpus_sha256") == fingerprint and pd.style.get("description")
            and pd.style.get("description_model") == "ollama:" + name):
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
        "description": (description or (old.get("description") if old.get("corpus_sha256") == fingerprint else None) or
                        "(无 LLM：未生成风格描述。连接 Ollama 后重新运行 `accuratejob style build`)").strip(),
        "description_model": model,
        "stats": stats,
        "habits": habits,
        "signature_phrases": habits["signature_phrases"],
        "banned_phrases_custom": old.get("banned_phrases_custom", []) or [],
        "banned_phrases": banned,
    }
    if stats["words"] < 1500:
        profile["warning"] = f"语料只有 {int(stats['words'])} 词，建议 1500+ 词，风格统计会更稳定。"
    if save:
        save_yaml(settings.data_dir / "style_profile.yaml", profile)
    return profile


def style_notes(style: dict[str, Any]) -> str:
    """把风格档案压缩成提示词里的一段。"""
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
