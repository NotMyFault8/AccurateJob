"""Local model setup: what this computer can run, what is already on it, and installs / downloads you start yourself.

A local model keeps your materials on this machine and costs nothing per call, so it is the default; rules are only the fallback.

  machine()         memory, disk, chip: enough to suggest a model size
  OPTIONS           model sizes for Ollama, the recommended 4B first. The macOS app has its own (builtin_models) and needs no Ollama
  recommend()       qwen3:4b-instruct, or the smallest option when this computer's memory or free disk is short
  tight_now()       what to say when the chosen size fits the computer, but other programs hold the memory at the moment
  detect()          Ollama (program, server, installed models) and other local servers that speak the OpenAI API
                    (LM Studio, llama.cpp, Jan, vLLM), probed on this machine only (loopback)
  pull()            download a model through your own Ollama (/api/pull), with progress
  install_ollama()  download the Ollama program from its official GitHub releases into .runtime/, checked against
                    the release's sha256sum.txt; no administrator rights, nothing outside this app's folder
  set_local_model() write your choice into the settings file as local_model (comments and other lines stay)

Nothing here runs by itself: every probe, download and install starts from a button or a command.
"""
from __future__ import annotations

import hashlib
import json
import logging
import os
import platform
import re
import shutil
import signal
import subprocess
import tarfile
import threading
import time
from contextlib import contextmanager
from pathlib import Path
from typing import Any, Callable
from urllib.error import HTTPError, URLError
from urllib.parse import urlsplit
from urllib.request import Request, build_opener

import yaml

from . import cancel
from .config import parse_yaml
from .ollama_api import NotInstalled, NotLocal, OllamaAPI, OllamaError, chat_ollama_host, embedding_ollama_host, is_loopback, local_opener, not_local_reason, same_host, shown
from .privacy import error_text

logger = logging.getLogger(__name__)

# Sizes are what Ollama's library lists for these tags (approximate); the real size shows while downloading.
OPTIONS: list[dict[str, Any]] = [
    {"model": "qwen3:4b-instruct", "label": "4B · 4-bit", "download_gb": 2.5, "min_ram_gb": 6, "loaded_gb": 4,
     "quality": "Recommended. More efficient, faster to download"},
    {"model": "qwen3:8b", "label": "8B · 4-bit", "download_gb": 5.2, "min_ram_gb": 10, "loaded_gb": 6.5,
     "quality": "More accurate, larger, needs more memory"},
    {"model": "qwen3:8b-q8_0", "label": "8B · 8-bit", "download_gb": 8.9, "min_ram_gb": 16, "loaded_gb": 10,
     "quality": "8B, slightly more precise, at nearly twice the size"},
    {"model": "qwen3:1.7b", "label": "1.7B · 4-bit", "download_gb": 1.4, "min_ram_gb": 0, "loaded_gb": 2.5,
     "quality": "Lowest quality, for older machines. Still private and free"},
]
RECOMMENDED = {"qwen3:4b-instruct", "qwen3:8b", "qwen3:8b-q8_0"}
OTHER_MODEL_NOTICE = ("AccurateJob recommends Qwen3 4B or 8B. You can use any other local model, but the quality of its scores, checks "
                      "and writing is not guaranteed: read every draft with extra care.")
EMBED_MODEL = {"model": "nomic-embed-text", "download_gb": 0.3}

# Other programs that run models locally and answer the OpenAI chat API (/v1/models, /v1/chat/completions)
LOCAL_SERVERS = [("LM Studio", "http://127.0.0.1:1234"), ("llama.cpp", "http://127.0.0.1:8080"),
                 ("Jan", "http://127.0.0.1:1337"), ("vLLM", "http://127.0.0.1:8000")]

RELEASES = "https://api.github.com/repos/ollama/ollama/releases/latest"


class SetupError(RuntimeError):
    for_user = True                   # shown as written, without a traceback


# ---------------------------------------------------------------- this machine
def _ram_bytes() -> int | None:
    try:
        return int(os.sysconf("SC_PAGE_SIZE")) * int(os.sysconf("SC_PHYS_PAGES"))
    except (ValueError, OSError, AttributeError):
        pass
    if platform.system() == "Darwin":
        try:
            return int(subprocess.run(["sysctl", "-n", "hw.memsize"], capture_output=True, text=True, timeout=5).stdout.strip())
        except (OSError, ValueError, subprocess.SubprocessError):
            pass
    return None


