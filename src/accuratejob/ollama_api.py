"""Small non-streaming client for Ollama's documented local HTTP API.

No optional Python SDK needed. This is an actual network client, not a model simulator.
"""
from __future__ import annotations

import json
import logging
import re
from urllib.parse import urlsplit
from urllib.request import HTTPRedirectHandler, ProxyHandler, Request, build_opener

from .privacy import error_text


class OllamaError(RuntimeError):
    own_words = True                  # its messages are written here, never by a server
    for_user = True                   # shown as written, without a traceback


class UnusableReply(OllamaError):
    """The model did answer, but the text can't be used: cut off, empty, only reasoning, or out of context. Asking again may help."""


CONTEXT_SIZES = (8192, 16384, 32768)
REPLY_TOKENS = 2048
REASONING_TOKENS = 4096             # extra room for models that always reason before they answer
log = logging.getLogger(__name__)


def context_size(system: str, prompt: str, reply: int = REPLY_TOKENS) -> int:
    """Choose the context size from the prompt length: a cautious 3 characters per token, plus room for the reply.
    Only a few fixed sizes, so Ollama doesn't reload the model for every request."""
    need = (len(system) + len(prompt)) // 3 + reply
    return next((n for n in CONTEXT_SIZES if n >= need), CONTEXT_SIZES[-1])


DEFAULT_HOST = "http://localhost:11434"


def chat_ollama_host(settings) -> str:
    """Where the Ollama for chat models is. When the local model is served by another program (LM Studio), or there is none,
    this is where an Ollama chat model would go: the Ollama that makes the embeddings."""
    host, backend = settings.get("llm.local.host"), settings.get("llm.local.backend")
    if backend == "ollama" or host and not backend:
        return host or DEFAULT_HOST
    return settings.get("embeddings.host") or DEFAULT_HOST


def embedding_ollama_host(settings) -> str:
    """Where the Ollama for embeddings is: embeddings.host; else the Ollama that runs the chat model; else the usual address.
    Never the address of LM Studio or another program."""
    return settings.get("embeddings.host") or chat_ollama_host(settings)


def same_host(a: str, b: str) -> bool:
    """localhost and 127.0.0.1 with the same port are one Ollama."""
    return a.rstrip("/") == b.rstrip("/") or is_loopback(a) and is_loopback(b) and (urlsplit(a).port or 11434) == (urlsplit(b).port or 11434)


def is_loopback(host: str) -> bool:
    """An http(s) address on this computer, without a user name or password in it."""
    try:
        url = urlsplit(str(host or ""))
        url.port                                 # raises when it is no number
    except ValueError:
        return False
    return url.scheme in {"http", "https"} and url.hostname in {"localhost", "127.0.0.1", "::1"} and url.username is None and url.password is None


def shown(host: str) -> str:
    """An address for messages: without the user name and password someone may have put in it."""
    return re.sub(r"//[^/@]*@", "//", str(host or ""))


def not_local_reason(host: str, model: str = "") -> str:
    """Why this model doesn't run on this computer; "" when, as far as its address and name tell, it does."""
    if not is_loopback(host):
        return f"{shown(host)} isn't on this computer (localhost)" if "@" not in str(host) else "An address with a user name or password isn't used for a model on this computer"
    tag = model.lower().rpartition(":")[2] if ":" in model else ""
    if tag == "cloud" or tag.endswith("-cloud"):
        return f"{model} is an Ollama cloud model; it doesn't run on this computer"
    return ""


class _NoRedirect(HTTPRedirectHandler):
    """A program on this computer has no reason to send its callers elsewhere, and what they send is private."""
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None                              # urllib then raises the HTTP error


def local_opener():
    """For requests to model programs on this computer: no system proxy, no redirects. Downloads from the internet don't use it."""
    return build_opener(ProxyHandler({}), _NoRedirect)


def full_name(model: str) -> str:
    """Ollama ignores case and lets you leave out its registry, "library/" and ":latest". Every comparison of model names uses this."""
    name = str(model or "").strip().lower().removeprefix("registry.ollama.ai/").removeprefix("library/")
    return name if ":" in name.rpartition("/")[2] else name + ":latest"


def has_model(names, model: str) -> bool:
    return full_name(model) in {full_name(n) for n in names}


class NotLocal(OllamaError):
    """The model would run somewhere else, so nothing was sent."""


class Unidentified(OllamaError):
    """Nothing says that this model runs on this computer, so nothing was sent."""


class NotInstalled(Unidentified):
    """The program answers, but it doesn't have this model."""


