"""Model profiles: named model settings, defined once and shared by the pipeline, experiments and calibration.

A profile only overrides the llm and embeddings sections of settings; everything else stays:

  offline   no model: rules + TF-IDF. Scores use skill coverage and semantics; writing returns your own text, marked for review
  local     local Ollama: qwen3:8b for scoring / writing / fact checks, nomic-embed-text for embeddings. No cloud requests
  hybrid    scoring, extraction and checks are local; writing (open questions, cover letters) uses Claude Haiku, then Sonnet on failure
  cloud     like hybrid, but writing always uses Sonnet (quality ceiling baseline)

model_profiles in settings.yaml can override or add profiles; active_model_profile sets the default;
`accuratejob --profile local run ...` switches for one command. `accuratejob models` lists them all with availability.

Routing of tasks to model tiers isn't here: see llm.py (WRITING_TASKS use writing_tier, the rest use local).
"""

from __future__ import annotations

import copy
from typing import Any

from .config import Settings

_LOCAL = {"backend": "ollama", "model": "qwen3:8b", "host": "http://localhost:11434"}
_EMB_LOCAL = {"backend": "ollama", "model": "nomic-embed-text"}

BUILTIN: dict[str, dict[str, Any]] = {
    "offline": {"description": "No model: rules + TF-IDF (free, fully offline, reproducible)",
                "llm": {"local": {"backend": "none"}, "cloud": {"backend": "none"}, "writing_tier": "local"},
                "embeddings": {"backend": "tfidf"}},
    "local": {"description": "Local Ollama: qwen3:8b + nomic-embed-text (no cloud requests)",
              "llm": {"local": _LOCAL, "cloud": {"backend": "none"}, "writing_tier": "local"},
              "embeddings": _EMB_LOCAL},
    "hybrid": {"description": "Local scoring/checks + cloud Haiku writing, escalating to Sonnet on failure",
               "llm": {"local": _LOCAL, "cloud": {"backend": "anthropic", "model": "claude-haiku-5-5",
                                                  "escalate_model": "claude-sonnet-5-5"}, "writing_tier": "cloud"},
               "embeddings": _EMB_LOCAL},
    "cloud": {"description": "Local scoring/checks + cloud Sonnet writing (quality ceiling baseline)",
              "llm": {"local": _LOCAL, "cloud": {"backend": "anthropic", "model": "claude-sonnet-5-5"},
                      "writing_tier": "cloud"},
              "embeddings": _EMB_LOCAL},
}


def _merge(base: dict, over: dict) -> dict:
    out = copy.deepcopy(base)
    for k, v in (over or {}).items():
        out[k] = _merge(out[k], v) if isinstance(v, dict) and isinstance(out.get(k), dict) else copy.deepcopy(v)
    return out


def profiles(settings: Settings) -> dict[str, dict[str, Any]]:
    custom = settings.get("model_profiles", {}) or {}
    names = list(BUILTIN) + [n for n in custom if n not in BUILTIN]
    return {n: _merge(BUILTIN.get(n, {}), custom.get(n, {})) for n in names}


def apply_profile(settings: Settings, name: str | None) -> Settings:
    """Returns a new Settings with the llm / embeddings sections replaced by the profile's. An empty name uses active_model_profile."""
    name = name or settings.get("active_model_profile")
    if not name:
        return settings
    table = profiles(settings)
    if name not in table:
        raise ValueError(f"Unknown model profile {name!r}; choose from {', '.join(table)}")
    raw = copy.deepcopy(settings.raw)
    p = table[name]
    raw["llm"] = copy.deepcopy(p.get("llm", raw.get("llm", {})))
    raw["embeddings"] = copy.deepcopy(p.get("embeddings", raw.get("embeddings", {})))
    raw["active_model_profile"] = name
    return Settings(raw=raw, root=settings.root)


def with_overrides(settings: Settings, overrides: dict[str, Any]) -> Settings:
    """Override by dotted path, e.g. {"tailoring.min_retention": 0.8} (for the experiment grid)."""
    raw = copy.deepcopy(settings.raw)
    for dotted, value in overrides.items():
        node = raw
        *parents, last = dotted.split(".")
        for k in parents:
            node = node.setdefault(k, {})
        node[last] = value
    return Settings(raw=raw, root=settings.root)


def availability(settings: Settings, name: str) -> dict[str, Any]:
    """Whether the profile really works (no fallback): status of local / cloud / embeddings."""
    from .embeddings import Embedder
    from .llm import LLMRouter

    s = apply_profile(settings, name)
    llm = LLMRouter(s)
    emb = Embedder(s)
    want_emb = s.get("embeddings.backend", "tfidf")
    want_cloud = s.get("llm.writing_tier") == "cloud" and s.get("llm.cloud.backend") != "none"
    want_local = s.get("llm.local.backend") != "none"
    status = {"local": llm.local.available() if want_local else None,
              "cloud": llm.cloud.available() if want_cloud else None,
              "embeddings": emb.backend == want_emb}
    status["ready"] = all(v is not False for v in status.values())
    return status
