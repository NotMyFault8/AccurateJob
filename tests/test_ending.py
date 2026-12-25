"""AJ-082 P1-01: however closing the app and starting Ollama fall together, nothing that this program started stays behind."""
import subprocess
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor

import pytest

from accuratejob import local_models as lm
from accuratejob.config import Settings
from accuratejob.ui.api import ApiError, App

SLEEP = [sys.executable, "-c", "import time; print('up', flush=True); time.sleep(60)"]
STUBBORN = [sys.executable, "-c", "import signal, time; signal.signal(signal.SIGTERM, signal.SIG_IGN); print('up', flush=True); time.sleep(60)"]


def program(command=SLEEP):
    p = subprocess.Popen(command, stdout=subprocess.PIPE)
    p.stdout.readline()
    return p


@pytest.fixture
def app(tmp_path, monkeypatch):
    """Two configured addresses, whose programs are real but harmless. .up says which answer; .asked counts the questions."""
    app = App(tmp_path, probe_ollama=False)
    app.up, app.asked, app.made, app.gate, app.starting = set(), [], [], threading.Event(), threading.Event()
    app.hosts, app.command = ["http://127.0.0.1:11434", "http://127.0.0.1:11500"], SLEEP
    app.gate.set()

    def status(s=None):
        app.asked.append(1)
        servers = [{"host": h, "running": h in app.up} for h in app.hosts]
        return {"running": all(x["running"] for x in servers), "servers": servers}

    def serve(root, host, log=None):
        app.starting.set()
        assert app.gate.wait(10)
        app.made.append(program(app.command))
        app.up.add(host)
        return app.made[-1]
    monkeypatch.setattr(app, "ollama_status", status)
    monkeypatch.setattr(lm, "serve_ollama", serve)
    yield app
    app.gate.set()
    app.end()
    app.tasks.close()
    for p in app.made:
        p.kill()
        p.wait(5)
        p.stdout.close()


def test_closing_while_one_is_being_started(app):
    app.gate.clear()
    with ThreadPoolExecutor(4) as pool:
        start = pool.submit(app.start_ollama)
        assert app.starting.wait(5)
        ends = [pool.submit(app.end) for _ in range(2)]
        time.sleep(.2)
        assert not any(e.done() for e in ends), "both wait for the start that is under way"
        app.gate.set()
        [e.result(10) for e in ends]
        with pytest.raises(ApiError, match="closing"):
            start.result(10)
    assert len(app.made) == 1 and app.made[0].returncode is not None and app.ollama_procs == []        # the second address isn't started any more


def test_after_closing_nothing_starts_and_nobody_is_asked(app):
    app.start_ollama()
    assert len(app.made) == 2 and all(p.poll() is None for p in app.made)
    app.asked.clear()
    app.end()
    app.end()
    assert app.asked == [] and all(p.returncode is not None for p in app.made)
    app.up.clear()
    with pytest.raises(ApiError, match="closing"):
        app.start_ollama()
    assert len(app.made) == 2


def test_your_own_ollama_goes_on_and_stop_and_start_still_work(app):
    mine = program()
    app.up.add(app.hosts[0])                                # yours answers at the first address
    try:
        assert app.start_ollama()["running"] and len(app.made) == 1
        app.stop_ollama()
        assert app.made[0].returncode is not None and mine.poll() is None
        app.up.discard(app.hosts[1])
        assert app.start_ollama()["running"] and len(app.made) == 2 and app.made[1].poll() is None
        app.end()
        assert app.made[1].returncode is not None and mine.poll() is None
    finally:
        mine.kill()
        mine.wait(5)
        mine.stdout.close()


def test_stopping_during_a_slow_start_ends_the_wait(app, monkeypatch):
    app.hosts = app.hosts[:1]
    serve = lm.serve_ollama
    monkeypatch.setattr(lm, "serve_ollama", lambda *a: (serve(*a), app.up.clear())[0])          # started, but it doesn't answer yet
    with ThreadPoolExecutor(1) as pool:
        start = pool.submit(app.start_ollama)
        while not app.ollama_procs:
            time.sleep(.01)
        app.stop_ollama()
        begin = time.monotonic()
        assert start.result(10)["running"] is False and time.monotonic() - begin < 3


@pytest.mark.skipif(sys.platform == "win32", reason="signals work differently on Windows")
def test_a_program_that_takes_no_notice_is_ended_and_waited_for():
    p = program(STUBBORN)
    lm.end_program(p, wait=.3)
    assert p.returncode == -9
    lm.end_program(p)                                               # already gone: nothing to do
    p.stdout.close()


def test_a_command_waits_for_what_it_stops():
    procs = lm.Started([program(), program()])
    procs.terminate()
    assert all(p.returncode is not None for p in procs)
    for p in procs:
        p.stdout.close()


def test_a_start_that_never_answers_leaves_nothing(tmp_path, monkeypatch):
    p = program()
    monkeypatch.setattr(lm, "ollama_up", lambda host, timeout=2: False)
    monkeypatch.setattr(lm, "serve_ollama", lambda *a: p)
    s = Settings({"llm": {"local": {"backend": "ollama", "host": "http://localhost:11434"}}}, root=tmp_path)
    assert lm.ensure_ollama(s, wait=.1) is None and p.returncode is not None
    p.stdout.close()
