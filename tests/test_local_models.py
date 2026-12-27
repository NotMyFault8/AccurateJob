"""Local model setup (local_models.py, System → Local model, accuratejob setup-model).
Fake HTTP only: nothing connects to Ollama, LM Studio, GitHub or any other host."""
from __future__ import annotations

import hashlib
import io
import json
import tarfile
from pathlib import Path

import pytest
import yaml

from accuratejob import local_models as lm
from accuratejob.config import Settings
from accuratejob.model_profiles import apply_profile
from accuratejob.ollama_api import OllamaAPI, OllamaError
from test_ui import app, root  # noqa: F401  (fixtures)


class Resp(io.BytesIO):
    def __init__(self, data: bytes, headers=None):
        super().__init__(data)
        self.headers = headers or {}

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False


class Opener:
    """url → bytes (or an exception); records every URL asked for."""
    def __init__(self, routes):
        self.routes, self.seen = routes, []

    def open(self, req, timeout=None):
        url = req.full_url if hasattr(req, "full_url") else req
        self.seen.append(url)
        got = self.routes.get(url)
        if got is None or isinstance(got, Exception):
            raise got or OSError(f"connection refused: {url}")
        return Resp(got if isinstance(got, bytes) else json.dumps(got).encode())


# ---------------------------------------------------------------- sizes for this machine
@pytest.mark.parametrize("ram,disk,expected", [
    (32, 200, "qwen3:8b"), (9.2, 200, "qwen3:8b"),      # a "10 GB" machine reports a little less
    (12, 200, "qwen3:8b"), (8, 200, "qwen3:4b-instruct"), (4, 200, "qwen3:1.7b"),
    (32, 5, "qwen3:4b-instruct"),                                            # not enough disk for the bigger ones
    (None, None, "qwen3:8b"),
])
def test_recommendation_follows_memory_and_disk(ram, disk, expected):
    assert lm.recommend({"ram_gb": ram, "free_disk_gb": disk})["model"] == expected


def test_options_mark_what_fits():
    opts = {o["model"]: o for o in lm.options_for({"ram_gb": 8, "free_disk_gb": 100})}
    assert not opts["qwen3:8b-q8_0"]["fits"] and not opts["qwen3:8b"]["fits"]
    assert opts["qwen3:4b-instruct"]["fits"] and opts["qwen3:4b-instruct"]["recommended"] and opts["qwen3:1.7b"]["fits"]


def test_4b_is_for_speed_and_small_memory_and_8b_stays_the_choice_where_it_fits():
    opts = {o["model"]: o for o in lm.options_for({"ram_gb": 32, "free_disk_gb": 200})}
    assert [m for m, o in opts.items() if o["recommended"]] == ["qwen3:8b"] and lm.OPTIONS[0]["model"] == "qwen3:8b"
    small = opts["qwen3:4b-instruct"]
    assert small["label"].endswith("speed first") and small["fits"] and not small["guaranteed"]
    assert "qwen3:4b-instruct" not in lm.RECOMMENDED                      # its lower quality is said wherever it is chosen


def test_memory_that_is_taken_right_now_is_said_but_changes_no_recommendation():
    info = {"ram_gb": 16, "free_ram_gb": 3.0, "free_disk_gb": 200}
    assert lm.recommend(info)["model"] == "qwen3:8b"
    note = lm.tight_now(info, "qwen3:8b")
    assert "3.0 GB is free now" in note and "smaller size" in note
    for enough in ({**info, "free_ram_gb": 12.0}, {**info, "free_ram_gb": None}, {"ram_gb": 16}):
        assert lm.tight_now(enough, "qwen3:8b") == ""
    assert lm.tight_now(info, "somebody/else") == ""


def test_free_memory_on_a_mac_is_read_from_vm_stat():
    text = ("Mach Virtual Memory Statistics: (page size of 16384 bytes)\nPages free:                               65536.\nPages active:                            400000.\n"
            "Pages inactive:                          131072.\nPages speculative:                        32768.\nPages throttled:                              0.\n"
            "Pages wired down:                        150000.\nPages purgeable:                          32768.\n\"Translation faults\":                 123456789.\n")
    assert lm._free_from_vm_stat(text) == 4 * 2**30
    assert lm._free_from_vm_stat("") is None and lm._free_from_vm_stat("vm_stat: not found") is None


def test_a_system_that_does_not_say_what_is_free_gives_none(monkeypatch):
    monkeypatch.setattr(lm.platform, "system", lambda: "Darwin")
    def gone(*a, **k):
        raise FileNotFoundError("vm_stat")
    monkeypatch.setattr(lm.subprocess, "run", gone)
    assert lm._free_ram_bytes() is None


