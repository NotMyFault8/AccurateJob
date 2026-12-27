"""AJ-082 P1-01, AJ-091: however closing the app and starting Ollama fall together, nothing that this program started stays behind."""
import logging
import os
import signal
import socket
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
    assert lm.end_programs([p], wait=.3) == []
    assert p.returncode == -9
    assert lm.end_programs([p]) == []                                               # already gone: nothing to do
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


# ---------------------------------------------------------------- AJ-091: trouble with one, twice, and signals at any moment
class Refuses:
    """A program that can't be asked to end the first time (or never)."""
    def __init__(self, proc, times=1, also=()):
        self.proc, self.times, self.also = proc, times, also

    def _try(self, name, *a):
        if (name == "terminate" or name in self.also) and self.times:
            self.times -= name == "terminate" or self.times > 5
            raise OSError("MARKSECRET in the text")
        return getattr(self.proc, name)(*a)

    def __getattr__(self, name):
        return (lambda *a: self._try(name, *a)) if name in {"terminate", "kill", "wait", "poll"} else getattr(self.proc, name)


def test_trouble_with_one_doesnt_keep_the_other_running(caplog):
    procs = [program(), program(STUBBORN), program()]
    try:
        with caplog.at_level(logging.WARNING):
            assert lm.end_programs([Refuses(procs[0]), procs[1], procs[2]], wait=.5) == []
        assert all(p.returncode is not None for p in procs) and "OSError" in caplog.text and "MARKSECRET" not in caplog.text
    finally:
        for p in procs:
            p.kill()
            p.wait(5)
            p.stdout.close()


@pytest.mark.parametrize("ask", ["poll", "terminate", "wait", "kill"])
@pytest.mark.parametrize("time_it_fails", [1, 2, 3])
def test_one_that_fails_at_any_question_doesnt_stop_the_others(ask, time_it_fails):
    """AJ-106: the state of a program is asked more than once, and each of these can fail."""
    from unittest.mock import Mock

    from accuratejob.local_models import end_programs

    def program(broken):
        calls, state = [0], {"code": None}

        def answer(what, value=None):
            if broken and what == ask:
                calls[0] += 1
                if calls[0] >= time_it_fails:
                    raise OSError("MARKED")
            if what == "terminate" and not broken:
                state["code"] = 0
            return state["code"] if what == "poll" else value
        return Mock(**{f"{w}.side_effect": (lambda *a, w=w, **k: answer(w)) for w in ("poll", "terminate", "wait", "kill")})
    first, bad, last = program(False), program(True), program(False)
    left = end_programs([first, bad, last], .05)
    assert left == [bad] and first.terminate.called and last.terminate.called and bad.kill.called


def test_what_is_still_there_is_kept_and_tried_again(app):
    app.start_ollama()
    first = app.ollama_procs[0] = Refuses(app.made[0], times=99, also=("kill",))
    with pytest.raises(ApiError, match="didn't stop"):
        app.stop_ollama()
    assert app.ollama_procs == [first] and app.made[0].poll() is None and app.made[1].returncode is not None
    first.times = 0
    app.end()
    assert app.ollama_procs == [] and app.made[0].returncode is not None


def test_closing_tries_twice_and_from_two_sides(app):
    app.start_ollama()
    app.ollama_procs[0] = Refuses(app.made[0], times=1, also=("kill",))
    with ThreadPoolExecutor(3) as pool:
        [f.result(20) for f in [pool.submit(app.end) for _ in range(3)]]
    assert app.ollama_procs == [] and all(p.returncode is not None for p in app.made)