def _free_from_vm_stat(text: str) -> int | None:
    """macOS: pages that programs can have at once, cached files included, as Activity Monitor counts them."""
    size = re.search(r"page size of (\d+) bytes", text)
    pages = dict(re.findall(r"^Pages (free|inactive|speculative|purgeable):\s+(\d+)\.", text, re.M))
    return int(size[1]) * sum(map(int, pages.values())) if size and "free" in pages else None


def _free_ram_bytes() -> int | None:
    """Memory that a program started now could get. None when the system doesn't say."""
    try:
        if platform.system() == "Darwin":
            return _free_from_vm_stat(subprocess.run(["vm_stat"], capture_output=True, text=True, timeout=5, env=_child_env()).stdout)
        found = re.search(r"^MemAvailable:\s+(\d+) kB", Path("/proc/meminfo").read_text(), re.M)
        return int(found[1]) * 1024 if found else None
    except (OSError, ValueError, subprocess.SubprocessError):
        return None


def machine(home: Path | None = None) -> dict[str, Any]:
    ram, unused = _ram_bytes(), _free_ram_bytes()
    system, arch = platform.system(), platform.machine().lower()
    try:
        free = shutil.disk_usage(home or Path.home()).free
    except OSError:
        free = None
    return {"system": system, "arch": arch, "cpus": os.cpu_count(),
            "ram_gb": round(ram / 2**30, 1) if ram else None,
            "free_ram_gb": round(unused / 2**30, 1) if unused is not None else None,
            "free_disk_gb": round(free / 2**30, 1) if free is not None else None,
            "apple_silicon": system == "Darwin" and arch in {"arm64", "aarch64"}}


def _fits(ram: float | None, opt: dict[str, Any]) -> bool:
    """A "16 GB" computer reports 15.5–16 GB of usable memory, so allow 10% below the nominal size."""
    return ram is None or ram >= 0.9 * opt["min_ram_gb"]


def recommend(info: dict[str, Any], options: list[dict[str, Any]] | None = None) -> dict[str, Any]:
    """The first option that fits: memory first, then free disk (model + embeddings + 1 GB to spare)."""
    options = options or OPTIONS
    ram, disk = info.get("ram_gb"), info.get("free_disk_gb")
    for opt in options:
        if not _fits(ram, opt):
            continue
        if disk is not None and disk < opt["download_gb"] + EMBED_MODEL["download_gb"] + 1:
            continue
        return opt
    return options[-1]


def tight_now(info: dict[str, Any], model: str) -> str:
    """The size is chosen by the memory this computer has, not by what happens to be free: that changes by the minute. But say so when it is short."""
    opt, free = next((o for o in OPTIONS if o["model"] == model), None), info.get("free_ram_gb")
    if opt is None or free is None or free >= opt["loaded_gb"]:
        return ""
    return (f"{model} takes about {opt['loaded_gb']} GB of memory while it works, and {free} GB is free now. Close other programs before a run, or choose a smaller size. "
            "If the model is loaded already, ignore this.")


def options_for(info: dict[str, Any]) -> list[dict[str, Any]]:
    best = recommend(info)["model"]
    ram = info.get("ram_gb")
    return [{**o, "fits": _fits(ram, o), "recommended": o["model"] == best, "guaranteed": o["model"] in RECOMMENDED} for o in OPTIONS]


# ---------------------------------------------------------------- what is already here
def _get_json(url: str, timeout: float, opener=None) -> Any:
    opener = opener or local_opener()
    with opener.open(Request(url, headers={"Accept": "application/json"}), timeout=timeout) as resp:
        return json.load(resp)


def ollama_binary(root: Path) -> str | None:
    for p in (root / ".runtime" / "ollama", Path("/Applications/Ollama.app/Contents/Resources/ollama"),
              Path.home() / "Applications/Ollama.app/Contents/Resources/ollama"):
        if p.exists():
            return str(p)
    return shutil.which("ollama")


def ollama_up(host: str, timeout: float = 2) -> bool:
    try:
        OllamaAPI(host).request("/api/tags", timeout=timeout)
        return True
    except Exception:
        return False