class OllamaAPI:
    """Every request goes through request(), which refuses an address that isn't on this computer.
    Prompts and texts go out only through chat() and embed(), and both also refuse a model that runs elsewhere."""
    def __init__(self, host: str):
        url = urlsplit(host)
        if url.scheme not in {"http", "https"} or not url.hostname or url.username or url.password or url.path not in {"", "/"} or url.query or url.fragment:
            raise ValueError("Invalid Ollama host URL")
        self.host = host.rstrip("/")
        self.is_loopback = is_loopback(host)
        self.opener = local_opener()
        self._reasons: dict[str, bool] = {}

    def request(self, endpoint: str, payload: dict | None = None, timeout: int = 120) -> dict:
        if reason := not_local_reason(self.host):
            raise NotLocal(reason)
        body = json.dumps(payload).encode() if payload is not None else None
        req = Request(self.host + endpoint, data=body, headers={"Content-Type": "application/json", "Accept":"application/json"})
        try:
            with self.opener.open(req, timeout=timeout) as response:
                data = json.load(response)
        except Exception as exc:
            error = OllamaError(f"Ollama {endpoint} at {self.host}: {error_text(exc)}")
            error.http_status = getattr(exc, "code", None)
            error.no_such_page = getattr(exc, "code", 0) in {404, 405, 501}
            raise error from None            # the server's own text may repeat the request
        if not isinstance(data, dict) or data.get("error"):
            error = OllamaError(f"Invalid Ollama response for {endpoint}")
            # LM Studio answers a page it doesn't know with status 200 and this text
            error.no_such_page = isinstance(data, dict) and "unexpected endpoint" in str(data.get("error")).lower()
            raise error
        return data

    def models(self) -> list[dict]:
        """What this Ollama has: one row for each model, with remote set when it only forwards to another computer."""
        rows = self.request("/api/tags", timeout=10).get("models")
        if not isinstance(rows, list) or not all(isinstance(r, dict) and (r.get("name") or r.get("model")) for r in rows):
            raise Unidentified(f"The list of models at {self.host} can't be read")
        return [{**r, "name": str(r.get("name") or r.get("model")), "remote": r.get("remote_host") or r.get("remote_model") or ""} for r in rows]

    def require_local(self, model: str) -> None:
        """Raises unless Ollama's own list has the model and doesn't forward it. Ollama can copy a cloud model to any name, also to one that
        ran here a minute ago, so the list is read again before every text."""
        if reason := not_local_reason(self.host, model):
            raise NotLocal(reason)
        rows = self.models()
        found = [r for r in rows if full_name(r["name"]) == full_name(model)]
        if not found:
            raise NotInstalled(f"Ollama model {model!r} is not installed; installed: {sorted(r['name'] for r in rows)}")
        if remote := next((r["remote"] for r in found if r["remote"]), ""):
            raise NotLocal(f"{model} is forwarded to {remote}; it doesn't run on this computer")

    require_model = require_local

    def always_reasons(self, model: str) -> bool:
        """Some tags (qwen3:4b since its 2507 update) can't turn reasoning off. Told not to, they write it into the answer."""
        if model not in self._reasons:
            try:
                values = (self.request("/api/show", {"model": model}, timeout=10).get("thinking") or {}).get("values") or []
            except (OllamaError, AttributeError):
                values = []                      # older Ollama versions don't say
            self._reasons[model] = bool(values) and False not in values
            if self._reasons[model]:
                log.warning("%s always reasons before it answers, which is slow; a tag without reasoning, such as qwen3:4b-instruct, is faster", model)
        return self._reasons[model]

    def chat(self, model, system, prompt, schema=None, temperature=0.3, *, max_tokens=None) -> str:
        self.require_local(model)
        reasons = self.always_reasons(model)
        extra = REASONING_TOKENS if reasons else 0
        num_ctx = context_size(system, prompt, REPLY_TOKENS + extra)
        payload = {"model":model, "messages":[{"role":"system","content":system},{"role":"user","content":prompt}],
                   "stream":False, "options":{"temperature":temperature, "num_ctx":num_ctx}}
        if max_tokens is not None:
            payload["options"]["num_predict"] = max_tokens + extra
        if schema is not None:
            payload["format"] = schema
        if reasons:
            payload["think"] = True              # kept apart from the answer, in message.thinking
        elif model.split(":")[0].startswith("qwen3"):
            payload["think"] = False
        data = self.request("/api/chat", payload, timeout=900 if reasons else 600 if (max_tokens or 0) > 1024 else 300)   # 2,048 tokens take over 5 minutes on a plain CPU
        content = (data.get("message") or {}).get("content")
        if isinstance(content, str) and "</think>" in content:
            content = content.rpartition("</think>")[2]
        if data.get("done_reason") == "length":
            raise UnusableReply(f"{model} was cut off at its limit of {data.get('eval_count') or 'the allowed'} tokens")
        if isinstance(content, str) and content.lstrip().startswith("<think>"):
            raise UnusableReply(f"{model} returned only reasoning and no answer")   # never closed, so where an answer would start is unknown
        if data.get("done") is not True or not isinstance(content, str) or not content.strip():
            raise UnusableReply(f"{model} returned " + ("only reasoning and no answer" if (data.get("message") or {}).get("thinking") else "no text"))
        used = int(data.get("prompt_eval_count") or 0) + int(data.get("eval_count") or 0)
        if used >= num_ctx:
            # Ollama defaults to a 4096-token context and silently drops the first part (system prompt included) when exceeded, so the output can't be trusted
            raise UnusableReply(f"Ollama chat overflowed its context ({used} ≥ {num_ctx} tokens)")
        return content.strip()

    def embed(self, model, texts):
        self.require_local(model)
        data = self.request("/api/embed", {"model":model,"input":texts,"truncate":False}, timeout=180)
        if "embeddings" not in data:
            raise OllamaError("Ollama embed returned no vectors")
        return data["embeddings"]
