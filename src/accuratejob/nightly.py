"""The unattended run: accuratejob nightly (scheduled by scripts/schedule.py, or by cron).

Preparation steps are optional: when one fails, the night goes on without it and the result says so. Only the run itself counts.
The night uses local models only, even when an API key is set, unless nightly.allow_cloud is true: nobody is there to see the cost.
The outcome is kept in output/state/nightly.json and shown under System in the interface.
"""

from __future__ import annotations

import importlib.util
import json
import logging
import os
import re
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path
from typing import Any, Callable

from .config import Settings, load_personal, save_yaml
from .model_profiles import apply_profile
from .privacy import SECRET_NAME, redact

log = logging.getLogger(__name__)
TUNE_MIN_EDITS = 20
TUNE_LIMIT_S = 2 * 3600


class Skip(Exception):
    """The step isn't needed or can't run here; the message says why."""


def state_file(settings: Settings) -> Path:
    return settings.output_dir / "state" / "nightly.json"


def night_settings(settings: Settings) -> Settings:
    if settings.get("active_model_profile") == "offline":        # allow_cloud widens no profile that never used the cloud
        return apply_profile(settings, None)
    if settings.get("nightly.allow_cloud", False) or settings.get("active_model_profile") == "local":
        return settings
    if settings.get("active_model_profile") in ("auto", "hybrid", "cloud"):
        return apply_profile(settings, "local")
    # your own profile, or the llm section of the settings: keep its models, without the cloud
    raw = json.loads(json.dumps(settings.raw, default=str))
    raw.setdefault("llm", {}).update(cloud={"backend": "none"}, writing_tier="local")
    return Settings(raw=raw, root=settings.root)


def _style(settings: Settings) -> str:
    from .llm import LLMRouter
    from .tailoring.style import build_style_profile, load_corpus
    pd = load_personal(settings)
    if not load_corpus(settings, pd):
        raise Skip("no writing samples yet")
    llm = LLMRouter(settings)
    if not llm.local.available():
        raise Skip("no local model is running")
    style = build_style_profile(settings, pd, llm, save=False)
    if not style["description"] and pd.style.get("description"):
        raise RuntimeError("the model gave no description; the earlier style profile stays")
    save_yaml(settings.data_dir / "style_profile.yaml", style)
    return f"{style['corpus_words']} words of samples"


def _tune(settings: Settings) -> str:
    script = settings.root / "optimize" / "dspy_tune.py"
    edits = settings.output_dir / "feedback.jsonl"
    n = sum(1 for line in edits.read_text(encoding="utf-8").splitlines() if line.strip()) if edits.exists() else 0
    if n < TUNE_MIN_EDITS:
        raise Skip(f"{n} of {TUNE_MIN_EDITS} edited answers so far")
    if not script.exists() or importlib.util.find_spec("dspy") is None:
        raise Skip('needs the optional package dspy: pip install -e ".[optimize]"')
    r = subprocess.run([sys.executable, str(script)], cwd=settings.root, capture_output=True, text=True, timeout=TUNE_LIMIT_S,
                       env={k: v for k, v in os.environ.items() if not SECRET_NAME.search(k)})        # it uses the local model, so it needs no key
    last = ((r.stdout if r.returncode == 0 else r.stderr).strip().splitlines() or [""])[-1]
    if r.returncode:                         # the kind of error only: its text may quote your answers
        kind = re.match(r"[\w.]*(?:Error|Exception|Exit)\b", last)
        raise RuntimeError(f"tuning stopped with exit code {r.returncode}" + (f" ({kind[0]})" if kind else ""))
    return last if last.startswith(("Skipped", "Tuning:")) else "done"


def _step(steps: list[dict[str, Any]], name: str, fn: Callable[[], Any]) -> Any:
    row: dict[str, Any] = {"step": name, "status": "ok", "detail": ""}
    steps.append(row)
    start = time.monotonic()
    result = None
    try:
        result = fn()
        row["detail"] = result if isinstance(result, str) else ""
    except Skip as exc:
        row.update(status="skipped", detail=str(exc))
    except (Exception, SystemExit) as exc:
        if getattr(exc, "for_user", False):          # it explains itself, a traceback would only look like a crash
            row.update(status="failed", detail=redact(str(exc))[:500])
        else:
            log.exception("Nightly step failed: %s", name)
            row.update(status="failed", detail=redact(f"{type(exc).__name__}: {exc}")[:500])
    row["seconds"] = round(time.monotonic() - start, 1)
    log.info("Nightly · %s: %s %s", name, row["status"], row["detail"])
    return result


def _save(settings: Settings, data: dict[str, Any]) -> None:
    path = state_file(settings)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    tmp.replace(path)


def nightly(settings: Settings, *, run: Callable[..., dict] | None = None) -> dict[str, Any]:
    from .local_models import ensure_ollama
    from .pipeline import require_own_profile, run as pipeline_run
    from .ui.tasks import TaskFailed
    run = run or pipeline_run
    s = night_settings(settings)
    out: dict[str, Any] = {"started": datetime.now().isoformat(timespec="seconds"), "status": "running", "steps": []}
    _save(settings, out)
    steps, started = out["steps"], None
    try:
        try:
            require_own_profile(load_personal(s))
        except ValueError as exc:
            out["status"] = "waiting"
            steps.append({"step": "profile", "status": "skipped", "detail": str(exc)})
            return out

        def model() -> str:
            nonlocal started
            started = ensure_ollama(s, wait=60)
            from .llm import LLMRouter
            local = LLMRouter(s).local
            if getattr(local, "name", "none") == "none":
                raise Skip("this profile uses no model")
            if not local.available():
                raise TaskFailed("the local model isn't available; scores come from rules tonight")
            return str(getattr(local, "model", ""))
        _step(steps, "local model", model)
        _step(steps, "style profile", lambda: _style(s))
        _step(steps, "tuning", lambda: _tune(s))
        summary = _step(steps, "run", lambda: run(s))
        if isinstance(summary, dict):
            out["status"] = "done"
            out["summary"] = {k: summary.get(k) for k in ("scraped", "new", "unscored", "tailored", "queue_size", "discovery_notice", "discovery_error", "index")}
            out["summary"]["notice"] = (summary.get("models") or {}).get("notice", "")
        else:
            out["status"] = "failed"
        return out
    except BaseException:
        out["status"] = "failed"
        raise
    finally:
        out["finished"] = datetime.now().isoformat(timespec="seconds")
        _save(settings, out)
        if started:
            started.terminate()
