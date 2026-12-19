"""界面“停止”：协作式停止，在检查点和节流等待中退出。全部离线。"""
import threading
import time

from accuratejob import cancel
from accuratejob.ui.tasks import TaskManager


def test_stop_interrupts_a_long_throttle_wait():
    tm = TaskManager()
    started = threading.Event()

    def job(task):
        started.set()
        cancel.sleep(300)               # 像 LinkedIn 429 后的 205 秒退避
        return "should not finish"

    t = tm.submit("run", "长等待", job)
    assert started.wait(2)
    t0 = time.time()
    tm.cancel(t.id)
    tm.wait(t.id, timeout=5)
    assert t.status == "cancelled"
    assert time.time() - t0 < 3
    assert t.result is None and "停止" in t.error
    assert any("收到停止请求" in line for line in t.logs)
    assert tm.busy() is None            # 停下后可以马上启动新任务
    tm.close()


def test_stop_is_seen_at_checkpoints_even_inside_except_exception():
    tm = TaskManager()
    go = threading.Event()
    seen = []

    def job(task):
        go.wait(2)
        for i in range(1000):
            try:
                cancel.check()          # Cancelled 是 BaseException，不会被 except Exception 吞掉
            except Exception:
                seen.append("swallowed")
            time.sleep(0.01)
        return "done"

    t = tm.submit("run", "循环", job)
    tm.cancel(t.id)
    go.set()
    tm.wait(t.id, timeout=5)
    assert t.status == "cancelled" and not seen
    tm.close()


def test_cancel_finished_task_is_a_noop_and_cli_sleep_is_plain():
    tm = TaskManager()
    t = tm.submit("misc", "快任务", lambda task: 1)
    tm.wait(t.id)
    tm.cancel(t.id)
    assert t.status == "done" and t.view()["stopping"] is False
    t0 = time.time()
    cancel.sleep(0.05)                  # 没有绑定任务（命令行）时就是普通 sleep
    assert time.time() - t0 >= 0.04
    tm.close()
