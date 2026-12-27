"""Open a built AccurateJob.app the way a user does and check that it works. Needs macOS and the .venv that built it.

    .venv/bin/python scripts/check_app.py dist/AccurateJob-0.2.0-macos-arm64.zip [--screenshot FILE] [--model qwen3-4b]

Unpacks the archive, opens the app with `open` (no terminal, no environment of ours), waits for its window and its page, runs the
fictional sample jobs, quits it, opens it again and checks that your files are still there. A stand-in for Ollama, started by the app,
has to be gone each time the app is, with the app's own address and every other program it started, also when the app is ended while
it opens or while it still waits for the model program. With --model it also downloads a built-in model the way a click does (about 3 GB),
stops half way, goes on, and scores the sample jobs with it. It uses the app's real data folder,
~/Library/Application Support/AccurateJob, so it refuses to start when that folder already exists.
"""
from __future__ import annotations

import argparse
import json
import re
import shutil
import socket
import subprocess
import sys
import tempfile
import threading
import time
import urllib.request
from pathlib import Path

HOME = Path.home() / "Library/Application Support/AccurateJob"
LOG = HOME / "output/logs/app.log"


def wait(what: str, check, seconds: float = 60):
    begin = time.monotonic()
    while time.monotonic() < begin + seconds:
        if found := check():
            print(f"ok: {what} ({time.monotonic() - begin:.1f} s)", flush=True)
            return found
        time.sleep(0.5)
    logs = [f"--- {p.name}\n{p.read_text(encoding='utf-8')[-3000:]}" for p in sorted(LOG.parent.glob("*.log"))]
    raise SystemExit("\n".join([f"FAILED: {what} (waited {seconds:.0f} s)", *logs]))


def windows() -> list[dict]:
    """Windows on screen that belong to the app, with a real size."""
    import Quartz
    shown = Quartz.CGWindowListCopyWindowInfo(Quartz.kCGWindowListOptionOnScreenOnly, Quartz.kCGNullWindowID) or []
    return [w for w in shown if w.get("kCGWindowOwnerName") == "AccurateJob" and w["kCGWindowBounds"]["Width"] > 600]


def processes(app: Path) -> list[int]:
    out = subprocess.run(["pgrep", "-f", str(app / "Contents/MacOS/AccurateJob")], capture_output=True, text=True).stdout
    return [int(x) for x in out.split()]


class Page:
    def __init__(self, url: str):
        self.url = url
        with urllib.request.urlopen(url, timeout=20) as r:
            html = r.read().decode("utf-8")
        self.token = re.search(r'token"?\s*(?:content=|[:=])\s*"([\w-]{20,})"', html, re.I)[1]

    def api(self, path: str, body: dict | None = None) -> dict:
        req = urllib.request.Request(self.url + path, data=None if body is None else json.dumps(body).encode(),
                                     headers={"X-AccurateJob-Token": self.token, "Content-Type": "application/json", "Origin": self.url.rstrip("/")})
        with urllib.request.urlopen(req, timeout=120) as r:
            return json.load(r)


def start(app: Path) -> Page:
    seen = LOG.read_text(encoding="utf-8").count("AccurateJob UI:") if LOG.exists() else 0
    subprocess.run(["open", str(app)], check=True)
    wait("the app wrote its log", lambda: LOG.exists() and LOG.read_text(encoding="utf-8").count("AccurateJob UI:") > seen, 120)
    page = Page(re.findall(r"AccurateJob UI: (http://127\.0\.0\.1:\d+/)", LOG.read_text(encoding="utf-8"))[-1])
    wait("its window is on the screen", windows)
    return page


def start_model(page: Page) -> None:
    """A tiny program in place of Ollama, so that nothing has to be downloaded."""
    program = HOME / ".runtime/ollama"
    program.parent.mkdir(exist_ok=True)
    program.write_text(f"""#!{sys.executable}
import http.server, socketserver
class H(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        self.send_response(200); self.end_headers(); self.wfile.write(b'{{"models": []}}')
socketserver.TCPServer.allow_reuse_address = True
print("stand-in for Ollama: starting", flush=True)
socketserver.TCPServer(("127.0.0.1", 11434), H).serve_forever()        # not HTTPServer: that one looks up this computer's name first
""", encoding="utf-8")
    program.chmod(0o755)
    status = page.api("api/ollama/start", {})
    wait(f"the app started the model program, which {'answers' if status['running'] else 'does not answer'}", lambda: status["running"] and model_programs(), 5)


def start_silent_model(page: Page) -> None:
    """A model program that never answers, so that the app is still waiting for it when it is ended."""
    (HOME / ".runtime/ollama").write_text(f"#!{sys.executable}\nimport time\ntime.sleep(600)\n", encoding="utf-8")

    def ask() -> None:
        try:
            page.api("api/ollama/start", {})
        except OSError:                 # the app is ended before it answers
            pass
    threading.Thread(target=ask, daemon=True).start()
    wait("the app started a model program that doesn't answer", model_programs, 10)