HEAD = """
import pathlib, signal, subprocess, sys, threading, time
from accuratejob import cli, local_models as lm
from accuratejob.config import Settings
root = pathlib.Path(sys.argv[1]); moment = sys.argv[2]
PROGRAM = '''import os, socket
s = socket.create_server(("127.0.0.1", 0)); print(s.getsockname()[1], flush=True); s.settimeout(120)
while True:                                        # says who answers: a free port may soon belong to a program of another test
    c = s.accept()[0]; c.sendall(str(os.getpid()).encode()); c.close()
'''
def serve(r, host, log=None):
    p = subprocess.Popen([sys.executable, "-c", PROGRAM], stdout=subprocess.PIPE, text=True)
    port = p.stdout.readline().strip()
    if moment == "before it is known":              # the signal is there before this function returns
        signal.raise_signal(signal.SIGTERM) if threading.current_thread() is threading.main_thread() else __import__("os").kill(__import__("os").getpid(), signal.SIGTERM)
    print("child", p.pid, port, flush=True)
    if moment == "before it is known":
        time.sleep(.5)
    return p
lm.serve_ollama = serve
"""
COMMAND = HEAD + """
up = []
lm.ollama_up = lambda host, timeout=2: moment == "while it works" and bool(up.append(1) or len(up) > 1)
cli.load_settings = lambda p=None: Settings({"llm": {"local": {"backend": "ollama", "host": "http://127.0.0.1:9"}}, "paths": {"data_dir": str(root / "d"), "output_dir": str(root / "o"), "db_path": str(root / "o/x")}}, root=root)
cli._setup_logging = lambda *_: None
import accuratejob.pipeline, accuratejob.nightly
def work(*a, **k):
    print("working", flush=True); time.sleep(60)
accuratejob.pipeline.run = work
accuratejob.pipeline.require_own_profile = lambda pd: None
accuratejob.nightly.load_personal = lambda s: None
cli.main([sys.argv[3]])
"""
WINDOW = HEAD + """
from accuratejob.ui import api, server
app_class = server.App
class App(app_class):
    def __init__(self, *a, **k):
        super().__init__(*a, **k)
        self.ollama_status = lambda s=None: {"running": False, "servers": [{"host": "http://127.0.0.1:9", "running": False}]}
        threading.Timer(.5, self.start_ollama).start()
server.App = App
server.serve(port=0, root=root, open_browser=False)
"""


def gone(pid):
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return True
    return False


def answers(port, pid):
    """Is it the program pid, or something it left behind, that answers there? Another program says its own number."""
    try:
        with socket.create_connection(("127.0.0.1", port), timeout=5) as s:
            return s.recv(20) == str(pid).encode()      # silence is an error: something still holds the port
    except (ConnectionRefusedError, ConnectionResetError):
        return False


@pytest.mark.skipif(sys.platform == "win32", reason="signals work differently on Windows")
@pytest.mark.parametrize("what,moment", [("run", "before it is known"), ("run", "while it starts"), ("run", "while it works"), ("nightly", "before it is known"),
                                         ("nightly", "while it starts"), ("window", "before it is known"), ("window", "while it starts")])
