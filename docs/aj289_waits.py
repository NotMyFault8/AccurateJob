"""Offline timing checks. Import the AJ-258 harness from 7198ff9."""
import errno
import fcntl
import json
import multiprocessing
import os
from pathlib import Path
from tempfile import TemporaryDirectory

from aj258_waits import GH, LEVER, Clock, Transport, ask, ats, controls, trial
from pytest import MonkeyPatch


def process(ctx, *args):
    p = ctx.Process(target=trial, args=args)
    p.start()
    p.join(30)
    assert p.exitcode == 0


def writer(path, group, wait, inside, blocked, first):
    """Hold the first replace until a second process actually contends for the lock."""
    with MonkeyPatch.context() as patch:
        if first:
            replace = os.replace

            def publish(src, dst):
                inside.set()
                assert blocked.wait(15)
                replace(src, dst)

            patch.setattr(os, "replace", publish)
        else:
            assert inside.wait(15)
            flock = fcntl.flock

            def watch(*args):
                try:
                    return flock(*args)
                except BlockingIOError:
                    blocked.set()
                    raise

            patch.setattr(fcntl, "flock", watch)
        assert trial(path, 0, group, wait) == 1


def overlap(ctx, path, other, short, at):
    inside, blocked = ctx.Event(), ctx.Event()
    ps = [ctx.Process(target=writer, args=(path, url, seconds, inside, blocked, first))
          for url, seconds, first in [(GH, 3600, True), (other, short, False)]]
    for p in ps:
        p.start()
    for p in ps:
        p.join(35)
        assert p.exitcode == 0
    print("after contention", path.read_text())
    assert blocked.is_set()
    assert json.loads(path.read_text()) == {"boards-api.greenhouse.io": 3600.75} | (
        {"api.lever.co": 3600.75} if other == LEVER else {})
    ats._ASKED.clear()
    assert trial(path, at, GH) == 0
    assert trial(path, 3600, GH) == 1


def in_flight(ctx, path, seconds):
    """The first client's request is in flight when a separate run receives 3600."""
    ats._ASKED.clear()
    with MonkeyPatch.context() as patch:
        c = Clock()
        patch.setattr(ats.time, "time", lambda: c.now + .75)

        def answer(url, n):
            if n == 1:
                process(ctx, path, 0, GH, 3600)
                return 429, {"Retry-After": str(seconds)}, ""
            return "{}"

        net = Transport(patch, answer, c)
        client = ats.Http(sleep=c.sleep, clock=lambda: c.now, waits=path)
        first = ask(client, GH)
        print("after short response", seconds, first, path.read_text(), client.held, client._known)
        if first == "deferred":
            c.now = seconds + 1
            ask(client, GH)
        print("original caller", net.asked, "file", path.read_text())
    ats._ASKED.clear()
    fresh = trial(path, seconds + 2, GH)
    return sum(t < 3600 for t, _ in net.asked[1:]) + fresh


def no_lock(path):
    ats._ASKED.clear()
    with MonkeyPatch.context() as patch:
        def unsupported(*args):
            raise OSError(errno.ENOTSUP, "fixture without flock")

        patch.setattr(fcntl, "flock", unsupported)
        assert trial(path, 0, GH, 3600) == 1
        assert trial(path, 1, GH) == 0
    print("persisted without flock", path.exists())
    ats._ASKED.clear()
    return trial(path, 2, GH)


def main(root):
    ctx = multiprocessing.get_context("spawn")
    controls(root)
    for now, wait in [(0, 3600), (1, None), (3600, None)]:
        process(ctx, root / "serial.json", now, GH, wait)
    if hasattr(ats.Http, "_writing"):
        overlap(ctx, root / "two.json", LEVER, 3600, 1)
        overlap(ctx, root / "one.json", GH, 900, 901)
    misses = [in_flight(ctx, root / str(s), s) for s in (900, 300)]
    lost = no_lock(root / "unsupported.json")
    print("Early calls by scenario", misses, "restart without flock", lost)
    return int(any(misses) or lost)


if __name__ == "__main__":
    with TemporaryDirectory() as tmp:
        raise SystemExit(main(Path(tmp)))
