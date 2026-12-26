"""Offline Retry-After controls and two overlapping writes to the same waits.json."""
import json
import multiprocessing
import os
from pathlib import Path
from tempfile import TemporaryDirectory

from pytest import MonkeyPatch
from test_aj207_sites import Clock, Transport

from accuratejob import ats

GH = "https://boards-api.greenhouse.io/x"
LEVER = "https://api.lever.co/x"


def ask(client, url):
    try:
        client.json(url)
    except ats.NotNow:
        return "deferred"
    return "ok"


def trial(path, now, url, wait=None, gate=None):
    """Each process has its own in-memory cache and shares only the waits file."""
    with MonkeyPatch.context() as patch:
        c = Clock()
        c.now = now
        patch.setattr(ats.time, "time", lambda: c.now + .75)
        net = Transport(patch, lambda u, n: (429, {"Retry-After": str(wait)}, "") if wait else "{}", c)
        if gate:
            barrier, first, done = gate
            replace = os.replace

            def ordered(src, dst):
                # Both temporary files now exist. Publish one, then the other.
                barrier.wait(timeout=15)
                if not first:
                    assert done.wait(timeout=15)
                replace(src, dst)
                if first:
                    done.set()

            patch.setattr(os, "replace", ordered)
        http = ats.Http(sleep=c.sleep, clock=lambda: c.now, waits=path)
        result = ask(http, url)
        print(now, url, wait, result, net.asked, flush=True)
        return len(net.asked)


def controls(path):
    for delay in ("600", "601", "Thu, 01 Jan 1970 00:05:00 GMT", "3600", "604802", "2592002"):
        with MonkeyPatch.context() as patch:
            c = Clock()
            patch.setattr(ats.time, "time", lambda: c.now + .75)
            ats._ASKED.clear()
            net = Transport(patch, lambda u, n: (429, {"Retry-After": delay}, "") if n == 1 else "{}", c)
            shared = path / f"wait-{delay[:3]}.json"

            def client():
                return ats.Http(sleep=c.sleep, clock=lambda: c.now, waits=shared)

            a, b = client(), client()
            result = [ask(a, GH)]
            if result == ["deferred"]:
                c.now = 2 if delay == "601" else 1
                result.append(ask(a, GH))
                ats._ASKED.clear()
                result.append(ask(b, GH))
                ats._ASKED.clear()
                result.append(ask(client(), GH))
            print(delay, result, [t for t, _ in net.asked])
    ats._ASKED.clear()


def main(root):
    controls(root)
    ctx = multiprocessing.get_context("spawn")
    file = root / "serial.json"
    for now, wait in [(0, 3600), (1, None), (3600, None)]:
        p = ctx.Process(target=trial, args=(file, now, GH, wait))
        p.start()
        p.join(30)
        assert p.exitcode == 0
    misses = 0
    for other, short, at in [(LEVER, 3600, 1), (GH, 900, 901)]:
        path = root / f"race-{at}.json"
        barrier, done = ctx.Barrier(2), ctx.Event()
        workers = [ctx.Process(target=trial, args=(path, 0, url, wait, (barrier, first, done)))
                   for url, wait, first in [(GH, 3600, True), (other, short, False)]]
        for p in workers:
            p.start()
        for p in workers:
            p.join(30)
            assert p.exitcode == 0
        print("After both writes", json.loads(path.read_text()))
        ats._ASKED.clear()
        misses += trial(path, at, GH)
    print("Early requests", misses)
    return int(bool(misses))


if __name__ == "__main__":
    with TemporaryDirectory() as tmp:
        raise SystemExit(main(Path(tmp)))
