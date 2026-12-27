"""Interface backend: turns every layer of the pipeline (profile, collection, dedupe, scoring, tailoring, checks, queue, feedback, experiments, calibration, system)
into JSON. HTTP is only a thin shell (server.py); every function here can be called directly in tests.

Workspaces:
  main  config/settings.yaml          your real data (data/, output/)
  demo  samples/demo_settings.yaml    the fictional Alex Demo; profile and settings are read-only (tests depend on these files)
"""

from __future__ import annotations

import copy
import hashlib
import importlib.util
import json
import os
import platform
import re
import shutil
import sqlite3
import subprocess
import sys
import tempfile
import threading
import time
from datetime import date, datetime
from pathlib import Path
from typing import Any

import yaml

from ..config import PLACEHOLDERS, ROOT, Explained, Settings, _load_yaml, as_mapping, bank_items, check_profile, load_personal, load_profile, load_settings, parse_yaml, read_text, strip_template
from .. import cancel
from ..llm import CLOUD, cloud_key, cloud_missing
from ..privacy import as_written, error_text, has_secret, hide_settings, hide_values, redact, repeated_name, secret_in_comment
from ..local_models import Helpers
from ..model_profiles import apply_profile, availability, profiles
from ..tailoring.style import private_style
from ..updates import Updates
from .catalog import COMMON_QUESTIONS, QUESTION_TYPES, STORY_TAGS
from .tasks import TaskFailed, TaskManager

WORKSPACES = {
    "main": {"config": "config/settings.yaml", "label": "Main", "readonly": False},
    "demo": {"config": "samples/demo_settings.yaml", "label": "Demo (Alex Demo)", "readonly": True},
}
READABLE_SUFFIX = {".md", ".json", ".jsonl", ".csv", ".txt", ".log", ".yaml", ".yml"}
STATUSES = ["new", "filtered_out", "scored", "deferred", "tailored", "applied", "skipped", "interview", "rejected", "offer", "closed"]


class ApiError(Exception):
    for_user = True                   # its message is written for the person using the interface

    def __init__(self, message: str, status: int = 400):
        super().__init__(message)
        self.status = status


def _now() -> str:
    return datetime.now().isoformat(timespec="seconds")


def _yaml_dump(data: Any) -> str:
    return yaml.safe_dump(data, allow_unicode=True, sort_keys=False, width=100)


def _question_key(text: Any) -> str:
    return re.sub(r"\W+", " ", str(text or "")).strip().casefold()


def set_in_yaml(text: str, path: list[str], value: str) -> str:
    """Change one value in a settings file; everything else, comments included, stays as it is."""
    node = parse_yaml(text, "settings.yaml", yaml.compose) if text.strip() else None
    if node is None:
        node = yaml.MappingNode("tag:yaml.org,2002:map", [])
    for depth, key in enumerate(path):
        rest = value
        for k in reversed(path[depth + 1:]):
            rest = f"{{{k}: {rest}}}"
        child = next((v for k, v in node.value if k.value == key), None)
        if child is None:
            if depth == 0 and node.flow_style:
                from ..local_models import in_braces
                return in_braces(text, node, f"{key}: {rest}")
            if depth == 0:
                return text.rstrip("\n") + f"\n\n{key}: {rest}\n"
            if node.flow_style:
                pos = node.end_mark.index - 1
                prefix = ", " if node.value and not text[:pos].rstrip().endswith(",") else " "
                return text[:pos] + prefix + f"{key}: {rest}" + text[pos:]
            first = node.value[0][0].start_mark
            return text[:first.index] + f"{key}: {rest}\n" + " " * first.column + text[first.index:]
        start, end = child.start_mark.index, child.end_mark.index
        if depth == len(path) - 1:
            if not isinstance(child, yaml.ScalarNode):
                raise ApiError(f"{'.'.join(path)} must be a single value")
            return text[:start] + value + text[end:]
        if isinstance(child, yaml.ScalarNode) and child.tag == "tag:yaml.org,2002:null":
            return text[:start] + " " + rest + text[end:]
        if not isinstance(child, yaml.MappingNode):
            raise ApiError(f"{'.'.join(path[:depth + 1])} must be a mapping")
        node = child
    return text


def _day(value: Any, *, past: bool = False) -> str:
    try:
        day = date.fromisoformat(str(value))
    except ValueError:
        raise ApiError("Use a date like 2026-12-24") from None
    if past and day > date.today():
        raise ApiError("This date is in the future")
    return day.isoformat()


