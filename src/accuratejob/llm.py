"""Tiered LLM calls.

- local : a model on this computer, built in or through Ollama (scoring, extraction, question prediction); free
- cloud : the Claude or OpenAI API with your own key (writing: open questions, cover letters); you pay the provider per use.
          Falls back to local without a key or when a call fails
- none  : no model. Every call returns None and the caller uses rules / templates (for offline tests)

Callers only use LLMRouter.complete(task, ...) / complete_json(...) and never deal with the backend.
"""

from __future__ import annotations

import importlib.util
import json
import logging
import os
import re
from pathlib import Path
from typing import Any

from .builtin_server import BuiltinAPI
from .config import Settings
from .ollama_api import NotInstalled, NotLocal, OllamaAPI, OllamaError, Unidentified, UnusableReply, local_opener, not_local_reason, shown
from .privacy import failure, error_text

log = logging.getLogger(__name__)

# tasks that count as writing (use writing_tier); everything else uses local
WRITING_TASKS = {"rewrite", "cover_letter"}
# these read your writing samples or what was learned from them
STYLE_TASKS = {"style_describe", "voice_expand", "voice_letter"}


class Backend:
    name = "none"

    def available(self) -> bool:
        return False

    def not_local(self) -> str:
        """Why this model isn't on this computer; "" when it is."""
        return ""

    def unsure(self) -> str:
        """Why it couldn't be told whether this model is on this computer; "" when it could, or when nothing answers."""
        return ""

    def absent(self) -> bool:
        """The local model program answers, but it doesn't have the model: not downloaded, or not loaded."""
        return getattr(self, "_absent", False)

    def complete(self, system: str, prompt: str, *, json_schema: dict | None = None,
                 temperature: float = 0.3, model: str | None = None) -> str | None:
        return None


class OllamaBackend(Backend):
    name = "ollama"

    def __init__(self, model: str, host: str):
        self.model, self.host = model, host
        try:
            self.api = OllamaAPI(host)
        except ValueError:                       # no usable address; _why says so
            self.api = None
        self._ok: bool | None = None
        self._why = not_local_reason(host, model)

    def not_local(self) -> str:
        return self._why

    def available(self) -> bool:
        if self._ok is None:
            try:
                if self._why:
                    raise NotLocal(self._why)
                self.api.require_model(self.model)
                self._ok = True
            except Exception as exc:
                if isinstance(exc, NotLocal):
                    self._why = str(exc)
                self._absent = isinstance(exc, NotInstalled)
                log.warning("Local model unavailable: %s", error_text(exc))
                self._ok = False
        return self._ok

    def complete(self, system, prompt, *, json_schema=None, temperature=0.3, model=None, max_tokens=None):
        if self._why:
            raise NotLocal(self._why)
        return self.api.chat(model or self.model, system, prompt, json_schema, temperature, max_tokens=max_tokens)


class BuiltinBackend(OllamaBackend):
    """A model that came with AccurateJob (builtin_models), run by its own program on this computer: nothing to install, and as strict about
    the form of an answer as Ollama."""
    name = "builtin"

    def __init__(self, model: str, root: Path):
        self.model, self.api = model, BuiltinAPI(root)
        self._ok: bool | None = None
        self._why = ""


