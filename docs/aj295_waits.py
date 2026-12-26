"""Run with pytest on Unix. Fake transport, real files, a separate process for the late response."""
import errno
import fcntl
import json
import multiprocessing
from pathlib import Path

import pytest
from aj258_waits import Clock, GH, LEVER, Transport, ask, ats, trial

HOST = "boards-api.greenhouse.io"


def deadlines(path):
    return [json.loads(p.read_text()) for p in [path, *path.parent.glob("*.note")] if p.exists()]


def late(path, started, release, fallback, seconds):
    with pytest.MonkeyPatch.context() as patch:
        clock = Clock()
        patch.setattr(ats.time, "time", lambda: clock.now + .75)

        def respond(url, n):
            assert n == 1
            started.set()
            assert release.wait(15)
            clock.now = .5
            return 429, {"Retry-After": str(seconds)}, ""

        def unavailable(*args):
            raise OSError(errno.ENOTSUP, "simulated missing lock")

        if fallback:
            patch.setattr(fcntl, "flock", unavailable)
        net = Transport(patch, respond, clock)
        client = ats.Http(sleep=clock.sleep, clock=lambda: clock.now, waits=path)
        assert ask(client, GH) == "deferred" and len(net.asked) == 1


@pytest.mark.parametrize("fallback", [False, True], ids=["lock", "note"])
@pytest.mark.parametrize("first,second", [(900, 3600), (3600, 3602), (3600, 3600)])
def test_late(tmp_path, monkeypatch, fallback, first, second):
    path, clock = tmp_path / "waits.json", Clock()
    ats._ASKED.clear()
    ctx = multiprocessing.get_context("spawn")
    started, release = ctx.Event(), ctx.Event()
    p = ctx.Process(target=late, args=(path, started, release, fallback, second))
    p.start()
    try:
        assert started.wait(15)
        monkeypatch.setattr(ats.time, "time", lambda: clock.now + .75)
        net = Transport(monkeypatch, lambda u, n: (429, {"Retry-After": str(first)}, "") if n == 1 else "{}", clock)
        client = ats.Http(sleep=clock.sleep, clock=lambda: clock.now, waits=path)
        assert ask(client, GH) == "deferred"
    finally:
        release.set()
        p.join(30)
    assert p.exitcode == 0
    before = deadlines(path)
    due = second + .5
    assert max(d[HOST] for d in before) == due + .75
    clock.now = first
    ask(client, GH)
    after = deadlines(path)
    ats._ASKED.clear()
    clock.now = first + .25
    ask(ats.Http(sleep=clock.sleep, clock=lambda: clock.now, waits=path), GH)
    print(first, second, fallback, before, after, net.asked)
    assert all(t >= due for t, _ in net.asked[1:]) and max(d.get(HOST, 0) for d in after) == due + .75
    if len(net.asked) == 1:
        clock.now = due
        assert ask(client, GH) == "ok"
    assert net.asked[-1][0] == due


@pytest.mark.parametrize("fault", [False, True], ids=["normal", "one-read-error"])
def test_unrelated_writer(tmp_path, fault):
    path = tmp_path / "waits.json"
    ats._ASKED.clear()
    assert trial(path, 0, GH, 3600) == 1
    ats._ASKED.clear()
    original, errors = Path.read_text, []
    with pytest.MonkeyPatch.context() as patch:
        def read(p, *args, **kwargs):
            if p == path and fault and not errors:
                errors.append(p)
                raise OSError(errno.EIO, "one transient read error")
            return original(p, *args, **kwargs)
        patch.setattr(Path, "read_text", read)
        assert trial(path, 1, LEVER, 900) == 1
    assert len(errors) == int(fault)
    ats._ASKED.clear()
    print(deadlines(path))
    assert trial(path, 2, GH) == 0
