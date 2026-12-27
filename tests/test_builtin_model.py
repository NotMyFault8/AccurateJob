"""The model that comes with the app: downloading it, running its program, and what the rest of the program sees of it."""
import json
import os
import re
import shutil
import threading
import time

import pytest

from accuratejob import builtin_models as bm, builtin_server, cancel, local_models as lm
from accuratejob.builtin_server import BuiltinAPI, BuiltinError
from accuratejob.config import ROOT, Settings, load_settings
from accuratejob.embeddings import Embedder
from accuratejob.llm import LLMRouter
from accuratejob.model_profiles import apply_profile, model_mode
from accuratejob.ollama_api import NotInstalled, OllamaError, UnusableReply
from accuratejob.ui.api import ApiError, App
from fake_llama import catalog, fake_sources, install_model, install_program


@pytest.fixture(autouse=True)
def none_left():
    yield
    assert builtin_server.servers().stop() == 0
    builtin_server.servers().reopen()


def alive(pid):
    try:
        os.kill(pid, 0)
        return True
    except ProcessLookupError:
        return False


def started(root):
    path = root / "started.jsonl"
    return [json.loads(x) for x in path.read_text().splitlines()] if path.exists() else []


@pytest.fixture
def ready(tmp_path, monkeypatch):
    """The program and both models are here."""
    install_program(tmp_path)
    install_model(tmp_path, catalog(monkeypatch))
    return tmp_path


def settings(root, model="qwen3-4b", **raw):
    return apply_profile(Settings(raw={"active_model_profile": "auto", "local_model": {"backend": "builtin", "model": model}, **raw}, root=root), None)


# ---------------------------------------------------------------- the files
def test_the_files_are_fixed():
    items = [*bm.MODELS.values(), bm.EMBED]
    assert all(re.fullmatch(r"[0-9a-f]{64}", i["sha256"]) and i["size"] > 10**8 for i in items)
    for item in items:
        first, second = item["urls"]
        assert re.fullmatch(r"https://huggingface\.co/[\w.-]+/[\w.-]+/resolve/[0-9a-f]{40}/" + re.escape(item["file"]), first)
        assert re.fullmatch(r"https://modelscope\.cn/models/[\w.-]+/[\w.-]+/resolve/master/" + re.escape(item["file"]), second)
    assert bm.RECOMMENDED == "qwen3-4b" and [m["text"] for m in bm.MODELS.values()] == [
        "Qwen3 4B: more efficient, faster to download (recommended)", "Qwen3 8B: more accurate, larger, needs more memory"]
    zh = (ROOT / "src/accuratejob/ui/static/i18n.zh.js").read_text(encoding="utf-8")
    assert "Qwen3 4B：效率更高，下载更快（推荐）" in zh and "Qwen3 8B：更精准，体积更大，需要更多内存" in zh        # Jimin's wording


# ---------------------------------------------------------------- download
def test_download_both_files_and_only_once(tmp_path, monkeypatch):
    with fake_sources(monkeypatch) as (data, seen):
        steps = []
        bm.download(tmp_path, "qwen3-4b", lambda stage, done, total: steps.append((stage, done, total)))
        assert bm.find(tmp_path, "qwen3-4b").read_bytes() == data["qwen3-4b"] and bm.find(tmp_path, "nomic-embed-text")
        total = len(data["qwen3-4b"]) + len(data["nomic-embed-text"])
        assert steps[-1] == ("download", total, total) and {s for s, *_ in steps} == {"download", "check"}
        assert [d for _, d, _ in steps] == sorted(d for _, d, _ in steps)
        assert [(p, n, a) for p, n, a, _ in seen] == [("huggingface", "qwen3-4b", 0), ("huggingface", "nomic-embed-text", 0)]
        assert all(re.fullmatch(r"accuratejob/[\d.]+ \(personal job search\)", agent) for *_, agent in seen)
        bm.download(tmp_path, "qwen3-4b")
        bm.download(tmp_path, "qwen3-8b")                    # the embedding model is there already
        assert [n for _, n, *_ in seen[2:]] == ["qwen3-8b"]
    assert not list(bm.folder(tmp_path).glob("*.part"))


def test_a_broken_connection_goes_on_where_it_was_at_the_other_place(tmp_path, monkeypatch):
    def answer(place, name, start, body):
        if name == "qwen3-4b" and place == "huggingface" and not start:
            return 200, {"Content-Length": str(len(body))}, body[:150_000]
    with fake_sources(monkeypatch, answer) as (data, seen):
        bm.download(tmp_path, "qwen3-4b")
        assert [(p, a) for p, n, a, _ in seen if n == "qwen3-4b"] == [("huggingface", 0), ("ms", 150_000)]
        assert bm.find(tmp_path, "qwen3-4b").read_bytes() == data["qwen3-4b"]


