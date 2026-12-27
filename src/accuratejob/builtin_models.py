"""The built-in local models: which files, where they come from, downloading them, and checking that they work.

  MODELS      the two that write and score; EMBED makes the numbers for semantic match. Name, size and SHA-256 are fixed here, so a file
              that differs in a single byte is never used, whoever sent it
  download()  Hugging Face first, ModelScope when that doesn't answer. What has arrived stays, and the next try goes on from there
  self_check  a small sum in a fixed form and three short texts, through the same way a run uses
  status()    what is on this computer, for the interface

Nothing here starts by itself: a download begins with a click.
"""
from __future__ import annotations

import errno
import hashlib
import logging
import math
import re
import shutil
import threading
import time
from pathlib import Path
from typing import Any, Callable
from urllib.error import HTTPError
from urllib.request import HTTPSHandler, Request, build_opener

from . import builtin_server, cancel
from .ollama_api import OllamaError
from .privacy import error_text

log = logging.getLogger(__name__)

_HF, _MS = "https://huggingface.co/{}/resolve/{}/{}", "https://modelscope.cn/models/{}/resolve/master/{}"


def _file(repo: str, revision: str, name: str, size: int, sha256: str, **more: Any) -> dict[str, Any]:
    return {"file": name, "size": size, "sha256": sha256, "urls": [_HF.format(repo, revision, name), _MS.format(repo, name)], **more}


# All three under Apache 2.0, by Alibaba (Qwen) and Nomic. memory_gb is what the computer should have in all, not what the model takes.
MODELS: dict[str, dict[str, Any]] = {
    "qwen3-4b": _file("unsloth/Qwen3-4B-Instruct-2507-GGUF", "a06e946bb6b655725eafa393f4a9745d460374c9", "Qwen3-4B-Instruct-2507-Q4_K_M.gguf",
                      2_497_281_120, "3605803b982cb64aead44f6c1b2ae36e3acdb41d8e46c8a94c6533bc4c67e597", label="Qwen3 4B",
                      text="Qwen3 4B: more efficient, faster to download (recommended)", memory_gb=8),
    "qwen3-8b": _file("Qwen/Qwen3-8B-GGUF", "7c41481f57cb95916b40956ab2f0b139b296d974", "Qwen3-8B-Q4_K_M.gguf",
                      5_027_783_488, "d98cdcbd03e17ce47681435b5150e34c1417f50b5c0019dd560e4882c5745785", label="Qwen3 8B",
                      text="Qwen3 8B: more accurate, larger, needs more memory", memory_gb=16),
}
EMBED_NAME = "nomic-embed-text"
EMBED = _file("nomic-ai/nomic-embed-text-v1.5-GGUF", "0188c9bf409793f810680a5a431e7b899c46104c", "nomic-embed-text-v1.5.f16.gguf",
              274_290_560, "f7af6f66802f4df86eda10fe9bbcfc75c39562bed48ef6ace719a251cf1c2fdb", label=EMBED_NAME)
RECOMMENDED = "qwen3-4b"
CHUNK, SPARE = 1 << 20, 10**9       # 1 GB stays free on the disk
TRIES = 6                           # in a row without a single new byte
_one = threading.Lock()


class DownloadError(OllamaError):
    pass


def folder(root: Path) -> Path:
    return root / ".runtime/builtin"


def _item(model: str) -> dict[str, Any] | None:
    return EMBED if model == EMBED_NAME else MODELS.get(model)


def label(model: str) -> str:
    return (_item(model) or {"label": model})["label"]


def _size(path: Path) -> int:
    try:
        return path.stat().st_size
    except OSError:
        return 0


def _part(root: Path, item: dict[str, Any]) -> Path:
    return folder(root) / (item["file"] + ".part")


def find(root: Path, model: str) -> Path | None:
    """The finished file. It gets its name only after its SHA-256 was right, so the size is enough here."""
    item = _item(model)
    path = folder(root) / item["file"] if item else None
    return path if path and _size(path) == item["size"] else None


