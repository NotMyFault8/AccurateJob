"""The built-in local model: llama-server (llama.cpp), which comes with the macOS app and runs the files that builtin_models downloads.

One program per model, started by the first text that needs it and ended with AccurateJob. It listens on this computer only, on a port
the system picks, behind a key made for this one start, and is told never to use the internet. After a while without work it gives the
memory back and takes it again with the next text. In a project folder scripts/build_llama.py puts the program where it is looked for.
"""
from __future__ import annotations

import atexit
import json
import logging
import os
import re
import secrets
import socket
import subprocess
import sys
import threading
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any
from urllib.error import HTTPError
from urllib.request import Request

from .ollama_api import NotInstalled, OllamaError, UnusableReply, context_size, local_opener
from .privacy import error_text

log = logging.getLogger(__name__)
PROGRAM = "llama-server"
IDLE_SECONDS = 300                  # then the model leaves the memory, as with Ollama
START_SECONDS = 180                 # an 8B model from a slow disk
EMBED_TOKENS = 2048                 # what nomic-embed-text reads at once


class BuiltinError(OllamaError):
    """The built-in model couldn't do it. Its messages are written here, never by the program."""


def program(root: Path) -> Path | None:
    """llama-server inside the app, or the one you built in the project folder."""
    inside = Path(getattr(sys, "_MEIPASS", root / ".runtime")) / "llama" / PROGRAM
    return inside if inside.is_file() and os.access(inside, os.X_OK) else None


@dataclass
class _Running:
    proc: subprocess.Popen
    port: int
    key: str
    file: Path
    context: int

    def alive(self) -> bool:
        return self.proc.poll() is None

    def ended(self, wait: float) -> bool:
        try:
            self.proc.wait(wait)
        except subprocess.TimeoutExpired:
            return False
        return True


class Servers:
    """The programs this process started: at most one that writes and one that makes embeddings."""

    def __init__(self) -> None:
        from .local_models import Started
        self._programs = Started()
        self._start = threading.Lock()                        # starting one and noting it down is one step, so the end can't miss it
        self._turn = {"chat": threading.RLock(), "embed": threading.RLock()}        # one text at a time, and none while the program changes
        self._now: dict[str, _Running] = {}
        self._closed = False
        self._opener = local_opener()

    def running(self) -> list[str]:
        """The model files that are in use now."""
        return [r.file.name for r in list(self._now.values()) if r.alive()]

    def ask(self, role: str, root: Path, file: Path, context: int, endpoint: str, payload: dict, timeout: float) -> dict:
        """One request to this model; the program is started first when it isn't there."""
        with self._turn[role]:
            now = self._now.get(role)
            if now is None or not now.alive() or now.file != file or now.context < context:
                self._stop(now)
                now = self._now[role] = self._launch(role, root, file, context)
            try:
                return self._send(now, endpoint, payload, timeout)
            except OSError as exc:
                if self._closed:
                    raise BuiltinError("AccurateJob is closing") from None
                if now.ended(1):                             # the connection breaks a moment before the program is gone
                    raise BuiltinError("The built-in model stopped while it worked; this computer may be short of memory. "
                                       "Close other programs, or use the smaller model") from None
                raise BuiltinError(f"The built-in model didn't answer: {error_text(exc)}") from None

    def _send(self, now: _Running, endpoint: str, payload: dict | None, timeout: float) -> dict:
        req = Request(f"http://127.0.0.1:{now.port}{endpoint}", data=None if payload is None else json.dumps(payload).encode(),
                      headers={"Content-Type": "application/json", "Authorization": f"Bearer {now.key}"})
        try:
            with self._opener.open(req, timeout=timeout) as resp:
                data = json.load(resp)
        except HTTPError as exc:                              # its text may repeat the request, so only the kind of the error is read
            try:
                kind = str(json.load(exc)["error"]["type"])
            except (ValueError, KeyError, TypeError, OSError):
                kind = ""
            if kind == "exceed_context_size_error":
                raise UnusableReply("The text is too long for the built-in model") from None
            error = BuiltinError(f"The built-in model answered HTTP {exc.code}")
            error.http_status = exc.code
            raise error from None
        except ValueError:
            raise BuiltinError("The built-in model sent something that can't be read") from None
        if not isinstance(data, dict):
            raise BuiltinError("The built-in model sent something that can't be read")
        return data

    def _launch(self, role: str, root: Path, file: Path, context: int) -> _Running:
        path = program(root)
        if path is None:
            raise BuiltinError("The built-in model program isn't part of this installation")
        for attempt in (1, 2):                                # the port may be taken in the moment between asking for it and using it
            now = self._begin(path, role, root, file, context)
            end = time.monotonic() + START_SECONDS
            while now.alive() and time.monotonic() < end and not self._closed:
                try:
                    if self._send(now, "/health", None, 2).get("status") == "ok":
                        return now
                except (OSError, BuiltinError):               # not there yet, or still reading the file (HTTP 503)
                    pass
                time.sleep(0.1)
            crashed = not now.alive()
            self._stop(now)
            if self._closed:
                raise BuiltinError("AccurateJob is closing")
            if not crashed:
                break
        raise BuiltinError("The built-in model didn't start; see output/logs/builtin_model.log. This computer may be short of memory")

    def _begin(self, path: Path, role: str, root: Path, file: Path, context: int) -> _Running:
        from .local_models import _child_env, signals_wait
        with socket.socket() as s:
            s.bind(("127.0.0.1", 0))
            port = s.getsockname()[1]
        key = secrets.token_urlsafe(32)
        command = [str(path), "--model", str(file), "--alias", file.stem, "--host", "127.0.0.1", "--port", str(port), "--offline", "--no-slots",
                   "--parallel", "1", "--ctx-size", str(context), "--sleep-idle-seconds", str(IDLE_SECONDS)]
        command += (["--embeddings", "--pooling", "mean", "--batch-size", str(context), "--ubatch-size", str(context)] if role == "embed"
                    else ["--reasoning", "off"])
        logs = root / "output/logs"
        logs.mkdir(parents=True, exist_ok=True)
        with self._start, signals_wait():
            if self._closed:
                raise BuiltinError("AccurateJob is closing")
            with (logs / "builtin_model.log").open("wb" if not self._programs else "ab") as fh:
                try:
                    proc = subprocess.Popen(command, env={**_child_env(), "LLAMA_API_KEY": key}, stdin=subprocess.DEVNULL, stdout=fh, stderr=fh, cwd=root)
                except OSError as exc:
                    raise BuiltinError(f"The built-in model program can't be started ({type(exc).__name__})") from None
            self._programs.append(proc)
        log.info("Built-in model: starting %s", file.stem)
        return _Running(proc, port, key, file, context)

    def _stop(self, now: _Running | None) -> None:
        from .local_models import end_programs, signals_wait
        if now is None:
            return
        with self._start, signals_wait():
            if not end_programs([now.proc]) and now.proc in self._programs:
                self._programs.remove(now.proc)

    def stop(self) -> int:
        """Ends what was started; the next text would start it again. Returns how many are still there."""
        with self._start:
            self._programs.terminate()
            return len(self._programs)

    def end(self) -> int:
        """AccurateJob is closing: nothing new starts after this."""
        self._closed = True
        return self.stop()

    def reopen(self) -> None:
        self._closed = False


