"""Model profiles: named model settings, defined once and shared by the pipeline, experiments and calibration.

A profile only overrides the llm and embeddings sections of settings; everything else stays:

  auto      the default: every model you have. Local Ollama scores, checks and writes; Claude writes if ANTHROPIC_API_KEY is set
            and there is no style profile (that never leaves this computer, so with one the local model writes).
            Whatever is missing falls back (no local model → rules + TF-IDF), and every run says so (model_mode)
  offline   no model: rules + TF-IDF. Only a fallback, or for a fast, reproducible test run; writing returns your own text, marked for review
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
    "auto": {"description": "Every model you have: local Ollama for scoring, checks and writing; Claude writes if an API key is set. "
                            "Rules only as a fallback, with a notice",
             "llm": {"local": _LOCAL, "cloud": {"backend": "anthropic", "model": "claude-haiku-5-5",
                                                "escalate_model": "claude-sonnet-5-5"}, "writing_tier": "cloud"},
             "embeddings": _EMB_LOCAL},
    "offline": {"description": "No model, only a fallback: rule scores + TF-IDF, and your own text unchanged",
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
        return Settings(raw=_with_local_model(copy.deepcopy(settings.raw)), root=settings.root) if settings.get("local_model") else settings
    table = profiles(settings)
    if name not in table:
        raise ValueError(f"Unknown model profile {name!r}; choose from {', '.join(table)}")
    raw = copy.deepcopy(settings.raw)
    p = table[name]
    raw["llm"] = copy.deepcopy(p.get("llm", raw.get("llm", {})))
    raw["embeddings"] = copy.deepcopy(p.get("embeddings", raw.get("embeddings", {})))
    raw["active_model_profile"] = name
    return Settings(raw=_with_local_model(raw), root=settings.root)


def _with_local_model(raw: dict) -> dict:
    """local_model (chosen under System → Local model or with accuratejob setup-model) replaces the local model of
    every profile that uses one; offline stays offline."""
    mine = raw.get("local_model") or {}
    local = (raw.get("llm") or {}).get("local") or {}
    if not isinstance(mine, dict) or not mine.get("model") or local.get("backend") in (None, "none"):
        return raw
    raw["llm"]["local"] = {**local, **{k: mine[k] for k in ("backend", "model", "host") if mine.get(k)}}
    if mine.get("backend") == "openai_local" and not mine.get("host"):
        raw["llm"]["local"]["host"] = "http://127.0.0.1:1234"
    return raw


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


STYLE_STAYS_LOCAL = "your style profile stays on this computer, so the local model writes the drafts, not Claude"
OFFLINE_NOTICE = "No model was used: scores come from rules and the materials are your own text, unchanged."


def model_mode(llm, emb, chose_offline: bool = False, style_private: bool = False) -> dict[str, Any]:
    """What a run really used, so a silent fallback to rules never looks like a model result.
    style_private: there is a style profile, which never leaves this computer, so Claude can't write with it.
    mode: model (everything it asked for answered) | partial (some fell back) | offline (no model at all)."""
    writes_in_cloud = getattr(llm, "writing_tier", "") == "cloud"
    local = llm.local.available() if getattr(llm.local, "name", "none") != "none" else None
    cloud = llm.cloud.available() if getattr(llm.cloud, "name", "none") != "none" else None
    semantic = getattr(emb, "backend", "tfidf")
    want_emb = getattr(emb, "wanted", semantic) != "tfidf"
    out: dict[str, Any] = {"local": local, "cloud": cloud, "embeddings": semantic,
                           "local_model": getattr(llm.local, "model", ""), "cloud_model": getattr(llm.cloud, "model", "")}
    missing = getattr(llm.cloud, "missing", lambda: "key")() if cloud is False else ""
    no_cloud = {"key": "there is no ANTHROPIC_API_KEY", "package": "the anthropic package isn't installed"}.get(missing, "")
    if not local and not cloud:
        out["mode"] = "offline"
        how = ("You chose the offline profile." if chose_offline else
               f"The local model {getattr(llm.local, 'model', '') or ''} isn't reachable"
               + (f" and {no_cloud}." if no_cloud else "."))
        fix = "" if chose_offline else " Set up a local model under System → Local model, or run accuratejob setup-model, then run again."
        out["notice"] = f"{OFFLINE_NOTICE} {how}{fix}".replace("  ", " ").strip()
        return out
    gaps, info = [], ""
    if local is False:
        gaps.append("the local model isn't reachable, so scoring and fact checks used rules")
    if cloud and writes_in_cloud and style_private:
        if local:
            info = STYLE_STAYS_LOCAL
        else:
            gaps.append("your style profile stays on this computer, so without a local model the drafts are your own text")
    elif missing == "key" and writes_in_cloud:
        info = "no ANTHROPIC_API_KEY, so the local model wrote the drafts"
    elif missing == "package" and writes_in_cloud:       # a key is set, so Claude was expected
        gaps.append("the anthropic package isn't installed, so Claude wrote nothing")
    if semantic == "tfidf" and want_emb:
        gaps.append("the embedding model is missing, so semantic match used TF-IDF")
    out["mode"] = "partial" if gaps else "model"
    out["notice"] = ("Partly without a model: " + "; ".join(gaps) + ".") if out["mode"] == "partial" else ""
    out["info"] = info
    return out


def cloud_failure_notice(failures: list[str]) -> str:
    """Shown when Claude was asked to write and calls failed (llm.LLMRouter.cloud_failures)."""
    if not failures:
        return ""
    return (f"Claude calls failed: {len(failures)} ({failures[-1]}). The local model wrote those drafts, "
            "or your own text was kept.")