class OpenAILocalBackend(Backend):
    """A model served on this computer by a program that speaks the OpenAI chat API (LM Studio, llama.cpp, Jan, vLLM).
    Loopback only: "local" has to mean your materials stay on this machine. Such a program can't prove where its model runs,
    so your settings are what names it, and your writing samples and style profile need read_style: true as well."""
    name = "openai_local"

    def __init__(self, model: str, host: str, read_style: bool = False):
        self.model, self.host, self.read_style = model, host.rstrip("/"), read_style is True
        self.opener = local_opener()
        self._ok: bool | None = None
        self._why = not_local_reason(host, model)
        self._unsure = ""

    def not_local(self) -> str:
        return self._why

    def unsure(self) -> str:
        return self._unsure

    def _call(self, endpoint: str, payload: dict | None = None, timeout: int = 300) -> dict:
        from urllib.request import Request
        if self._why:
            raise NotLocal(self._why)
        req = Request(self.host + endpoint, data=json.dumps(payload).encode() if payload is not None else None,
                      headers={"Content-Type": "application/json", "Accept": "application/json"})
        with self.opener.open(req, timeout=timeout) as resp:
            data = json.load(resp)
        if not isinstance(data, dict) or data.get("error"):
            raise OllamaError(f"Invalid answer from {self.host}{endpoint}")
        return data

    def _identify(self, model: str) -> None:
        """Ollama also speaks this API. If that is what answers here, its list says which models it only forwards to the cloud.
        Raises unless the model is on that list, or the program clearly isn't Ollama. No answer is no proof of either."""
        self._unsure = ""
        try:
            OllamaAPI(self.host).require_local(model)
        except NotLocal as exc:
            self._why = str(exc)
            raise
        except (OllamaError, ValueError) as exc:
            if getattr(exc, "no_such_page", False):
                return                           # LM Studio, llama.cpp or another program: the one your settings name
            self._unsure = f"It couldn't be checked where {model} at {shown(self.host)} runs, so nothing was sent to it"
            raise Unidentified(f"{self._unsure}: {error_text(exc)}") from None

    def available(self) -> bool:
        if self._ok is None:
            try:
                if self._why:
                    raise NotLocal(self._why)
                ids = {str(m.get("id")) for m in self._call("/v1/models", timeout=5).get("data") or [] if isinstance(m, dict)}
                self._ok = self.model in ids
                if self._ok:
                    self._identify(self.model)
                else:
                    self._absent = True
                    log.warning("%s doesn't serve %s; it serves %s", self.host, self.model, sorted(ids))
            except Exception as exc:
                log.warning("Local model server unavailable: %s", error_text(exc))
                self._ok = False
        return self._ok

    def complete(self, system, prompt, *, json_schema=None, temperature=0.3, model=None, max_tokens=None):
        if reason := self._why or not_local_reason(self.host, model or self.model):
            raise NotLocal(reason)
        self._identify(model or self.model)
        if json_schema:
            prompt += "\n\nReturn ONLY a JSON object matching this schema:\n" + json.dumps(json_schema)
        payload = {"model": model or self.model, "temperature": temperature, "stream": False,
                   "messages": [{"role": "system", "content": system}, {"role": "user", "content": prompt}]}
        if max_tokens:
            payload["max_tokens"] = max_tokens
        choice = (self._call("/v1/chat/completions", payload).get("choices") or [{}])[0]
        text = (choice.get("message") or {}).get("content")
        if choice.get("finish_reason") == "length" or not isinstance(text, str) or not text.strip():
            raise UnusableReply("The local model server returned incomplete or empty text")
        return re.sub(r"^\s*<think>.*?</think>\s*", "", text, flags=re.S).strip()


# The cloud services that can write, each with your own API key: name shown, key in .env, everyday and stronger model
# OpenAI names checked in its model docs (developers.openai.com/api/docs/models), December 2026
CLOUD = {
    "anthropic": {"label": "Claude", "key": "ANTHROPIC_API_KEY", "model": "claude-haiku-5-5", "escalate_model": "claude-sonnet-5-5"},
    "openai": {"label": "OpenAI", "key": "OPENAI_API_KEY", "model": "gpt-6.1-terra", "escalate_model": "gpt-6.2-sol"},
}


def cloud_key(backend: str) -> str:
    """Your API key as a header can carry it: without spaces around it, "" when one is inside. Its text never goes into a message."""
    name = CLOUD.get(backend, CLOUD["anthropic"])["key"]
    key = os.environ.get(name, "").strip()
    if key and not re.fullmatch(r"[\x21-\x7e]+", key):
        log.warning("%s has a space, line break or other character that can't be part of a key; copy it again", name)
        return ""
    return key


def cloud_missing(backend: str = "anthropic") -> str:
    """What cloud writing still needs on this computer: "key", "package" or "" when it is ready."""
    if not cloud_key(backend):
        return "key"
    return "" if backend == "openai" or importlib.util.find_spec("anthropic") else "package"


class CloudError(RuntimeError):
    """The cloud model answered, but the text can't be used. The message is written here; nothing the service says is repeated."""
    own_words = True

    def __init__(self, message: str, error_code: str = "unusable_reply", http_status: int | None = None):
        super().__init__(message)
        self.error_code, self.http_status = error_code, http_status


def _why_stopped(value: Any) -> str:
    """A service's reason for stopping, when it is one of those in its documentation."""
    return value if value in {"max_tokens", "max_output_tokens", "content_filter", "tool_use", "pause_turn", "failed", "cancelled", "incomplete", "in_progress", "queued"} else "unknown reason"


class AnthropicBackend(Backend):
    name = "anthropic"
    # Thinking is on by default and counts toward this limit, so it is far above the length of a letter
    MAX_TOKENS = 8000

    def __init__(self, model: str):
        self.model = model

    def missing(self) -> str:
        return cloud_missing()

    def available(self) -> bool:
        return not self.missing()

    def complete(self, system, prompt, *, json_schema=None, temperature=0.3, model=None):
        """temperature is ignored: current Claude models reject it."""
        import anthropic

        if json_schema:
            prompt += "\n\nReturn ONLY a JSON object matching this schema:\n" + json.dumps(json_schema)
        # max_retries=0: the package would send the same text three times; what happens after a failure is decided in LLMRouter and Writing
        resp = anthropic.Anthropic(api_key=cloud_key("anthropic"), timeout=120.0, max_retries=0).messages.create(
            model=model or self.model, max_tokens=self.MAX_TOKENS,
            system=system, messages=[{"role": "user", "content": prompt}],
        )
        if resp.stop_reason == "refusal":
            raise CloudError("request declined", "declined")
        if resp.stop_reason not in {"end_turn", "stop_sequence"}:
            raise CloudError(f"incomplete reply ({_why_stopped(resp.stop_reason)})")
        text = "".join(b.text for b in resp.content if getattr(b, "type", "") == "text")
        if not text.strip():
            raise CloudError("empty reply")
        return text