# What a program needs to run, and nothing else: your keys and tokens stay out of Ollama's environment and of whatever it logs
_ENV = re.compile(r"PATH|HOME|USER|LOGNAME|SHELL|LANG|LANGUAGE|LC_\w+|TZ|TMPDIR|TMP|TEMP|SYSTEMROOT|WINDIR|SYSTEMDRIVE|COMSPEC|PATHEXT|APPDATA|LOCALAPPDATA|PROGRAMDATA|"
                  r"PROGRAMFILES.*|USERPROFILE|LD_LIBRARY_PATH|DYLD_\w+|XDG_\w+|SSL_CERT_(?:FILE|DIR)|(?:CUDA|NVIDIA|HSA|ROCR|HIP|GPU|GGML|OLLAMA|VK|OMP)_\w+", re.I)
_PROXY = re.compile(r"(?:https?|all|no)_proxy", re.I)
_SECRET = re.compile(r"key|token|secret|passw|credential|auth", re.I)


def _child_env() -> dict[str, str]:
    env = {k: v for k, v in os.environ.items() if _ENV.fullmatch(k) and not _SECRET.search(k)}
    # model downloads may need the proxy; its user name and password are left out
    env |= {k: re.sub(r"(^|//)[^/@]*@", r"\1", v) for k, v in os.environ.items() if _PROXY.fullmatch(k)}
    return env


def serve_ollama(root: Path, host: str = "http://localhost:11434", log: Path | None = None) -> subprocess.Popen | None:
    """Start an installed Ollama: the copy in .runtime/ (its models in .runtime/models), otherwise the one installed on
    this computer, with its usual model folder. Only on a loopback address. None when there is no program to start."""
    if not is_loopback(host):
        return None
    own = root / ".runtime" / "ollama"
    binary = str(own) if own.exists() else ollama_binary(root)
    if not binary:
        return None
    env = {**_child_env(), "OLLAMA_NO_CLOUD": "1", "OLLAMA_HOST": f"127.0.0.1:{urlsplit(host).port or 11434}"}
    if own.exists():
        env.update(HOME=str(root / ".runtime"), OLLAMA_MODELS=str(root / ".runtime" / "models"))
    log = log or root / "output" / "logs" / "ollama.log"
    log.parent.mkdir(parents=True, exist_ok=True)
    with log.open("ab") as fh:
        try:
            return subprocess.Popen([binary, "serve"], env=env, stdout=fh, stderr=fh, cwd=root)
        except OSError as exc:
            logger.warning("Ollama didn't start: %s", type(exc).__name__)       # the message could quote the environment
            return None


def ollama_hosts(settings) -> list[str]:
    """The addresses where the settings use Ollama: for the chat model, for the embeddings, or one for both."""
    hosts = [chat_ollama_host(settings)] if settings.get("llm.local.backend") == "ollama" else []
    if settings.get("embeddings.backend") == "ollama" and not any(same_host(h, embedding_ollama_host(settings)) for h in hosts):
        hosts.append(embedding_ollama_host(settings))
    return hosts


def end_programs(procs, wait: float = 5) -> list[subprocess.Popen]:
    """Stops programs started here and waits until they are gone, so none stays behind, not even as an entry in the process list.
    Trouble with one doesn't keep the others running. Returns those that are still there, for another try."""
    def attempt(what: Callable[[], Any]) -> bool:
        try:
            what()
            return True
        except subprocess.TimeoutExpired:
            return False
        except Exception as exc:                                  # its text may quote the environment
            logger.warning("Trouble stopping a model program: %s", type(exc).__name__)
            return False

    def gone(proc) -> bool:
        status: list[int | None] = [None]
        return attempt(lambda: status.append(proc.poll())) and status[-1] is not None
    left = [p for p in procs if not gone(p)]
    asked = [p for p in left if attempt(p.terminate)]
    end = time.monotonic() + wait                                 # one limit for all of them
    for p in asked:
        attempt(lambda: p.wait(max(0.0, end - time.monotonic())))
    left = [p for p in left if not gone(p)]
    killed = [p for p in left if attempt(p.kill)]
    end = time.monotonic() + wait
    for p in killed:
        attempt(lambda: p.wait(max(0.0, end - time.monotonic())))
    left = [p for p in left if not gone(p)]
    if left:
        logger.warning("%d model program(s) didn't end", len(left))
    return left