def test_machine_reports_memory_and_disk(tmp_path):
    m = lm.machine(tmp_path)
    assert {"system", "arch", "ram_gb", "free_ram_gb", "free_disk_gb", "cpus", "apple_silicon"} <= set(m)
    assert m["free_disk_gb"] is None or m["free_disk_gb"] >= 0


# ---------------------------------------------------------------- what is already here
def test_detect_lists_ollama_models_and_other_local_servers(tmp_path):
    op = Opener({
        "http://localhost:11434/api/tags": {"models": [
            {"name": "qwen3:8b", "size": 5_200_000_000, "details": {"parameter_size": "8.2B", "quantization_level": "Q4_K_M", "family": "qwen3"}},
            {"name": "nomic-embed-text:latest", "size": 274_000_000, "details": {"family": "nomic-bert"}}]},
        "http://127.0.0.1:1234/v1/models": {"data": [{"id": "llama-3.1-8b-instruct"}, {"id": "text-embedding-nomic-embed-text-v1.5"}]},
    })
    found = lm.detect(tmp_path, "http://localhost:11434", op,
                      servers=[("LM Studio", "http://127.0.0.1:1234"), ("llama.cpp", "http://127.0.0.1:8080"), ("LAN", "http://10.0.0.5:1234")])
    ol = found["ollama"]
    assert ol["running"] and [m["name"] for m in ol["models"] if m["chat"]] == ["qwen3:8b"]
    assert ol["models"][0]["quant"] == "Q4_K_M" and ol["models"][1]["chat"] is False
    (lms,) = found["servers"]
    assert lms["name"] == "LM Studio" and [m["chat"] for m in lms["models"]] == [True, False]
    assert not any("10.0.0.5" in u for u in op.seen)                 # only this computer is probed


def test_detect_without_anything_running(tmp_path):
    found = lm.detect(tmp_path, "http://localhost:11434", Opener({}), servers=lm.LOCAL_SERVERS)
    assert found["ollama"]["running"] is False and found["servers"] == []


# ---------------------------------------------------------------- downloading a model through Ollama
def fake_pull(monkeypatch, lines):
    seen = []

    class Op:
        def open(self, req, timeout=None):
            seen.append(json.loads(req.data))
            return Resp(b"\n".join(json.dumps(x).encode() for x in lines) + b"\n")
    monkeypatch.setattr(lm.OllamaAPI, "__init__", lambda self, host: (setattr(self, "host", host), setattr(self, "opener", Op()))[0])
    return seen


def test_pull_reports_progress(monkeypatch):
    seen = fake_pull(monkeypatch, [{"status": "pulling manifest"}, {"status": "downloading", "completed": 5, "total": 10},
                                   {"status": "verifying sha256 digest"}, {"status": "success"}])
    steps = []
    lm.pull("http://localhost:11434", "qwen3:4b", lambda *a: steps.append(a))
    assert seen == [{"model": "qwen3:4b", "stream": True}]
    assert steps[1] == ("downloading", 5, 10) and steps[-1][0] == "success"


def test_pull_errors(monkeypatch):
    fake_pull(monkeypatch, [{"status": "pulling manifest"}, {"error": "pull model manifest: file does not exist"}])
    with pytest.raises(lm.SetupError, match="no model called nope:1b"):
        lm.pull("http://localhost:11434", "nope:1b")
    fake_pull(monkeypatch, [{"status": "downloading", "completed": 1, "total": 10}])
    with pytest.raises(lm.SetupError, match="stopped before it finished"):
        lm.pull("http://localhost:11434", "qwen3:4b")
    with pytest.raises(lm.SetupError):
        lm.pull("http://localhost:11434", "qwen3:4b; rm -rf /")


# ---------------------------------------------------------------- installing Ollama itself
def tgz(files: dict[str, bytes]) -> bytes:
    buf = io.BytesIO()
    with tarfile.open(fileobj=buf, mode="w:gz") as tar:
        for name, data in files.items():
            info = tarfile.TarInfo(name)
            info.size, info.mode = len(data), 0o755
            tar.addfile(info, io.BytesIO(data))
    return buf.getvalue()


