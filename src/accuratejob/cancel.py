"""Cooperative stopping of background tasks.

Python threads can't be killed from outside, so stopping is cooperative: the interface sets a stop flag,
and the task raises Cancelled when it sees it at a checkpoint (between searches, between jobs, during throttle waits).
Jobs already in the database are kept; the request or model call in progress finishes first.

Cancelled subclasses BaseException so `except Exception` in connectors (e.g. treating errors as rate limits) can't swallow it.
On the command line no flag is bound, so sleep / check are just time.sleep / a no-op.
"""
from __future__ import annotations

import threading
import time

_events: dict[int, tuple[threading.Event, ...]] = {}


class Cancelled(BaseException):
    pass


def bind(*events: threading.Event) -> None:
    """This thread stops when any of these is set."""
    _events[threading.get_ident()] = events


def bound() -> tuple[threading.Event, ...]:
    """What stops this thread, for threads that work for it."""
    return _events.get(threading.get_ident(), ())


def unbind() -> None:
    _events.pop(threading.get_ident(), None)


def requested() -> bool:
    mine = _events.get(threading.get_ident())
    if mine is not None:
        return any(e.is_set() for e in mine)
    # Worker threads started by third-party libraries aren't bound: they stop if any task asked to stop.
    # The interface runs one fetch / pipeline task at a time, so no other long task is stopped by mistake.
    return any(e.is_set() for events in list(_events.values()) for e in events)


def check() -> None:
    if requested():
        raise Cancelled("Stopped as requested")


def sleep(seconds: float) -> None:
    """A sleep that a stop request can interrupt."""
    end = time.monotonic() + max(0.0, seconds)
    while True:
        check()
        left = end - time.monotonic()
        if left <= 0:
            return
        mine = _events.get(threading.get_ident())
        if mine:
            mine[0].wait(min(left, 1.0 if len(mine) == 1 else 0.2))
        else:
            time.sleep(min(left, 0.5))
