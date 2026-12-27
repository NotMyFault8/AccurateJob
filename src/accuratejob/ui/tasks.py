"""Background tasks: slow work such as the pipeline, fetches, experiments and resume parsing runs in threads; the interface polls progress and logs.

- Each task has its own log buffer (only logging records from its own thread), read in steps by offset
- Tasks that write the database / fetch are mutually exclusive (one at a time when kind is in EXCLUSIVE), so two pipelines never write SQLite together
- Results are kept in memory; after a restart only the summaries in output/ui_tasks.jsonl remain
"""

from __future__ import annotations

import json
import logging
import threading
import time
import traceback
import uuid
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable

from .. import cancel
from ..privacy import SafeFormatter, quiet_clients, redact, without_values

class TaskFailed(RuntimeError):
    """A task stopped for a reason it explains itself; shown without a traceback. Other errors whose class sets
    for_user = True are shown the same way."""
    for_user = True


EXPECTED = (TaskFailed, SystemExit, ConnectionError, TimeoutError, FileNotFoundError, PermissionError)

EXCLUSIVE = {"run", "discover", "experiment", "style", "calibrate", "ats_test", "verify"}


@dataclass
class Task:
    id: str
    kind: str
    title: str
    status: str = "queued"           # queued | running | done | failed | cancelled
    created: float = field(default_factory=time.time)
    started: float | None = None
    finished: float | None = None
    logs: list[str] = field(default_factory=list)
    result: Any = None
    error: str = ""
    params: dict[str, Any] = field(default_factory=dict)
    progress: dict[str, Any] = field(default_factory=dict)      # numbers for a bar, for tasks that know them
    workspace: str = ""
    stop: threading.Event = field(default_factory=threading.Event, repr=False)
    over: threading.Event = field(default_factory=threading.Event)       # set last, after the history is written

    def view(self, since: int = 0, with_result: bool = True) -> dict[str, Any]:
        return {"id": self.id, "kind": self.kind, "title": self.title, "status": self.status,
                "created": self.created, "started": self.started, "finished": self.finished,
                "seconds": round((self.finished or time.time()) - (self.started or self.created), 1),
                "log_count": len(self.logs), "logs": self.logs[since:], "error": self.error,
                "params": self.params, "progress": self.progress, "result": self.result if with_result else None, "workspace": self.workspace,
                "stopping": self.stop.is_set() and self.status in ("queued", "running")}


class _ThreadLogHandler(logging.Handler):
    def __init__(self, manager: "TaskManager"):
        super().__init__(logging.INFO)
        self.manager = manager
        self.setFormatter(SafeFormatter("%(asctime)s %(levelname)-7s %(name)s · %(message)s", "%H:%M:%S"))

    def emit(self, record: logging.LogRecord) -> None:
        task = self.manager.by_thread.get(threading.get_ident())
        if task is not None:
            try:
                task.logs.append(self.format(record))
                if len(task.logs) > 5000:
                    del task.logs[:1000]
            except Exception:
                pass


class TaskManager:
    def __init__(self, history_path: Path | None = None):
        self.tasks: dict[str, Task] = {}
        self.by_thread: dict[int, Task] = {}
        self.lock = threading.Lock()
        self.history_path = history_path
        self.scope = ""                   # the interface's workspace; each task records the one it was started in
        handler = _ThreadLogHandler(self)
        root = logging.getLogger()
        if root.level > logging.INFO or root.level == logging.NOTSET:
            root.setLevel(logging.INFO)
        root.addHandler(handler)
        quiet_clients()
        self.handler = handler

    def busy(self) -> Task | None:
        return next((t for t in self.tasks.values() if t.kind in EXCLUSIVE and t.status in ("queued", "running")), None)

    def submit(self, kind: str, title: str, fn: Callable[[Task], Any], params: dict | None = None) -> Task:
        with self.lock:
            if kind in EXCLUSIVE and (b := self.busy()):
                raise RuntimeError(f"A task is already running: {b.title} ({b.id}). Start this after it finishes.")
            t = Task(id=uuid.uuid4().hex[:10], kind=kind, title=title, params=params or {}, workspace=self.scope)
            self.tasks[t.id] = t
        th = threading.Thread(target=self._run, args=(t, fn), daemon=True, name=f"task-{t.id}")
        th.start()
        return t

    def _run(self, t: Task, fn: Callable[[Task], Any]) -> None:
        self.by_thread[threading.get_ident()] = t
        cancel.bind(t.stop)
        t.status, t.started = "running", time.time()
        try:
            cancel.check()
            t.result = fn(t)
            t.status = "done"
        except cancel.Cancelled:              # the status goes last: whoever waits on it then sees the whole log
            t.error = "Stopped on request: results already written are kept; the step in progress did not finish"
            t.logs.append(t.error)
            t.status = "cancelled"
        except BaseException as exc:          # show SystemExit in the interface too
            if isinstance(exc, EXPECTED) or getattr(exc, "for_user", False):
                t.error = redact(exc) or type(exc).__name__      # a message written for you (a bad link, a missing file)
                t.logs.append(t.error)
            else:
                t.error = redact(without_values(f"{type(exc).__name__}: {exc}"))
                t.logs.append(redact(without_values(traceback.format_exc(limit=6))))
            t.status = "failed"
        finally:
            t.finished = time.time()
            cancel.unbind()
            self.by_thread.pop(threading.get_ident(), None)
            self._persist(t)
            t.over.set()

    def _persist(self, t: Task) -> None:
        if not self.history_path:
            return
        try:
            self.history_path.parent.mkdir(parents=True, exist_ok=True)
            with self.history_path.open("a", encoding="utf-8") as f:
                f.write(json.dumps({k: v for k, v in t.view(with_result=False).items() if k not in ("logs", "result")},
                                   ensure_ascii=False, default=str) + "\n")
        except OSError:
            pass

    def cancel(self, task_id: str) -> Task | None:
        """Request a stop. The task exits at the next checkpoint (each search, job, request or throttle wait)."""
        t = self.tasks.get(task_id)
        if t is not None and t.status in ("queued", "running"):
            if not t.stop.is_set():
                t.stop.set()
                t.logs.append(time.strftime("%H:%M:%S") + " Stop requested: will stop at the next checkpoint (the current request or model call finishes first)")
        return t

    def get(self, task_id: str) -> Task | None:
        return self.tasks.get(task_id)

    def list(self, workspace: str | None = None) -> list[dict[str, Any]]:
        return [t.view(len(t.logs), with_result=False) for t in sorted(self.tasks.values(), key=lambda t: -t.created)
                if workspace is None or t.workspace == workspace]

    def wait(self, task_id: str, timeout: float = 30) -> Task:
        """Until the task is over and in the history."""
        t = self.tasks[task_id]
        t.over.wait(timeout)
        return t

    def close(self) -> None:
        logging.getLogger().removeHandler(self.handler)
