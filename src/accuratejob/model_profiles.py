"""Model profiles: named model settings, defined once and shared by the pipeline, experiments and calibration.

A profile only overrides the llm and embeddings sections of settings; everything else stays:

  auto      the default: every model you have. A model on this computer scores, checks and writes; Claude or OpenAI writes if its API key is set
            and there is no style profile (that never leaves this computer, so with one the local model writes).
            Whatever is missing falls back (no local model → rules + TF-IDF), and every run says so (model_mode)
  local     a model on this computer: qwen3:4b-instruct for scoring / writing / fact checks, nomic-embed-text for embeddings. No cloud requests
  hybrid    scoring, extraction and checks are local; writing (open questions, cover letters) uses the smaller cloud model, then the stronger one on failure
  cloud     like hybrid, but writing always uses the stronger cloud model

The models named here are Ollama's. With the built-in model (local_model: {backend: builtin}) it takes their place, embeddings included.
model_profiles in settings.yaml can override or add profiles; active_model_profile sets the default;
cloud_model in the settings picks Claude (default) or OpenAI for every profile that writes in the cloud.
`accuratejob --profile local run ...` switches for one command. `accuratejob models` lists them all with availability.

Routing of tasks to model tiers isn't here: see llm.py (WRITING_TASKS use writing_tier, the rest use local).
"""

from __future__ import annotations

import copy
import logging
from typing import Any

from .builtin_models import EMBED_NAME
from .config import Explained, Settings
from .llm import CLOUD

log = logging.getLogger(__name__)

_LOCAL = {"backend": "ollama", "model": "qwen3:4b-instruct", "host": "http://localhost:11434"}
_EMB_LOCAL = {"backend": "ollama", "model": "nomic-embed-text"}

BUILTIN: dict[str, dict[str, Any]] = {
    "auto": {"description": "Every model you have: a local model for scoring, checks and writing; Claude or OpenAI writes if its API key is set. "
                            "Rules only as a fallback, with a notice",
             "llm": {"local": _LOCAL, "cloud": {"backend": "anthropic", "model": "claude-haiku-5-5",
                                                "escalate_model": "claude-sonnet-5-5"}, "writing_tier": "cloud"},
             "embeddings": _EMB_LOCAL},
    "local": {"description": "A model on this computer: Qwen3 + nomic-embed-text (no cloud requests)",
              "llm": {"local": _LOCAL, "cloud": {"backend": "none"}, "writing_tier": "local"},
              "embeddings": _EMB_LOCAL},
    "hybrid": {"description": "Local scoring/checks + cloud writing, with the stronger cloud model when checks fail",
               "llm": {"local": _LOCAL, "cloud": {"backend": "anthropic", "model": "claude-haiku-5-5",
                                                  "escalate_model": "claude-sonnet-5-5"}, "writing_tier": "cloud"},
               "embeddings": _EMB_LOCAL},
    "cloud": {"description": "Local scoring/checks + writing by the stronger cloud model",
              "llm": {"local": _LOCAL, "cloud": {"backend": "anthropic", "model": "claude-sonnet-5-5"},
                      "writing_tier": "cloud"},
              "embeddings": _EMB_LOCAL},
}


def _merge(base: dict, over: dict) -> dict:
    out = copy.deepcopy(base)
    for k, v in (over or {}).items():
        if v is None and isinstance(out.get(k), dict):          # "llm:" with nothing below it changes nothing
            continue
        out[k] = _merge(out[k], v) if isinstance(v, dict) and isinstance(out.get(k), dict) else copy.deepcopy(v)
    return out


def profiles(settings: Settings) -> dict[str, dict[str, Any]]:
    custom = settings.get("model_profiles", {}) or {}
    names = list(BUILTIN) + [n for n in custom if n not in BUILTIN]
    return {n: _merge(BUILTIN.get(n, {}), custom.get(n) or {}) for n in names}


