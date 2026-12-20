"""Small non-streaming client for Ollama's documented local HTTP API.

No optional Python SDK needed. This is an actual network client, not a model simulator.
"""
from __future__ import annotations

import json
from urllib.parse import urlsplit
from urllib.request import Request, build_opener, ProxyHandler


class OllamaError(RuntimeError):
    for_user = True                   # shown as written, without a traceback


CONTEXT_SIZES = (8192, 16384, 32768)
REPLY_TOKENS = 2048


def context_size(system: str, prompt: str) -> int:
    """Choose the context size from the prompt length: a cautious 3 characters per token, plus room for the reply.
    Only a few fixed sizes, so Ollama doesn't reload the model for every request."""
    need = (len(system) + len(prompt)) // 3 + REPLY_TOKENS
    return next((n for n in CONTEXT_SIZES if n >= need), CONTEXT_SIZES[-1])


class OllamaAPI:
    def __init__(self, host: str):
        url = urlsplit(host)
        if url.scheme not in {"http", "https"} or not url.hostname or url.username or url.password or url.path not in {"", "/"} or url.query or url.fragment:
            raise ValueError("Invalid Ollama host URL")
        self.host = host.rstrip("/")
        self.is_loopback = url.hostname in {"localhost", "127.0.0.1", "::1"}
        self.opener = build_opener(ProxyHandler({})) if self.is_loopback else build_opener()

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

    def require_model(self, model: str) -> None:
        data = self.request("/api/tags", timeout=10)
        names = {str(row.get("name") or row.get("model")) for row in data.get("models", [])}
        if model not in names and f"{model}:latest" not in names:
            raise OllamaError(f"Ollama model {model!r} is not installed; installed: {sorted(names)}")

    def chat(self, model, system, prompt, schema=None, temperature=0.3, *, max_tokens=None) -> str:
        num_ctx = context_size(system, prompt)
        payload = {"model":model, "messages":[{"role":"system","content":system},{"role":"user","content":prompt}],
                   "stream":False, "options":{"temperature":temperature, "num_ctx":num_ctx}}
        if max_tokens is not None:
            payload["options"]["num_predict"] = max_tokens
        if schema is not None:
            payload["format"] = schema
        if model.split(":")[0].startswith("qwen3"):
            payload["think"] = False
        data = self.request("/api/chat", payload, timeout=300)
        content = (data.get("message") or {}).get("content")
        if data.get("done") is not True or data.get("done_reason") == "length" or not isinstance(content, str) or not content.strip():
            raise OllamaError("Ollama chat returned incomplete/empty text")
        used = int(data.get("prompt_eval_count") or 0) + int(data.get("eval_count") or 0)
        if used >= num_ctx:
            # Ollama defaults to a 4096-token context and silently drops the first part (system prompt included) when exceeded, so the output can't be trusted
            raise OllamaError(f"Ollama chat overflowed its context ({used} ≥ {num_ctx} tokens)")
        return content.strip()

    def embed(self, model, texts):
        data = self.request("/api/embed", {"model":model,"input":texts,"truncate":False}, timeout=180)
        if "embeddings" not in data:
            raise OllamaError("Ollama embed returned no vectors")
        return data["embeddings"]