@contextmanager
def signals_wait():
    """Ctrl+C and SIGTERM are acted on after this block, not in it: a program that was just started is on its list first."""
    if threading.current_thread() is not threading.main_thread():      # Python handles signals in the main thread only
        yield
        return
    missed: list[int] = []
    before = {s: signal.getsignal(s) for s in (signal.SIGINT, signal.SIGTERM)}
    before = {s: h for s, h in before.items() if h is not None}         # None: not set by Python, and it couldn't be put back
    try:
        for s in before:
            signal.signal(s, lambda number, _: missed.append(number))
        yield
    finally:
        for s, handler in before.items():
            signal.signal(s, handler)
        for number in missed[:1]:
            signal.raise_signal(number)


class Started(list):
    """The Ollama programs this run started, stopped together."""
    def terminate(self) -> None:
        with signals_wait():
            self[:] = end_programs(self)


class Helpers:
    """Programs that are waited for, such as an unpacker or the nightly tuning. Each is on the list from the moment it runs, so neither a signal
    nor the end of the app leaves one behind; after end() no other starts."""
    def __init__(self) -> None:
        self._lock, self._programs, self._closed = threading.Lock(), Started(), False

    def run(self, command: list[str], timeout: float, env: dict[str, str], check: bool = False, capture: bool = False, **options) -> subprocess.CompletedProcess:
        out = subprocess.PIPE if capture else None
        proc = None
        try:
            with self._lock:
                if self._closed:
                    raise SetupError("AccurateJob is closing")
                with signals_wait():
                    proc = subprocess.Popen(command, env=env, stdout=out, stderr=out, **options)
                    self._programs.append(proc)
            said, errors = proc.communicate(timeout=timeout)
        finally:
            with self._lock, signals_wait():
                if proc is not None and not end_programs([proc]) and proc in self._programs:
                    self._programs.remove(proc)
        if check and proc.returncode:
            raise subprocess.CalledProcessError(proc.returncode, command)
        return subprocess.CompletedProcess(command, proc.returncode, said, errors)

    def end(self) -> None:
        self._closed = True
        with self._lock:
            self._programs.terminate()


def ensure_ollama(settings, log: Path | None = None, wait: float = 10, started: Started | None = None) -> Started | None:
    """When the settings use Ollama on this computer and it isn't answering, start the installed program and wait for it,
    once for each address. Returns what it started (the caller stops it), or None: not needed, nothing to start, or it didn't come up.
    With a list of your own in started, the programs are on it from the moment they run, also when a signal ends the wait."""
    started = Started() if started is None else started
    try:
        for host in ollama_hosts(settings):
            if not is_loopback(host) or ollama_up(host):
                continue
            with signals_wait():
                proc = serve_ollama(settings.root, host, log)
                if proc is not None:
                    started.append(proc)
            if proc is None:
                continue
            end = time.monotonic() + wait
            while time.monotonic() < end and proc.poll() is None:
                time.sleep(0.25)
                if ollama_up(host, 1):
                    break
            else:
                with signals_wait():
                    started.remove(proc)
                    started.extend(end_programs([proc]))
    except BaseException:
        started.terminate()
        raise
    return started or None


def _is_embedding(name: str, details: dict | None = None) -> bool:
    fam = " ".join(str(x) for x in ((details or {}).get("families") or [(details or {}).get("family", "")]))
    return bool(re.search(r"embed|bge|minilm|e5-", name, re.I) or re.search(r"bert", fam, re.I))