@pytest.mark.parametrize("bad", [
    lambda start, body: (200, {}, b"<html>Sign in to this Wi-Fi</html>"),
    lambda start, body: (206, {"Content-Range": f"bytes 5-{len(body) - 1}/{len(body)}"}, body[5:]),        # not the part that was asked for
    lambda start, body: (403, {}, b"no"),
    lambda start, body: (200, {"Content-Length": str(len(body))}, body),                                   # everything again: fine, from the start
])
def test_what_a_place_sends_wrongly_never_gets_into_the_file(tmp_path, monkeypatch, bad):
    with fake_sources(monkeypatch, lambda place, name, start, body: bad(start, body) if place == "huggingface" and name == "qwen3-4b" else None) as (data, seen):
        bm.folder(tmp_path).mkdir(parents=True)
        part = bm._part(tmp_path, bm.MODELS["qwen3-4b"])
        part.write_bytes(data["qwen3-4b"][:1000])
        bm.download(tmp_path, "qwen3-4b")
        assert bm.find(tmp_path, "qwen3-4b").read_bytes() == data["qwen3-4b"] and seen[0][2] == 1000


def test_a_file_with_another_sha256_is_never_used(tmp_path, monkeypatch):
    other = lambda place, name, start, body: (200, {}, b"x" * len(body)) if name == "qwen3-4b" else None
    with fake_sources(monkeypatch, other) as (_, seen):
        with pytest.raises(bm.DownloadError, match="doesn't match its published SHA-256, twice"):
            bm.download(tmp_path, "qwen3-4b")
        assert [p for p, *_ in seen] == ["huggingface", "ms"] and not list(bm.folder(tmp_path).iterdir())
    once = lambda place, name, start, body: other(place, name, start, body) if place == "huggingface" else None
    with fake_sources(monkeypatch, once):
        bm.download(tmp_path, "qwen3-4b")
        assert bm.find(tmp_path, "qwen3-4b")


def test_without_a_connection_it_says_so_and_keeps_what_is_there(tmp_path, monkeypatch):
    data = catalog(monkeypatch)                              # port 1: nobody answers
    bm.folder(tmp_path).mkdir(parents=True)
    part = bm._part(tmp_path, bm.MODELS["qwen3-4b"])
    part.write_bytes(data["qwen3-4b"][:1000])
    with pytest.raises(bm.DownloadError, match="No connection to Hugging Face or ModelScope"):
        bm.download(tmp_path, "qwen3-4b")
    assert part.stat().st_size == 1000 and bm.status(tmp_path)["models"][0]["got"] == 1000


def test_a_full_disk_is_noticed_before_and_during(tmp_path, monkeypatch):
    with fake_sources(monkeypatch) as (_, seen):
        monkeypatch.setattr(bm, "SPARE", 10**18)
        with pytest.raises(bm.DownloadError, match=r"Not enough free disk space: [\d.]+ GB needed"):
            bm.download(tmp_path, "qwen3-4b")
        assert not seen
        monkeypatch.setattr(bm, "SPARE", 0)

        def full(*_):
            raise OSError(28, "No space left on device")
        monkeypatch.setattr(bm, "_receive", full)
        with pytest.raises(bm.DownloadError, match="The disk is full"):
            bm.download(tmp_path, "qwen3-4b")


def test_stop_and_go_on(tmp_path, monkeypatch):
    monkeypatch.setattr(bm, "CHUNK", 50_000)
    stop = threading.Event()
    with fake_sources(monkeypatch) as (data, seen):
        cancel.bind(stop)
        try:
            with pytest.raises(cancel.Cancelled):
                bm.download(tmp_path, "qwen3-4b", lambda stage, done, total: done >= 100_000 and stop.set())
        finally:
            cancel.unbind()
        assert bm._part(tmp_path, bm.MODELS["qwen3-4b"]).stat().st_size == 100_000
        bm.download(tmp_path, "qwen3-4b")
        assert seen[1][:3] == ("huggingface", "qwen3-4b", 100_000) and bm.find(tmp_path, "qwen3-4b").read_bytes() == data["qwen3-4b"]