def sources_answer() -> None:
    """Both places still have every file under its address, can go on in the middle of it, and send the same bytes."""
    from accuratejob.builtin_models import EMBED, MODELS, _opener
    for item in (*MODELS.values(), EMBED):
        ends = []
        for url in item["urls"]:
            req = urllib.request.Request(url, headers={"Range": f"bytes={item['size'] - 1000}-"})
            with _opener().open(req, timeout=60) as r:
                assert r.status == 206 and r.headers["Content-Range"].endswith(f"/{item['size']}"), f"{url}: {r.status} {r.headers['Content-Range']}"
                ends.append(r.read())
        assert len(ends[0]) == 1000 and ends[0] == ends[1], f"{item['file']} differs between the two places"
        print("ok: both places have", item["file"], flush=True)


def built_in_model(page: Page, model: str) -> None:
    """One click in the first-use guide: download, stop, go on, check, use. Then a sample job with it."""
    def task(name: str) -> dict:
        return page.api(f"api/tasks/{name}")

    def bytes_there() -> int:
        return next(m["got"] for m in page.api("api/builtin-model")["models"] if m["model"] == model)
    page.api("api/workspace", {"name": "main"})
    first = page.api("api/builtin-model/install", {"model": model})["task"]
    wait("300 MB of the model are there", lambda: task(first)["status"] != "running" or bytes_there() > 300e6, 600)
    page.api(f"api/tasks/{first}/cancel", {})
    wait("the download stops when asked to", lambda: task(first)["status"] == "cancelled", 60)
    had = bytes_there()
    second = page.api("api/builtin-model/install", {"model": model})["task"]
    done = wait("the model is downloaded, checked and in use", lambda: (t := task(second))["status"] not in {"running", "queued"} and t, 1200)
    print("\n".join(done["logs"]))
    assert done["status"] == "done" and any("going on at" in line for line in done["logs"]) and had > 300e6, done["error"]
    assert "backend: builtin" in (HOME / "config/settings.yaml").read_text(encoding="utf-8")
    page.api("api/workspace", {"name": "demo"})
    earlier = HOME / "output_demo.earlier"                   # the first sample run is finished with those jobs: start anew, or the model has nothing to do
    (HOME / "output_demo").rename(earlier)
    one = HOME / "samples/one_jobs.json"                     # GitHub's Macs have no real graphics chip: all the sample jobs take them half an hour
    one.write_text(json.dumps(json.loads((HOME / "samples/jobs.json").read_text(encoding="utf-8"))[:1]), encoding="utf-8")
    run = page.api("api/run", {"mode": "sample", "sample": "samples/one_jobs.json", "no_tailor": True, "allow_sample": True})["task"]
    done = wait("a sample job is scored", lambda: (t := task(run))["status"] not in {"running", "queued"} and t, 2400)
    result = done["result"] or {}
    models, calls = result.get("models") or {}, result.get("llm_usage") or {}
    print("models of the run:", json.dumps(models), "\ncalls:", json.dumps(calls))
    speed = re.findall(r"(?:prompt eval|  eval|total) time = .*", (HOME / "output/logs/builtin_model.log").read_text(encoding="utf-8", errors="replace"))
    print("last answers of the model:", *speed[-9:], sep="\n  ")
    assert done["status"] == "done" and calls.get(f"builtin:{model}", 0) >= 2 and models.get("embeddings") == "builtin", "\n".join([done["error"] or "", *done["logs"][-40:]])
    print(f"ok: the model answered {calls[f'builtin:{model}']} times")
    one.unlink()
    shutil.rmtree(HOME / "output_demo")
    earlier.rename(HOME / "output_demo")


def end_while_it_opens(app: Path, delay: float) -> None:
    subprocess.run(["open", str(app)], check=True)
    begin = time.monotonic()
    while not (pids := processes(app)) and time.monotonic() < begin + 30:
        time.sleep(0.02)
    assert pids, "the app didn't start"
    time.sleep(delay)
    others = started_by(pids)
    for pid in pids:
        subprocess.run(["kill", str(pid)], check=False)
    wait(f"the app ends {delay} s after it was opened, with everything it started", lambda: not [p for p in [*processes(app), *others] if alive(p)], 30)
    time.sleep(1)                       # macOS needs a moment before it opens the same app again


def alive(pid: int) -> bool:
    return subprocess.run(["ps", "-p", str(pid)], capture_output=True).returncode == 0


def model_programs() -> list[str]:
    return subprocess.run(["pgrep", "-f", str(HOME / ".runtime/ollama")], capture_output=True, text=True).stdout.split()


def built_in() -> list[str]:
    return subprocess.run(["pgrep", "-x", "llama-server"], capture_output=True, text=True).stdout.split()


