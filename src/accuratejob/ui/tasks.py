"""后台任务：流水线、抓取、实验、简历解析等耗时操作在线程里跑，界面轮询进度和日志。

- 每个任务有自己的日志缓冲（只收本线程产生的 logging 记录），界面按偏移量增量读取
- 写数据库 / 抓取类任务互斥（kind 属于 EXCLUSIVE 时同一时间只允许一个），避免两个流水线同时写 SQLite
- 任务结果保存在内存里；重启服务后只保留在 output/ui_tasks.jsonl 的摘要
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
    stop: threading.Event = field(default_factory=threading.Event, repr=False)

    def view(self, since: int = 0, with_result: bool = True) -> dict[str, Any]:
        return {"id": self.id, "kind": self.kind, "title": self.title, "status": self.status,
                "created": self.created, "started": self.started, "finished": self.finished,
                "seconds": round((self.finished or time.time()) - (self.started or self.created), 1),
                "log_count": len(self.logs), "logs": self.logs[since:], "error": self.error,
                "params": self.params, "result": self.result if with_result else None,
                "stopping": self.stop.is_set() and self.status in ("queued", "running")}


class _ThreadLogHandler(logging.Handler):
    def __init__(self, manager: "TaskManager"):
        super().__init__(logging.INFO)
        self.manager = manager
        self.setFormatter(logging.Formatter("%(asctime)s %(levelname)-7s %(name)s · %(message)s", "%H:%M:%S"))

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
        handler = _ThreadLogHandler(self)
        root = logging.getLogger()
        if root.level > logging.INFO or root.level == logging.NOTSET:
            root.setLevel(logging.INFO)
        root.addHandler(handler)
        self.handler = handler

    def busy(self) -> Task | None:
        return next((t for t in self.tasks.values() if t.kind in EXCLUSIVE and t.status in ("queued", "running")), None)

    def submit(self, kind: str, title: str, fn: Callable[[Task], Any], params: dict | None = None) -> Task:
        with self.lock:
            if kind in EXCLUSIVE and (b := self.busy()):
                raise RuntimeError(f"已有任务在运行：{b.title}（{b.id}）。等它结束再启动。")
            t = Task(id=uuid.uuid4().hex[:10], kind=kind, title=title, params=params or {})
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
        except cancel.Cancelled:
            t.status = "cancelled"
            t.error = "已按要求停止：已写入的结果保留，正在进行的那一步没有完成"
            t.logs.append(t.error)
        except BaseException as exc:          # SystemExit 也要显示给界面
            t.status = "failed"
            t.error = f"{type(exc).__name__}: {exc}"
            t.logs.append(traceback.format_exc(limit=6))
        finally:
            t.finished = time.time()
            cancel.unbind()
            self.by_thread.pop(threading.get_ident(), None)
            self._persist(t)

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
        """请求停止。任务在下一个检查点退出（每次搜索、每个职位、每次请求或节流等待）。"""
        t = self.tasks.get(task_id)
        if t is not None and t.status in ("queued", "running"):
            if not t.stop.is_set():
                t.stop.set()
                t.logs.append(time.strftime("%H:%M:%S") + " 收到停止请求：会在下一个检查点停下（当前这次请求或模型调用会先完成）")
        return t

    def get(self, task_id: str) -> Task | None:
        return self.tasks.get(task_id)

    def list(self) -> list[dict[str, Any]]:
        return [t.view(len(t.logs), with_result=False) for t in sorted(self.tasks.values(), key=lambda t: -t.created)]

    def wait(self, task_id: str, timeout: float = 30) -> Task:
        end = time.time() + timeout
        t = self.tasks[task_id]
        while t.status in ("queued", "running") and time.time() < end:
            time.sleep(0.05)
        return t

    def close(self) -> None:
        logging.getLogger().removeHandler(self.handler)