def detect(root: Path, host: str = "http://localhost:11434", opener=None, servers=LOCAL_SERVERS) -> dict[str, Any]:
    """Ollama and other local model servers on this machine. Only loopback addresses are probed, each with a short timeout."""
    out: dict[str, Any] = {"ollama": {"binary": ollama_binary(root), "host": host, "running": False, "models": []}, "servers": []}
    try:
        if reason := not_local_reason(host):
            raise NotLocal(reason)
        data = _get_json(host.rstrip("/") + "/api/tags", 2, opener)
        out["ollama"]["running"] = True
        for m in data.get("models", []):
            name = str(m.get("name") or m.get("model"))
            if m.get("remote_host") or m.get("remote_model") or not_local_reason(host, name):       # an Ollama cloud model
                continue
            details = m.get("details") or {}
            out["ollama"]["models"].append({
                "name": name, "size_gb": round(int(m.get("size") or 0) / 1e9, 1),
                "params": details.get("parameter_size", ""), "quant": details.get("quantization_level", ""),
                "chat": not _is_embedding(name, details)})
    except Exception as exc:                       # not running, or not Ollama
        out["ollama"]["error"] = error_text(exc)[:160]
    for name, url in servers:
        if not is_loopback(url):
            continue
        try:
            data = _get_json(url + "/v1/models", 0.6, opener)
        except Exception:
            continue
        ids = [str(m.get("id")) for m in (data.get("data") or []) if isinstance(m, dict) and m.get("id")]
        if ids:
            out["servers"].append({"name": name, "host": url, "models": [{"name": i, "chat": not _is_embedding(i)} for i in ids]})
    return out


# ---------------------------------------------------------------- download a model through Ollama
def _must_be_local(host: str, model: str) -> None:
    if not is_loopback(host):
        raise SetupError("The local model must run on this computer (localhost)")
    if not_local_reason(host, model):
        raise SetupError(f"{model} is an Ollama cloud model: it doesn't run on this computer, so it can't be the local model")


def missing(host: str, model: str) -> bool:
    """True when Ollama answers and doesn't have this model. When it doesn't answer nobody knows."""
    try:
        OllamaAPI(host).require_model(model)
    except NotInstalled:
        return True
    except (OllamaError, ValueError):
        pass
    return False


def pull(host: str, model: str, progress: Callable[[str, int | None, int | None], None] | None = None) -> None:
    """Stream Ollama's /api/pull: progress(status, completed bytes, total bytes) for each update. Stops at cancel.check()."""
    if not re.fullmatch(r"[\w.\-/]+(?::[\w.\-]+)?", model or ""):
        raise SetupError(f"Not a model name: {model!r}")
    _must_be_local(host, model)
    api = OllamaAPI(host)
    req = Request(api.host + "/api/pull", data=json.dumps({"model": model, "stream": True}).encode(),
                  headers={"Content-Type": "application/json"})
    try:
        with api.opener.open(req, timeout=120) as resp:
            for raw in resp:
                cancel.check()
                line = json.loads(raw.decode("utf-8") or "{}") if raw.strip() else {}
                if line.get("error"):
                    why = str(line["error"])
                    if "file does not exist" in why:
                        raise SetupError(f"There is no model called {model}. The names are on ollama.com/library")
                    if re.search(r"dial tcp|no such host|connection re|i/o timeout|proxyconnect", why):
                        raise SetupError(f"Ollama has no connection to its library, so {model} wasn't downloaded. Check the internet connection or the proxy, then try again")
                    raise SetupError(f"Ollama couldn't download {model}: {why}")
                if progress and line.get("status"):
                    progress(line["status"], line.get("completed"), line.get("total"))
                if line.get("status") == "success":
                    return
    except (OSError, ValueError) as exc:
        raise SetupError(f"Ollama at {shown(host)} didn't answer while downloading {model}: {error_text(exc)}") from None
    raise SetupError(f"The download of {model} stopped before it finished; try again")


# ---------------------------------------------------------------- install the Ollama program (user-started)
def _asset_patterns(system: str, arch: str) -> list[str]:
    arch = {"x86_64": "amd64", "amd64": "amd64", "aarch64": "arm64", "arm64": "arm64"}.get(arch, arch)
    if system == "Darwin":
        return [r"ollama-darwin\.tgz", r"Ollama-darwin\.zip"]
    if system == "Linux" and arch in {"amd64", "arm64"}:
        return [rf"ollama-linux-{arch}\.tgz", rf"ollama-linux-{arch}\.tar\.zst"]
    return []


def _download(url: str, dest: Path, opener, progress=None, size: int | None = None) -> str:
    h = hashlib.sha256()
    part = dest.with_suffix(dest.suffix + ".part")
    done = 0
    with opener.open(Request(url), timeout=60) as resp, part.open("wb") as f:
        total = size or int(resp.headers.get("Content-Length") or 0) or None
        while chunk := resp.read(1 << 20):
            cancel.check()
            f.write(chunk)
            h.update(chunk)
            done += len(chunk)
            if progress:
                progress("downloading", done, total)
    part.replace(dest)
    return h.hexdigest()


