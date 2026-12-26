"""AJ-112: what a new user meets first: no Ollama, a model that isn't downloaded, a refused key, no internet, a typing mistake.
Each says what to do in a line or two. Before, most of them were a Python traceback."""
import json
from http.server import BaseHTTPRequestHandler, HTTPServer
from threading import Thread
from urllib.error import HTTPError, URLError

import pytest

from accuratejob import ats, cli, local_models, pipeline
from accuratejob.config import ROOT, Settings, load_settings
from accuratejob.model_profiles import cloud_failure_notice, model_mode


@pytest.fixture
def program():
    """A program for local models that runs and has only the models in the list."""
    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *a):
            pass

        def do_GET(self):
            body = json.dumps({"models": [{"name": "other:7b"}], "data": [{"id": "other"}]}).encode()
            self.send_response(200)
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
    server = HTTPServer(("127.0.0.1", 0), Handler)
    Thread(target=server.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{server.server_port}"
    server.shutdown()
    server.server_close()


def run(monkeypatch, *args):
    """The command as typed; returns the line it ends with."""
    monkeypatch.setattr(cli, "_setup_logging", lambda verbose: None)
    with pytest.raises(SystemExit) as end:
        cli.main(list(args))
    assert end.value.code not in (0, None)
    return str(end.value)


def config(tmp_path, text=""):
    path = tmp_path / "settings.yaml"
    path.write_text(text or f"paths: {{data_dir: {tmp_path / 'data'}, db_path: {tmp_path / 'jobs.sqlite'}, output_dir: {tmp_path / 'out'}}}\n", encoding="utf-8")
    return str(path)


# ------------------------------------------------------------ the command line
@pytest.mark.parametrize("error,said", [
    (URLError(OSError("refused")), "No connection. Check the internet"),
    (TimeoutError("timed out"), "No connection. Check the internet"),
    (HTTPError("https://api.github.com/users/x", 403, "Forbidden", {}, None), "api.github.com answered HTTP 403"),
    (FileNotFoundError(2, "No such file", "resume.pdf"), "No such file or folder: resume.pdf"),
    (IsADirectoryError(21, "Is a directory", "resumes"), "A folder, not a file: resumes"),
    (PermissionError(13, "Denied", "/root/x"), "No permission to use /root/x"),
])
def test_an_error_from_outside_is_one_line(tmp_path, monkeypatch, error, said):
    def fails(args, settings):
        raise error
    monkeypatch.setattr(cli, "cmd_stats", fails)
    assert run(monkeypatch, "--config", config(tmp_path), "stats").startswith(said)


@pytest.mark.parametrize("error", [ValueError("a fault"), KeyError("x"), RuntimeError("x"), BrokenPipeError()])
def test_a_fault_in_the_program_keeps_its_traceback(tmp_path, monkeypatch, error):
    def fails(args, settings):
        raise error
    monkeypatch.setattr(cli, "cmd_stats", fails)
    monkeypatch.setattr(cli, "_setup_logging", lambda verbose: None)
    with pytest.raises(type(error)):
        cli.main(["--config", config(tmp_path), "stats"])


def test_windows_gets_a_sentence(monkeypatch):
    monkeypatch.setattr(cli.sys, "platform", "win32")
    assert "macOS and Linux, not on Windows" in run(monkeypatch, "ui")


def test_verbose_shows_everything(tmp_path, monkeypatch):
    monkeypatch.setattr(cli, "_setup_logging", lambda verbose: None)
    with pytest.raises(FileNotFoundError):
        cli.main(["-v", "--config", str(tmp_path / "none.yaml"), "stats"])


def test_a_run_before_the_profile_is_filled_in(tmp_path, monkeypatch):
    assert "accuratejob init" in run(monkeypatch, "--config", config(tmp_path), "run")


def test_a_typing_mistake_in_the_settings_gives_the_line_and_quotes_nothing(tmp_path, monkeypatch):
    said = run(monkeypatch, "--config", config(tmp_path, 'a: 1\nllm:\n  api_key: "sk-secret-value\nb: 2\n'), "stats")
    assert "can't be read: look at line" in said and "secret" not in said
    with pytest.raises(ValueError):            # the interface catches it as either
        load_settings(tmp_path / "settings.yaml")


def test_no_ollama_and_no_model(tmp_path, monkeypatch, program):
    settings = config(tmp_path) and (tmp_path / "settings.yaml").read_text() + 'active_model_profile: local\nlocal_model: {backend: ollama, model: "qwen3:8b", host: "%s"}\n'
    said = run(monkeypatch, "--config", config(tmp_path, settings % program), "verify-ollama")
    assert "'qwen3:8b' is not installed" in said and said.endswith("accuratejob setup-model")
    monkeypatch.setattr(local_models, "serve_ollama", lambda *a, **k: None)
    said = run(monkeypatch, "--config", config(tmp_path, settings % "http://localhost:9"), "verify-ollama")
    assert "no connection" in said and said.endswith("accuratejob setup-model")


# ------------------------------------------------------------ the notice of a run
@pytest.mark.parametrize("backend", ["ollama", "openai_local"])
@pytest.mark.parametrize("key", [False, True])
def test_a_model_that_is_not_downloaded_is_not_called_unreachable(tmp_path, monkeypatch, program, backend, key):
    from accuratejob.embeddings import Embedder
    from accuratejob.llm import LLMRouter
    if key:
        monkeypatch.setattr("accuratejob.llm.AnthropicBackend.available", lambda self: True)

    def notice(host):
        s = Settings({"llm": {"local": {"backend": backend, "model": "qwen3:8b", "host": host}, "cloud": {"backend": "anthropic"}, "writing_tier": "cloud"}}, root=tmp_path)
        return model_mode(LLMRouter(s), Embedder(Settings({"embeddings": {"backend": "tfidf"}}, root=tmp_path)))["notice"]
    assert "isn't downloaded or loaded in it" in notice(program) and "reachable" not in notice(program)
    assert "isn't reachable" in notice("http://localhost:9") and "downloaded" not in notice("http://localhost:9")


def test_choosing_a_model_that_is_not_there_says_how_to_get_it(tmp_path, program):
    assert local_models.missing(program, "qwen3:8b") and not local_models.missing(program, "other:7b")
    assert not local_models.missing("http://localhost:9", "qwen3:8b")          # nobody knows


def test_a_refused_key_says_where_to_look():
    assert "Check it in .env" in cloud_failure_notice(["AuthenticationError 401"]) and "Check it in .env" in cloud_failure_notice(["HTTP 401"], "openai")
    assert ".env" not in cloud_failure_notice(["RateLimitError 429"])


# ------------------------------------------------------------ no internet
KINDS = ["greenhouse", "lever", "ashby", "smartrecruiters"]


def crawl(answers, boards=40, kinds=4):
    reg = ats.BoardRegistry([], [{"ats": KINDS[i % kinds], "board": f"b{i}"} for i in range(boards)])
    asked = []

    class Fetcher:
        def fetch(self, b):
            asked.append(b.key)
            got = answers(len(asked))
            if isinstance(got, Exception):
                raise got
            return got
    return asked, lambda: ats.crawl(reg, Fetcher(), [], lambda *a, **k: None)


def test_without_internet_a_run_stops_early():
    asked, go = crawl(lambda n: URLError(OSError("unreachable")))
    with pytest.raises(ats.NoInternet, match="first 8 companies"):
        go()
    assert len(asked) == 8


@pytest.mark.parametrize("answers,kinds", [
    (lambda n: [] if n == 3 else URLError("x"), 4),                                       # something answered
    (lambda n: HTTPError("https://x.example", 404, "", {}, None) if n == 1 else URLError("x"), 4),       # a refusal is an answer
    (lambda n: URLError("x"), 2),                                                          # two hosts can be blocked while the internet works
])
def test_otherwise_every_company_is_tried(answers, kinds):
    asked, go = crawl(answers, kinds=kinds)
    go()
    assert len(asked) == 40


def test_without_internet_waiting_jobs_are_still_prepared(tmp_path, monkeypatch):
    s = load_settings(ROOT / "samples/demo_settings.yaml")
    s.raw["llm"]["local"]["backend"] = "none"
    s.raw["embeddings"]["backend"] = "tfidf"
    s.raw["paths"].update(db_path=str(tmp_path / "jobs.sqlite"), output_dir=str(tmp_path / "out"))
    s.raw.setdefault("queue", {})["check_open"] = False
    monkeypatch.setattr(pipeline, "require_own_profile", lambda pd: None)

    def offline(*a, **k):
        raise ats.NoInternet("No internet connection: x")
    with monkeypatch.context() as m:
        m.setattr(pipeline, "collect", offline)
        with pytest.raises(ats.NoInternet):               # nothing waits: say so
            pipeline.run(s)
    pipeline.run(s, sample=ROOT / "samples/jobs.json", tailor=False)
    monkeypatch.setattr(pipeline, "collect", offline)
    out = pipeline.run(s)
    assert out["tailored"] and "No internet connection" in out["discovery_notice"]


@pytest.mark.parametrize("why,said", [
    ('pull model manifest: Get "https://registry.ollama.ai/v2/library/qwen3/manifests/8b": proxyconnect tcp: dial tcp 127.0.0.1:9: connect: connection refused', "Check the internet connection"),
    ('pull model manifest: Get "https://registry.ollama.ai/v2/": dial tcp: lookup registry.ollama.ai: no such host', "Check the internet connection"),
    ("pull model manifest: file does not exist", "There is no model called qwen3:8b"),
    ("max retries exceeded: no space left on device", "no space left on device"),
])
def test_a_download_that_fails_says_why(monkeypatch, why, said):
    import io
    from accuratejob.ollama_api import OllamaAPI
    real = OllamaAPI.__init__

    def init(self, host):
        real(self, host)
        self.opener = type("O", (), {"open": lambda *a, **k: io.BytesIO(json.dumps({"error": why}).encode())})()
    monkeypatch.setattr(OllamaAPI, "__init__", init)
    with pytest.raises(local_models.SetupError) as error:
        local_models.pull("http://localhost:11434", "qwen3:8b")
    assert said in str(error.value) and "registry" not in str(error.value)


@pytest.mark.parametrize("moment", ["release", "checksums", "download"])
@pytest.mark.parametrize("error,said", [(URLError("x"), "No connection to GitHub"), (ConnectionResetError(), "No connection to GitHub"),
                                        (HTTPError("https://x.example", 403, "", {}, None), "GitHub refused")])
def test_installing_ollama_without_internet(tmp_path, monkeypatch, moment, error, said):
    import io
    name = "ollama-linux-amd64.tgz"
    monkeypatch.setattr(local_models, "_asset_patterns", lambda *a: [r"ollama-linux-amd64\.tgz"])
    pages = {"release": {"assets": [{"name": n, "browser_download_url": f"https://x.example/{n}"} for n in (name, "sha256sum.txt")]}}

    class Opener:
        n = -1

        def open(self, request, timeout=None):
            self.n += 1
            if ["release", "checksums", "download"][self.n] == moment:
                raise error
            return io.BytesIO(json.dumps(pages["release"]).encode() if self.n == 0 else f"{'0' * 64}  {name}\n".encode())
    with pytest.raises(local_models.SetupError, match=said):
        local_models.install_ollama(tmp_path, opener=Opener())