_servers: Servers | None = None
_making = threading.Lock()


def servers() -> Servers:
    global _servers
    with _making:
        if _servers is None:
            _servers = Servers()
            atexit.register(_servers.end)
        return _servers


class BuiltinAPI:
    """What OllamaAPI offers the rest of the program, for the built-in models."""

    def __init__(self, root: Path):
        self.root = root

    def require_model(self, model: str) -> Path:
        """The file of this model. Raises when it isn't downloaded, or when this installation can't run it."""
        from .builtin_models import find, label
        if program(self.root) is None:
            raise BuiltinError("The built-in model program isn't part of this installation")
        file = find(self.root, model)
        if file is None:
            raise NotInstalled(f"The built-in model {label(model)} isn't downloaded")
        return file

    require_local = require_model

    def chat(self, model: str, system: str, prompt: str, schema: dict | None = None, temperature: float = 0.3, *, max_tokens: int | None = None) -> str:
        payload: dict[str, Any] = {"messages": [{"role": "system", "content": system}, {"role": "user", "content": prompt}],
                                   "temperature": temperature, "top_k": 20, "top_p": 0.95, "min_p": 0.0}      # as Ollama runs Qwen3
        if max_tokens is not None:
            payload["max_tokens"] = max_tokens
        if schema is not None:
            payload["response_format"] = {"type": "json_schema", "json_schema": {"name": "answer", "schema": schema}}
        data = servers().ask("chat", self.root, self.require_model(model), context_size(system, prompt), "/v1/chat/completions", payload,
                             600 if (max_tokens or 0) > 1024 else 300)
        choice = (data.get("choices") or [{}])[0]
        text = (choice.get("message") or {}).get("content")
        if choice.get("finish_reason") == "length":
            raise UnusableReply(f"{model} was cut off at its limit")
        if not isinstance(text, str):
            raise UnusableReply(f"{model} returned no text")
        text = re.sub(r"\A\s*<think>.*?</think>", "", text, flags=re.S).strip()
        if not text or text.startswith("<think>"):
            raise UnusableReply(f"{model} returned no answer")
        return text

    def embed(self, model: str, texts: list[str]) -> list[list[float]]:
        data = servers().ask("embed", self.root, self.require_model(model), EMBED_TOKENS, "/v1/embeddings", {"input": texts}, 180)
        rows = data.get("data")
        if not isinstance(rows, list) or len(rows) != len(texts):
            raise BuiltinError("The built-in model returned no vectors")
        try:
            return [r["embedding"] for r in sorted(rows, key=lambda r: r["index"])]
        except (KeyError, TypeError):
            raise BuiltinError("The built-in model returned no vectors") from None