NO_GITHUB = "No connection to GitHub. Check the internet connection or the proxy, or install Ollama from ollama.com/download"


@contextmanager
def _reaching_github():
    try:
        yield
    except (URLError, TimeoutError, ConnectionError) as exc:
        raise SetupError(f"GitHub refused the download (HTTP {exc.code}). Try again later, or install Ollama from ollama.com/download"
                         if isinstance(exc, HTTPError) else NO_GITHUB) from None


def install_ollama(root: Path, opener=None, progress=None, system: str | None = None, arch: str | None = None, helpers: Helpers | None = None) -> dict[str, Any]:
    """Download the Ollama program from github.com/ollama/ollama (latest release), check its SHA-256 against the release's
    sha256sum.txt, unpack it into .runtime/ and link .runtime/ollama to it. The interface starts it from there."""
    system, arch, helpers = system or platform.system(), (arch or platform.machine()).lower(), helpers or Helpers()
    patterns = _asset_patterns(system, arch)
    if not patterns:
        raise SetupError(f"No automatic install for {system} {arch}: install Ollama from ollama.com, then detect again")
    opener = opener or build_opener()
    try:
        release = _get_json(RELEASES, 20, opener)
    except (URLError, TimeoutError, ConnectionError) as exc:
        if not isinstance(exc, HTTPError):
            raise SetupError(NO_GITHUB) from None                       # 403 and 429: too many anonymous questions from this address, for example in an office
        raise SetupError(f"GitHub refused to say which Ollama release is the latest (HTTP {exc.code}). Try again in an hour, "
                         "or install Ollama from ollama.com/download") from None
    assets = {a["name"]: a for a in release.get("assets", []) if isinstance(a, dict) and a.get("name")}
    found = [n for p in patterns for n in assets if re.fullmatch(p, n)]
    zstd = bool(shutil.which("tar") and shutil.which("zstd"))
    name = next((n for n in found if zstd or not n.endswith(".tar.zst")), None)     # decided before downloading
    if not name and found:
        raise SetupError("The latest Ollama release for this computer is a .tar.zst file and zstd isn't installed; "
                         "install zstd, or install Ollama from ollama.com")
    if not name or "sha256sum.txt" not in assets:
        raise SetupError("The latest Ollama release has no download for this computer; install Ollama from ollama.com")
    sums = {}
    with _reaching_github(), opener.open(Request(assets["sha256sum.txt"]["browser_download_url"]), timeout=30) as resp:
        for line in resp.read().decode("utf-8", "replace").splitlines():
            parts = line.split()
            if len(parts) == 2:
                sums[parts[1].lstrip("*").removeprefix("./")] = parts[0].lower()
    if name not in sums:
        raise SetupError(f"sha256sum.txt doesn't list {name}; not installing an unchecked file")
    rt = root / ".runtime"
    downloads = rt / "downloads"
    downloads.mkdir(parents=True, exist_ok=True)
    archive = downloads / name
    with _reaching_github():
        digest = _download(assets[name]["browser_download_url"], archive, opener, progress, assets[name].get("size"))
    if digest != sums[name]:
        archive.unlink(missing_ok=True)
        raise SetupError(f"{name} doesn't match its published SHA-256; deleted it, nothing installed")
    dist = rt / "ollama-dist"
    shutil.rmtree(dist, ignore_errors=True)
    dist.mkdir(parents=True)
    if name.endswith(".tgz"):
        with tarfile.open(archive) as tar:
            tar.extractall(dist, filter="data")
    elif name.endswith(".tar.zst"):
        helpers.run(["tar", "--zstd", "-xf", str(archive), "-C", str(dist), "--no-same-owner"], check=True, timeout=900, env=_child_env())
    elif system == "Darwin" and shutil.which("ditto"):
        helpers.run(["ditto", "-x", "-k", str(archive), str(dist)], check=True, timeout=600, env=_child_env())
    else:
        raise SetupError(f"Can't unpack {name} here; install Ollama from ollama.com")
    archive.unlink(missing_ok=True)
    binary = next((p for p in [dist / "bin" / "ollama", dist / "ollama", dist / "Ollama.app/Contents/Resources/ollama"] if p.is_file()), None)
    if binary is None:
        raise SetupError("The Ollama download has no program in the expected place; install Ollama from ollama.com")
    binary.chmod(binary.stat().st_mode | 0o111)
    link = rt / "ollama"
    if link.is_symlink() or link.exists():
        link.unlink()
    link.symlink_to(binary.relative_to(rt))
    return {"binary": str(link), "version": str(release.get("tag_name") or ""), "asset": name}


