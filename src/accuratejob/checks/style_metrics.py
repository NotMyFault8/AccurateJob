"""Style metrics (pure Python, no model).

Used for three things:
1. measuring your writing habits when building the style profile (sentence length, punctuation, function words...)
2. checks: does the text sound like you, how much of your wording is kept, any AI clichés
3. evaluation: are answers to the same question too alike across companies

How often someone uses function words (the, of, and, I, but...) is one of the most stable authorship signals in stylometry:
it hardly depends on the topic and mostly reflects personal habit.
"""

from __future__ import annotations

import math
import re
from collections import Counter
from difflib import SequenceMatcher
from itertools import combinations

FUNCTION_WORDS = (
    "the a an and but or so because although though while if when then than as of in on at to for "
    "with from by about into over after before through during without within between i me my we our "
    "you it this that these those there here which who what how why not no very really just also "
    "still even only more most much many some any all both each can could would should will "
    "might must have has had do does did is was are were be been being am"
).split()

# Common AI phrases / clichés. Merged with your own list when the style profile is built.
DEFAULT_BANNED = [
    "passionate about", "i am thrilled", "i'm thrilled", "excited to apply", "leverage", "leveraging",
    "delve", "fast-paced environment", "dynamic team", "synergy", "cutting-edge", "spearheaded",
    "tapestry", "testament to", "unwavering", "seamlessly", "in today's", "ever-evolving",
    "i am confident that", "align perfectly", "aligns perfectly", "a strong fit", "furthermore",
    "this aligns with", "this mirrors", "moreover", "foster", "embark", "navigate the complexities", "robust", "holistic",
]

SENT_SPLIT = re.compile(r"(?<=[.!?])\s+(?=[A-Z0-9\"'(])")
WORD_RE = re.compile(r"[A-Za-z][A-Za-z'’-]*|\d+(?:\.\d+)?%?")


def sentences(text: str) -> list[str]:
    return [s.strip() for s in SENT_SPLIT.split((text or "").strip()) if s.strip()]


def words(text: str) -> list[str]:
    return [w.lower() for w in WORD_RE.findall(text or "")]


def is_contraction(word):
    return bool(re.fullmatch(r"(?:[a-z]+n't|[a-z]+'(?:re|ll|ve|d|m)|(?:it|he|she|that|what|there|here|who|let|how|where|when|why)'s)",
                             word.lower().replace("’", "'")))


def features(text: str) -> dict[str, float]:
    ws, ss = words(text), sentences(text)
    n = max(len(ws), 1)
    lens = [len(words(s)) for s in ss] or [0]
    mean = sum(lens) / len(lens)
    std = math.sqrt(sum((x - mean) ** 2 for x in lens) / len(lens))
    per100 = lambda pat: 100 * len(re.findall(pat, text or "")) / n  # noqa: E731
    return {
        "words": float(len(ws)),
        "sent_len_mean": round(mean, 2),
        "sent_len_std": round(std, 2),
        "word_len_mean": round(sum(len(w) for w in ws) / n, 3),
        "type_token_ratio": round(len(set(ws)) / n, 3),
        "first_person_rate": round(100 * sum(w in {"i", "me", "my"} for w in ws) / n, 2),
        "contraction_rate": round(100 * sum(is_contraction(w) for w in ws) / n, 2),
        "comma_per100": round(per100(r","), 2),
        "dash_per100": round(per100(r"—|–| - "), 2),
        "semicolon_per100": round(per100(r";"), 2),
        "paren_per100": round(per100(r"\("), 2),
        "question_per100": round(per100(r"\?"), 2),
    }


def function_word_vector(text: str) -> list[float]:
    c = Counter(words(text))
    total = sum(c.values()) or 1
    return [c[w] / total for w in FUNCTION_WORDS]


def _cos(a: list[float], b: list[float]) -> float:
    dot = sum(x * y for x, y in zip(a, b))
    na, nb = math.sqrt(sum(x * x for x in a)), math.sqrt(sum(y * y for y in b))
    return dot / (na * nb) if na and nb else 0.0


def style_similarity(text: str, corpus: list[str]) -> float:
    """0–1. Cosine of function word distributions (main) + sentence length z-score penalty (minor)."""
    if not corpus or not text.strip():
        return 0.0
    joined = "\n".join(corpus)
    fw = _cos(function_word_vector(text), function_word_vector(joined))
    ref, cur = features(joined), features(text)
    z = abs(cur["sent_len_mean"] - ref["sent_len_mean"]) / max(ref["sent_len_std"], 3.0)
    penalty = min(0.3, 0.1 * z)
    return round(max(0.0, fw - penalty), 3)


def retention(base: str, new: str) -> float:
    """Share of the base answer's word sequence that appears unchanged in the new text (the measure of minimal editing)."""
    a, b = words(base), words(new)
    if not a:
        return 0.0
    sm = SequenceMatcher(a=a, b=b, autojunk=False)
    kept = sum(m.size for m in sm.get_matching_blocks())
    return round(kept / len(a), 3)


def banned_hits(text: str, banned: list[str]) -> list[str]:
    t = (text or "").lower()
    return [p for p in banned if re.search(rf"(?<!\w){re.escape(p.lower())}(?!\w)", t)]


def homogeneity(texts: list[str]) -> float:
    """Highest pairwise similarity among several answers. Higher means less tailoring."""
    if len(texts) < 2:
        return 0.0
    return round(max(SequenceMatcher(a=words(x), b=words(y), autojunk=False).ratio()
                     for x, y in combinations(texts, 2)), 3)


def signature_ngrams(corpus: list[str], n_range=(2, 4), min_count=2, top=25) -> list[str]:
    """Phrases you use again and again ("signature phrases"), to help keep your habits when generating."""
    stop = set(FUNCTION_WORDS)
    c: Counter[str] = Counter()
    for doc in corpus:
        ws = words(doc)
        for n in range(n_range[0], n_range[1] + 1):
            for i in range(len(ws) - n + 1):
                gram = ws[i:i + n]
                if all(g in stop for g in gram) or any(g.isdigit() for g in gram):
                    continue
                c[" ".join(gram)] += 1
    return [g for g, k in c.most_common(top * 3) if k >= min_count][:top]