# ---------------------------------------------------------------- download
def _opener():
    from .ats import ssl_context
    return build_opener(HTTPSHandler(context=ssl_context()))


def _gb(n: float) -> str:
    return f"{n / 1e9:.1f} GB"


def _receive(opener, url: str, part: Path, item: dict[str, Any], progress: Callable[[int], None]) -> None:
    """Adds to the part what is still missing. Raises OSError when the connection breaks; what came until then stays."""
    from .ats import USER_AGENT
    have = _size(part)
    headers = {"User-Agent": USER_AGENT, "Accept-Encoding": "identity"} | ({"Range": f"bytes={have}-"} if have else {})
    with opener.open(Request(url, headers=headers), timeout=30) as resp:
        if have and resp.status == 206:
            where = re.fullmatch(r"bytes (\d+)-\d+/(\d+)", resp.headers.get("Content-Range") or "")
            if not where or (int(where[1]), int(where[2])) != (have, item["size"]):
                raise ConnectionError("another part of the file than the one asked for")
        else:                                                 # the whole file, also when only the rest was asked for
            if resp.headers.get("Content-Length") not in (None, str(item["size"])):
                raise ConnectionError("not the expected file")         # for example the sign-in page of a Wi-Fi
            have = 0
        with part.open("ab" if have else "wb") as out:
            while chunk := resp.read(CHUNK):
                out.write(chunk)
                have += len(chunk)
                if have > item["size"]:
                    raise ConnectionError("more than the expected file")
                progress(have)
                cancel.check()
    if have < item["size"]:
        raise ConnectionError("the connection ended early")


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as f:
        while chunk := f.read(CHUNK * 8):
            digest.update(chunk)
            cancel.check()
    return digest.hexdigest()


def _fetch(root: Path, item: dict[str, Any], opener, progress: Callable[[str, int], None], say: Callable[[str], None]) -> None:
    part, target = _part(root, item), folder(root) / item["file"]
    quiet = source = wrong = 0
    while True:
        cancel.check()
        have = _size(part)
        if have > item["size"]:
            part.unlink()
            have = 0
        if have < item["size"]:
            url = item["urls"][source % len(item["urls"])]
            where = "Hugging Face" if "huggingface" in url else "ModelScope"
            say(f"{item['label']}: " + (f"going on at {_gb(have)}, from {where}" if have else f"downloading {_gb(item['size'])} from {where}"))
            try:
                _receive(opener, url, part, item, lambda n: progress("download", n))
            except OSError as exc:                            # URLError, a timeout and a broken connection are all of this kind
                if exc.errno == errno.ENOSPC:
                    raise DownloadError("The disk is full. Free some space, then try again: what is downloaded stays") from None
                quiet = 0 if _size(part) > have else quiet + 1
                source += 1
                why = f"HTTP {exc.code}" if isinstance(exc, HTTPError) else error_text(exc)
                log.warning("Download of %s from %s stopped: %s", item["label"], where, why)
                if quiet >= TRIES:
                    raise DownloadError("No connection to Hugging Face or ModelScope. Check the internet connection or the proxy, then try again: "
                                        "what is downloaded stays") from None
                cancel.sleep(min(2 ** quiet, 15))
                continue
        say(f"{item['label']}: checking the file")
        progress("check", item["size"])
        if _sha256(part) == item["sha256"]:
            part.replace(target)
            return
        part.unlink()                                         # broken somewhere, and nobody can say where
        wrong, source = wrong + 1, source + 1
        say(f"{item['label']}: the file isn't the published one, so it was deleted")
        if wrong > 1:
            raise DownloadError(f"{item['label']} doesn't match its published SHA-256, twice. Nothing was installed. Try again later")


