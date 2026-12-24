"""Small non-streaming client for Ollama's documented local HTTP API.

No optional Python SDK needed. This is an actual network client, not a model simulator.
"""
from __future__ import annotations

import json
import logging
from urllib.parse import urlsplit
from urllib.request import Request, build_opener, ProxyHandler


class OllamaError(RuntimeError):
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


def ollama_host(settings) -> str:
    """Where Ollama is. llm.local.host is another program's address when LM Studio or a similar server is the local model."""
    local = settings.get("llm.local.host") if settings.get("llm.local.backend") != "openai_local" else ""
    return local or settings.get("embeddings.host") or "http://localhost:11434"


def is_loopback(host: str) -> bool:
    return urlsplit(host).hostname in {"localhost", "127.0.0.1", "::1"}


def not_local_reason(host: str, model: str = "") -> str:
    """Why this model doesn't run on this computer; "" when, as far as its address and name tell, it does."""
    if not is_loopback(host):
        return f"{host} isn't on this computer (localhost)"
    tag = model.lower().rpartition(":")[2] if ":" in model else ""
    if tag == "cloud" or tag.endswith("-cloud"):
        return f"{model} is an Ollama cloud model; it doesn't run on this computer"
    return ""


def _full_name(model: str) -> str:
    """Ollama ignores case and lets you leave out its registry, "library/" and ":latest"."""
    name = model.lower().removeprefix("registry.ollama.ai/").removeprefix("library/")
    return name if ":" in name else name + ":latest"


class NotLocal(OllamaError):
    """The model would run somewhere else, so nothing was sent."""


class OllamaAPI:
    """Prompts and texts go out only through chat() and embed(), and both refuse a model that isn't on this computer."""
    def __init__(self, host: str):
        url = urlsplit(host)
        if url.scheme not in {"http", "https"} or not url.hostname or url.username or url.password or url.path not in {"", "/"} or url.query or url.fragment:
            raise ValueError("Invalid Ollama host URL")
        self.host = host.rstrip("/")
        self.is_loopback = is_loopback(host)
        self.opener = build_opener(ProxyHandler({})) if self.is_loopback else build_opener()
        self._reasons: dict[str, bool] = {}
        self._local: set[str] = set()

    def request(self, endpoint: str, payload: dict | None = None, timeout: int = 120) -> dict:
        body = json.dumps(payload).encode() if payload is not None else None
        req = Request(self.host + endpoint, data=body, headers={"Content-Type": "application/json", "Accept":"application/json"})
        try:
            with self.opener.open(req, timeout=timeout) as response:
                data = json.load(response)
        except Exception as exc:
            raise OllamaError(f"Ollama {endpoint} at {self.host}: {exc}") from exc
        if not isinstance(data, dict) or data.get("error"):
            raise OllamaError(f"Invalid Ollama response for {endpoint}")
        return data

    def require_local(self, model: str) -> None:
        """Raises NotLocal unless the model runs on this computer. Ollama can copy a cloud model to any name, so its own list decides."""
        if reason := not_local_reason(self.host, model):
            raise NotLocal(reason)
        if model not in self._local:
            for row in self.request("/api/tags", timeout=10).get("models") or []:
                if row.get("remote_host") and _full_name(str(row.get("name") or row.get("model"))) == _full_name(model):
                    raise NotLocal(f"{model} is forwarded to {row['remote_host']}; it doesn't run on this computer")
            self._local.add(model)

    def require_model(self, model: str) -> None:
        self.require_local(model)
        data = self.request("/api/tags", timeout=10)
        names = {str(row.get("name") or row.get("model")) for row in data.get("models", [])}
        if model not in names and f"{model}:latest" not in names:
            raise OllamaError(f"Ollama model {model!r} is not installed; installed: {sorted(names)}")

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
