""" "Stop" in the interface: cooperative, exits at checkpoints and during throttle waits. All offline."""
import threading
import time

from accuratejob import cancel
from accuratejob.ui.tasks import TaskManager


def test_stop_interrupts_a_long_throttle_wait():
    tm = TaskManager()
    started = threading.Event()

    def job(task):
        started.set()
        cancel.sleep(300)               # like the 205 s backoff after a LinkedIn 429
        return "should not finish"

    t = tm.submit("run", "long wait", job)
    assert started.wait(2)
    t0 = time.time()
    tm.cancel(t.id)
    tm.wait(t.id, timeout=5)
    assert t.status == "cancelled"
    assert time.time() - t0 < 3
    assert t.result is None and "Stop" in t.error
    assert any("Stop requested" in line for line in t.logs)
    assert tm.busy() is None            # a new task can start right after stopping
    tm.close()


def test_stop_is_seen_at_checkpoints_even_inside_except_exception():
    tm = TaskManager()
    go = threading.Event()
    seen = []

    def job(task):
        go.wait(2)
        for i in range(1000):
            try:
                cancel.check()          # Cancelled is a BaseException and isn't swallowed by except Exception
            except Exception:
                seen.append("swallowed")
            time.sleep(0.01)
        return "done"

    t = tm.submit("run", "loop", job)
    tm.cancel(t.id)
    go.set()
    tm.wait(t.id, timeout=5)
    assert t.status == "cancelled" and not seen
    tm.close()


def test_cancel_finished_task_is_a_noop_and_cli_sleep_is_plain():
    tm = TaskManager()
    t = tm.submit("misc", "quick task", lambda task: 1)
    tm.wait(t.id)
    tm.cancel(t.id)
    assert t.status == "done" and t.view()["stopping"] is False
    t0 = time.time()
    cancel.sleep(0.05)                  # an ordinary sleep when no task is bound (command line)
    assert time.time() - t0 >= 0.04
    tm.close()