def download(root: Path, model: str, progress: Callable[[str, int, int], None] | None = None, say: Callable[[str], None] | None = None, opener=None) -> None:
    """The model and the embedding model, each only when it is missing. progress(stage, bytes there, bytes in all), counted over both."""
    if model not in MODELS:
        raise DownloadError(f"There is no built-in model called {model}")
    items = {model: MODELS[model], EMBED_NAME: EMBED}
    total = sum(i["size"] for i in items.values())
    say, progress = say or log.info, progress or (lambda *_: None)
    if not _one.acquire(blocking=False):
        raise DownloadError("A model is already being downloaded")
    try:
        folder(root).mkdir(parents=True, exist_ok=True)
        waiting = [i for n, i in items.items() if not find(root, n)]
        need = sum(i["size"] - min(_size(_part(root, i)), i["size"]) for i in waiting) + SPARE
        free = shutil.disk_usage(folder(root)).free
        if waiting and free < need:
            raise DownloadError(f"Not enough free disk space: {_gb(need)} needed, {_gb(free)} free")
        opener, before = opener or _opener(), 0
        for name, item in items.items():
            if not find(root, name):
                _fetch(root, item, opener, lambda stage, n, before=before: progress(stage, before + n, total), say)
            before += item["size"]
            progress("download", before, total)
    finally:
        _one.release()


# ---------------------------------------------------------------- does it work
_SUM = {"type": "object", "properties": {"sum": {"type": "integer"}}, "required": ["sum"]}


def self_check(root: Path, model: str) -> float:
    """Asks both models something with a known answer, the way a run does. Returns the seconds it took, loading included; raises when it is wrong."""
    api, begin = builtin_server.BuiltinAPI(root), time.monotonic()
    said = api.chat(model, "You add numbers and answer in JSON.", 'What is 17 + 25? Answer as {"sum": number}.', _SUM, 0.0, max_tokens=64)
    if not re.fullmatch(r'\{\s*"sum"\s*:\s*42\s*\}', said):
        raise builtin_server.BuiltinError(f"{label(model)} gave a wrong answer in the self-check, so it isn't used")
    a, b, c = api.embed(EMBED_NAME, ["Data analyst who writes SQL", "Analyzing data with SQL queries", "Baker of bread and cakes"])

    def near(x: list[float], y: list[float]) -> float:
        return sum(p * q for p, q in zip(x, y, strict=True)) / (math.hypot(*x) * math.hypot(*y) or 1)
    if not near(a, b) > near(a, c):
        raise builtin_server.BuiltinError("The embedding model gave a wrong answer in the self-check, so it isn't used")
    return time.monotonic() - begin


# ---------------------------------------------------------------- what is here
def status(root: Path, memory_gb: float | None = None) -> dict[str, Any]:
    used, rows = builtin_server.servers().running(), []
    for name, item in MODELS.items():
        mine = max(_size(folder(root) / item["file"]), _size(_part(root, item)))
        shared = max(_size(folder(root) / EMBED["file"]), _size(_part(root, EMBED)))
        rows.append({"model": name, "label": item["label"], "text": item["text"], "recommended": name == RECOMMENDED, "memory_gb": item["memory_gb"],
                     "size": item["size"] + EMBED["size"], "got": mine + shared if mine else 0,
                     "ready": bool(find(root, name) and find(root, EMBED_NAME)), "loaded": item["file"] in used,
                     "tight": memory_gb is not None and memory_gb < 0.9 * item["memory_gb"]})       # a "16 GB" computer reports a little less
    return {"supported": builtin_server.program(root) is not None, "models": rows}


def remove(root: Path, model: str) -> int:
    """Deletes the files of one model, also a part of a download. The embedding model goes with the last one. Returns the bytes that are free again."""
    if model not in MODELS:
        raise DownloadError(f"There is no built-in model called {model}")
    if not _one.acquire(blocking=False):
        raise DownloadError("A model is being downloaded; stop that first")
    try:
        builtin_server.servers().stop()
        others = [n for n in MODELS if n != model and find(root, n)]
        gone = 0
        for item in [MODELS[model], *([] if others else [EMBED])]:
            for path in (folder(root) / item["file"], _part(root, item)):
                gone += _size(path)
                path.unlink(missing_ok=True)
        return gone
    finally:
        _one.release()