def release(archive: bytes, digest: str | None = None):
    base = "https://github.com/ollama/ollama/releases/download/v9.9.9/"
    return Opener({
        lm.RELEASES: {"tag_name": "v9.9.9", "assets": [
            {"name": "ollama-linux-amd64.tgz", "browser_download_url": base + "ollama-linux-amd64.tgz", "size": len(archive)},
            {"name": "sha256sum.txt", "browser_download_url": base + "sha256sum.txt"}]},
        base + "sha256sum.txt": f"{digest or hashlib.sha256(archive).hexdigest()}  ./ollama-linux-amd64.tgz\n".encode(),
        base + "ollama-linux-amd64.tgz": archive,
    })


def test_install_ollama_checks_sha256_and_links_runtime(tmp_path):
    archive = tgz({"bin/ollama": b"#!/bin/sh\necho ollama\n", "lib/ollama/libggml.so": b"x"})
    op = release(archive)
    res = lm.install_ollama(tmp_path, op, system="Linux", arch="x86_64")
    link = tmp_path / ".runtime" / "ollama"
    assert res["version"] == "v9.9.9" and link.is_symlink() and link.resolve() == (tmp_path / ".runtime/ollama-dist/bin/ollama").resolve()
    assert link.resolve().stat().st_mode & 0o111 and not list((tmp_path / ".runtime/downloads").iterdir())
    assert all(u.startswith(("https://api.github.com/", "https://github.com/")) for u in op.seen)


def test_install_ollama_refuses_a_mismatched_download(tmp_path):
    archive = tgz({"bin/ollama": b"x"})
    with pytest.raises(lm.SetupError, match="SHA-256"):
        lm.install_ollama(tmp_path, release(archive, digest="0" * 64), system="Linux", arch="x86_64")
    assert not (tmp_path / ".runtime" / "ollama").exists() and not (tmp_path / ".runtime/ollama-dist").exists()


def test_install_ollama_zst_release_needs_zstd_before_downloading(tmp_path, monkeypatch):
    base = "https://github.com/ollama/ollama/releases/download/v9.9.9/"
    op = Opener({lm.RELEASES: {"tag_name": "v9.9.9", "assets": [
        {"name": "ollama-linux-amd64.tar.zst", "browser_download_url": base + "ollama-linux-amd64.tar.zst"},
        {"name": "sha256sum.txt", "browser_download_url": base + "sha256sum.txt"}]}})
    monkeypatch.setattr(lm.shutil, "which", lambda name: None)
    with pytest.raises(lm.SetupError, match="zstd"):
        lm.install_ollama(tmp_path, op, system="Linux", arch="x86_64")
    assert op.seen == [lm.RELEASES]                     # nothing downloaded


def test_install_ollama_unsupported_platform(tmp_path):
    with pytest.raises(lm.SetupError, match="ollama.com"):
        lm.install_ollama(tmp_path, Opener({}), system="Windows", arch="amd64")


def test_install_rejects_paths_outside_the_folder(tmp_path):
    archive = tgz({"../../escape": b"x", "bin/ollama": b"x"})
    with pytest.raises(Exception):
        lm.install_ollama(tmp_path, release(archive), system="Linux", arch="x86_64")
    assert not (tmp_path.parent / "escape").exists()


# ---------------------------------------------------------------- remembering the choice
def test_set_local_model_keeps_comments_and_other_lines():
    text = "# my settings\nactive_model_profile: auto   # keep this\nfilters:\n  max_years_required: 3\n"
    out = lm.set_local_model(text, {"backend": "ollama", "model": "qwen3:4b", "host": "http://localhost:11434"})
    assert out.startswith(text) and yaml.safe_load(out)["local_model"] == {"backend": "ollama", "model": "qwen3:4b", "host": "http://localhost:11434"}
    again = lm.set_local_model(out, {"backend": "openai_local", "model": "llama-3.1-8b-instruct", "host": "http://127.0.0.1:1234"})
    assert again.count("local_model:") == 1 and yaml.safe_load(again)["local_model"]["backend"] == "openai_local"
    block = "local_model:\n  backend: ollama\n  model: qwen3:8b\nfilters:\n  max_years_required: 3\n"
    data = yaml.safe_load(lm.set_local_model(block, {"backend": "ollama", "model": "qwen3:1.7b"}))
    assert data == {"local_model": {"backend": "ollama", "model": "qwen3:1.7b"}, "filters": {"max_years_required": 3}}


def test_set_local_model_refuses_remote_servers_and_bad_input():
    with pytest.raises(lm.SetupError, match="this computer"):
        lm.set_local_model("", {"backend": "openai_local", "model": "x", "host": "http://10.0.0.5:1234"})
    with pytest.raises(lm.SetupError):
        lm.set_local_model("", {"backend": "anthropic", "model": "x"})