def apply_profile(settings: Settings, name: str | None) -> Settings:
    """Returns a new Settings with the llm / embeddings sections replaced by the profile's. An empty name uses active_model_profile."""
    name = name or settings.get("active_model_profile")
    if not name:
        return Settings(raw=_with_your_models(copy.deepcopy(settings.raw)), root=settings.root) if settings.get("local_model") or settings.get("cloud_model") else settings
    table = profiles(settings)
    if name == "offline" and name not in table:            # removed in the public version; old settings files still name it. It sent
        #                                                    nothing anywhere, so its successor may use this computer only, whatever keys are set
        log.warning("The offline profile was removed; using local (a model on this computer, no cloud requests)")
        name = "local"
    if name not in table:
        raise Explained(f"Unknown model profile; choose from {', '.join(table)} (active_model_profile, or --profile)")
    raw = copy.deepcopy(settings.raw)
    p = table[name]
    raw["llm"] = copy.deepcopy(p.get("llm") or raw.get("llm") or {})
    host = (raw.get("embeddings") or {}).get("host")
    raw["embeddings"] = {**({"host": host} if host else {}), **copy.deepcopy(p.get("embeddings") or raw.get("embeddings") or {})}
    raw["active_model_profile"] = name
    if name in ("local", "offline"):                       # both names promise it, also when your own version names a cloud model
        raw["llm"] = _no_cloud(raw["llm"])
    return Settings(raw=_with_your_models(raw), root=settings.root)


def _no_cloud(llm: dict | None) -> dict:
    return {**(llm or {}), "cloud": {"backend": "none"}, "writing_tier": "local"}


def without_cloud(settings: Settings) -> Settings:
    """The same settings and the same local model, with no way to a cloud service. Call it last, after every override."""
    raw = copy.deepcopy(settings.raw)
    raw["llm"] = _no_cloud(raw.get("llm"))
    return Settings(raw=raw, root=settings.root)


def _with_your_models(raw: dict) -> dict:
    """local_model (System → Local model, accuratejob setup-model) and cloud_model (System → Cloud writing,
    accuratejob setup-cloud) replace the models of every profile that uses one."""
    llm = raw.get("llm") or {}
    mine, local = raw.get("local_model") or {}, llm.get("local") or {}
    if isinstance(mine, dict) and mine.get("model") and local.get("backend") not in (None, "none"):
        llm["local"] = {**local, **{k: mine[k] for k in ("backend", "model", "host", "read_style") if mine.get(k)}}
        if mine.get("backend") == "openai_local" and not mine.get("host"):
            llm["local"]["host"] = "http://127.0.0.1:1234"
        if mine.get("backend") == "builtin":                    # one download for both, and no Ollama anywhere
            llm["local"].pop("host", None)
            if (raw.get("embeddings") or {}).get("backend") == "ollama":
                raw["embeddings"] = {"backend": "builtin", "model": EMBED_NAME}
    mine, cloud = raw.get("cloud_model") or {}, llm.get("cloud") or {}
    if isinstance(mine, dict) and mine and cloud.get("backend") not in (None, "none"):
        backend = mine.get("backend") or cloud["backend"]
        if backend not in CLOUD:
            raise Explained(f"cloud_model.backend must be one of {', '.join(CLOUD)}")
        known = CLOUD[backend]
        strong = mine.get("escalate_model") or mine.get("model") or known["escalate_model"]
        if "escalate_model" in cloud:
            llm["cloud"] = {"backend": backend, "model": mine.get("model") or known["model"], "escalate_model": strong}
        else:                                      # the cloud profile always writes with the stronger model
            llm["cloud"] = {"backend": backend, "model": strong}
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
    """Whether the profile really works (no fallback): status of local / cloud / embeddings. auto writes on this computer until there is a key,
    so it is ready without a cloud service, which then counts as not wanted (None)."""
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
    if name == "auto" and status["cloud"] is False:
        status["cloud"] = None
    status["ready"] = all(v is not False for v in status.values())
    return status


NO_MODEL_NOTICE = "No model was used: scores come from rules and the materials are your own text, unchanged."