class OpenAIBackend(Backend):
    """OpenAI's Responses API, over the standard library."""
    name = "openai"
    URL = "https://api.openai.com/v1/responses"
    MAX_TOKENS = 8000                 # reasoning counts toward this limit

    def __init__(self, model: str):
        self.model = model

    def missing(self) -> str:
        return cloud_missing("openai")

    def available(self) -> bool:
        return not self.missing()

    def _post(self, payload: dict) -> dict:
        from urllib.error import HTTPError, URLError
        from urllib.request import Request, urlopen

        from .ats import ssl_context
        req = Request(self.URL, data=json.dumps(payload).encode(), headers={
            "Content-Type": "application/json", "Authorization": f"Bearer {cloud_key('openai')}"})
        try:
            with urlopen(req, timeout=120, context=ssl_context()) as resp:
                return json.load(resp)
        except HTTPError as exc:                  # the body may repeat the prompt, so only the status is kept
            raise CloudError(f"HTTP {exc.code}", "not_authorized" if exc.code in {401, 403} else "rate_limited" if exc.code == 429 else
                             "bad_request" if exc.code < 500 else "provider_unavailable", exc.code) from None
        except URLError as exc:
            raise CloudError(f"no connection ({type(exc.reason).__name__})", "provider_unavailable") from None

    def complete(self, system, prompt, *, json_schema=None, temperature=0.3, model=None):
        """temperature is ignored: reasoning models reject it. store=False: OpenAI doesn't keep the reply for later retrieval."""
        if json_schema:
            prompt += "\n\nReturn ONLY a JSON object matching this schema:\n" + json.dumps(json_schema)
        data = self._post({"model": model or self.model, "instructions": system, "input": prompt,
                           "max_output_tokens": self.MAX_TOKENS, "store": False})
        if data.get("status") != "completed":
            raise CloudError(f"incomplete reply ({_why_stopped((data.get('incomplete_details') or {}).get('reason') or data.get('status'))})")
        parts = [c for item in data.get("output") or [] if item.get("type") == "message" for c in item.get("content") or []]
        if any(c.get("type") == "refusal" for c in parts):
            raise CloudError("request declined", "declined")
        text = "".join(c.get("text") or "" for c in parts if c.get("type") == "output_text")
        if not text.strip():
            raise CloudError("empty reply")
        return text


# Which programs may stand where. A cloud service under llm.local would get what only a model on this computer may read.
BACKENDS = {"local": ("builtin", "ollama", "openai_local", "none"), "cloud": (*CLOUD, "none")}


def _make(cfg: dict[str, Any], kind: str, root: Path) -> Backend:
    cfg = cfg or {}
    backend = cfg.get("backend") or "none"
    if backend not in BACKENDS[kind]:
        log.warning("llm.%s.backend can't be %r (allowed: %s); no %s model is used", kind, backend, ", ".join(BACKENDS[kind]), kind)
        return Backend()
    if backend == "builtin":
        return BuiltinBackend(cfg.get("model") or "", root)
    if backend == "ollama":
        return OllamaBackend(cfg.get("model", "qwen3:4b-instruct"), cfg.get("host", "http://localhost:11434"))
    if backend == "anthropic":
        return AnthropicBackend(cfg.get("model", "claude-haiku-5-5"))
    if backend == "openai":
        return OpenAIBackend(cfg.get("model") or CLOUD["openai"]["model"])
    if backend == "openai_local":
        return OpenAILocalBackend(cfg.get("model", ""), cfg.get("host", "http://127.0.0.1:1234"), cfg.get("read_style", False))
    return Backend()


def _once(pairs):
    out = dict(pairs)
    if len(out) != len(pairs):
        raise OllamaError("The model's JSON names a key twice")
    return out


