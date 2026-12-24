"""What an error may say. Texts of errors from a model service can quote the request (your answers) or the key, so they are never
logged, saved or shown: a failure keeps its kind, its status code and the task. redact() is the last net, over every log line."""
from __future__ import annotations

import json
import logging
import os
import re
from typing import Any

SECRET_NAME = re.compile(r"key|token|secret|passw|credential", re.I)
_LOOKS_SECRET = re.compile(r"\b(?:sk|sk-ant|sk-proj|ghp|gho|github_pat|xox[abp])[-_][\w-]{8,}|(?<=[Bb]earer )[\w.~+/-]{8,}=*")
_IN_URL = re.compile(r"(?<=://)[^/\s@]+@")
_YAML_SECRET = re.compile(r"(?mi)^(([ \t]*)(?:-\s*)?[\"']?[\w-]*(?:api[_-]?key|access[_-]?token|secret|password)[\w-]*[\"']?\s*:[ \t]*)(?=\S)(?!null\b|~)(?:[|>][^\n]*(?:\n\2[ \t]+[^\n]*)*|[^\n]+)")
_FLOW_SECRET = re.compile(r"(?i)([{,]\s*[\"']?[\w-]*(?:api[_-]?key|access[_-]?token|secret|password)[\w-]*[\"']?\s*:\s*)(?:\"[^\"]*\"|'[^']*'|[^,}\n]+)")
_SECRET_KEY = re.compile(r"api[_-]?key|access[_-]?token|secret|password", re.I)
HIDDEN = "(hidden)"


def _values() -> list[str]:
    return sorted((v for k, v in os.environ.items() if SECRET_NAME.search(k) and len(v) >= 8 and not v.startswith("/")), key=len, reverse=True)


def redact(text: str) -> str:
    """The text without the keys of this computer's environment, without anything written like a key, and without passwords in addresses."""
    text = str(text)
    for value in _values():
        text = text.replace(value, HIDDEN)
    return _IN_URL.sub("", _LOOKS_SECRET.sub(HIDDEN, text))


def hide_settings(text: str) -> str:
    """A settings file for the screen: keys that someone wrote into it are masked. They belong in .env."""
    return redact(_YAML_SECRET.sub(rf"\1{HIDDEN}", _FLOW_SECRET.sub(rf"\1{HIDDEN}", text)))


def has_secret(data: Any) -> bool:
    """Whether settings hold a key or password, or the mask of one, which must not be saved over it."""
    if isinstance(data, dict):
        return any(bool(v) and bool(_SECRET_KEY.search(str(k))) or has_secret(v) for k, v in data.items())
    return any(map(has_secret, data)) if isinstance(data, list) else isinstance(data, str) and (redact(data) != data or data == HIDDEN)


def hide_values(data: Any) -> Any:
    if isinstance(data, dict):
        return {k: HIDDEN if _SECRET_KEY.search(str(k)) and v else hide_values(v) for k, v in data.items()}
    return [hide_values(v) for v in data] if isinstance(data, list) else redact(data) if isinstance(data, str) else data


def error_text(exc: BaseException) -> str:
    """One error in a few safe words. Only messages this program wrote itself are kept."""
    from urllib.error import HTTPError, URLError
    if getattr(exc, "own_words", False):
        return redact(exc)
    if isinstance(exc, HTTPError):
        return f"HTTP {exc.code}"
    if isinstance(exc, URLError):
        return f"no connection ({type(exc.reason).__name__})"
    if isinstance(exc, TimeoutError):
        return "timed out"
    if isinstance(exc, (json.JSONDecodeError, UnicodeDecodeError)):
        return "an answer that can't be read"
    status = getattr(exc, "status_code", None)
    return type(exc).__name__ + (f" {status}" if isinstance(status, int) else "")


def failure(exc: BaseException, provider: str, task: str) -> dict[str, Any]:
    """The record of a failed model call."""
    from .ollama_api import NotLocal, Unidentified, UnusableReply
    status = next((v for v in (getattr(exc, "status_code", None), getattr(exc, "http_status", None), getattr(exc, "code", None)) if isinstance(v, int)), None)
    code = ("not_local" if isinstance(exc, NotLocal) else "unidentified_model" if isinstance(exc, Unidentified) else "unusable_reply" if isinstance(exc, UnusableReply)
            else getattr(exc, "error_code", None) or ("not_authorized" if status in {401, 403} else "rate_limited" if status == 429 else "bad_request" if status and 400 <= status < 500
                                                      else "timeout" if isinstance(exc, TimeoutError) else "provider_unavailable"))
    return {"provider": provider, "task": task, "error_code": code, "http_status": status,
            "retryable": code in {"rate_limited", "timeout", "provider_unavailable"}}


class SafeFormatter(logging.Formatter):
    """Every log line passes redact(), tracebacks included."""
    def format(self, record: logging.LogRecord) -> str:
        return redact(super().format(record))


def quiet_clients() -> None:
    """At debug level these libraries log whole requests, prompts included."""
    for name in ("anthropic", "openai", "httpx", "httpcore", "urllib3"):
        logging.getLogger(name).setLevel(logging.WARNING)