class App:
    def __init__(self, root: Path = ROOT, workspace: str = "main", probe_ollama: bool = True,
                 *, cli_settings: Settings | None = None, config: str | Path | None = None):
        """config: the settings file of --config; the main workspace reads and saves that one instead of config/settings.yaml."""
        self._cli_settings = cli_settings
        self._config = str(Path(config).resolve()) if config else ""
        self.root = root
        self.workspace = workspace if workspace in WORKSPACES else "main"
        self.probe_ollama = probe_ollama          # off in tests: don't connect to the local Ollama
        self.tasks = TaskManager(root / "output" / "ui_tasks.jsonl")
        self.tasks.scope = self.workspace
        self.ollama_procs: list[subprocess.Popen] = []
        self.helpers = Helpers()
        self.updates = Updates(root / "output" / "state" / "updates.json")
        self._ollama_lock = threading.Lock()      # starting one and noting it down is one step, so ending the app can't miss it
        self._ending = False
        from ..builtin_server import servers
        servers().reopen()

    # ------------------------------------------------------------------ workspaces
    @property
    def ws(self) -> dict[str, Any]:
        ws = WORKSPACES[self.workspace]
        return {**ws, "config": self._config} if self._config and self.workspace == "main" else ws

    @property
    def readonly(self) -> bool:
        return bool(self.ws["readonly"])

    def settings(self, profile: str | None = None) -> Settings:
        s = self._cli_settings or load_settings(self.root / self.ws["config"])
        if s.root != self.root:
            s = Settings(raw=s.raw, root=self.root)
        if self.readonly and not s.get("local_model") and (mine := self._builtin_of_main()):
            s = Settings(raw={**s.raw, "local_model": mine}, root=s.root)
        return apply_profile(s, profile) if profile else apply_profile(s, None)

    def _builtin_of_main(self) -> dict[str, str]:
        """The demo has settings of its own that nobody can change, so it uses the built-in model you set up in the main workspace."""
        try:
            mine = _load_yaml(self.root / (self._config or WORKSPACES["main"]["config"])).get("local_model") or {}
            return {"backend": "builtin", "model": str(mine["model"])} if mine.get("backend") == "builtin" else {}
        except (OSError, KeyError, AttributeError, ValueError, yaml.YAMLError):
            return {}                    # a broken settings file is reported in the main workspace

    def set_workspace(self, name: str) -> dict:
        if name not in WORKSPACES:
            raise ApiError(f"Unknown workspace {name}")
        if any(t["status"] in ("queued", "running") and t["kind"] != "builtin_model" for t in self.tasks.list()):     # a download may take a while
            raise ApiError("A task is running; switch workspace after it finishes", 409)
        self.workspace = self.tasks.scope = name
        return self.workspace_info()

    def workspace_info(self) -> dict:
        s = self.settings()
        return {"name": self.workspace, "label": self.ws["label"], "readonly": self.readonly, "person": self._person(s),
                "config": self.ws["config"], "data_dir": self._rel(s.data_dir), "output_dir": self._rel(s.output_dir),
                "workspaces": {k: v["label"] for k, v in WORKSPACES.items()}}

    def _person(self, s: Settings) -> str:
        """The name in the saved profile, for the menu; "" while there is none. The page asks every few seconds, so the file is read only when it changed."""
        path = s.data_dir / "profile.yaml"
        try:
            stamp = (str(path), path.stat().st_mtime_ns)
        except OSError:
            return ""
        if getattr(self, "_person_seen", (None, ""))[0] != stamp:
            try:
                basics = (parse_yaml(path.read_text(encoding="utf-8"), path.name) or {}).get("basics") or {}
                name = " ".join(x for x in (str(basics.get(k) or "").strip() for k in ("first_name", "last_name")) if x and x not in PLACEHOLDERS)
            except Exception:                # a broken file is reported by the profile page
                name = ""
            self._person_seen = (stamp, name[:60])
        return self._person_seen[1]

    def _rel(self, p: Path) -> str:
        try:
            return str(Path(p).resolve().relative_to(self.root.resolve()))
        except ValueError:
            return str(p)

    def _guard_write(self) -> None:
        if self.readonly:
            raise ApiError("The demo workspace's profile and config are read-only (tests depend on them). Switch to the “Main” workspace to edit.", 403)

    def _inside(self, path: Path, *bases: Path) -> Path:
        p = Path(path).resolve()
        for b in bases:
            try:
                p.relative_to(Path(b).resolve())
                return p
            except ValueError:
                continue
        raise ApiError("Path is outside the allowed folders", 403)

    def _backup_and_write(self, path: Path, text: str | bytes) -> str | None:
        self._guard_write()
        backup = None
        if path.exists():
            bdir = path.parent / ".backups"
            bdir.mkdir(parents=True, exist_ok=True)
            backup = bdir / f"{path.stem}.{datetime.now().strftime('%Y%m%dT%H%M%S%f')}{path.suffix}"
            shutil.copy2(path, backup)
        path.parent.mkdir(parents=True, exist_ok=True)
        with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as tmp:
            tmp.write(text if isinstance(text, bytes) else text.encode("utf-8"))
        try:
            Path(tmp.name).replace(path)
        finally:
            Path(tmp.name).unlink(missing_ok=True)
        return self._rel(backup) if backup else None

    def _settings_file(self) -> Path:
        return self.root / self.ws["config"]

    def _no_secrets(self, new: str) -> None:
        """Before anything is written: a key in the settings would be copied into every backup."""
        path = self._settings_file()
        if line := repeated_name(read_text(path) if path.exists() else ""):
            raise ApiError(f"Line {line} of the settings file repeats a name that is already there, so nothing was changed. Open the file yourself, remove one of the two, then save again")
        if line := repeated_name(new):
            raise ApiError(f"Line {line} repeats a name that is already there. Remove one of the two")
        for text, message in ((read_text(path) if path.exists() else "",
                               "There is an API key or password in the settings file, so nothing was changed. Open the file yourself, remove that line, put the key in the .env file, then save again"),
                              (new, "There is an API key or password in this file. Remove that line and put the key in the .env file")):
            try:
                data = yaml.safe_load(text)
            except Exception:                    # a broken file, or a value such as "!!int abc"
                data = None
            if has_secret(data) or has_secret(as_written(text)) or redact(text) != text or secret_in_comment(text) or data is None and hide_settings(text) != text:
                raise ApiError(message)

    def _save_settings(self, text: str, answer=None) -> dict[str, Any]:
        """The one way settings are saved, whichever page or command changes them. answer: what else the page shows, worked out from the new settings
        before anything is written, so an answer that can't be given leaves the file, its backups and the models in use as they were."""
        self._guard_write()
        self._no_secrets(text)
        with tempfile.NamedTemporaryFile("w", suffix=".yaml", delete=False, encoding="utf-8") as tmp:       # what is saved can be read again
            tmp.write(text)
        try:
            parse_yaml(text, "settings.yaml")
            new = apply_profile(load_settings(Path(tmp.name)), None)
        except Explained as exc:
            raise ApiError(f"Config validation failed: {exc}") from None
        finally:
            Path(tmp.name).unlink(missing_ok=True)
        try:
            more = answer(Settings(raw=new.raw, root=self.root)) if answer else {}
        except Explained as exc:
            raise ApiError(f"Nothing was saved: {exc}") from None
        path = self._settings_file()
        backup = self._backup_and_write(path, text)
        if self._cli_settings:                       # a command read them before this change
            self._cli_settings = load_settings(path)
        return {"saved": self._rel(path), "backup": backup, **more}

    # ------------------------------------------------------------------ overview
    def _db(self, s: Settings) -> sqlite3.Connection | None:
        if not s.db_path.exists():
            return None
        conn = sqlite3.connect(f"file:{s.db_path}?mode=ro", uri=True, timeout=5)
        conn.row_factory = sqlite3.Row
        return conn

    def status_counts(self, s: Settings) -> dict[str, int]:
        conn = self._db(s)
        if not conn:
            return {}
        try:
            return {r["status"]: r["c"] for r in conn.execute("SELECT status, COUNT(*) c FROM jobs GROUP BY status")}
        finally:
            conn.close()

    def checklist(self, s: Settings) -> list[dict[str, Any]]:
        from ..progress import checklist
        return checklist(s, self.ollama_status(s))

    def analysis(self) -> dict[str, Any]:
        from ..analysis import summary
        s = self.settings()
        if not s.db_path.exists():
            return {"scored": 0}
        from ..db import JobDB
        with JobDB(s.db_path) as db:
            return summary(db.conn)

    def overview(self) -> dict[str, Any]:
        from ..analysis import funnel
        s = self.settings()
        counts = self.status_counts(s)
        interviewed = 0
        if s.db_path.exists():
            from ..db import JobDB
            with JobDB(s.db_path) as db:          # reached an interview at any time, also when a rejection came later
                interviewed = db.ever("interview", "offer")
        runs = self.bronze_runs(limit=1)
        return {"workspace": self.workspace_info(), "checklist": self.checklist(s), "counts": counts, "funnel": funnel(counts, interviewed),
                "follow_ups": self.follow_ups(s), "queue": len(self.queue()["rows"]), "latest_bronze": runs[0] if runs else None,
                "builtin": self.builtin_model(s), "boards": len(self.ats_boards()["boards"]), "tasks": self.tasks.list(self.workspace)[:6],
                "schedule": self.schedule_status(), "active_profile": s.get("active_model_profile") or ""}

    # ------------------------------------------------------------------ system
    def ollama_status(self, s: Settings | None = None) -> dict[str, Any]:
        """The Ollama that runs the chat model and the one that makes the embeddings; usually the same. servers has one row for each address,
        the other fields sum them up: running = all of them answer, models = what the chat one has, missing = what any of them lacks."""
        s = s or self.settings()
        if s.get("llm.local.backend") == "builtin":
            return self._builtin_status(s)
        from ..ollama_api import chat_ollama_host, embedding_ollama_host, same_host
        chat, embed = chat_ollama_host(s), embedding_ollama_host(s)
        want_chat = [s.get("llm.local.model", "qwen3:4b-instruct")] if s.get("llm.local.backend") == "ollama" else []
        want_embed = [s.get("embeddings.model", "nomic-embed-text")] if s.get("embeddings.backend") == "ollama" else []
        if not want_embed or same_host(chat, embed):
            servers = [self._ollama_at(chat, want_chat + want_embed)]
        else:
            servers = [{**self._ollama_at(chat, want_chat), "use": "chat"}, {**self._ollama_at(embed, want_embed), "use": "embeddings"}]
        first, down = servers[0], [x for x in servers if not x["running"]]
        out = {"running": not down, "host": first["host"], "models": first["models"], "missing": [m for x in servers for m in x["missing"]], "servers": servers}
        if down:
            out.update(error=down[0]["error"], can_start=any(x["can_start"] for x in down))
        return {**out, "started_by_ui": any(p.poll() is None for p in self.ollama_procs)}

    def _builtin_status(self, s: Settings) -> dict[str, Any]:
        """The same for the built-in model. Its program starts with the first text, so it runs as soon as it can be started."""
        from .. import builtin_models as bm, builtin_server
        want = [str(s.get("llm.local.model") or ""), *([bm.EMBED_NAME] if s.get("embeddings.backend") == "builtin" else [])]
        there = builtin_server.program(self.root) is not None
        return {"running": there, "builtin": True, "host": "", "models": [m for m in want if bm.find(self.root, m)],
                "missing": [m for m in want if not bm.find(self.root, m)], "servers": [], "started_by_ui": False,
                "loaded": bool(builtin_server.servers().running()), "name": bm.label(want[0]),
                **({} if there else {"error": "The built-in model program isn't part of this installation", "can_start": False})}

    def _ollama_at(self, host: str, want: list[str]) -> dict[str, Any]:
        from .. import local_models as lm
        from ..ollama_api import NotLocal, OllamaAPI, has_model
        try:
            if reason := lm.not_local_reason(host):
                raise NotLocal(reason)
            if not self.probe_ollama:
                return {"running": False, "host": host, "models": [], "missing": want, "error": "Not probed", "can_start": False}
            data = OllamaAPI(host).request("/api/tags", timeout=2)
            names = sorted(str(m.get("name") or m.get("model")) for m in data.get("models", []))
            return {"running": True, "host": host, "models": names, "missing": [m for m in want if not has_model(names, m)]}
        except Exception as exc:
            return {"running": False, "host": lm.shown(host), "models": [], "missing": want, "error": error_text(exc)[:200],
                    "can_start": lm.is_loopback(host) and bool(lm.ollama_binary(self.root))}

    def start_ollama(self) -> dict[str, Any]:
        """Starts Ollama at each address that the settings use and that doesn't answer."""
        from .. import local_models as lm
        waiting = [x["host"] for x in self.ollama_status()["servers"] if not x["running"]]
        if not waiting:
            return self.ollama_status()
        started = False
        for host in waiting:
            with self._ollama_lock:
                if self._ending:
                    raise ApiError("AccurateJob is closing", 409)
                with lm.signals_wait():                  # a command may be told to end between the start and the note of it
                    if proc := lm.serve_ollama(self.root, host, self.root / "output/logs/ollama_ui.log"):
                        self.ollama_procs.append(proc)
                        started = True
        if not started:
            if lm.ollama_binary(self.root):
                raise ApiError("Ollama didn't start; see output/logs/ollama_ui.log", 500)
            raise ApiError("Ollama isn't installed on this computer: install it under System → Local model, or from ollama.com", 404)
        for _ in range(40):
            time.sleep(0.25)
            if self._ending or not self.ollama_procs:        # stopped again in the meantime
                break
            st = self.ollama_status()
            if st["running"]:
                return st
        if self._ending:
            raise ApiError("AccurateJob is closing", 409)
        return self.ollama_status()

    def _wake_ollama(self, s: Settings, task) -> None:
        """For a task that uses the local model: an installed Ollama that isn't running is started. The task goes on without it."""
        st = self.ollama_status(s) if self.probe_ollama else {"running": True}
        if not st["running"] and st.get("can_start"):
            task.logs.append("Starting Ollama…")
            try:
                task.logs.append("Ollama is running" if self.start_ollama().get("running") else
                                 "Ollama didn't start; see output/logs/ollama_ui.log")
            except ApiError as exc:
                task.logs.append(str(exc))

    # ------------------------------------------------------------------ local model setup (System → Local model)
    @staticmethod
    def _local_choice(s: Settings) -> dict[str, Any]:
        return {k: s.get(f"llm.local.{k}", "") for k in ("backend", "model", "host")}

    def builtin_model(self, s: Settings | None = None) -> dict[str, Any]:
        """The two models that come with the app: what is downloaded, which one is used, and the download that runs now."""
        from .. import builtin_models as bm, local_models as lm
        s, info = s or self.settings(), lm.machine(self.root)
        now = next((t for t in self.tasks.tasks.values() if t.kind == "builtin_model" and t.status in ("queued", "running")), None)
        return {**bm.status(self.root, info["ram_gb"]), "current": s.get("llm.local.model") if s.get("llm.local.backend") == "builtin" else "",
                "task": now.id if now else "", "free_disk_gb": info["free_disk_gb"], "readonly": self.readonly}

    def install_builtin(self, body: dict[str, Any]) -> dict[str, Any]:
        """One click: download (or go on with it), check the files, ask the model something, use it from now on."""
        from .. import builtin_models as bm, builtin_server
        self._guard_write()
        model = str(body.get("model") or bm.RECOMMENDED)
        if model not in bm.MODELS:
            raise ApiError(f"There is no built-in model called {model}")
        if builtin_server.program(self.root) is None:
            raise ApiError("The built-in model comes with the macOS app only. Here, use Ollama or LM Studio")
        if running := self.builtin_model()["task"]:
            return {"task": running}

        main = copy.copy(self)
        main.workspace = "main"                      # also when the demo is open by the time the download ends

        def job(task):
            seen: list[tuple[float, int]] = []

            def progress(stage, done, total):
                now = time.monotonic()
                seen.append((now, done))
                while now - seen[0][0] > 8:
                    seen.pop(0)
                span = now - seen[0][0]
                task.progress = {"stage": stage, "done": done, "total": total, "per_second": round((done - seen[0][1]) / span) if span > 1 else None}
            bm.download(self.root, model, progress, task.logs.append)
            task.progress = {**task.progress, "stage": "self_check"}
            task.logs.append("Self-check: starting the model and asking it something with a known answer…")
            seconds = bm.self_check(self.root, model)
            cancel.check()
            main.use_local_model({"backend": "builtin", "model": model})
            task.logs.append(f"{bm.label(model)} works ({seconds:.0f} s, loading included). From now on it needs no internet connection")
            return {"model": model, "seconds": round(seconds, 1)}
        return {"task": self.tasks.submit("builtin_model", f"Set up {bm.label(model)}", job, {"model": model}).id}

    def remove_builtin(self, body: dict[str, Any]) -> dict[str, Any]:
        """Deletes a downloaded model that isn't the one in use."""
        from .. import builtin_models as bm
        self._guard_write()
        model = str(body.get("model") or "")
        now = self.builtin_model()
        if model == now["current"]:
            raise ApiError("This model is in use. Choose another one first")
        if busy := self.tasks.busy():
            raise ApiError(f"A task may be using the model: {busy.title}. Try again when it has finished", 409)
        return {"freed": bm.remove(self.root, model)}

    def local_model(self) -> dict[str, Any]:
        """This machine, the model sizes that fit it, what is set now. Probes nothing but the configured Ollama."""
        from .. import local_models as lm
        s = self.settings()
        info = lm.machine(self.root)
        return {"machine": info, "options": lm.options_for(info), "tight": lm.tight_now(info, lm.recommend(info)["model"]), "embed_model": lm.EMBED_MODEL,
                "current": self._local_choice(s), "builtin": self.builtin_model(s),
                "chosen": s.get("local_model") or {}, "ollama": self.ollama_status(s),
                "binary": lm.ollama_binary(self.root), "can_install": bool(lm._asset_patterns(info["system"], info["arch"])),
                "other_notice": lm.OTHER_MODEL_NOTICE, "recommended": sorted(lm.RECOMMENDED), "readonly": self.readonly}

    def cloud_model(self, s: Settings | None = None) -> dict[str, Any]:
        """System → Cloud writing: the services, whether a key is set (never the key itself), what is chosen."""
        s = s or self.settings()
        return {"services": [{"backend": k, **v, "missing": cloud_missing(k)} for k, v in CLOUD.items()],
                "current": {k: v for k in ("backend", "model", "escalate_model") if isinstance(v := s.get(f"llm.cloud.{k}"), str)},
                "key_configured": cloud_missing(s.get("llm.cloud.backend") or "anthropic") != "key", "writing_tier": s.get("llm.writing_tier"),
                "writes_in_cloud": s.get("llm.writing_tier") == "cloud" and s.get("llm.cloud.backend", "none") != "none", "profile": s.get("active_model_profile") or "",
                "style_private": private_style(_load_yaml(s.data_dir / "style_profile.yaml")),
                "env_file": str(self.root / ".env"), "readonly": self.readonly}

    def use_cloud_model(self, body: dict[str, Any]) -> dict[str, Any]:
        from .. import local_models as lm
        self._guard_write()
        path = self._settings_file()
        try:
            text = lm.set_cloud_model(read_text(path) if path.exists() else "", body)
        except lm.SetupError as exc:
            raise ApiError(str(exc)) from exc
        return self._save_settings(text, lambda s: {k: v for k, v in self.cloud_model(s).items() if k in ("current", "writes_in_cloud", "profile")})

    def local_model_detect(self) -> dict[str, Any]:
        from .. import local_models as lm
        s = self.settings()
        host = lm.chat_ollama_host(s)
        if not self.probe_ollama:
            return {"ollama": {"binary": lm.ollama_binary(self.root), "host": host, "running": False, "models": [], "error": "Not probed"},
                    "servers": []}
        return {**lm.detect(self.root, host), "current": self._local_state(s)}

    def _local_state(self, s: Settings) -> dict[str, str]:
        """The local model of the settings: ready, down (nothing answers), elsewhere, or unidentified (it answers, but not where the model runs)."""
        from ..llm import LLMRouter
        be = LLMRouter(s).local
        if be.name == "none":
            return {"state": "none", "why": ""}
        ready, why = be.available(), be.not_local()
        return {"state": "ready" if ready else "elsewhere" if why else "unidentified" if be.unsure() else "down", "why": why or be.unsure()}

    def use_local_model(self, body: dict[str, Any]) -> dict[str, Any]:
        """Remember the model to use: local_model in the settings file (backed up first; other lines and comments stay)."""
        from .. import local_models as lm
        self._guard_write()
        path = self._settings_file()
        try:
            text = lm.set_local_model(read_text(path) if path.exists() else "",
                                      {"backend": body.get("backend") or "ollama", "model": str(body.get("model") or "").strip(),
                                       "host": body.get("host") or "", "read_style": body.get("read_style") is True})
        except lm.SetupError as exc:
            raise ApiError(str(exc)) from exc
        return self._save_settings(text, lambda s: {"current": self._local_choice(s)})

    def pull_local_model(self, body: dict[str, Any]) -> dict[str, Any]:
        """Download a model (and the embedding model) through Ollama, then use it. Starts the Ollama in .runtime/ if needed."""
        from .. import local_models as lm
        from ..ollama_api import has_model
        self._guard_write()
        model = str(body.get("model") or "").strip()
        if not model:
            raise ApiError("Choose a model to download")
        s = self.settings()
        chat, embed = lm.chat_ollama_host(s), lm.embedding_ollama_host(s)

        def job(task):
            if not self.ollama_status(s)["running"]:
                if not lm.ollama_binary(self.root):
                    raise TaskFailed("Ollama isn't running and isn't installed here: install it first (button above), or start your own Ollama")
                task.logs.append("Starting Ollama…")
                self.start_ollama()
            for name, host in [(model, chat)] + ([(lm.EMBED_MODEL["model"], embed)] if body.get("with_embeddings", True) else []):
                have = self._ollama_at(host, [])["models"]
                if has_model(have, name):
                    task.logs.append(f"{name} is already downloaded")
                    continue
                last = {"status": "", "pct": -10}

                def progress(status, done, total, name=name):
                    pct = int(100 * done / total) if done and total else None
                    if status != last["status"] or (pct is not None and pct >= last["pct"] + 10):
                        task.logs.append(f"{name}: {status}" + (f" {pct}% of {total / 1e9:.1f} GB" if pct is not None else ""))
                        last.update(status=status, pct=pct if pct is not None else last["pct"])
                task.logs.append(f"Downloading {name} through Ollama…")
                lm.pull(host, name, progress)
            if body.get("use", True):
                self.use_local_model({"backend": "ollama", "model": model, "host": chat})
                task.logs.append(f"Saved: the local model is now {model}")
            return {"model": model, "used": bool(body.get("use", True))}
        return {"task": self.tasks.submit("pull_model", f"Download {model}", job, {"model": model}).id}

    def install_ollama(self) -> dict[str, Any]:
        """Download the Ollama program from its official GitHub releases into .runtime/ (checked by SHA-256), then start it."""
        from .. import local_models as lm
        self._guard_write()

        def job(task):
            last = {"pct": -10}

            def progress(status, done, total):
                pct = int(100 * done / total) if done and total else None
                if pct is not None and pct >= last["pct"] + 10:
                    task.logs.append(f"Ollama download {pct}% of {total / 1e6:.0f} MB")
                    last["pct"] = pct
            task.logs.append("Downloading Ollama from github.com/ollama/ollama (latest release)…")
            res = lm.install_ollama(self.root, progress=progress, helpers=self.helpers)
            task.logs.append(f"Installed Ollama {res['version']} in .runtime/ (checked against sha256sum.txt); starting it…")
            st = self.start_ollama()
            task.logs.append("Ollama is running" if st.get("running") else "Installed, but it didn't start; see output/logs/ollama_ui.log")
            return {**res, "running": bool(st.get("running"))}
        return {"task": self.tasks.submit("install_ollama", "Install Ollama", job, {}).id}

    def stop_ollama(self) -> dict[str, Any]:
        if self._end_ollama():
            raise ApiError("Ollama didn't stop. Try again, or close it yourself", 500)
        return self.ollama_status()

    def _end_ollama(self) -> int:
        """Stops what this app started, and only that. Returns how many are still there; they stay on the list for another try."""
        from ..local_models import end_programs
        with self._ollama_lock:
            self.ollama_procs = end_programs(self.ollama_procs)
            return len(self.ollama_procs)

    def end(self) -> None:
        """The app is closing: nothing new is started, and what it started is stopped. A second call waits for the first and
        tries again what is still there."""
        self._ending = True
        from ..builtin_server import servers
        if servers().end():
            servers().end()
        if self._end_ollama():
            self._end_ollama()
        self.helpers.end()

    def schedule_status(self) -> dict[str, Any]:
        from ..local_models import _child_env
        from ..nightly import state_file
        label = "com.accuratejob.nightly"
        last = _load_json(state_file(self.settings())) or None
        if sys.platform != "darwin":
            return {"supported": False, "installed": False, "last": last}
        try:
            r = subprocess.run(["launchctl", "print", f"gui/{os.getuid()}/{label}"], capture_output=True, text=True, timeout=3, env=_child_env())
            installed = r.returncode == 0
        except Exception:
            installed = False
        return {"supported": True, "last": last, "installed": installed, "label": label, "time": "02:17",
                "install": "python scripts/schedule.py install", "remove": "python scripts/schedule.py remove"}

    def system(self) -> dict[str, Any]:
        s = self.settings()
        pkgs = {name: importlib.util.find_spec(mod) is not None for name, mod in
                (("pypdf", "pypdf"), ("anthropic", "anthropic"), ("dspy", "dspy"),
                 ("scikit-learn", "sklearn"), ("beautifulsoup4", "bs4"))}
        return {"python": sys.version.split()[0], "platform": platform.platform(), "root": str(self.root),
                "packages": pkgs, "cloud_keys": {c["key"]: bool(cloud_key(b)) for b, c in CLOUD.items()},
                "ollama": self.ollama_status(s), "schedule": self.schedule_status(),
                "profiles": {k: {"description": v.get("description", ""),
                                 "writing": (v.get("llm") or {}).get("writing_tier", ""),
                                 "chat": ((v.get("llm") or {}).get("local") or {}).get("model", "—"),
                                 "embeddings": (v.get("embeddings") or {}).get("backend", "")}
                             for k, v in profiles(s).items()},
                "active_profile": s.get("active_model_profile") or ""}

    def model_check(self) -> dict[str, Any]:
        s = self.settings()
        return {name: availability(s, name) for name in profiles(s)}

    # ------------------------------------------------------------------ architecture map
    def architecture(self) -> dict[str, Any]:
        s = self.settings()
        c = self.status_counts(s)
        runs = self.bronze_runs(limit=1)
        last = runs[0] if runs else {}
        boards = self.ats_boards()
        g = s.get
        total = sum(c.values())
        def n(*keys):
            return sum(c.get(k, 0) for k in keys)
        stages = [
            {"id": "discover", "group": "① Discover", "name": "Companies", "module": "directory.py · companies.json",
             "desc": "Your own companies and the company directory that comes with the program; job sites such as LinkedIn and Indeed are never asked",
             "config": {"directory": g("ats.directory", True), "own": len(g("ats.boards", []) or [])},
             "metric": f"{len(boards['boards'])} company boards"},
            {"id": "ats", "group": "① Discover", "name": "ATS direct", "module": "ats.py",
             "desc": "Public APIs of 9 ATSs + JSON-LD fallback", "config": {"enabled": g("ats.enabled")},
             "metric": f"Last run {last.get('raw_count', '—')} raw rows" if last else "Not running"},
            {"id": "bronze", "group": "① Discover", "name": "Bronze raw batches", "module": "bronze.py",
             "desc": "Raw responses + cleaned rows + SHA-256; every job traces back to its raw row",
             "config": {"output": self._rel(s.output_dir / "bronze")},
             "metric": f"{last.get('clean_count', '—')} usable / {last.get('rejected_count', '—')} quarantined" if last else "—"},
            {"id": "dedupe", "group": "① Discover", "name": "Cross-site dedupe", "module": "identity.py · db.py",
             "desc": "Strong IDs → conflicting evidence → content similarity → visit apply link → if still unsure, don't merge",
             "config": {"resolve_web": g("dedupe.resolve_web"), "window_days": g("dedupe.fuzzy_window_days")},
             "metric": f"{total} jobs in database"},
            {"id": "filter", "group": "② Match", "name": "Hard filters", "module": "filters.py · profile_rules.py",
             "desc": "Years, title exclusions, location and work-permit rules", "config": {"max_years": g("filters.max_years_required"),
                                                         "exclude": len(g("filters.title_exclude", []) or [])},
             "metric": f"{n('filtered_out')} filtered"},
            {"id": "score", "group": "② Match", "name": "Scoring", "module": "matching.py",
             "desc": "Skill coverage + embedding similarity + LLM rating → 1–5", "config": {"weights": g("matching.weights"),
                                                                 "focus": g("routing.focus_min_score", g("matching.min_score_to_tailor", 4)),
                                                                 "quick": g("routing.quick_min_score", 3)},
             "metric": f"{n('scored')} below cutoff"},
            {"id": "resume", "group": "③ Tailor", "name": "Resume bullet ordering", "module": "resume.py",
             "desc": "Reorders only, never rewords; experience stays chronological", "config": {}, "metric": "One resume.md per package"},
            {"id": "tailor", "group": "③ Tailor", "name": "Tiered tailoring", "module": "routing.py · tailoring/",
             "desc": "Focus prepares open questions; quick picks a resume first. Cover letters only when the form asks", "config": {
                 "min_retention": g("tailoring.min_retention"), "max_jobs": g("tailoring.max_jobs_per_night"),
                 "quick_max": g("routing.quick_max_per_night", 10),
                 "writing_tier": g("llm.writing_tier")}, "metric": f"{n('tailored', 'applied', 'interview', 'offer', 'rejected')} generated"},
            {"id": "checks", "group": "④ Self-check", "name": "Checks & rewrite", "module": "checks/",
             "desc": "Fact sources, retention, style similarity, clichés, length; failures are rewritten with feedback", "config": {"max_retries": g("tailoring.max_retries")},
             "metric": "Fail → flagged for review"},
            {"id": "queue", "group": "⑤ Morning", "name": "Review queue", "module": "report.py",
             "desc": "Report, answers, cover letter, resume order; you review, then submit with Simplify",
             "config": {"output": self._rel(s.output_dir / "queue")}, "metric": f"{n('tailored', 'deferred')} pending"},
            {"id": "learn", "group": "⑥ Feedback", "name": "Feedback & tuning", "module": "learn.py · optimize/dspy_tune.py",
             "desc": "Collect your edited finals → evaluation and prompt tuning", "config": {}, "metric": f"{n('applied', 'interview', 'offer', 'rejected')} applied"},
            {"id": "calibrate", "group": "⑦ Evaluate", "name": "Calibration & experiments", "module": "calibration.py · experiments.py",
             "desc": "Calibrate scoring with interview / rejection outcomes; model × min_retention comparison", "config": {},
             "metric": f"Interviews {n('interview', 'offer')} · Rejections {n('rejected')}"},
        ]
        edges = [["discover", "ats"], ["ats", "bronze"], ["bronze", "dedupe"], ["dedupe", "filter"], ["filter", "score"],
                 ["score", "resume"], ["score", "tailor"], ["tailor", "checks"], ["checks", "tailor"], ["checks", "queue"],
                 ["resume", "queue"], ["queue", "learn"], ["learn", "tailor"], ["queue", "calibrate"], ["calibrate", "score"]]
        llm = s.get("llm", {}) or {}
        local_model = (llm.get("local") or {}).get("model", "—") if (llm.get("local") or {}).get("backend") != "none" else "None"
        service = CLOUD.get((llm.get("cloud") or {}).get("backend"), CLOUD["anthropic"])
        missing = cloud_missing((llm.get("cloud") or {}).get("backend") or "anthropic")
        own_style = private_style(_load_yaml(s.data_dir / "style_profile.yaml"))
        cloud_ok = (llm.get("cloud") or {}).get("backend") not in (None, "none") and not missing
        writing = (llm.get("cloud") or {}).get("model") if llm.get("writing_tier") == "cloud" and cloud_ok and not own_style else local_model
        loops = [{"from": "checks", "to": "tailor", "label": "Check fails → rewrite with the list of problems (up to max_retries times)"},
                 {"from": "learn", "to": "tailor", "label": "Your edited finals → answer bank; once you confirm one, it can be the base for next time"},
                 {"from": "calibrate", "to": "score", "label": "Interview / rejection outcomes → suggested scoring weights and cutoff, used once you accept them"}]
        edges = [e for e in edges if e not in (["checks", "tailor"], ["learn", "tailor"], ["calibrate", "score"])]
        ost = self.ollama_status(s)

        def chips(p: dict[str, Any]) -> dict[str, Any]:
            lc = p.get("llm") or {}
            loc, cl, em = lc.get("local") or {}, lc.get("cloud") or {}, p.get("embeddings") or {}
            local = loc.get("model", "") if loc.get("backend") not in (None, "none") else ""
            cloud = cl.get("model", "") if cl.get("backend") not in (None, "none") and not missing and not own_style else ""
            return {"local": local or "None", "writing": (cloud if lc.get("writing_tier") == "cloud" and cloud else local) or "Your own text",
                    "embeddings": em.get("model", "") if em.get("backend") in ("builtin", "ollama") else "TF-IDF", "needs_local": bool(local),
                    "local_ok": bool(local) and ost["running"] and local not in ost.get("missing", [])}

        def note(p: dict[str, Any]) -> str:
            """Why the cloud won't write under a profile that would use it."""
            lc = p.get("llm") or {}
            if lc.get("writing_tier") != "cloud" or (lc.get("cloud") or {}).get("backend") in (None, "none") or missing == "key":
                return ""
            if missing == "package":
                return "ANTHROPIC_API_KEY is set, but the anthropic package isn't installed, so Claude can't write. Run: .venv/bin/pip install -e \".[cloud]\""
            return f"Your style profile stays on this computer, so the local model writes the drafts, not {service['label']}." if own_style else ""
        return {"stages": stages, "edges": edges, "loops": loops, "counts": c, "writing_model": writing,
                "profile_chips": {name: chips(apply_profile(s, name).raw) for name in profiles(s)},
                "active_profile": s.get("active_model_profile") or "",
                "local_state": {k: ost.get(k) for k in ("running", "missing", "error", "host")},
                "profile_notes": {name: note(p) for name, p in profiles(s).items()},
                "models": {"local": (llm.get("local") or {}).get("model", "—") if (llm.get("local") or {}).get("backend") != "none" else "None",
                           "cloud": (llm.get("cloud") or {}).get("model", "—") if (llm.get("cloud") or {}).get("backend") != "none" else "None",
                           "writing_tier": llm.get("writing_tier"), "embeddings": s.get("embeddings.backend")}}

    # ------------------------------------------------------------------ profile
    def profile(self) -> dict[str, Any]:
        s = self.settings()
        from ..profile_rules import stale_fields
        real = s.data_dir / "profile.yaml"
        path = real if real.exists() else s.data_dir / "profile.example.yaml"
        data = strip_template(load_profile(path))
        resumes = sorted(p.name for p in (s.data_dir / "resume").glob("*") if p.is_file()) if (s.data_dir / "resume").exists() else []
        return {"profile": data, "path": self._rel(path), "is_example": path != real, "readonly": self.readonly,
                "stale": stale_fields(data), "resumes": resumes}

    def profile_duplicates(self, body: dict) -> dict:
        from ..resume import duplicate_groups
        return {"groups": duplicate_groups(body)}

    def save_profile(self, body: dict[str, Any]) -> dict[str, Any]:
        self._guard_write()
        data = body.get("profile")
        if not isinstance(data, dict):
            raise ApiError("profile must be an object")
        for key in ("education", "experience", "projects"):
            if key in data and not isinstance(data[key], list):
                raise ApiError(f"{key} must be a list")
        if not isinstance(data.get("skills") or [], list) or any(g and not isinstance(g, (str, list)) for g in data.get("skills") or []):
            raise ApiError("skills must be a list")
        check_profile(data, "profile.yaml")
        data["skills"] = [([g] if isinstance(g, str) else [str(x) for x in g]) for g in data.get("skills") or [] if g]
        for proj in data.get("projects") or []:
            if isinstance(proj, dict) and "tech" in proj:
                tech = proj["tech"]
                tech = [tech] if isinstance(tech, str) else tech if isinstance(tech, list) else []
                proj["tech"] = list(dict.fromkeys(str(t).strip() for t in tech if str(t).strip()))
        s = self.settings()
        backup = self._backup_and_write(s.data_dir / "profile.yaml", _yaml_dump(data))
        return {"saved": self._rel(s.data_dir / "profile.yaml"), "backup": backup}

    @staticmethod
    def resume_name(filename: str) -> str:
        return re.sub(r"[^\w.\- ]+", "_", Path(filename or "resume.txt").name)[:80] or "resume.txt"

    def parse_resume(self, data: bytes, filename: str, mode: str = "local") -> dict[str, Any]:
        """Background task: save the upload (main workspace) → parse → check → merge the draft."""
        from ..resume_parse import ResumeError, drop_missing, extract_text, merge_into_profile, parse_resume
        s = self.settings()
        safe = self.resume_name(filename)
        try:
            extract_text(data, safe)          # validate the format right away so broken files never reach the background
        except ResumeError as exc:
            raise ApiError(str(exc))
        if not self.readonly:
            rdir = s.data_dir / "resume"
            self._backup_and_write(self._inside(rdir / safe, rdir), data)
        prof = self.profile()
        current, union = prof["profile"], not prof["is_example"]      # a real profile exists: merge with it instead of replacing sections

        def job(task):
            llm = None
            task.logs.append(f"Reading {safe} ({len(data) // 1024 + 1} KB)")
            if mode == "local":
                from ..llm import LLMRouter
                ls = apply_profile(s, "local")
                self._wake_ollama(ls, task)
                llm = LLMRouter(ls)
                if llm.goes_to("resume_parse") != "local":
                    task.logs.append("WARNING Local model unavailable; using rule-based parsing (set one up under System → Local model, then parse the file again)")
                    llm = None
                else:
                    task.logs.append(f"Calling local model {ls.get('llm.local.model')} to split the structure (10–40 s with a graphics chip, a few minutes without)…")
            res = parse_resume(data, safe, llm)
            sm = res["summary"]
            task.logs.append(f"Method: {"Local model" if res['method'] == 'local_model' else "Rules"} · checked against source: verbatim {sm['verbatim']} · swapped back {sm['snapped']} · not found {sm['missing']}")
            for w in res.get("warnings") or []:
                task.logs.append(f"WARNING Structure hint: {w}")
            kept = drop_missing(res["draft"], res["checks"])
            res["merged"] = merge_into_profile(current, kept, union=union)
            res["filename"] = safe
            if not self.readonly:          # keep the parse result so it can be viewed and merged later in the resume library
                record = {k: res[k] for k in ("filename", "method", "summary", "warnings", "checks", "text")}
                record.update(parsed_at=_now(), sha256=hashlib.sha256(data).hexdigest(), draft=kept)
                pdir = s.data_dir / "resume" / ".parsed"
                self._backup_and_write(self._inside(pdir / f"{safe}.json", pdir),
                                       json.dumps(record, ensure_ascii=False, indent=1))
            return res
        t = self.tasks.submit("resume", f"Parse resume {safe}", job, {"mode": mode, "filename": safe})
        return {"task": t.id}

    # ------------------------------------------------------------------ resume library: parse results of several versions
    def _resume_dirs(self) -> tuple[Path, Path]:
        rdir = self.settings().data_dir / "resume"
        return rdir, rdir / ".parsed"

    def _resume_record(self, name: str) -> dict[str, Any] | None:
        rdir, pdir = self._resume_dirs()
        path = self._inside(pdir / f"{Path(name).name}.json", pdir)
        if not path.exists():
            return None
        try:
            return json.loads(path.read_text(encoding="utf-8"))
        except ValueError:
            return None

    def resume_library(self) -> dict[str, Any]:
        rdir, _ = self._resume_dirs()
        files = sorted((p for p in rdir.glob("*") if p.is_file() and not p.name.startswith(".")),
                       key=lambda p: -p.stat().st_mtime) if rdir.exists() else []
        rows = []
        for f in files:
            rec = self._resume_record(f.name)
            row: dict[str, Any] = {"name": f.name, "size": f.stat().st_size,
                                   "modified": datetime.fromtimestamp(f.stat().st_mtime).isoformat(timespec="seconds"),
                                   "parsed": None}
            if rec:
                d = rec.get("draft") or {}
                stale = rec.get("sha256") != hashlib.sha256(self._inside(f, rdir).read_bytes()).hexdigest()
                row["parsed"] = {"parsed_at": rec.get("parsed_at"), "method": rec.get("method"), "summary": rec.get("summary"),
                                 "warnings": len(rec.get("warnings") or []), "stale": stale,
                                 "counts": {"experience": len(d.get("experience") or []), "projects": len(d.get("projects") or []),
                                            "bullets": sum(len(x.get("bullets") or []) for x in (d.get("experience") or []) + (d.get("projects") or [])),
                                            "skills": len(d.get("skills") or [])}}
            rows.append(row)
        return {"resumes": rows, "readonly": self.readonly}

    def resume_record(self, name: str) -> dict[str, Any]:
        rec = self._resume_record(name)
        if rec is None:
            raise ApiError("This resume has no parse record yet: upload it again", 404)
        return rec

    def merge_resume_library(self, names: list[str] | None = None) -> dict[str, Any]:
        """Merge the parsed versions in the resume library (all by default, newest first) into one profile draft for the form; writes no file.
        The same role / project becomes one entry, bullets are unioned with one of any near-identical sentences; names follow the newer version."""
        from ..resume_parse import merge_into_profile
        if names is not None and not (isinstance(names, list) and all(isinstance(x, str) for x in names)):
            raise ApiError("names must be a list of file names")
        lib = [r for r in self.resume_library()["resumes"] if r["parsed"] and (not names or r["name"] in names)]
        missing = set(names or []) - {r["name"] for r in lib}
        stale = [r["name"] for r in lib if r["parsed"]["stale"]]
        if missing or stale:
            raise ApiError("No parse record, or the file changed; re-parse first: " + ", ".join(sorted(missing) + stale))
        if not lib:
            raise ApiError("No parsed resumes in the library")
        prof = self.profile()
        merged, union, used = prof["profile"], not prof["is_example"], []
        for r in lib:                                  # resume_library is already sorted by modification time, newest first
            merged = merge_into_profile(merged, self._resume_record(r["name"])["draft"], union=union)
            union = True
            used.append(r["name"])
        n = {k: len(merged.get(k) or []) for k in ("experience", "projects", "skills")}
        n["bullets"] = sum(len(x.get("bullets") or []) for x in (merged.get("experience") or []) + (merged.get("projects") or []))
        return {"merged": merged, "sources": used, "counts": n}

    # ------------------------------------------------------------------ GitHub projects: public README → candidate sentences → you tick → fill the profile form
    def _github_dir(self) -> Path:
        return self.settings().data_dir / "github"

    def _github_record(self) -> dict[str, Any] | None:
        d = self._github_dir()
        files = sorted(d.glob("*.json"), key=lambda p: -p.stat().st_mtime) if d.exists() and not d.is_symlink() else []
        for f in files:
            try:
                return json.loads(self._inside(f, d).read_text(encoding="utf-8"))
            except ValueError:
                continue
        return None

    def github(self) -> dict[str, Any]:
        from ..github_import import parse_user, suggest_project
        prof = self.profile()["profile"]
        try:
            user = parse_user(str((prof.get("basics") or {}).get("github") or ""))
        except ValueError:
            user = ""
        projects = [p for p in prof.get("projects") or [] if isinstance(p, dict)]
        rec = self._github_record()
        for r in (rec or {}).get("repos") or []:
            r["suggested_project"] = suggest_project(r, projects)
        return {"user": user, "record": rec, "projects": [p.get("name", "") for p in projects], "readonly": self.readonly}

    def github_fetch(self, body: dict[str, Any]) -> dict[str, Any]:
        """Only reads public data from api.github.com; results go to data/github/<username>.json and the profile isn't changed."""
        self._guard_write()
        from ..ats import Http
        from ..github_import import fetch, parse_user
        try:
            user = parse_user(str(body.get("user") or ""))
        except ValueError as exc:
            raise ApiError(str(exc))
        d = self._github_dir()

        def job(task):
            rec = fetch(user, Http(min_interval_s=0.5, retries=1))
            path = self._inside(d / f"{user}.json", d)
            d.mkdir(parents=True, exist_ok=True)
            self._backup_and_write(path, json.dumps(rec, ensure_ascii=False, indent=1))
            return {"repos": len(rec["repos"]), "candidates": sum(len(r["candidates"]) for r in rec["repos"])}
        return {"task": self.tasks.submit("github", f"Read GitHub {user}", job).id}

    def github_merge(self, body: dict[str, Any]) -> dict[str, Any]:
        """Merge ticked README sentences into the profile and return it to the form; writes no file (you click save, as with merging resumes)."""
        from ..github_import import to_draft
        from ..resume_parse import merge_into_profile, same_project
        picks = body.get("picks")
        if not (isinstance(picks, list) and all(isinstance(p, dict) for p in picks)):
            raise ApiError("picks must be a list")
        rec = self._github_record()
        if rec is None:
            raise ApiError("GitHub has not been read yet")
        try:
            draft = to_draft(rec, picks)
        except ValueError as exc:
            raise ApiError(str(exc))
        if not draft["projects"]:
            raise ApiError("No sentences ticked")
        merged = merge_into_profile(self.profile()["profile"], draft, union=True)
        for p in draft["projects"]:                  # when merging into an existing project
            hit = next((m for m in merged.get("projects") or [] if same_project(m.get("name"), p["name"])), None)
            if hit is not None and not hit.get("url"):
                hit["url"] = p["url"]
        return {"merged": merged, "added": sum(len(p["bullets"]) for p in draft["projects"]),
                "projects": [p["name"] for p in draft["projects"]]}

    # ------------------------------------------------------------------ answer bank / story bank / writing samples
    def _bank(self, name: str, key: str) -> tuple[list[dict], Path, bool]:
        s = self.settings()
        real = s.data_dir / f"{name}.yaml"
        path = real if real.exists() else s.data_dir / f"{name}.example.yaml"
        return bank_items(path, key), path, path != real

    def answers(self) -> dict[str, Any]:
        from ..tailoring.retrieval import is_placeholder, original, reusable
        items, path, example = self._bank("answer_bank", "answers")
        stories = load_personal(self.settings()).stories
        for a in items:
            a["_original"] = bool(original(a))
            a["_placeholder"] = is_placeholder(a.get("answer"))
            a["_words"] = len(str(a.get("answer") or "").split())
        coverage = {t: sum(1 for a in items if a.get("question_type") == t and reusable(a)) for t in QUESTION_TYPES}
        return {"answers": items, "path": self._rel(path), "is_example": example, "readonly": self.readonly,
                "types": QUESTION_TYPES, "common": COMMON_QUESTIONS, "coverage": coverage,
                "stories": [{"id": x.get("id"), "title": x.get("title", "")} for x in stories]}

    def import_answers(self, data: bytes, filename: str) -> dict[str, Any]:
        """Split a prepared Q&A file into entries for you to check and tick. Writes nothing."""
        from ..qa_import import QAImportError, parse_file
        try:
            result = parse_file(data, filename)
        except QAImportError as exc:
            raise ApiError(str(exc)) from exc
        known = {_question_key(a.get("question")) for a in self.answers()["answers"] if a["_original"]}
        for item in result["items"]:
            item["duplicate"] = _question_key(item["question"]) in known
        return result

    def save_answers(self, body: dict[str, Any]) -> dict[str, Any]:
        self._guard_write()
        items = body.get("answers")
        if not isinstance(items, list):
            raise ApiError("answers must be a list")
        clean, seen = [], set()
        for i, a in enumerate(items):
            if not isinstance(a, dict) or not isinstance(a.get("story_ids") or [], list):
                raise ApiError(f"Item {i + 1} is not an object")
            aid = str(a.get("id") or "").strip()
            if not re.fullmatch(r"[\w-]{2,60}", aid):
                raise ApiError(f"Item {i + 1}: the id may only use letters, digits, underscores and hyphens (2–60 characters)")
            if aid in seen:
                raise ApiError(f"Duplicate id: {aid}")
            seen.add(aid)
            qt = a.get("question_type") or "other"
            if not isinstance(qt, str) or qt not in QUESTION_TYPES:
                raise ApiError(f"{aid}: unknown question type {qt}")
            row = {"id": aid, "question": str(a.get("question") or "").strip(), "question_type": qt}
            if a.get("story_ids"):
                row["story_ids"] = [str(x) for x in a["story_ids"]]
            row["approved"] = a.get("approved") is True
            for k in ("source", "job_id", "learned_job_id", "company", "role"):        # fields written by learn are kept as they are
                if a.get(k):
                    row[k] = a[k]
            if "auto_signature" in a:              # "" and null mean something too, see tailoring.signature
                row["auto_signature"] = a["auto_signature"] if isinstance(a["auto_signature"], str) else None
            row["answer"] = str(a.get("answer") or "").strip() + "\n"
            clean.append(row)
        s = self.settings()
        backup = self._backup_and_write(s.data_dir / "answer_bank.yaml", _yaml_dump({"answers": clean}))
        return {"saved": len(clean), "backup": backup}

    def analyze_answer(self, body: dict[str, Any]) -> dict[str, Any]:
        """Live hints while writing an answer: word count, sentence length, clichés, and whether numbers and skills have a source."""
        from ..checks import facts
        from ..checks.style_metrics import DEFAULT_BANNED, banned_hits, features, sentences
        text = str(body.get("text") or "")
        qtype = body.get("question_type") or "other"
        s = self.settings()
        pd = load_personal(s)
        linked = [x for x in pd.stories if x.get("id") in set(body.get("story_ids") or [])]
        allowed = facts.allowed_text(pd.profile, linked or pd.stories)
        lo, hi = QUESTION_TYPES.get(qtype, QUESTION_TYPES["other"])["words"]
        f = features(text) if text.strip() else {}
        n = len(text.split())
        sents = sentences(text)
        hints = []
        if n and n < lo:
            hints.append({"level": "info", "msg": f"Short: {n} words, suggested {lo}–{hi}"})
        if n > hi:
            hints.append({"level": "warn", "msg": f"Long: {n} words, suggested {lo}–{hi}"})
        for h in banned_hits(text, sorted(set(DEFAULT_BANNED) | set((pd.style or {}).get("banned_phrases") or []))):
            hints.append({"level": "warn", "msg": f"Cliché: “{h}”. Replace it with something specific you'd actually say"})
        for p in facts.rule_check(text, allowed):
            hints.append({"level": "error", "msg": p + " (add it to story bank facts or your profile first)"})
        if qtype in ("why_role", "why_company", "cover_letter"):
            if re.search(r"\b(at|join)\s+[A-Z][a-z]+\b", text):
                hints.append({"level": "info", "msg": "Avoid naming a specific company in a general answer; the system adapts it for each company"})
        long = [x for x in sents if len(x.split()) > 40]
        if long:
            hints.append({"level": "info", "msg": f"{len(long)} sentence(s) over 40 words are hard to read"})
        return {"words": n, "sentences": len(sents), "avg_sentence": f.get("sent_len_mean", 0) if f else 0,
                "first_person": f.get("first_person_rate", 0) if f else 0,
                "contractions": f.get("contraction_rate", 0) if f else 0, "target": [lo, hi], "hints": hints}

    def stories(self) -> dict[str, Any]:
        from ..tailoring.retrieval import is_placeholder
        items, path, example = self._bank("story_bank", "stories")
        answers, _, _ = self._bank("answer_bank", "answers")
        for x in items:
            x["_used_by"] = [a.get("id") for a in answers if x.get("id") in (a.get("story_ids") or [])]
            x["_complete"] = all(not is_placeholder(x.get(k)) for k in ("situation", "task", "action", "result"))
        return {"stories": items, "path": self._rel(path), "is_example": example, "readonly": self.readonly, "tags": STORY_TAGS}

    def draft_story(self, body: dict) -> dict:
        """Only returns a draft to edit; nothing is written to the story bank and no model is called."""
        self._guard_write()
        from ..checks.facts import NUM_RE
        from ..matching import COMMON_SKILLS, find_mention, skill_groups
        from ..tailoring.retrieval import is_placeholder
        profile_path = self._inside(self.settings().data_dir / "profile.yaml", self.settings().data_dir)
        profile = load_profile(profile_path)
        section, index = body.get("section"), body.get("index")
        if section not in ("experience", "projects") or type(index) is not int or not 0 <= index < len(profile.get(section) or []):
            raise ApiError("Choose a saved role or project first")
        item = profile[section][index]
        bullets = [b for b in item.get("bullets") or [] if isinstance(b, str) and not is_placeholder(b) and b.strip() != "…"]
        if not bullets:
            raise ApiError("This entry has no usable source text")
        tools = set(COMMON_SKILLS) | {a for group in skill_groups(profile) for a in group if a}

        def facts_in(b: str) -> list[str]:
            found = [m.group() for m in NUM_RE.finditer(b)]
            for term in sorted(tools):
                found.append(find_mention(b, term))
            found = [x for x in found if x]
            return list(dict.fromkeys(found))
        # One bullet is one story: two bullets side by side would claim that one caused the other.
        pick = body.get("bullet")
        if type(pick) is int and 0 <= pick < len(bullets):
            bullet = bullets[pick]
        else:
            bullet = max(bullets, key=lambda b: (len(NUM_RE.findall(b)), len(facts_in(b))))
        # "Built X, reducing Y by 30%": the result is the part the bullet itself states as one
        parts = re.split(r",?\s+(?=(?:reducing|cutting|saving|improving|increasing|raising|lowering|boosting|halving|"
                         r"resulting in|leading to|which (?:cut|reduced|saved|improved|increased|raised|lowered))\b)",
                         bullet, maxsplit=1, flags=re.I)
        action, result = (parts[0].strip(), parts[1].strip()) if len(parts) == 2 else (bullet, "")
        return {"story": {"id": f"draft_{section}_{index}", "approved": False,
                          "title": item.get("name") or item.get("title") or item.get("company") or "",
                          "situation": "", "task": "", "action": action, "result": result,
                          "facts": facts_in(bullet), "tags": []},
                "other_bullets": [b for b in bullets if b != bullet]}

    def save_stories(self, body: dict[str, Any]) -> dict[str, Any]:
        self._guard_write()
        items = body.get("stories")
        if not isinstance(items, list):
            raise ApiError("stories must be a list")
        clean, seen = [], set()
        for i, x in enumerate(items):
            if not isinstance(x, dict) or not all(isinstance(x.get(k) or [], list) for k in ("tags", "facts")):
                raise ApiError(f"Item {i + 1} is not an object")
            sid = str(x.get("id") or "").strip()
            if not re.fullmatch(r"[\w-]{2,60}", sid) or sid in seen:
                raise ApiError(f"Story {i + 1}: invalid or duplicate id: {sid!r}")
            seen.add(sid)
            clean.append({"id": sid, "approved": x.get("approved", True) is True, "title": str(x.get("title") or ""), "tags": [str(t) for t in x.get("tags") or []],
                          **{k: str(x.get(k) or "") for k in ("situation", "task", "action", "result")},
                          "facts": [str(f).strip() for f in x.get("facts") or [] if str(f).strip()]})
        s = self.settings()
        backup = self._backup_and_write(s.data_dir / "story_bank.yaml", _yaml_dump({"stories": clean}))
        return {"saved": len(clean), "backup": backup}

    def upload_writing(self, data: bytes, filename: str):
        self._guard_write()
        from ..resume_parse import extract_text
        from ..tailoring.voice import LIMITS, learn_habits, prepare_sample
        file = Path(filename)
        if file.suffix.lower() not in {".txt", ".md", ".pdf", ".docx"}:
            raise ApiError("Only PDF, DOCX, TXT and Markdown are supported")
        stem = re.sub(r"[^\w. -]+", "_", file.stem).strip(" .")
        if not stem or stem.casefold() == "readme":
            raise ApiError("Please use a different sample file name")
        sample = prepare_sample(extract_text(data, filename))
        if len(sample["text"].replace("[quote]", "").split()) < 20:
            raise ApiError("Fewer than 20 words left after cleaning")
        root = (self.settings().data_dir if self._cli_settings or (self.root / self.ws["config"]).exists()
                else self.root / "data")
        folder = self._inside(root / "writing_samples", root)
        path = self._inside(folder / (stem + ".md"), folder)
        if path.parent != folder or path.name != stem + ".md":
            raise ApiError("Invalid sample path")
        limits = learn_habits(sample["text"])["cannot_learn"]
        self._backup_and_write(path, sample["text"])
        return {"saved": path.name, "removed": sample["removed"], "cannot_learn": limits,
                "limitations": [LIMITS[k] for k in limits]}

    def writing(self) -> dict[str, Any]:
        s = self.settings()
        d = self._inside(s.data_dir / "writing_samples", s.data_dir)
        files = []
        if d.exists():
            for p in sorted(d.glob("*")):
                if p.is_file() and p.suffix.lower() in {".txt", ".md"} and p.name.lower() != "readme.md":
                    t = self._inside(p, d).read_text(encoding="utf-8", errors="ignore")
                    files.append({"name": p.name, "words": len(t.split()), "preview": t[:400]})
        style = _load_yaml(self._inside(s.data_dir / "style_profile.yaml", s.data_dir))
        from ..tailoring.voice import LIMITS, habit_card
        habits = style.get("habits")
        return {"card": habit_card(habits) if habits else "",
                "limitations": [LIMITS[k] for k in (habits or {}).get("cannot_learn", []) if k in LIMITS],
                "files": files, "words": sum(f["words"] for f in files), "target": 1500, "style": style,
                "readonly": self.readonly}

    def save_writing(self, body: dict[str, Any]) -> dict[str, Any]:
        self._guard_write()
        name = re.sub(r"[^\w.\- ]+", "_", str(body.get("name") or "")).strip()
        if not name:
            raise ApiError("A file name is required")
        if name.lower() == "readme.md":
            raise ApiError("README.md describes the samples folder; use another file name")
        if not name.endswith((".txt", ".md")):
            name += ".txt"
        text = str(body.get("text") or "")
        if len(text.split()) < 20:
            raise ApiError("Sample too short (under 20 words)")
        s = self.settings()
        path = self._inside(s.data_dir / "writing_samples" / name, s.data_dir / "writing_samples")
        self._backup_and_write(path, text)
        return {"saved": name}

    def delete_writing(self, name: str) -> dict[str, Any]:
        self._guard_write()
        s = self.settings()
        path = self._inside(s.data_dir / "writing_samples" / name, s.data_dir / "writing_samples")
        if (path.name.lower() == "readme.md" or path.suffix.lower() not in {".txt", ".md"}
                or not path.is_file() or path.parent != (s.data_dir / "writing_samples").resolve()):
            raise ApiError("Sample not found", 404)
        trash = s.data_dir / ".backups"
        trash.mkdir(parents=True, exist_ok=True)
        shutil.move(str(path), trash / f"{path.stem}.deleted.{int(time.time())}{path.suffix}")
        return {"deleted": name, "moved_to": self._rel(trash)}

    def build_style(self, offline: bool = False) -> dict[str, Any]:
        self._guard_write()
        s = self.settings()

        def job(task):
            from ..llm import LLMRouter
            from ..tailoring.style import build_style_profile
            if not offline:
                self._wake_ollama(s, task)
            prof = build_style_profile(s, load_personal(s), LLMRouter(s, force_offline=offline), save=False)
            path = self._inside(s.data_dir / "style_profile.yaml", s.data_dir)
            if self.settings().data_dir != s.data_dir:
                raise ApiError("Workspace changed; please rebuild")
            self._backup_and_write(path, _yaml_dump(prof))
            res = {k: prof.get(k) for k in ("corpus_docs", "corpus_words", "warning")}
            if not offline and not prof.get("description_model"):
                res["notice"] = ("The local model didn't answer, so only the statistics were rebuilt and there is no style "
                                 "description: start it under System → Local model, then build again")
            return res
        return {"task": self.tasks.submit("style", "Build style profile", job).id}

    # ------------------------------------------------------------------ jobs / queue / materials
    def jobs(self, status: str = "", q: str = "", limit: int = 500) -> dict[str, Any]:
        s = self.settings()
        conn = self._db(s)
        if not conn:
            return {"jobs": [], "counts": {}, "statuses": STATUSES, "follow_ups": []}
        try:
            cols = {r[1] for r in conn.execute("PRAGMA table_info(jobs)")}
            comp = "components" if "components" in cols else "NULL AS components"
            sql = (f"SELECT id, title, company, location, site, status, score, raw_score, {comp}, first_seen, updated_at, "
                   "package_dir, notes, url FROM jobs WHERE 1=1")
            args: list[Any] = []
            if status:
                sql += " AND status=?"
                args.append(status)
            if q:
                sql += " AND (title LIKE ? OR company LIKE ? OR location LIKE ?)"
                args += [f"%{q}%"] * 3
            sql += " ORDER BY COALESCE(score,0) DESC, updated_at DESC LIMIT ?"
            rows = []
            for r in conn.execute(sql, (*args, limit)):
                d = dict(r)
                d["components"] = json.loads(d["components"]) if d.get("components") else None
                try:
                    d["filter"] = (json.loads(d.pop("notes") or "{}") or {}).get("filter")
                except ValueError:
                    d["filter"] = None
                rows.append(d)
            return {"jobs": rows, "counts": self.status_counts(s), "statuses": STATUSES, "follow_ups": self.follow_ups(s)}
        finally:
            conn.close()

    def job(self, job_id: str) -> dict[str, Any]:
        s = self.settings()
        conn = self._db(s)
        if not conn:
            raise ApiError("No job database yet", 404)
        try:
            r = conn.execute("SELECT * FROM jobs WHERE id=?", (job_id,)).fetchone()
            if not r:
                raise ApiError("Job not found", 404)
            d = dict(r)
            for k in ("components", "extra", "notes", "match_detail"):
                try:
                    d[k] = json.loads(d[k]) if d.get(k) else None
                except (ValueError, TypeError):
                    pass
            obs = [dict(x) for x in conn.execute("SELECT * FROM observations WHERE job_id=?", (job_id,))] \
                if conn.execute("SELECT 1 FROM sqlite_master WHERE name='observations'").fetchone() else []
            dups = [dict(x) for x in conn.execute("SELECT * FROM possible_dups WHERE job_id=? OR other_id=?", (job_id, job_id))] \
                if conn.execute("SELECT 1 FROM sqlite_master WHERE name='possible_dups'").fetchone() else []
        finally:
            conn.close()
        d["observations"], d["possible_dups"] = obs, dups
        from ..analysis import score_parts
        d["score_parts"] = score_parts(d["components"], d["raw_score"], s.get("matching.weights", {}) or {})
        pkg = {}
        if d.get("package_dir"):
            pdir = self._inside(Path(d["package_dir"]), s.output_dir)
            files = {}
            for name in ("report.md", "answers.md", "cover_letter.md", "resume.md"):
                p = self._inside(pdir / name, pdir)
                if p.exists():
                    files[name] = p.read_text(encoding="utf-8")
            meta = {}
            metadata = self._inside(pdir / "package.json", pdir)
            if metadata.exists():
                full = json.loads(metadata.read_text(encoding="utf-8"))
                meta = {"route": full.get("route"), "match": full.get("match"), "derived_fields": full.get("derived_fields"),
                        "model_notice": full.get("model_notice") or "",
                        "warnings": full.get("warnings"), "resume": full.get("resume"),
                        "answers": [{k: a.get(k) for k in ("question", "question_type", "needs_review", "attempts", "model",
                                                           "base_answer_id", "hook", "source_ids", "story_ids")}
                                    | {"metrics": (a.get("check") or {}).get("metrics"), "problems": (a.get("check") or {}).get("problems"),
                                       "delivery_status": (a.get("delivery") or {}).get("delivery_status") or ""}
                                    for a in full.get("answers", []) + ([full["cover_letter"]] if full.get("cover_letter") else [])]}
            pkg = {"dir": self._rel(pdir), "files": files, "meta": meta}
        d["readonly"] = self.readonly
        d["package"] = pkg
        from ..db import JobDB, follow_up_day
        with JobDB(s.db_path) as db:
            d["history"] = db.history(job_id)
            d["follow_up_at"] = db.get(job_id)["follow_up_at"]
        d["applied_at"] = next((e["at"][:10] for e in reversed(d["history"]) if e["status"] == "applied"), "")
        d["follow_up_days"] = int(s.get("tracking.follow_up_days", 10) or 0)
        d["follow_up"] = follow_up_day(d["status"], d["applied_at"], d["follow_up_at"], d["follow_up_days"])
        return d

    def set_status(self, job_id: str, status: str, at: str = "", note: str = "") -> dict[str, Any]:
        self._guard_write()
        if status not in STATUSES:
            raise ApiError(f"Unknown status {status}")
        at = _day(at, past=True) if at else ""
        from ..db import JobDB
        s = self.settings()
        with JobDB(s.db_path) as db:
            if not db.get(job_id):
                raise ApiError("Job not found", 404)
            db.update(job_id, status=status, at=at, note=str(note or "").strip()[:4000])
        return {"id": job_id, "status": status}

    def edit_history(self, job_id: str, body: dict[str, Any]) -> dict[str, Any]:
        """Your own record of an application: notes, interviews, and corrected dates. Kept in the local database only."""
        self._guard_write()
        from ..db import JobDB
        note = str(body["note"]).strip()[:4000] if body.get("note") is not None else None
        at = _day(body["at"], past=True) if body.get("at") else None
        with JobDB(self.settings().db_path) as db:
            row = db.get(job_id)
            if not row:
                raise ApiError("Job not found", 404)
            event = body.get("event")
            if event is not None:
                if type(event) is not int or not db.edit_event(job_id, event, at=at, note=note, remove=body.get("remove") is True):
                    raise ApiError("This entry no longer exists; reload the page", 404)
            elif body.get("kind") == "interview":
                if row["status"] in ("interview", "offer", "rejected"):       # another round, or one before the outcome
                    db.add_event(job_id, "interview", at or "", note or "")
                else:
                    db.update(job_id, status="interview", at=at or "", note=note or "")
            elif body.get("kind") == "note":
                if not note:
                    raise ApiError("Write a note first")
                db.add_event(job_id, None, at or "", note)
            else:
                raise ApiError("kind must be note or interview")
            return {"history": db.history(job_id), "status": db.get(job_id)["status"]}

    def set_follow_up(self, job_id: str, day: str | None) -> dict[str, Any]:
        self._guard_write()
        from ..db import JobDB
        day = _day(day) if day else day
        with JobDB(self.settings().db_path) as db:
            if not db.get(job_id):
                raise ApiError("Job not found", 404)
            db.set_follow_up(job_id, day)
        return {"follow_up_at": day}

    def follow_ups(self, s: Settings | None = None) -> list[dict[str, Any]]:
        """Applications to follow up on by today."""
        s = s or self.settings()
        if not s.db_path.exists():
            return []
        from ..db import JobDB
        today = date.today().isoformat()
        with JobDB(s.db_path) as db:
            return [r for r in db.follow_ups(int(s.get("tracking.follow_up_days", 10) or 0)) if r["due"] <= today]

    def save_package_file(self, job_id: str, name: str, text: str) -> dict[str, Any]:
        self._guard_write()
        if name not in ("answers.md", "cover_letter.md"):
            raise ApiError("Only answers.md and cover_letter.md can be edited")
        d = self.job(job_id)
        if not d["package"] or name not in d["package"]["files"]:
            raise ApiError("This job has no materials yet", 404)
        s = self.settings()
        path = self._inside(self.root / d["package"]["dir"] / name, s.output_dir)
        if name == "answers.md":
            from ..learn import parse_answers_text

            def headers(content):
                return [(a["question"], a["question_type"], a["base"]) for a in parse_answers_text(content)]

            old = d["package"]["files"].get(name, "")
            expected = headers(old)
            if headers(text) != expected or len(re.findall(r"^## Q: ", text, re.M)) != len(expected):
                raise ApiError("The questions or source markers in answers.md were changed. Edit only the answer text.")
        self._backup_and_write(path, text)
        return {"saved": name}

    def export_file(self, job_id: str, body: dict[str, Any]) -> dict[str, Any]:
        """Resume or letter as Word / PDF: saved next to the job's materials and returned for download. Changes none of your data."""
        import base64

        from ..export import ExportError, export
        s = self.settings()
        conn = self._db(s)
        if not conn:
            raise ApiError("No job database yet", 404)
        try:
            row = conn.execute("SELECT package_dir FROM jobs WHERE id=?", (job_id,)).fetchone()
        finally:
            conn.close()
        if not row:
            raise ApiError("Job not found", 404)
        if not row["package_dir"]:
            raise ApiError("This job has no materials yet", 404)
        try:
            out = export(self._inside(Path(row["package_dir"]), s.output_dir), load_personal(s).profile, str(body.get("kind") or ""),
                         str(body.get("format") or ""), sections=s.get("resume.sections"))
        except ExportError as exc:
            raise ApiError(str(exc)) from None
        path = out["path"]
        return {"name": path.name, "path": self._rel(path), "notices": out["notices"], "can_reveal": sys.platform == "darwin",
                "data": base64.b64encode(path.read_bytes()).decode()}

    def reveal_export(self, rel: str) -> dict[str, Any]:
        """Show an exported file in Finder."""
        path = self._inside(self.root / str(rel), self.settings().output_dir)
        if sys.platform != "darwin" or path.suffix not in (".docx", ".pdf") or path.parent.name != "export" or not path.is_file():
            raise ApiError("Can't show this file", 400)
        subprocess.run(["open", "-R", str(path)], check=False, timeout=10)
        return {"shown": path.name}

    def learn(self, job_id: str) -> dict[str, Any]:
        self._guard_write()
        d = self.job(job_id)
        if not d["package"]:
            raise ApiError("This job has no materials yet", 404)
        from ..learn import learn
        try:
            return {"result": learn(self.settings(), self.root / d["package"]["dir"])}
        except SystemExit as exc:
            raise ApiError(str(exc))

    def queue(self) -> dict[str, Any]:
        s = self.settings()
        if not s.db_path.exists():
            return {"rows": []}
        from ..db import JobDB
        from ..report import pending_rows
        with JobDB(s.db_path) as db:
            rows = pending_rows(db, s.output_dir / "queue", inside=self._inside)
            for r in rows:
                row = db.get(r["id"])
                r["status"], r["skills"] = row["status"] if row else "tailored", _matched_skills(row["match_detail"] if row else "")
        return {"rows": sorted(rows, key=lambda r: (-(r["score"] or 0), -r.get("raw", 0), r["company"]))}

    def check_open(self) -> dict[str, Any]:
        """Look now whether the waiting jobs are still open."""
        self._guard_write()
        s = self.settings()

        def job(task):
            from ..db import JobDB
            from ..postings import review_with
            with JobDB(s.db_path) as db:
                res = review_with(s, db, web=True, recheck_days=0)
            for kind in ("closed", "expired", "flagged"):
                task.logs.extend(f"{r['company']} · {r['title']}: {r['why']}" for r in res[kind])
            return res
        return {"task": self.tasks.submit("discover", "Check open postings", job).id}

    # ------------------------------------------------------------------ collection
    def bronze_runs(self, limit: int = 30) -> list[dict[str, Any]]:
        s = self.settings()
        base = s.output_dir / "bronze"
        out = []
        if base.exists():
            for p in sorted(base.iterdir(), reverse=True):
                m = p / "manifest.json"
                if m.exists():
                    try:
                        man = json.loads(m.read_text(encoding="utf-8"))
                    except ValueError:
                        continue
                    out.append({k: man.get(k) for k in ("run_id", "mode", "status", "raw_count", "clean_count",
                                                         "rejected_count", "duplicate_count", "coverage",
                                                         "started_at_utc", "finished_at_utc")} | {"path": self._rel(p)})
                if len(out) >= limit:
                    break
        return out

    def bronze_run(self, run_id: str) -> dict[str, Any]:
        s = self.settings()
        p = self._inside(s.output_dir / "bronze" / run_id, s.output_dir / "bronze")
        if not (p / "manifest.json").exists():
            raise ApiError("Batch not found", 404)
        searches = [json.loads(l) for l in (p / "raw/searches.jsonl").read_text(encoding="utf-8").splitlines() if l.strip()]
        jobs = []
        for line in (p / "clean/jobs.jsonl").read_text(encoding="utf-8").splitlines()[:300]:
            r = json.loads(line)
            jobs.append({k: r.get(k) for k in ("job_id", "source", "title", "company", "location", "date_posted",
                                               "description_chars", "quality_flags", "listing_url")})
        rejected = [json.loads(l) for l in (p / "clean/rejected.jsonl").read_text(encoding="utf-8").splitlines()[:100] if l.strip()]
        return {"manifest": json.loads((p / "manifest.json").read_text(encoding="utf-8")), "searches": searches,
                "jobs": jobs, "rejected": rejected}

    def ats_boards(self) -> dict[str, Any]:
        s = self.settings()
        from ..ats import SUPPORTED, registry_for
        cfg = s.get("ats", {}) or {}
        reg = registry_for(s)
        boards = [{"key": b.key, "ats": b.ats, "board": b.board or b.url, "company": b.company, "source": b.source} for b in reg.boards.values()]
        problems = [{k: p[k] for k in ("entry", "source", "error")} for p in reg.problems]
        return {"enabled": bool(cfg.get("enabled")), "boards": boards, "problems": problems, "supported": list(SUPPORTED),
                "title_keywords": cfg.get("title_keywords") or [], "locations_any": cfg.get("locations_any") or []}

    def ats_test(self, body: dict[str, Any]) -> dict[str, Any]:
        s = self.settings()
        from ..ats import Board, Fetcher, Http, title_matcher
        spec = {"ats": body.get("ats"), ("url" if str(body.get("board", "")).startswith("http") else "board"): body.get("board")}
        try:
            board = Board.from_cfg(spec)
        except ValueError as exc:
            raise ApiError(str(exc))
        cfg = s.get("ats", {}) or {}
        kw = [] if body.get("all") else (cfg.get("title_keywords") or [])

        def job(task):
            f = Fetcher(Http(min_interval_s=1.0), title_ok=title_matcher(kw, [] if body.get("all") else s.get("filters.title_exclude", []) or []),
                        max_jobs=int(body.get("n") or 8), search_terms=kw)
            rows = f.fetch(board)
            return [{k: r.get(k) for k in ("company", "title", "location", "date_posted", "job_url", "is_remote")}
                    | {"jd_chars": len(r.get("description") or "")} for r in rows]
        return {"task": self.tasks.submit("ats_test", f"Test fetch {board.ats}:{board.board or board.url}", job).id}

    # ------------------------------------------------------------------ running
    def run_pipeline(self, body: dict[str, Any]) -> dict[str, Any]:
        mode = body.get("mode") or "sample"
        profile = body.get("profile") or None
        s = self.settings(profile)
        sample = bronze = None
        urls: list[str] = []
        if mode == "sample":
            sample = self._inside(self.root / (body.get("sample") or "samples/jobs.json"), self.root / "samples",
                                  s.output_dir / "imports")
            if not sample.exists():
                raise ApiError("Sample file not found", 404)
            if self._is_fictional(sample, s) and body.get("allow_sample") is not True:
                raise ApiError("These are fictional sample jobs: running them here would mix them with your real applications. "
                               "Use the demo workspace instead")
        elif mode == "bronze":
            bronze = self._inside(self.root / str(body.get("bronze_run") or ""), s.output_dir / "bronze")
            if not self.readonly and body.get("allow_sample") is not True and (_load_json(bronze / "manifest.json") or {}).get("mode") == "sample":
                raise ApiError("This batch came from a sample file. Running it here would mix sample jobs with your real applications")
        elif mode == "urls":
            raw = body.get("urls") or []
            lines = [(n, u.strip()) for n, u in enumerate(raw.splitlines() if isinstance(raw, str) else raw, 1)
                     if isinstance(u, str) and u.strip()]
            urls = [u for _, u in lines]
            if not urls:
                raise ApiError("Paste one http(s) job link per line")
            bad = [(n, u) for n, u in lines if not re.match(r"https?://\S+$", u)]
            if bad:
                n, u = bad[0]
                raise ApiError(f"Line {n} is not a job link (it must start with http:// or https://): {u[:80]}"
                               + (f" · {len(bad) - 1} more lines like this" if len(bad) > 1 else ""))
            if len(urls) > 30:
                raise ApiError("At most 30 links per import")
            if self.readonly:
                raise ApiError("Demo workspace is read-only: switch to “Main” to import by link", 403)
            self._require_own_profile(s)
        elif mode != "live":
            raise ApiError("mode must be sample / bronze / urls / live")
        limit = body.get("limit")
        limit = int(limit) if limit not in (None, "") else None

        def job(task):
            from ..pipeline import run
            self._wake_ollama(s, task)
            src = sample
            if mode == "urls":
                from ..ats import fetch_job_urls, save_import
                rows, errors = fetch_job_urls(urls)
                if not rows:
                    raise TaskFailed("No jobs imported: " + "; ".join(e["error"] for e in errors))
                src = save_import(s.output_dir, rows)
                task.logs.append(f"Imported {len(rows)} jobs, saved in {self._rel(src)}; {len(errors)} failed")
            summary = run(s, sample=src, tailor=not body.get("no_tailor"), limit=limit,
                          rescore=bool(body.get("rescore")) or mode == "urls", bronze_run=bronze,
                          refresh_llm=bool(body.get("refresh_llm")))
            if mode == "urls":
                summary["imported"], summary["import_errors"] = self._rel(src), errors
            return {k: (len(v) if k in ("merged", "possible_duplicates") and isinstance(v, list) else v)
                    for k, v in summary.items()}
        title = {"sample": f"Pipeline · sample {sample.name if sample else ''}", "bronze": "Pipeline · replay Bronze",
                 "urls": f"Pipeline · import {len(urls)} links", "live": "Pipeline · live fetch"}[mode]
        return {"task": self.tasks.submit("run", title + (f" · {profile}" if profile else ""), job,
                                          {k: v for k, v in body.items()}).id}

    @staticmethod
    def _require_own_profile(s: Settings) -> None:
        from ..pipeline import require_own_profile
        try:
            require_own_profile(load_personal(s))
        except ValueError as exc:
            raise ApiError(str(exc)) from None

    def discover(self) -> dict[str, Any]:
        s = self.settings()

        def job(task):
            from ..discovery import collect
            jobs, path = collect(s)
            manifest = json.loads((path / "manifest.json").read_text(encoding="utf-8"))
            task.logs.extend("WARNING " + n for n in manifest.get("notices") or [])
            return json.loads((path / "manifest.json").read_text(encoding="utf-8")) | {"path": self._rel(path)}
        return {"task": self.tasks.submit("discover", "Fetch only", job).id}

    def experiment(self, body: dict[str, Any]) -> dict[str, Any]:
        s = self.settings()
        jobs_file = self._inside(self.root / (body.get("jobs") or "samples/jobs.json"), self.root / "samples")
        profiles_ = [p for p in (body.get("profiles", ["baseline"])) if p]
        rets = [float(x) for x in (body.get("retention", [0.7]))]

        def job(task):
            from ..experiments import load_jobs, run_experiment
            limit = int(body["limit"]) if body.get("limit") not in (None, "") else None
            out = run_experiment(s, load_jobs(jobs_file), profiles_, rets, limit=limit)
            return {"dir": self._rel(out), "results": json.loads((out / "results.json").read_text(encoding="utf-8"))}
        return {"task": self.tasks.submit("experiment", f"Experiment {','.join(profiles_)} × {rets}", job).id}

    def calibrate(self, ghost_days: int = 30) -> dict[str, Any]:
        s = self.settings()

        def job(task):
            from ..calibration import run_calibration
            path, result = run_calibration(s, ghost_days)
            return {"path": self._rel(path), **result}
        return {"task": self.tasks.submit("calibrate", "Score calibration", job).id}

    def apply_calibration(self, body: dict[str, Any]) -> dict[str, Any]:
        """Write the suggested weights and cutoff into the settings file, after you agreed to them in the interface."""
        self._guard_write()
        latest = sorted((self.settings().output_dir / "calibration").glob("*/calibration.json"))
        cal = _load_json(latest[-1]) if latest else None
        sug = (cal or {}).get("suggestion") or {}
        if not sug.get("enough_data") or not (sug.get("weights") or sug.get("min_score_to_tailor")):
            raise ApiError("There is no suggestion to use yet")
        if body.get("suggestion") != sug:
            raise ApiError("The calibration changed since this page was opened; reload it first", 409)
        text = read_text(self.root / self.ws["config"])
        for name, value in (sug.get("weights") or {}).items():
            text = set_in_yaml(text, ["matching", "weights", name], f"{float(value):.2f}")
        if sug.get("min_score_to_tailor"):
            cutoff = int(sug["min_score_to_tailor"])
            text = set_in_yaml(text, ["routing", "focus_min_score"], str(cutoff))
            if int(self.settings().get("routing.quick_min_score", 3)) > cutoff:       # quick may not start above focus
                text = set_in_yaml(text, ["routing", "quick_min_score"], str(cutoff))
        return self.save_config(text)

    def _is_fictional(self, path: Path, s: Settings) -> bool:
        from ..ats import is_import
        return not self.readonly and not is_import(s.output_dir, path)

    def samples(self) -> list[str]:
        found = sorted(self._rel(p) for p in (self.root / "samples").rglob("*.json") if "jobs" in p.name)
        imports = self.settings().output_dir / "imports"
        mine = sorted((self._rel(p) for p in imports.glob("jobs_*.json")), reverse=True) if imports.exists() else []
        return mine + sorted(found, key=lambda x: (x != "samples/jobs.json", x))

    # ------------------------------------------------------------------ reports
    def reports(self) -> dict[str, Any]:
        s = self.settings()
        ex = _load_json(self.root / "reports/examples/report.json")
        exp = _load_json(self.root / "reports/experiments/results.json")
        exp_runs = []
        for base in {s.output_dir / "experiments", self.root / "output/experiments"}:
            if base.exists():
                for p in sorted(base.iterdir(), reverse=True)[:20]:
                    if (p / "results.json").exists():
                        exp_runs.append({"dir": self._rel(p), "name": p.name})
        cal = None
        cbase = s.output_dir / "calibration"
        if cbase.exists():
            latest = sorted(cbase.glob("*/calibration.json"))
            cal = _load_json(latest[-1]) if latest else None
            if cal and cal.get("current"):
                cal["current"]["quick_min_score"] = int(s.get("routing.quick_min_score", 3))
        try:
            from ..evaluation import metrics
            m = metrics(s)
        except Exception as exc:
            m = {"note": f"Can't compute: {exc}"}
        return {"examples": ex or None, "experiments": exp or None, "experiment_runs": exp_runs,
                "calibration": cal, "metrics": m}

    def read_file(self, rel: str) -> dict[str, Any]:
        s = self.settings()
        p = self._inside(self.root / rel, self.root / "reports", self.root / "output", self.root / "output_demo",
                         s.output_dir, self.root / "README.md", self.root / "AGENTS.md")
        if p.suffix not in READABLE_SUFFIX or not p.is_file():
            raise ApiError("Can't read this kind of file", 403)
        text = p.read_text(encoding="utf-8", errors="replace")
        return {"path": self._rel(p), "text": (hide_settings(text) if p.suffix in {".yaml", ".yml"} else redact(text) if p.suffix == ".log" else text)[-400_000:], "truncated": len(text) > 400_000}

    def logs(self) -> dict[str, Any]:
        s = self.settings()
        files = []
        for base in {s.output_dir / "logs", self.root / "output/logs"}:
            if base.exists():
                files += [{"path": self._rel(p), "size": p.stat().st_size, "mtime": p.stat().st_mtime}
                          for p in base.iterdir() if p.is_file()]
        hist = []
        hp = self.root / "output/ui_tasks.jsonl"
        if hp.exists():
            hist = [x for x in (json.loads(l) for l in hp.read_text(encoding="utf-8").splitlines()[-200:] if l.strip())
                    if x.get("workspace", self.workspace) == self.workspace][-50:]
        return {"files": sorted(files, key=lambda f: -f["mtime"]), "history": hist[::-1]}

    # ------------------------------------------------------------------ settings
    def config(self) -> dict[str, Any]:
        path = self.root / self.ws["config"]
        return {"path": self.ws["config"], "text": hide_settings(read_text(path)), "readonly": self.readonly,
                "parsed": hide_values(self.settings().raw)}

    def internships(self) -> dict[str, Any]:
        return {"enabled": bool(self.settings().get("filters.include_internships", False)), "readonly": self.readonly}

    def set_internships(self, body: dict[str, Any]) -> dict[str, Any]:
        """Tick / untick "Include internship / co-op jobs": changes only the filters.include_internships line in the settings file; other content and comments stay."""
        self._guard_write()
        on = bool(body.get("enabled"))
        text = read_text(self.root / self.ws["config"])
        text = set_in_yaml(text, ["filters", "include_internships"], "true" if on else "false")
        res = self.save_config(text)
        return {"enabled": on, **res}

    # ------------------------------------------------------------------ newer versions
    def update_state(self) -> dict[str, Any]:
        """on: the setting. told: whether you have read that this asks GitHub; before that nothing is asked. The demo never asks."""
        on = not self.readonly and self.settings().get("updates.check", True) is True
        return {"on": on, "told": self.updates.told(), "current": self.updates.current, "readonly": self.readonly,
                "newer": self.updates.newer() if on else None}

    def check_updates(self) -> dict[str, Any]:
        """The interface calls this when it opens. At most one request a day, and none while the setting is off."""
        if self.update_state()["on"]:
            self.updates.check()
        return self.update_state()

    def set_updates(self, body: dict[str, Any]) -> dict[str, Any]:
        """{"on": true | false} from the note or the switch, both of which say what is asked; {"hide": version} for one version."""
        self._guard_write()
        if "hide" in body:
            self.updates.hide(str(body["hide"]))
            return self.update_state()
        on, saved = body.get("on"), {}
        if type(on) is not bool:
            raise ApiError("on must be on or off")
        if on != self.update_state()["on"]:
            text = read_text(self._settings_file())
            saved = self.save_config(set_in_yaml(text, ["updates", "check"], "true" if on else "false"))
        self.updates.accept()
        return {**self.update_state(), **saved}

    def search_form(self) -> dict[str, Any]:
        """Companies and filters as form fields."""
        from .. import settings_form
        s = self.settings()
        values = settings_form.read(s)
        return {"values": values, "directory": sum(b["source"] == "directory" for b in self.ats_boards()["boards"]),
                "readonly": self.readonly, "path": self.ws["config"]}

    def save_search_form(self, body: dict[str, Any]) -> dict[str, Any]:
        """Write the changed fields into the settings file; everything else in it, comments included, stays."""
        self._guard_write()
        from .. import settings_form
        changes = body.get("changes")
        if not isinstance(changes, dict) or not changes:
            raise ApiError("Nothing to save")
        try:
            changes = settings_form.check(changes)
            text = settings_form.apply(read_text(self.root / self.ws["config"]), changes)
        except settings_form.FormError as exc:
            raise ApiError(str(exc)) from None
        return {**self.save_config(text), "values": settings_form.read(self.settings())}

    def cleanup(self, body: dict[str, Any]) -> dict[str, Any]:
        """Old batches, cached answers, logs and backups: a list first, deleted only with apply."""
        from ..cleanup import clean
        apply = body.get("apply") is True
        if apply:
            self._guard_write()
            if self.tasks.busy():
                raise ApiError("A task is running. Clean up after it finishes")
        try:
            out = clean(self.settings(), body.get("days", 30), apply=apply)
        except ValueError as exc:
            raise ApiError(str(exc)) from None
        items = [{**x, "path": self._rel(Path(x["path"]))} for x in out["items"]]
        return {**out, "items": items[:200], "failed": [self._rel(Path(p)) for p in out["failed"]]}

    def save_config(self, text: str) -> dict[str, Any]:
        self._guard_write()
        try:
            data = parse_yaml(text, "settings.yaml")
            as_mapping(data, "settings.yaml")
        except Explained as exc:
            raise ApiError(str(exc)) from None
        self._no_secrets(text)
        if data is None:
            raise ApiError("The settings are empty. To go back to the defaults, write {} instead")
        return self._save_settings(text)

    def init_personal(self) -> dict[str, Any]:
        """Copy the examples to real files (never overwrites existing ones)."""
        self._guard_write()
        s = self.settings()
        made = []
        for name in ("profile", "story_bank", "answer_bank"):
            src, dst = s.data_dir / f"{name}.example.yaml", s.data_dir / f"{name}.yaml"
            if not dst.exists() and src.exists():
                shutil.copy(src, dst)
                made.append(self._rel(dst))
        return {"created": made}


def _matched_skills(detail: str | None) -> list[str]:
    """The skills a posting names that you have, for the job card; the required ones first. Nothing is worked out here, only read."""
    try:
        match = json.loads(detail or "{}")
    except ValueError:
        return []
    rows = [r for r in match.get("skill_rows") or [] if r.get("tier") == "have" and r.get("term")]
    if not rows:
        return list(match.get("matched_skills") or [])
    return [r["term"] for r in sorted(rows, key=lambda r: r.get("priority") == "nice")]


def _load_json(path: Path) -> dict:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