def test_local_model_replaces_the_model_of_every_profile():
    raw = yaml.safe_load((Path(__file__).resolve().parents[1] / "config/settings.yaml").read_text(encoding="utf-8"))
    raw["local_model"] = {"backend": "openai_local", "model": "llama-3.1-8b-instruct", "host": "http://127.0.0.1:1234"}
    s = Settings(raw, root=Path("."))
    for name in ("auto", "local", "hybrid", "cloud"):
        p = apply_profile(s, name)
        assert p.get("llm.local") == {"backend": "openai_local", "model": "llama-3.1-8b-instruct", "host": "http://127.0.0.1:1234"}
    raw["active_model_profile"] = ""
    assert apply_profile(Settings(raw, root=Path(".")), None).get("llm.local.model") == "llama-3.1-8b-instruct"


# ---------------------------------------------------------------- other local servers as the model
def not_ollama(self, endpoint, payload=None, timeout=0):
    """LM Studio's answer to Ollama's pages."""
    error = OllamaError("Invalid Ollama response")
    error.no_such_page = True
    raise error


def test_openai_local_backend(monkeypatch):
    from accuratejob.llm import LLMRouter, OpenAILocalBackend
    calls = []

    def call(self, endpoint, payload=None, timeout=300):
        calls.append((endpoint, payload))
        if endpoint == "/v1/models":
            return {"data": [{"id": "llama-3.1-8b-instruct"}]}
        return {"choices": [{"message": {"content": "<think>hmm</think>\n{\"unsupported\": []}"}, "finish_reason": "stop"}]}
    monkeypatch.setattr(OpenAILocalBackend, "_call", call)
    monkeypatch.setattr(OllamaAPI, "request", not_ollama)
    s = Settings({"llm": {"local": {"backend": "openai_local", "model": "llama-3.1-8b-instruct", "host": "http://127.0.0.1:1234"},
                          "cloud": {"backend": "none"}, "writing_tier": "local"}})
    llm = LLMRouter(s)
    assert isinstance(llm.local, OpenAILocalBackend) and llm.local.available()
    schema = {"type": "object", "properties": {"unsupported": {"type": "array", "items": {"type": "string"}}}, "required": ["unsupported"]}
    assert llm.complete_json("fact_check", "sys", "prompt", schema) == {"unsupported": []}     # on this machine: may read your materials
    assert "Return ONLY a JSON object" in calls[-1][1]["messages"][1]["content"]


def test_openai_local_backend_refuses_other_hosts():
    from accuratejob.llm import LLMRouter, OpenAILocalBackend
    be = OpenAILocalBackend("m", "http://10.0.0.5:1234")
    assert be.available() is False
    s = Settings({"llm": {"local": {"backend": "openai_local", "model": "m", "host": "http://10.0.0.5:1234"}, "cloud": {"backend": "none"}}})
    assert LLMRouter(s)._pick("fact_check").name == "none"


# ---------------------------------------------------------------- interface
def test_ui_local_model_page_and_choice(app, root):
    d = app.local_model()
    assert d["options"] and sum(o["recommended"] for o in d["options"]) == 1 and d["embed_model"]["model"] == "nomic-embed-text"
    assert d["current"]["model"] == "qwen3:8b" and d["readonly"] is False
    assert app.local_model_detect()["ollama"]["error"] == "Not probed"            # tests never probe this machine
    r = app.use_local_model({"backend": "ollama", "model": "qwen3:4b"})
    assert r["backup"] and r["current"]["model"] == "qwen3:4b"
    assert "qwen3:8b" in d["recommended"] and "not guaranteed" in d["other_notice"] and "qwen3:4b" not in d["recommended"]
    assert yaml.safe_load((root / "config/settings.yaml").read_text())["local_model"]["model"] == "qwen3:4b"


def test_ui_demo_workspace_cannot_change_the_model(root):
    from accuratejob.ui.api import ApiError, App
    demo = App(root, "demo", probe_ollama=False)
    try:
        with pytest.raises(ApiError):
            demo.use_local_model({"backend": "ollama", "model": "qwen3:4b"})
        with pytest.raises(ApiError):
            demo.pull_local_model({"model": "qwen3:4b"})
    finally:
        demo.tasks.close()


def test_ui_pull_needs_ollama(app):
    t = app.tasks.wait(app.pull_local_model({"model": "qwen3:4b"})["task"], 30)
    assert t.status == "failed" and "install it first" in t.error


