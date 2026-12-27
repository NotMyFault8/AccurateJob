"""Local interface server: standard library HTTP server + single-page frontend (src/accuratejob/ui/static).

Security boundary (it can read and write your personal data and start the pipeline):
  - listens on 127.0.0.1 only
  - creates a random token at each start and writes it only into the index.html sent to the browser; every /api request must carry X-AccurateJob-Token
    (cross-site requests from other websites can't get this token)
  - checks Host (against DNS rebinding) and Origin
  - request bodies are limited to 15 MB
"""

from __future__ import annotations

import hmac
import json
import logging
import mimetypes
import os
import re
import secrets
import signal
import socketserver
import sys
import threading
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any, Callable
from urllib.parse import parse_qs, unquote, urlsplit

import yaml

from ..config import Explained
from ..privacy import redact, without_values
from .api import ApiError, App

STATIC = Path(__file__).parent / "static"
RESUME_UPLOAD = "/api/resume/parse"
RAW_UPLOADS = {"/api/writing/upload", "/api/answers/import"}      # request body = the file itself
MAX_BODY = 15 * 1024 * 1024

log = logging.getLogger("accuratejob.ui")

Route = tuple[str, re.Pattern, Callable[..., Any]]


def routes(app: App) -> list[Route]:
    R: list[Route] = []

    def add(method: str, pattern: str, fn: Callable[..., Any]) -> None:
        R.append((method, re.compile("^" + pattern + "$"), fn))

    q1 = lambda q, k, d="": (q.get(k) or [d])[0]  # noqa: E731
    add("GET", "/api/workspace", lambda m, q, b: app.workspace_info())
    add("POST", "/api/workspace", lambda m, q, b: app.set_workspace(b.get("name", "")))
    add("GET", "/api/overview", lambda m, q, b: app.overview())
    add("GET", "/api/analysis", lambda m, q, b: app.analysis())
    add("GET", "/api/system", lambda m, q, b: app.system())
    add("GET", "/api/models/check", lambda m, q, b: app.model_check())
    add("POST", "/api/ollama/start", lambda m, q, b: app.start_ollama())
    add("POST", "/api/ollama/stop", lambda m, q, b: app.stop_ollama())
    add("GET", "/api/local-model", lambda m, q, b: app.local_model())
    add("GET", "/api/cloud-model", lambda m, q, b: app.cloud_model())
    add("POST", "/api/cloud-model/use", lambda m, q, b: app.use_cloud_model(b))
    add("POST", "/api/local-model/detect", lambda m, q, b: app.local_model_detect())
    add("POST", "/api/local-model/use", lambda m, q, b: app.use_local_model(b))
    add("POST", "/api/local-model/pull", lambda m, q, b: app.pull_local_model(b))
    add("GET", "/api/builtin-model", lambda m, q, b: app.builtin_model())
    add("POST", "/api/builtin-model/install", lambda m, q, b: app.install_builtin(b))
    add("POST", "/api/builtin-model/remove", lambda m, q, b: app.remove_builtin(b))
    add("POST", "/api/local-model/install-ollama", lambda m, q, b: app.install_ollama())
    add("GET", "/api/architecture", lambda m, q, b: app.architecture())
    add("POST", "/api/profile/duplicates", lambda m, q, b: app.profile_duplicates(b))
    add("POST", "/api/stories/draft", lambda m, q, b: app.draft_story(b))
    add("GET", "/api/profile", lambda m, q, b: app.profile())
    add("POST", "/api/profile", lambda m, q, b: app.save_profile(b))
    add("POST", "/api/init", lambda m, q, b: app.init_personal())
    add("GET", "/api/resumes", lambda m, q, b: app.resume_library())
    add("GET", "/api/resumes/record", lambda m, q, b: app.resume_record(q1(q, "name")))
    add("POST", "/api/resumes/merge", lambda m, q, b: app.merge_resume_library(b.get("names") or None))
    add("GET", "/api/github", lambda m, q, b: app.github())
    add("POST", "/api/github/fetch", lambda m, q, b: app.github_fetch(b))
    add("POST", "/api/github/merge", lambda m, q, b: app.github_merge(b))
    add("GET", "/api/answers", lambda m, q, b: app.answers())
    add("POST", "/api/answers", lambda m, q, b: app.save_answers(b))
    add("POST", "/api/answers/import", lambda m, q, b: app.import_answers(b, q1(q, "filename")))
    add("POST", "/api/answers/analyze", lambda m, q, b: app.analyze_answer(b))
    add("GET", "/api/stories", lambda m, q, b: app.stories())
    add("POST", "/api/stories", lambda m, q, b: app.save_stories(b))
    add("GET", "/api/writing", lambda m, q, b: app.writing())
    add("POST", "/api/writing", lambda m, q, b: app.save_writing(b))
    add("POST", "/api/writing/upload", lambda m, q, b: app.upload_writing(b, q1(q, "filename")))
    add("DELETE", "/api/writing/(?P<name>[^/]+)", lambda m, q, b: app.delete_writing(unquote(m["name"])))
    add("POST", "/api/style/build", lambda m, q, b: app.build_style(bool(b.get("offline"))))
    add("GET", "/api/jobs", lambda m, q, b: app.jobs(q1(q, "status"), q1(q, "q")))
    add("GET", "/api/jobs/(?P<id>[\\w-]+)", lambda m, q, b: app.job(m["id"]))
    add("POST", "/api/jobs/(?P<id>[\\w-]+)/status", lambda m, q, b: app.set_status(m["id"], b.get("status", ""), b.get("at") or "", b.get("note") or ""))
    add("POST", "/api/jobs/(?P<id>[\\w-]+)/history", lambda m, q, b: app.edit_history(m["id"], b))
    add("POST", "/api/jobs/(?P<id>[\\w-]+)/follow-up", lambda m, q, b: app.set_follow_up(m["id"], b.get("day")))
    add("POST", "/api/jobs/(?P<id>[\\w-]+)/file", lambda m, q, b: app.save_package_file(m["id"], b.get("name", ""), b.get("text", "")))
    add("POST", "/api/jobs/(?P<id>[\\w-]+)/learn", lambda m, q, b: app.learn(m["id"]))
    add("GET", "/api/queue", lambda m, q, b: app.queue())
    add("POST", "/api/jobs/(?P<id>[\\w-]+)/export", lambda m, q, b: app.export_file(m["id"], b))
    add("POST", "/api/exports/reveal", lambda m, q, b: app.reveal_export(b.get("path", "")))
    add("POST", "/api/queue/check-open", lambda m, q, b: app.check_open())
    add("GET", "/api/bronze", lambda m, q, b: {"runs": app.bronze_runs()})
    add("GET", "/api/bronze/(?P<id>[\\w-]+)", lambda m, q, b: app.bronze_run(m["id"]))
    add("GET", "/api/ats", lambda m, q, b: app.ats_boards())
    add("POST", "/api/ats/test", lambda m, q, b: app.ats_test(b))
    add("POST", "/api/run", lambda m, q, b: app.run_pipeline(b))
    add("POST", "/api/discover", lambda m, q, b: app.discover())
    add("POST", "/api/experiment", lambda m, q, b: app.experiment(b))
    add("POST", "/api/calibrate", lambda m, q, b: app.calibrate(int(b.get("ghost_days", 30))))
    add("POST", "/api/calibrate/apply", lambda m, q, b: app.apply_calibration(b))
    add("GET", "/api/samples", lambda m, q, b: {"samples": app.samples()})
    add("GET", "/api/reports", lambda m, q, b: app.reports())
    add("GET", "/api/file", lambda m, q, b: app.read_file(q1(q, "path")))
    add("GET", "/api/logs", lambda m, q, b: app.logs())
    add("GET", "/api/settings/search", lambda m, q, b: app.search_form())
    add("POST", "/api/settings/search", lambda m, q, b: app.save_search_form(b))
    add("POST", "/api/cleanup", lambda m, q, b: app.cleanup(b))
    add("GET", "/api/settings/internships", lambda m, q, b: app.internships())
    add("POST", "/api/settings/internships", lambda m, q, b: app.set_internships(b))
    add("GET", "/api/updates", lambda m, q, b: app.update_state())
    add("POST", "/api/updates", lambda m, q, b: app.set_updates(b))
    add("POST", "/api/updates/check", lambda m, q, b: app.check_updates())
    add("GET", "/api/config", lambda m, q, b: app.config())
    add("POST", "/api/config", lambda m, q, b: app.save_config(b.get("text", "")))
    add("GET", "/api/tasks", lambda m, q, b: {"tasks": app.tasks.list(app.workspace)})
    add("POST", "/api/tasks/(?P<id>\\w+)/cancel", lambda m, q, b: _cancel(app, m["id"]))
    add("GET", "/api/tasks/(?P<id>\\w+)", lambda m, q, b: _task(app, m["id"], int(q1(q, "since", "0") or 0)))
    return R


