"""Tiered LLM calls.

- local : a local Ollama model (scoring, extraction, question prediction); free
- cloud : Anthropic API (writing: open questions, cover letters); pay per use, falls back to local without a key
- none  : no model. Every call returns None and the caller uses rules / templates (for offline tests)

Callers only use LLMRouter.complete(task, ...) / complete_json(...) and never deal with the backend.
"""

from __future__ import annotations

import json
import logging
import os
import re
from typing import Any

from .config import Settings
from .ollama_api import OllamaAPI, OllamaError

log = logging.getLogger(__name__)

# tasks that count as writing (use writing_tier); everything else uses local
WRITING_TASKS = {"rewrite", "cover_letter"}


class Backend:
    name = "none"

    def available(self) -> bool:
        return False

    def complete(self, system: str, prompt: str, *, json_schema: dict | None = None,
                 temperature: float = 0.3, model: str | None = None) -> str | None:
        return None


class OllamaBackend(Backend):
    name = "ollama"

    def __init__(self, model: str, host: str):
        self.model, self.host = model, host
        self.api = OllamaAPI(host)
        self._ok: bool | None = None

    def available(self) -> bool:
        if self._ok is None:
            try:
                self.api.require_model(self.model)
                self._ok = True
            except Exception as exc:
                log.warning("Ollama unavailable: %s", exc)
                self._ok = False
        return self._ok

    def complete(self, system, prompt, *, json_schema=None, temperature=0.3, model=None, max_tokens=None):
        return self.api.chat(model or self.model, system, prompt, json_schema, temperature, max_tokens=max_tokens)


class AnthropicBackend(Backend):
    name = "anthropic"

    def __init__(self, model: str):
        self.model = model

    def available(self) -> bool:
        if not os.environ.get("ANTHROPIC_API_KEY"):
            return False
        try:
            import anthropic  # noqa: F401
            return True
        except ImportError:
            return False

    def complete(self, system, prompt, *, json_schema=None, temperature=0.3, model=None):
        import anthropic

        if json_schema:
            prompt += "\n\nReturn ONLY a JSON object matching this schema:\n" + json.dumps(json_schema)
        resp = anthropic.Anthropic(timeout=120.0).messages.create(
            model=model or self.model, max_tokens=1500, temperature=temperature,
            system=system, messages=[{"role": "user", "content": prompt}],
        )
        return "".join(b.text for b in resp.content if getattr(b, "type", "") == "text")


def _make(cfg: dict[str, Any], kind: str) -> Backend:
    backend = (cfg or {}).get("backend", "none")
    if backend == "ollama":
        return OllamaBackend(cfg.get("model", "qwen3:8b"), cfg.get("host", "http://localhost:11434"))
    if backend == "anthropic":
        return AnthropicBackend(cfg.get("model", "claude-haiku-5-5"))
    return Backend()


def _extract_json(text: str) -> Any:
    text = re.sub(r"^```(?:json)?|```$", "", text.strip(), flags=re.M).strip()
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        m = re.search(r"\{.*\}", text, flags=re.S)
        return json.loads(m.group(0)) if m else None


def _valid_schema(value: Any, schema: dict) -> bool:
    kind = schema.get("type")
    if kind == "object":
        return (isinstance(value, dict) and all(k in value for k in schema.get("required", []))
                and all(_valid_schema(value[k], s) for k, s in schema.get("properties", {}).items() if k in value))
    if kind == "array":
        return (isinstance(value, list) and len(value) <= schema.get("maxItems", len(value))
                and all(_valid_schema(v, schema.get("items", {})) for v in value))
    if kind == "string":
        return isinstance(value, str) and ("enum" not in schema or value in schema["enum"])
    if kind == "integer":
        return type(value) is int and schema.get("minimum", value) <= value <= schema.get("maximum", value)
    return True


class LLMRouter:
    def __init__(self, settings: Settings, force_offline: bool = False, require_local: bool = False):
        self.settings = settings
        self.require_local = require_local
        if force_offline and require_local:
            raise ValueError("Cannot require local inference in offline mode")
        if force_offline:
            self.local, self.cloud = Backend(), Backend()
        else:
            self.local = _make(settings.get("llm.local", {}), "local")
            self.cloud = _make(settings.get("llm.cloud", {}), "cloud")
        self.writing_tier = settings.get("llm.writing_tier", "cloud")
        self.escalate_model = settings.get("llm.cloud.escalate_model")
        self.usage: dict[str, int] = {}
        self.task_usage: dict[str, int] = {}
        if require_local:
            self.cloud = Backend()
            self.writing_tier = "local"
            if not isinstance(self.local, OllamaBackend) or not self.local.api.is_loopback:
                raise OllamaError("Strict local inference requires an Ollama backend on loopback")
            self.local.api.require_model(self.local.model)
            self.local._ok = True

    def _success(self, task, label):
        self.usage[label] = self.usage.get(label, 0) + 1
        self.task_usage[task] = self.task_usage.get(task, 0) + 1

    def _pick(self, task: str) -> Backend:
        if task in {"fact_check", "resume_parse", "style_describe", "voice_expand", "voice_letter", "skill_evidence"}:
            if (not isinstance(self.local, OllamaBackend) or not self.local.api.is_loopback
                    or self.local.model.lower().endswith((":cloud", "-cloud"))):
                return Backend()
            return self.local
        if task in WRITING_TASKS and self.writing_tier == "cloud" and self.cloud.available():
            return self.cloud
        if self.local.available():
            return self.local
        return Backend()

    def describe(self) -> dict[str, str]:
        return {
            "local": f"{self.local.name} ({'on' if self.local.available() else 'off'})",
            "cloud": f"{self.cloud.name} ({'on' if self.cloud.available() else 'off'})",
        }

    def complete(self, task: str, system: str, prompt: str, *, temperature: float = 0.3,
                 escalate: bool = False) -> tuple[str | None, str]:
        be = self._pick(task)
        model = None
        if escalate and isinstance(be, AnthropicBackend) and self.escalate_model:
            model = self.escalate_model
        if not be.available():
            if self.require_local:
                raise OllamaError(f"Local model unavailable for {task}")
            return None, "none"
        try:
            options = {}
            if isinstance(be, OllamaBackend) and task in {"voice_expand", "voice_letter"}:
                options["max_tokens"] = 768 if task == "voice_letter" else 2048
            out = be.complete(system, prompt, temperature=temperature, model=model, **options)
            label = f"{be.name}:{model or getattr(be, 'model', '')}"
            self._success(task, label)
            return out, label
        except Exception as e:
            log.warning("LLM call failed (%s/%s): %s", be.name, task, e)
            if self.require_local:
                raise OllamaError(f"Required local inference failed for {task}: {e}") from e
            return None, "error"

    def complete_json(self, task: str, system: str, prompt: str, schema: dict) -> Any:
        be = self._pick(task)
        if not be.available():
            if self.require_local:
                raise OllamaError(f"Local model unavailable for {task}")
            return None
        try:
            out = be.complete(system, prompt, json_schema=schema, temperature=0.0)
            value = _extract_json(out or "")
            if not _valid_schema(value, schema):
                raise OllamaError(f"LLM JSON schema mismatch for {task}")
            self._success(task, f"{be.name}:{getattr(be, 'model', '')}")
            return value
        except Exception as e:
            log.warning("LLM JSON call failed (%s/%s): %s", be.name, task, e)
            if self.require_local:
                raise OllamaError(f"Required local JSON inference failed for {task}: {e}") from e
            return None