# ---------------------------------------------------------------- starting an installed Ollama
class FakeProc:
    def __init__(self, cmd, env, **kw):
        self.cmd, self.env, self.terminated = cmd, env, False

    def poll(self):
        return 0 if self.terminated else None

    def terminate(self):
        self.terminated = True

    def wait(self, timeout=None):
        assert self.terminated


def test_serve_ollama_prefers_the_runtime_copy_and_its_model_folder(tmp_path, monkeypatch):
    started = []
    monkeypatch.setattr(lm.subprocess, "Popen", lambda cmd, env, **kw: started.append(FakeProc(cmd, env)) or started[-1])
    monkeypatch.setattr(lm, "ollama_binary", lambda root: None)
    assert lm.serve_ollama(tmp_path) is None                           # nothing installed
    (tmp_path / ".runtime").mkdir()
    (tmp_path / ".runtime/ollama").write_text("x")
    proc = lm.serve_ollama(tmp_path, "http://127.0.0.1:11500")
    assert proc.cmd == [str(tmp_path / ".runtime/ollama"), "serve"] and proc.env["OLLAMA_HOST"] == "127.0.0.1:11500"
    assert proc.env["OLLAMA_MODELS"] == str(tmp_path / ".runtime/models") and proc.env["OLLAMA_NO_CLOUD"] == "1"
    assert lm.serve_ollama(tmp_path, "http://10.0.0.5:11434") is None   # never a server on another machine


def test_serve_ollama_uses_an_installed_program_with_its_own_models(tmp_path, monkeypatch):
    monkeypatch.setattr(lm.subprocess, "Popen", lambda cmd, env, **kw: FakeProc(cmd, env))
    monkeypatch.setattr(lm, "ollama_binary", lambda root: "/usr/local/bin/ollama")
    monkeypatch.delenv("OLLAMA_MODELS", raising=False)
    proc = lm.serve_ollama(tmp_path)
    assert proc.cmd == ["/usr/local/bin/ollama", "serve"] and "OLLAMA_MODELS" not in proc.env


def test_ensure_ollama_starts_only_when_needed(tmp_path, monkeypatch):
    up = {"v": False}
    monkeypatch.setattr(lm, "ollama_up", lambda host, timeout=2: up["v"])
    monkeypatch.setattr(lm.time, "sleep", lambda s: up.update(v=True))   # comes up after the first wait
    procs = []
    monkeypatch.setattr(lm, "serve_ollama", lambda root, host, log=None: procs.append(FakeProc([], {})) or procs[-1])
    s = Settings({"llm": {"local": {"backend": "ollama", "host": "http://localhost:11434"}}, "embeddings": {"backend": "tfidf"}}, root=tmp_path)
    proc = lm.ensure_ollama(s)
    assert proc == procs and not procs[0].terminated
    assert lm.ensure_ollama(s) is None and len(procs) == 1                # already answering: nothing started
    off = Settings({"llm": {"local": {"backend": "none"}}, "embeddings": {"backend": "tfidf"}}, root=tmp_path)
    up["v"] = False
    assert lm.ensure_ollama(off) is None and len(procs) == 1              # the settings use no Ollama


def test_ensure_ollama_gives_up_and_stops_what_it_started(tmp_path, monkeypatch):
    monkeypatch.setattr(lm, "ollama_up", lambda host, timeout=2: False)
    monkeypatch.setattr(lm.time, "sleep", lambda s: None)
    proc = FakeProc([], {})
    monkeypatch.setattr(lm, "serve_ollama", lambda root, host, log=None: proc)
    s = Settings({"llm": {"local": {"backend": "ollama", "host": "http://localhost:11434"}}}, root=tmp_path)
    assert lm.ensure_ollama(s, wait=0.01) is None and proc.terminated


def test_cli_run_starts_and_stops_ollama(tmp_path, monkeypatch, capsys):
    from types import SimpleNamespace
    from accuratejob import cli, local_models, pipeline
    proc = FakeProc([], {})
    monkeypatch.setattr(local_models, "ensure_ollama", lambda settings, started: started.append(proc) or started)
    monkeypatch.setattr(pipeline, "run", lambda settings, **kw: {"index": "output/index.md", "models": {"notice": ""}})
    args = SimpleNamespace(sample=None, no_tailor=False, limit=None, rescore=False, refresh_llm=False,
                           bronze_run=None, require_ollama=False)
    cli.cmd_run(args, Settings({}, root=tmp_path))
    assert "Started Ollama for this run" in capsys.readouterr().out and proc.terminated