def _cancel(app: App, task_id: str) -> dict:
    t = app.tasks.cancel(task_id)
    if not t:
        raise ApiError("Task not found", 404)
    return t.view(len(t.logs), with_result=False)


def _task(app: App, task_id: str, since: int) -> dict:
    t = app.tasks.get(task_id)
    if not t:
        raise ApiError("Task not found", 404)
    return t.view(since)


class Handler(BaseHTTPRequestHandler):
    server_version = "AccurateJobUI/1.0"
    app: App
    token: str
    port: int
    table: list[Route]

    def log_message(self, fmt: str, *args: Any) -> None:  # stay quiet: log errors only
        pass

    # ------------------------------------------------------------------ security checks
    def _host_ok(self) -> bool:
        host = (self.headers.get("Host") or "").lower()
        return host in {f"127.0.0.1:{self.port}", f"localhost:{self.port}"}

    def _origin_ok(self) -> bool:
        origin = self.headers.get("Origin")
        return origin is None or origin.lower() in {f"http://127.0.0.1:{self.port}", f"http://localhost:{self.port}"}

    def _send(self, status: int, body: bytes, ctype: str, extra: dict[str, str] | None = None) -> None:
        self.send_response(status)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Referrer-Policy", "no-referrer")
        for k, v in (extra or {}).items():
            self.send_header(k, v)
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(body)

    def _json(self, status: int, data: Any) -> None:
        self._send(status, json.dumps(data, ensure_ascii=False, default=str).encode(), "application/json; charset=utf-8")

    # ------------------------------------------------------------------ dispatch
    def do_GET(self) -> None:
        self._dispatch("GET")

    def do_POST(self) -> None:
        self._dispatch("POST")

    def do_DELETE(self) -> None:
        self._dispatch("DELETE")

    def _dispatch(self, method: str) -> None:
        if not self._host_ok():
            return self._send(421, b"bad host", "text/plain")
        url = urlsplit(self.path)
        if not url.path.startswith("/api/"):
            return self._static(url.path) if method == "GET" else self._send(405, b"", "text/plain")
        if not self._origin_ok() or not hmac.compare_digest(self.headers.get("X-AccurateJob-Token", ""), self.token):
            return self._json(403, {"error": "Invalid token: use the page opened by accuratejob ui"})
        try:
            length = int(self.headers.get("Content-Length") or 0)
            if length < 0:
                raise ValueError
        except ValueError:
            return self._json(400, {"error": "Invalid request body length"})
        if length > MAX_BODY:
            return self._json(413, {"error": "Request body too large (limit 15 MB)"})
        raw = self.rfile.read(length) if length else b""
        query = parse_qs(url.query)
        try:
            if url.path == RESUME_UPLOAD and method == "POST":
                result = self.app.parse_resume(raw, (query.get("filename") or ["resume"])[0], (query.get("mode") or ["local"])[0])
                return self._json(200, result)
            upload = method == "POST" and url.path in RAW_UPLOADS
            body = raw if upload else (json.loads(raw.decode("utf-8")) if raw else {})
            if not upload and b"\\ud" in raw.lower():
                try:
                    json.dumps(body, ensure_ascii=False).encode("utf-8")
                except UnicodeEncodeError:             # half an emoji: it couldn't be read again
                    raise ApiError("The text has a broken character, such as half an emoji. Remove it and save again") from None
            if not upload and not isinstance(body, dict):
                raise ApiError("Request body must be a JSON object")
            for m, pat, fn in self.table:
                if m == method and (match := pat.match(url.path)):
                    return self._json(200, fn(match.groupdict(), query, body))
            return self._json(404, {"error": f"No such endpoint: {method} {url.path}"})
        except ApiError as exc:
            return self._json(exc.status, {"error": redact(exc)})
        except RuntimeError as exc:           # e.g. mutually exclusive tasks
            return self._json(409, {"error": redact(exc)})
        except Explained as exc:              # written for you, and it quotes nothing
            return self._json(400, {"error": redact(exc)})
        except yaml.YAMLError as exc:         # its text would quote your file
            log.error("bad request: %s", type(exc).__name__)
            return self._json(400, {"error": "One of your files can't be read. Often a colon, a quote or the indentation is wrong"})
        except (ValueError, KeyError, TypeError) as exc:
            log.exception("bad request")
            return self._json(400, {"error": redact(without_values(f"{type(exc).__name__}: {exc}"))})
        except Exception as exc:
            log.exception("server error")
            return self._json(500, {"error": redact(without_values(f"{type(exc).__name__}: {exc}"))})

    def _static(self, path: str) -> None:
        if path in ("/", "/index.html"):
            html = (STATIC / "index.html").read_text(encoding="utf-8").replace("__ACCURATEJOB_TOKEN__", self.token)
            return self._send(200, html.encode(), "text/html; charset=utf-8", {
                "Content-Security-Policy": "default-src 'self'; script-src 'self'; style-src 'self'; img-src 'self' data:; "
                                           "connect-src 'self'; frame-ancestors 'none'; base-uri 'none'; form-action 'none'"})
        rel = path.lstrip("/")
        target = (STATIC / rel).resolve()
        if not str(target).startswith(str(STATIC.resolve())) or not target.is_file():
            return self._send(404, b"not found", "text/plain")
        ctype = mimetypes.guess_type(target.name)[0] or "application/octet-stream"
        if ctype.startswith("text/") or ctype.endswith("javascript"):
            ctype += "; charset=utf-8"
        self._send(200, target.read_bytes(), ctype)