# ---------------------------------------------------------------- remember the choice
def set_local_model(text: str, choice: dict[str, Any]) -> str:
    """Settings text with local_model set to choice ({backend, model, host}); every other line and comment stays."""
    value = {k: str(choice[k]) for k in ("backend", "model", "host") if choice.get(k)}
    if value.get("backend") not in {"builtin", "ollama", "openai_local"} or not value.get("model"):
        raise SetupError("A local model needs a backend (builtin, ollama or openai_local) and a model name")
    if value["backend"] == "builtin":
        from .builtin_models import MODELS
        if value["model"] not in MODELS:
            raise SetupError(f"There is no built-in model called {value['model']}")
        value.pop("host", None)
    _must_be_local(value.get("host") or "http://localhost", value["model"])
    if value["backend"] == "openai_local" and choice.get("read_style") is True:
        value["read_style"] = True
    return _set_top(text, "local_model", value, "Your local model (System → Local model, or accuratejob setup-model). It replaces the local model of every profile")


def set_cloud_model(text: str, choice: dict[str, Any]) -> str:
    """Settings text with cloud_model set to choice ({backend, model?, escalate_model?}). The API key never goes in here."""
    from .llm import CLOUD
    value = {k: str(choice[k]).strip() for k in ("backend", "model", "escalate_model") if choice.get(k)}
    if value.get("backend") not in CLOUD:
        raise SetupError(f"Cloud writing needs one of: {', '.join(CLOUD)}")
    if any(re.match(r"sk-", v) for v in value.values()):
        raise SetupError("That looks like an API key, not a model name. Keys go in the .env file")
    return _set_top(text, "cloud_model", value, "Who writes in the cloud (System → Cloud writing, or accuratejob setup-cloud). Your API key stays in .env")


def in_braces(text: str, node: yaml.MappingNode, line: str) -> str:
    """The settings {} or {a: 1} with one more entry: nothing may follow the closing brace."""
    if not node.value:
        return text[:node.start_mark.index] + line + text[node.end_mark.index:]
    end = node.end_mark.index - 1
    return text[:end] + (" " if text[:end].rstrip().endswith(",") else ", ") + line + text[end:]


def _set_top(text: str, key: str, value: dict[str, Any], comment: str) -> str:
    flow = yaml.safe_dump(value, default_flow_style=True, sort_keys=False, width=10**6).strip()
    node = parse_yaml(text, "settings.yaml", yaml.compose) if text.strip() else None
    if isinstance(node, yaml.MappingNode):
        for k, v in node.value:
            if k.value == key:
                block = isinstance(v, yaml.MappingNode) and not v.flow_style and v.value    # ends at the next key's line
                return text[:k.start_mark.index] + f"{key}: " + flow + ("\n" if block else "") + text[v.end_mark.index:]
        if node.flow_style:
            return in_braces(text, node, f"{key}: {flow}")
    sep = "" if text.endswith("\n") or not text else "\n"
    return text + sep + f"\n# {comment}\n{key}: {flow}\n"


def guide_lines() -> list[str]:
    """Short how-to for the CLI; the interface shows the same steps."""
    return [
        "1. Install Ollama: https://ollama.com/download (or let AccurateJob install it: accuratejob setup-model --install-ollama)",
        "2. Download a model that fits your memory: accuratejob setup-model --pull recommended (or any tag from ollama.com/library)",
        "3. Already have models? accuratejob setup-model lists what Ollama, LM Studio, llama.cpp or Jan serve on this computer;",
        "   pick one with: accuratejob setup-model --use NAME [--server http://127.0.0.1:1234]",
        "4. Check it: accuratejob models --check",
    ]