def _extract_json(text: str) -> Any:
    text = re.sub(r"^```(?:json)?|```$", "", text.strip(), flags=re.M).strip()
    try:
        return json.loads(text, object_pairs_hook=_once)
    except json.JSONDecodeError:
        m = re.search(r"\{.*\}", text, flags=re.S)
        return json.loads(m.group(0), object_pairs_hook=_once) if m else None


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
            self.local = _make(settings.get("llm.local", {}), "local", settings.root)
            self.cloud = _make(settings.get("llm.cloud", {}), "cloud", settings.root)
        self.writing_tier = settings.get("llm.writing_tier", "cloud")
        self.escalate_model = settings.get("llm.cloud.escalate_model")
        self.usage: dict[str, int] = {}
        self.task_usage: dict[str, int] = {}
        self.failures: list[dict[str, Any]] = []    # every failed call, see privacy.failure
        self.cloud_failures: list[str] = []         # reasons, one per failed cloud call; the run reports them
        if require_local:
            self.cloud = Backend()
            self.writing_tier = "local"
            if not isinstance(self.local, OllamaBackend) or self.local.not_local():
                raise OllamaError("Strict local inference requires the built-in model or an Ollama backend on loopback. " + self.local.not_local())
            self.local.api.require_model(self.local.model)
            self.local._ok = True

    def _success(self, task, label):
        self.usage[label] = self.usage.get(label, 0) + 1
        self.task_usage[task] = self.task_usage.get(task, 0) + 1

    def may_read_style(self) -> bool:
        """A program other than the built-in one and Ollama gets your writing samples and style profile only when your settings say so."""
        return not isinstance(self.local, OpenAILocalBackend) or self.local.read_style

    def goes_to(self, task: str) -> str:
        """Where this task would be sent now: cloud, local or none."""
        be = self._pick(task)
        return "cloud" if be is self.cloud and be.available() else "local" if be.available() else "none"

    def from_cloud(self, label: str) -> bool:
        return self.cloud.name != "none" and label.startswith(f"{self.cloud.name}:")

    def _pick(self, task: str, local_only: bool = False) -> Backend:
        if task in STYLE_TASKS and not self.may_read_style():
            return Backend()
        if task in STYLE_TASKS | {"fact_check", "resume_parse", "skill_evidence"}:
            # these read your whole profile or a sample of your writing: only a model on this computer may see them
            if not isinstance(self.local, (OllamaBackend, OpenAILocalBackend)) or self.local.not_local():
                return Backend()
            return self.local
        if task in WRITING_TASKS and not local_only and self.writing_tier == "cloud" and self.cloud.available():
            return self.cloud
        if self.local.available():
            return self.local
        return Backend()

    def has(self, task: str) -> bool:
        """Whether a model is there to do this task now."""
        return self._pick(task).available()

    def describe(self) -> dict[str, str]:
        return {
            "local": f"{self.local.name} ({'on' if self.local.available() else 'off'})",
            "cloud": f"{self.cloud.name} ({'on' if self.cloud.available() else 'off'})",
        }

    def complete(self, task: str, system: str, prompt: str, *, temperature: float = 0.3,
                 escalate: bool = False, local_only: bool = False) -> tuple[str | None, str]:
        be = self._pick(task, local_only)
        model = None
        if escalate and be is self.cloud and self.escalate_model:
            model = self.escalate_model
        if not be.available():
            if self.require_local:
                raise OllamaError(f"Local model unavailable for {task}")
            return None, "none"
        try:
            return self._write(be, task, system, prompt, temperature, model)
        except Exception as e:
            self._failed(be, task, e)
            if self.require_local:
                raise (UnusableReply if isinstance(e, UnusableReply) else OllamaError)(f"Required local inference failed for {task}: {error_text(e)}") from None
            if be is not self.cloud:
                return None, "error"
            self.cloud_failures.append(error_text(e))
        # The cloud failed: the local model writes this one, if there is one
        if self.local is be or not self.local.available():
            return None, "error"
        try:
            return self._write(self.local, task, system, prompt, temperature, None)
        except Exception as e:
            self._failed(self.local, task, e)
            return None, "error"

    def _failed(self, be: Backend, task: str, exc: Exception) -> None:
        """Kept without the error's own text, which may quote the request or a key."""
        row = failure(exc, be.name, task)
        self.failures.append(row)
        log.warning("Model call failed (%s/%s): %s [%s]", be.name, task, error_text(exc), row["error_code"])

    def _write(self, be: Backend, task: str, system: str, prompt: str, temperature: float, model: str | None) -> tuple[str | None, str]:
        options = {}
        if isinstance(be, OllamaBackend) and task in {"voice_expand", "voice_letter"}:
            options["max_tokens"] = 768 if task == "voice_letter" else 2048
        out = be.complete(system, prompt, temperature=temperature, model=model, **options)
        label = f"{be.name}:{model or getattr(be, 'model', '')}"
        self._success(task, label)
        return out, label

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
            self._failed(be, task, e)
            if self.require_local:
                raise OllamaError(f"Required local JSON inference failed for {task}: {error_text(e)}") from None
            return None
