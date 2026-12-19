"""后台任务的协作式停止。

Python 线程不能从外部强行结束，所以“停止”是协作式的：界面设置停止标志，
任务在检查点（每次搜索之间、每个职位之间、每次节流等待中）看到标志后抛出 Cancelled 退出。
已经写进数据库的职位保留；正在进行的那一次请求或模型调用会先跑完。

Cancelled 继承 BaseException：连接器里的 `except Exception`（例如把异常当作限流处理）不会把它吞掉。
命令行运行时没有绑定任何标志，sleep / check 等同于 time.sleep / 空操作。
"""
from __future__ import annotations

import threading
import time

_events: dict[int, threading.Event] = {}


class Cancelled(BaseException):
    pass


def bind(event: threading.Event) -> None:
    _events[threading.get_ident()] = event


def unbind() -> None:
    _events.pop(threading.get_ident(), None)


def _requested() -> bool:
    ev = _events.get(threading.get_ident())
    if ev is not None:
        return ev.is_set()
    # 第三方库自己开的工作线程（JobSpy 用线程池）没有绑定：只要有任务要求停止就停。
    # 界面同一时间只跑一个抓取 / 流水线任务，所以不会误停别的长任务。
    return any(e.is_set() for e in list(_events.values()))


def check() -> None:
    if _requested():
        raise Cancelled("已按要求停止")


def sleep(seconds: float) -> None:
    """可被停止打断的 sleep。"""
    end = time.monotonic() + max(0.0, seconds)
    while True:
        check()
        left = end - time.monotonic()
        if left <= 0:
            return
        ev = _events.get(threading.get_ident())
        if ev is not None:
            if ev.wait(min(left, 1.0)):
                raise Cancelled("已按要求停止")
        else:
            time.sleep(min(left, 0.5))