def started_by(pids: list[int]) -> list[int]:
    """Every program these started, and what those started."""
    kids = [int(x) for p in pids for x in subprocess.run(["pgrep", "-P", str(p)], capture_output=True, text=True).stdout.split()]
    return kids + (started_by(kids) if kids else [])


def answers(port: int) -> bool:
    with socket.socket() as s:
        s.settimeout(1)
        return s.connect_ex(("127.0.0.1", port)) == 0


def stop(app: Path, page: Page, how: str, model_answers: bool = True) -> None:
    """quit: as with Cmd+Q or logging out. kill: the signal a shutdown sends to programs that are left."""
    from AppKit import NSRunningApplication
    others, port = started_by(processes(app)), int(page.url.rsplit(":", 1)[1].strip("/"))
    assert others and answers(port) and answers(11434) is model_answers, "nothing to check: the app, its page or the model program wasn't running"
    for pid in processes(app):
        if how == "quit":
            NSRunningApplication.runningApplicationWithProcessIdentifier_(pid).terminate()
        else:
            subprocess.run(["kill", str(pid)], check=False)
    wait(f"the app ends ({how})", lambda: not processes(app), 30)
    wait("and the model program with it", lambda: not model_programs(), 10)
    wait("and the built-in one", lambda: not built_in(), 10)
    wait(f"and everything else it started ({len(others)} in all)", lambda: not [p for p in others if alive(p)], 10)
    wait("both addresses are free again", lambda: not answers(port) and not answers(11434), 10)


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("archive", type=Path)
    ap.add_argument("--screenshot", type=Path)
    ap.add_argument("--model", help="also try this built-in model for real; downloads about 3 GB")
    args = ap.parse_args()
    if sys.platform != "darwin":
        raise SystemExit("Only on macOS")
    if HOME.exists():
        raise SystemExit(f"{HOME} already exists: this check would use your own data. Run it with another macOS user account")
    with tempfile.TemporaryDirectory() as tmp:
        subprocess.run(["ditto", "-x", "-k", str(args.archive), tmp], check=True)
        app = Path(tmp).resolve() / "AccurateJob.app"
        subprocess.run(["codesign", "--verify", "--deep", "--strict", str(app)], check=True)
        try:
            page = start(app)
            assert page.api("api/builtin-model")["supported"], "the built-in model program isn't in the app"
            assert (HOME / ".env").stat().st_mode & 0o777 == 0o600, ".env must be private"
            page.api("api/workspace", {"name": "demo"})
            task = page.api("api/run", {"mode": "sample"})["task"]
            done = wait("the sample run ends", lambda: (t := page.api(f"api/tasks/{task}"))["status"] not in {"running", "queued"} and t, 180)
            rows = page.api("api/queue")["rows"]
            if len(rows) != 4:
                raise SystemExit(f"FAILED: expected 4 jobs in the queue, got {len(rows)}: {json.dumps(done)[-2000:]}")
            for fmt in ("docx", "pdf"):
                print("ok: exported", page.api(f"api/jobs/{rows[0]['id']}/export", {"kind": "resume", "format": fmt})["path"])
            if args.screenshot:
                time.sleep(3)
                shot = subprocess.run(["screencapture", "-x", "-l", str(windows()[0]["kCGWindowNumber"]), str(args.screenshot)], capture_output=True, text=True)
                print("screenshot:", args.screenshot if args.screenshot.exists() else f"not possible here ({shot.stderr.strip()})")
            settings = HOME / "config/settings.yaml"
            if args.model:
                sources_answer()
                built_in_model(page, args.model)
                assert built_in(), "the model program should still be there"
                settings.write_text(re.sub(r"(?m)^local_model:.*$", "", settings.read_text(encoding="utf-8")), encoding="utf-8")     # Ollama's turn
            settings.write_text(settings.read_text(encoding="utf-8") + "\n# mine\n", encoding="utf-8")
            start_model(page)
            stop(app, page, "quit")
            page = start(app)
            assert settings.read_text(encoding="utf-8").endswith("# mine\n"), "the settings were overwritten"
            page.api("api/workspace", {"name": "demo"})
            assert len(page.api("api/queue")["rows"]) == 4, "the queue is gone after a restart"
            print("ok: your files survive a restart")
            start_model(page)
            stop(app, page, "kill")
            for how in ("quit", "kill"):
                page = start(app)
                start_silent_model(page)
                stop(app, page, how, model_answers=False)
            for delay in (0, 0.3, 1):
                end_while_it_opens(app, delay)
            stop_page = start(app)      # and it still opens after that
            start_model(stop_page)
            stop(app, stop_page, "quit")
        finally:
            for pid in [*processes(app), *map(int, model_programs()), *map(int, built_in())]:
                subprocess.run(["kill", "-9", str(pid)], check=False)
    print("AccurateJob.app works")


if __name__ == "__main__":
    main()