def model_mode(llm, emb, style_private: bool = False) -> dict[str, Any]:
    """What a run really used, so a silent fallback to rules never looks like a model result.
    style_private: there is a style profile, which never leaves this computer, so no cloud model can write with it.
    mode: model (everything it asked for answered) | partial (some fell back) | none (no model at all)."""
    writes_in_cloud = getattr(llm, "writing_tier", "") == "cloud"
    local = llm.local.available() if getattr(llm.local, "name", "none") != "none" else None
    cloud = llm.cloud.available() if getattr(llm.cloud, "name", "none") != "none" else None
    semantic = getattr(emb, "backend", "tfidf")
    want_emb = getattr(emb, "wanted", semantic) != "tfidf"
    out: dict[str, Any] = {"local": local, "cloud": cloud, "embeddings": semantic,
                           "local_model": getattr(llm.local, "model", ""), "cloud_model": getattr(llm.cloud, "model", "")}
    missing = getattr(llm.cloud, "missing", lambda: "key")() if cloud is False else ""
    service = CLOUD.get(getattr(llm.cloud, "name", ""), CLOUD["anthropic"])
    elsewhere = local is False and bool(getattr(llm.local, "not_local", str)())
    unsure = local is False and bool(getattr(llm.local, "unsure", str)())
    absent = local is False and bool(getattr(llm.local, "absent", bool)())
    no_cloud = {"key": f"there is no {service['key']}", "package": "the anthropic package isn't installed"}.get(missing, "")
    if not local and not cloud:
        out["mode"] = "none"
        name = getattr(llm.local, "model", "")
        how = (f"The local model {name} doesn't run on this computer, so nothing was sent to it" if elsewhere else
               f"It couldn't be checked where the local model {name} runs, so nothing was sent to it" if unsure else
               f"The local model {name} isn't there: the program for local models runs, but the model isn't downloaded or loaded in it" if absent else
               f"The local model {name} isn't reachable" if name else "No local model is set") + (f" and {no_cloud}." if no_cloud else ".")
        out["notice"] = (f"{NO_MODEL_NOTICE} {how} Set up a local model under System → Local model, "
                         "or run accuratejob setup-model, then run again.")
        return out
    gaps, info = [], ""
    if local is False:
        gaps.append("the local model doesn't run on this computer, so nothing was sent to it, and scoring and fact checks used rules" if elsewhere else
                    "it couldn't be checked where the local model runs, so nothing was sent to it, and scoring and fact checks used rules" if unsure
                    else "the program for local models runs, but the model isn't downloaded or loaded in it, so scoring and fact checks used rules" if absent
                    else "the local model isn't reachable, so scoring and fact checks used rules")
    if local and style_private and not getattr(llm, "may_read_style", lambda: True)():
        gaps.append("the local model program may not read your style profile, so the drafts are your own text; allow it under System → Local model")
    elif cloud and writes_in_cloud and style_private:
        if local:
            info = f"your style profile stays on this computer, so the local model writes the drafts, not {service['label']}"
        else:
            gaps.append("your style profile stays on this computer, so without a local model the drafts are your own text")
    elif missing == "key" and writes_in_cloud:
        info = f"no {service['key']}, so the local model wrote the drafts"
    elif missing == "package" and writes_in_cloud:       # a key is set, so Claude was expected (OpenAI needs no package)
        gaps.append("the anthropic package isn't installed, so Claude wrote nothing")
    if semantic == "tfidf" and want_emb:
        gaps.append("the embedding model is missing, so semantic match used TF-IDF")
    out["mode"] = "partial" if gaps else "model"
    out["notice"] = ("Partly without a model: " + "; ".join(gaps) + ".") if out["mode"] == "partial" else ""
    out["info"] = info
    return out


EMBED_STOPPED = "The embedding model stopped working during the run, so semantic match used TF-IDF from then on."


def embedding_stopped(models: dict[str, Any], emb) -> None:
    """model_mode looked at the start of the run. When the embedding model failed after that, the result has to say so too."""
    if getattr(emb, "backend", "") == "tfidf" and models.get("embeddings") not in (None, "tfidf"):
        models["embeddings"] = "tfidf"
        models["notice"] = "\n".join(x for x in (models.get("notice"), EMBED_STOPPED) if x)
        if models.get("mode") == "model":
            models["mode"] = "partial"


def cloud_failure_notice(failures: list[str], backend: str = "anthropic") -> str:
    """Shown when the cloud model was asked to write and calls failed (llm.LLMRouter.cloud_failures)."""
    if not failures:
        return ""
    return (f"{CLOUD.get(backend, CLOUD['anthropic'])['label']} calls failed: {len(failures)} ({failures[-1]}). The local model wrote those drafts, "
            "or your own text was kept."
            + ("\nThe service refused your API key. Check it in .env, then restart AccurateJob." if failures[-1].endswith(" 401") else ""))