@pytest.mark.parametrize("signals", [[signal.SIGTERM], [signal.SIGTERM, signal.SIGTERM], [signal.SIGINT, signal.SIGTERM]], ids=["once", "twice", "both"])
def test_a_signal_at_any_moment_leaves_nothing(tmp_path, what, moment, signals):
    p = subprocess.Popen([sys.executable, "-c", WINDOW if what == "window" else COMMAND, str(tmp_path), moment, what], stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    child = 0
    try:
        for line in p.stdout:
            if line.startswith("child"):
                child, port = map(int, line.split()[1:])
                break
        assert child, p.stderr.read()
        if moment == "while it works":
            assert p.stdout.readline() == "Started Ollama for this run\n" and p.stdout.readline() == "working\n"
        if moment != "before it is known":
            time.sleep(.4)
            for s in signals:
                if p.poll() is None:
                    p.send_signal(s)
                    time.sleep(.05)         # two in the same instant may both go to a thread of a library, and then nothing wakes the main thread
        assert p.wait(20) in ({0, -signal.SIGTERM} if what == "window" else {143, 130, -signal.SIGINT, -signal.SIGTERM}), p.stderr.read()
        assert gone(child)
        assert not answers(port, child)
    finally:
        p.kill()
        p.wait(5)
        p.stdout.close()
        p.stderr.close()
        if child and not gone(child):
            os.kill(child, signal.SIGKILL)


SETUP = HEAD.replace('if moment == "before it is known":', 'if moment == "before it is known" or moment == "the second address" and host.endswith(":10"):') + """
signal.signal(signal.SIGINT, signal.default_int_handler)
ran = subprocess.Popen
lm.install_ollama = lambda *a, **k: {"version": "1", "binary": "x"}
lm.ollama_binary = lambda root: "x"
lm.ollama_up = lambda host, timeout=2: False
lm.pull = lambda *a, **k: None
cli.load_settings = lambda p=None: Settings({"llm": {"local": {"backend": "ollama", "host": "http://127.0.0.1:9"}}, "embeddings": {"backend": "ollama", "host": "http://127.0.0.1:10"}}, root=root)
cli._setup_logging = lambda *_: None
cli.main(["setup-model", *sys.argv[3].split()])
"""


@pytest.mark.skipif(sys.platform == "win32", reason="signals work differently on Windows")
@pytest.mark.parametrize("command", ["--install-ollama --yes", "--pull recommended"])
@pytest.mark.parametrize("moment", ["before it is known", "the second address", "while it starts"])
@pytest.mark.parametrize("signals", [[signal.SIGTERM], [signal.SIGINT], [signal.SIGINT, signal.SIGTERM]], ids=["term", "int", "both"])
def test_setting_up_the_model_leaves_nothing_after_a_signal(tmp_path, command, moment, signals):
    """AJ-139 S1: setup-model starts Ollama too."""
    mine = program()                                    # an Ollama of your own goes on
    program_text = SETUP.replace("signal.SIGTERM", f"signal.Signals({int(signals[0])})")
    p = subprocess.Popen([sys.executable, "-c", program_text, str(tmp_path), moment, command], stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    children, need = [], 1 if moment == "before it is known" else 2
    try:
        for line in p.stdout:
            if line.startswith("child"):
                children.append(tuple(map(int, line.split()[1:])))
                if len(children) == need:
                    break
        assert len(children) == need, p.stderr.read()
        for s in signals if moment == "while it starts" else signals[1:]:
            time.sleep(.3 if moment == "while it starts" else 0)
            if p.poll() is None:
                p.send_signal(s)
        code = p.wait(20)
        assert code != 0, p.stderr.read()
        for pid, port in children:
            assert gone(pid)
            assert not answers(port, pid)
        assert mine.poll() is None
    finally:
        for x in (p, mine):
            x.kill()
            x.wait(5)
            x.stdout.close()
        p.stderr.close()
        for pid, _ in children:
            if not gone(pid):
                os.kill(pid, signal.SIGKILL)


def test_a_missing_window_package_is_said_and_doesnt_hang(tmp_path, monkeypatch):
    from accuratejob.ui import server
    monkeypatch.setitem(sys.modules, "webview", None)
    before = signal.getsignal(signal.SIGTERM), signal.getsignal(signal.SIGINT)
    with ThreadPoolExecutor(1) as pool, pytest.raises(SystemExit, match="pywebview"):
        pool.submit(server.serve, port=0, native=True, root=tmp_path).result(10)
    assert before == (signal.getsignal(signal.SIGTERM), signal.getsignal(signal.SIGINT))


# ------------------------------------------------------------ programs that are waited for: the nightly tuning, unpacking Ollama
@pytest.mark.parametrize("number", [signal.SIGTERM, signal.SIGINT])
@pytest.mark.parametrize("moment", ["before it is known", "while it works"])
def test_a_signal_during_the_nightly_tuning_leaves_nothing(tmp_path, monkeypatch, number, moment):
    from accuratejob import cli, nightly
    (tmp_path / "optimize").mkdir()
    (tmp_path / "optimize/dspy_tune.py").write_text("import time; time.sleep(60)")
    (tmp_path / "output").mkdir()
    (tmp_path / "output/feedback.jsonl").write_text("{}\n" * 30)
    monkeypatch.setattr(nightly.importlib.util, "find_spec", lambda name: True)
    made, start = [], subprocess.Popen.__init__
    usual = signal.signal(signal.SIGINT, signal.default_int_handler)      # a shell that runs the tests in the background has it ignored

    def init(self, *a, **k):
        start(self, *a, **k)
        made.append(self)
        if moment == "before it is known":
            signal.raise_signal(number)
        else:
            threading.Timer(.3, os.kill, (os.getpid(), number)).start()
    monkeypatch.setattr(subprocess.Popen, "__init__", init)
    before = time.monotonic()
    try:
        with pytest.raises(KeyboardInterrupt), cli._ends_cleanly():
            nightly._tune(Settings({"paths": {"output_dir": "output"}}, root=tmp_path))
        assert len(made) == 1 and gone(made[0].pid) and time.monotonic() - before < 15
    finally:
        signal.signal(signal.SIGINT, usual)
        for p in made:
            p.kill()
            p.wait(5)


def test_closing_the_app_ends_an_unpacker_and_starts_no_other(app):
    failed = []

    def work():
        try:
            app.helpers.run(SLEEP, env=dict(os.environ), timeout=60, check=True)
        except subprocess.CalledProcessError as exc:
            failed.append(exc)
    t = threading.Thread(target=work)
    t.start()
    end = time.monotonic() + 10
    while not app.helpers._programs and time.monotonic() < end:
        time.sleep(.01)
    (program,) = app.helpers._programs
    app.end()
    t.join(10)
    assert not t.is_alive() and failed and gone(program.pid) and not app.helpers._programs
    with pytest.raises(lm.SetupError):
        app.helpers.run(SLEEP, env=dict(os.environ), timeout=60)


def test_a_helper_is_waited_for_like_any_other_program():
    helpers = lm.Helpers()
    done = helpers.run([sys.executable, "-c", "print('hello')"], env=dict(os.environ), timeout=20, capture=True, text=True)
    assert (done.returncode, done.stdout) == (0, "hello\n") and not helpers._programs
    with pytest.raises(subprocess.TimeoutExpired):
        helpers.run(SLEEP, env=dict(os.environ), timeout=.2)
    with pytest.raises(subprocess.CalledProcessError):
        helpers.run([sys.executable, "-c", "raise SystemExit(3)"], env=dict(os.environ), timeout=20, check=True)
    assert not helpers._programs


# ---------------------------------------------------------------- AJ-208, P2-1: a program that ends and one that doesn't are two cases
class Stub:
    """A program that ends when it is asked to (obeys), or stays until it is let go."""
    def __init__(self, obeys):
        self.obeys, self.code, self.asked = obeys, None, []

    def poll(self):
        return self.code

    def terminate(self):
        self.asked.append("terminate")
        self.code = 0 if self.obeys else None

    kill = terminate

    def wait(self, timeout=None):
        if self.code is None:
            raise subprocess.TimeoutExpired("ollama", timeout)
        return self.code


def closed_during_a_start(tmp_path, monkeypatch, stub):
    app, starting, gate = App(tmp_path, probe_ollama=False), threading.Event(), threading.Event()
    monkeypatch.setattr(app, "ollama_status", lambda s=None: {"running": False, "servers": [{"host": "http://127.0.0.1:11434", "running": False}]})
    monkeypatch.setattr(lm, "serve_ollama", lambda *a, **k: (starting.set(), gate.wait(10), stub)[-1])
    end_programs = lm.end_programs
    monkeypatch.setattr(lm, "end_programs", lambda procs: end_programs(procs, .05))
    with ThreadPoolExecutor(2) as pool:
        start = pool.submit(app.start_ollama)
        assert starting.wait(5)
        end = pool.submit(app.end)
        gate.set()
        end.result(10)
        with pytest.raises(ApiError, match="closing"):
            start.result(10)
    app.tasks.close()
    return app


def test_closing_during_a_start_ends_a_program_that_obeys(tmp_path, monkeypatch):
    stub = Stub(obeys=True)
    app = closed_during_a_start(tmp_path, monkeypatch, stub)
    assert app.ollama_procs == [] and stub.asked == ["terminate"]


def test_closing_during_a_start_keeps_a_live_program_for_another_try(tmp_path, monkeypatch):
    stub = Stub(obeys=False)
    app = closed_during_a_start(tmp_path, monkeypatch, stub)
    assert app.ollama_procs == [stub] and len(stub.asked) == 4           # asked and forced, twice
    with pytest.raises(ApiError, match="didn't stop"):
        app.stop_ollama()
    stub.obeys = True
    app.end()
    assert app.ollama_procs == []