# ---------------------------------------------------------------- its program
def test_it_starts_with_the_first_text_and_ends_with_the_app(ready, monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", "sk-not-for-it")
    api = BuiltinAPI(ready)
    api.require_model("qwen3-4b")
    assert not started(ready)
    assert api.chat("qwen3-4b", "s", "p", {"type": "object", "properties": {"ok": {"type": "boolean"}}, "required": ["ok"]}) == '{"ok": false}'
    assert api.chat("qwen3-4b", "s", "again") == "Plain and direct."
    assert len(api.embed("nomic-embed-text", ["data", "sql"])) == 2
    chat, embed = started(ready)                             # one program for each model, and the second text used the first one again
    args = chat["args"]
    assert args[args.index("--host") + 1] == "127.0.0.1" and "--offline" in args and "--sleep-idle-seconds" in args and "--embeddings" in embed["args"]
    assert chat["env"]["LLAMA_API_KEY"] != embed["env"]["LLAMA_API_KEY"] and chat["env"]["LLAMA_API_KEY"] not in " ".join(args)
    assert "OPENAI_API_KEY" not in chat["env"]
    assert builtin_server.servers().end() == 0 and not alive(chat["pid"]) and not alive(embed["pid"])
    with pytest.raises(BuiltinError, match="closing"):
        api.chat("qwen3-4b", "s", "p")
    assert len(started(ready)) == 2


def test_another_model_or_a_longer_text_starts_it_anew(ready):
    api = BuiltinAPI(ready)
    api.chat("qwen3-4b", "s", "p")
    api.chat("qwen3-4b", "s", "p" * 30_000)
    api.chat("qwen3-4b", "s", "p")                           # stays at the larger size: loading takes longer than the memory is worth
    api.chat("qwen3-8b", "s", "p")
    runs = started(ready)
    assert [r["args"][r["args"].index("--ctx-size") + 1] for r in runs] == ["8192", "16384", "8192"]
    assert [alive(r["pid"]) for r in runs] == [False, False, True]


def test_what_can_go_wrong_is_said_without_your_text(ready, tmp_path, monkeypatch):
    api = BuiltinAPI(ready)
    with pytest.raises(UnusableReply, match="too long"):
        api.chat("qwen3-4b", "s", "TOO LONG")
    with pytest.raises(UnusableReply, match="cut off"):
        api.chat("qwen3-4b", "s", "CUT OFF")
    with pytest.raises(BuiltinError, match="short of memory"):
        api.chat("qwen3-4b", "s", "DIE NOW")
    assert api.chat("qwen3-4b", "s", "p") == "Plain and direct."        # and it is started again
    install_model(ready, catalog(monkeypatch, qwen3_8b=b"broken" * 100), "qwen3-8b")
    with pytest.raises(BuiltinError, match="didn't start; see output/logs/builtin_model.log"):
        api.chat("qwen3-8b", "s", "p")
    bm.find(ready, "qwen3-8b").unlink()
    with pytest.raises(NotInstalled, match="Qwen3 8B isn't downloaded"):
        api.chat("qwen3-8b", "s", "p")
    shutil.rmtree(ready / ".runtime/llama")
    with pytest.raises(BuiltinError, match="isn't part of this installation"):
        api.chat("qwen3-4b", "s", "p")


def test_the_end_doesnt_wait_for_a_start(ready, monkeypatch):
    monkeypatch.setattr(builtin_server, "START_SECONDS", 30)
    path = ready / ".runtime/llama/llama-server"
    path.write_text("#!/bin/sh\nexec sleep 60\n", encoding="utf-8")        # never answers
    said = []

    def ask():
        try:
            BuiltinAPI(ready).chat("qwen3-4b", "s", "p")
        except BuiltinError as exc:
            said.append(str(exc))
    t = threading.Thread(target=ask)
    t.start()
    while not builtin_server.servers()._programs:
        time.sleep(0.02)
    pid, begin = builtin_server.servers()._programs[0].pid, time.monotonic()
    assert builtin_server.servers().end() == 0 and not alive(pid)
    t.join(10)
    assert said == ["AccurateJob is closing"] and time.monotonic() - begin < 10


def test_in_the_app_its_own_program_is_used(tmp_path, monkeypatch):
    inside = tmp_path / "AccurateJob.app/Contents/Frameworks"
    monkeypatch.setattr(builtin_server.sys, "_MEIPASS", str(inside), raising=False)
    install_program(tmp_path / "home")
    assert builtin_server.program(tmp_path / "home") is None
    assert builtin_server.program(tmp_path / "home") != install_program(None, inside) == builtin_server.program(tmp_path / "home")


# ---------------------------------------------------------------- what the rest of the program sees
def test_the_router_treats_it_as_a_model_on_this_computer(ready):
    s = settings(ready)
    assert s.get("llm.local") == {"backend": "builtin", "model": "qwen3-4b"} and s.get("embeddings") == {"backend": "builtin", "model": "nomic-embed-text"}
    llm, emb = LLMRouter(s, require_local=True), Embedder(s, require_local=True)
    schema = {"type": "object", "properties": {"score": {"type": "integer", "minimum": 1}}, "required": ["score"]}
    assert llm.complete_json("skill_evidence", "s", "p", schema) == {"score": 1} and llm.may_read_style() and llm.has("voice_letter")
    assert llm.complete("voice_letter", "s", "p") == ("Plain and direct.", "builtin:qwen3-4b")
    assert emb.backend == "builtin" and emb.similarity(["data"], ["data", "cakes"]).argmax() == 0
    mode = model_mode(LLMRouter(s), emb)
    assert mode["mode"] == "model" and mode["embeddings"] == "builtin" and not mode["notice"]


def test_without_the_file_a_run_says_so_and_uses_rules(ready):
    bm.remove(ready, "qwen3-4b")
    s = settings(ready)
    mode = model_mode(LLMRouter(s), Embedder(s))
    assert mode["mode"] == "none" and "isn't downloaded or loaded" in mode["notice"] and mode["embeddings"] == "builtin"
    with pytest.raises(OllamaError, match="isn't downloaded"):
        LLMRouter(s, require_local=True)
    assert not started(ready)


def test_the_choice_goes_into_the_settings(tmp_path):
    text = lm.set_local_model("a: 1  # mine\n", {"backend": "builtin", "model": "qwen3-8b", "host": "http://localhost:1"})
    assert "a: 1  # mine" in text and "local_model: {backend: builtin, model: qwen3-8b}" in text
    with pytest.raises(lm.SetupError, match="no built-in model"):
        lm.set_local_model("", {"backend": "builtin", "model": "qwen3:8b"})


# ---------------------------------------------------------------- the interface
@pytest.fixture
def app(tmp_path, monkeypatch):
    for rel in ("config/settings.yaml", "samples/demo_settings.yaml"):
        (tmp_path / rel).parent.mkdir(exist_ok=True)
        shutil.copy(ROOT / rel, tmp_path / rel)
    (tmp_path / "data").mkdir()
    install_program(tmp_path)
    app = App(tmp_path, probe_ollama=False)
    yield app
    app.end()
    app.tasks.close()


def finish(app, task):
    t = app.tasks.get(task)
    assert t.over.wait(30)
    return t


def test_one_click_downloads_checks_and_uses_it(app, monkeypatch):
    with fake_sources(monkeypatch) as (data, seen):
        before = app.builtin_model()
        assert before["supported"] and not before["current"] and not any(m["got"] for m in before["models"])
        t = finish(app, app.install_builtin({"model": "qwen3-4b"})["task"])
        assert t.status == "done", t.logs
        assert t.view()["progress"]["stage"] == "self_check" and t.result["model"] == "qwen3-4b"
        now = app.builtin_model()
        assert now["current"] == "qwen3-4b" and [m["ready"] for m in now["models"]] == [True, False] and not now["task"]
        s = app.settings()
        assert s.get("llm.local.backend") == s.get("embeddings.backend") == "builtin"
        assert next(c for c in app.checklist(s) if c["id"] == "model")["done"] and app.ollama_status(s)["loaded"]
        assert app.architecture()["profile_chips"]["auto"] == {"local": "qwen3-4b", "writing": "qwen3-4b", "embeddings": "nomic-embed-text", "needs_local": True, "local_ok": True}
        with pytest.raises(ApiError, match="in use"):
            app.remove_builtin({"model": "qwen3-4b"})
        assert finish(app, app.install_builtin({"model": "qwen3-8b"})["task"]).status == "done"
        assert app.remove_builtin({"model": "qwen3-4b"})["freed"] == len(data["qwen3-4b"]) and bm.find(app.root, "nomic-embed-text")
        pids = [r["pid"] for r in started(app.root)]
    app.end()
    assert pids and not any(map(alive, pids))


def test_a_model_that_answers_wrongly_isnt_used(app, monkeypatch):
    with fake_sources(monkeypatch, qwen3_4b=b"stupid" * 9000):
        t = finish(app, app.install_builtin({})["task"])
    assert t.status == "failed" and "gave a wrong answer in the self-check" in t.error and app.settings().get("llm.local.backend") == "ollama"


def test_the_demo_can_be_opened_meanwhile_and_uses_it_too(app, monkeypatch):
    go = threading.Event()
    with fake_sources(monkeypatch, lambda *_: go.wait(20) and None):
        task = app.install_builtin({"model": "qwen3-4b"})["task"]
        assert app.install_builtin({"model": "qwen3-4b"})["task"] == task == app.builtin_model()["task"]        # a second click follows the first
        app.set_workspace("demo")
        with pytest.raises(ApiError, match="read-only"):
            app.install_builtin({"model": "qwen3-4b"})
        go.set()
        assert finish(app, task).status == "done"
        assert app.settings().get("llm.local.model") == "qwen3-4b" and app.workspace == "demo"
        assert "local_model:" not in (app.root / "samples/demo_settings.yaml").read_text()
        assert load_settings(app.root / "config/settings.yaml").get("local_model") == {"backend": "builtin", "model": "qwen3-4b"}


def test_without_the_program_nothing_is_offered(app):
    shutil.rmtree(app.root / ".runtime/llama")
    assert not app.builtin_model()["supported"]
    with pytest.raises(ApiError, match="macOS app only"):
        app.install_builtin({"model": "qwen3-4b"})