class _Server(ThreadingHTTPServer):
    def server_bind(self) -> None:
        """Without the standard library's lookup of this computer's network name: nothing uses it, and on a Mac it can take half a minute."""
        socketserver.TCPServer.server_bind(self)
        self.server_name, self.server_port = self.server_address[:2]


def make_server(app: App, port: int = 8765) -> tuple[ThreadingHTTPServer, str]:
    token = secrets.token_urlsafe(24)
    server = _Server(("127.0.0.1", port), Handler)
    actual = server.server_address[1]
    handler = type("BoundHandler", (Handler,), {"app": app, "token": token, "port": actual, "table": routes(app)})
    server.RequestHandlerClass = handler
    return server, token


def _mac_app_identity(root: Path) -> None:
    """When started from AccurateJob.app the process is really the venv's python: set the Dock name and icon to AccurateJob."""
    if sys.platform != "darwin":
        return
    try:
        from AppKit import NSApplication, NSImage
        from Foundation import NSBundle
        info = NSBundle.mainBundle().infoDictionary()
        info["CFBundleName"] = "AccurateJob"
        icon = root / "scripts" / "app" / "AccurateJob.png"
        if icon.exists():
            NSApplication.sharedApplication().setApplicationIconImage_(NSImage.alloc().initWithContentsOfFile_(str(icon)))
    except Exception:                    # no pyobjc or a changed API: only affects the look, not the function
        pass


def _clean_up_when_the_app_ends(clean_up) -> None:
    """The window runs in macOS's own event loop, so Python code after it isn't reached when the app is quit (Cmd+Q, the menu, logging
    out), and a Python signal handler never gets its turn. Without this the Ollama started here would stay behind."""
    try:
        from AppKit import NSApplicationWillTerminateNotification, NSNotificationCenter
        NSNotificationCenter.defaultCenter().addObserverForName_object_queue_usingBlock_(
            NSApplicationWillTerminateNotification, None, None, lambda _: clean_up())
    except ImportError:                 # not macOS
        pass
    if threading.current_thread() is not threading.main_thread():
        return
    read, write = os.pipe()             # Python writes the signal number here at once, whatever the main thread is doing
    os.set_blocking(write, False)
    signal.signal(signal.SIGTERM, lambda *_: None)
    signal.set_wakeup_fd(write, warn_on_full_buffer=False)

    def wait() -> None:
        while signal.SIGTERM not in os.read(read, 1):
            pass
        try:
            clean_up()
        finally:
            os._exit(0)
    threading.Thread(target=wait, daemon=True).start()


def serve(port: int = 8765, workspace: str = "main", open_browser: bool = True, root: Path | None = None,
          native: bool = False, config: str | None = None) -> None:
    from ..config import ROOT
    app = App(root or ROOT, workspace, config=config)
    try:
        server, _ = make_server(app, port)
    except OSError as exc:
        if not native:
            raise SystemExit(f"Port {port} is in use ({exc}). Try another: accuratejob ui --port 8766")
        server, _ = make_server(app, 0)     # own window: if the port is taken, use a free one so the user needn't care
    url = f"http://127.0.0.1:{server.server_address[1]}/"
    print(f"AccurateJob UI: {url}  (Ctrl+C to quit)")

    ending = threading.Event()

    def _term(*_):                      # also go through finally when killed: stops the Ollama started by the interface
        if not ending.is_set():         # once: a second one must not cut the way there short
            ending.set()
            raise KeyboardInterrupt
    main_thread = threading.current_thread() is threading.main_thread()
    serving = None
    before = {s: signal.getsignal(s) for s in (signal.SIGINT, signal.SIGTERM)}
    if main_thread:
        signal.signal(signal.SIGTERM, _term)
        signal.signal(signal.SIGINT, _term)
    try:
        if native:
            try:
                import webview  # pywebview: optional dependency
            except ImportError:
                raise SystemExit("A separate window needs pywebview: .venv/bin/pip install pywebview; or drop --native to use the browser")
            serving = threading.Thread(target=server.serve_forever, daemon=True)
            serving.start()
            window = webview.create_window("AccurateJob", url, width=1380, height=900, min_size=(1000, 680))

            def _closing():              # closing the window while a task runs: confirm first (closing interrupts it)
                busy = app.tasks.busy()
                if busy and not window.create_confirmation_dialog(
                        "Task running",
                        f"“{busy.title}” is still running and will be interrupted. Quit anyway?"):
                    return False
                return True
            window.events.closing += _closing
            _clean_up_when_the_app_ends(app.end)
            _mac_app_identity(app.root)
            # private_mode=False: interface settings such as the language survive a restart
            webview.start(private_mode=False, storage_path=str(app.root / "output" / "webview"))
        else:
            if open_browser:
                threading.Timer(0.6, lambda: webbrowser.open(url)).start()
            server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        if main_thread:                 # a second Ctrl+C or signal must not cut this short; every wait in it has a limit
            signal.signal(signal.SIGINT, signal.SIG_IGN)
            signal.signal(signal.SIGTERM, signal.SIG_IGN)
        app.end()                       # first, and whatever happens to the rest
        if serving:                     # shutdown() waits for a loop that has to have started
            server.shutdown()
        server.server_close()
        app.tasks.close()
        if main_thread:
            for s, handler in before.items():
                signal.signal(s, handler or signal.SIG_DFL)
