"""AJ-038 P07: no key, prompt or server text in logs, records, reports, the interface or a child process."""
import io
import json
import logging
import time
import urllib.request
from types import SimpleNamespace
from unittest.mock import Mock
from urllib.error import HTTPError

import pytest

from accuratejob import privacy
from accuratejob.config import Settings
from accuratejob.llm import LLMRouter
from accuratejob.personal_writing import PersonalWriter, WritingRequest
from fake_ollama import fake_ollama

KEY, PROMPT = "madeup-key-71c2f0", "My private answer about Northwind"


@pytest.fixture(autouse=True)
def keys(monkeypatch):
    for name in ("OPENAI_API_KEY", "ANTHROPIC_API_KEY"):
        monkeypatch.setenv(name, KEY)


def leaky(status=401):
    return type("AuthenticationError", (Exception,), {"status_code": status})(f"bad key {KEY} for request {PROMPT}")


def clean(text):
    assert KEY not in str(text) and PROMPT not in str(text), str(text)[:500]


def router(provider="openai", host="http://127.0.0.1:1"):
    return LLMRouter(Settings({"llm": {"local": {"backend": "ollama", "model": "qwen3:8b", "host": host}, "cloud": {"backend": provider, "model": "m"}, "writing_tier": "cloud"}}))


@pytest.mark.parametrize("provider", ["openai", "anthropic"])
def test_a_library_error_keeps_only_its_kind(provider, caplog):
    caplog.set_level(logging.DEBUG)
    r = router(provider)
    r.cloud.complete = Mock(side_effect=leaky())
    r.local._ok = False
    assert r.complete("cover_letter", "s", PROMPT) == (None, "error")
    assert r.cloud_failures == ["AuthenticationError 401"]
    assert r.failures == [{"provider": provider, "task": "cover_letter", "error_code": "not_authorized", "http_status": 401, "retryable": False}]
    clean(caplog.text)


@pytest.mark.parametrize("status,code,again", [(400, "bad_request", False), (403, "not_authorized", False), (429, "rate_limited", True), (503, "provider_unavailable", True)])
def test_openai_status_codes(monkeypatch, caplog, status, code, again):
    def refuse(req, **kw):
        raise HTTPError(req.full_url, status, f"{KEY} {PROMPT}", {}, io.BytesIO(f"{KEY} {PROMPT}".encode()))
    monkeypatch.setattr(urllib.request, "urlopen", refuse)
    r = router()
    r.local._ok = False
    r.complete("rewrite", "s", PROMPT)
    assert r.cloud_failures == [f"HTTP {status}"]
    assert (r.failures[0]["error_code"], r.failures[0]["http_status"], r.failures[0]["retryable"]) == (code, status, again)
    clean(caplog.text)


@pytest.mark.parametrize("answer", [{"status": PROMPT}, {"status": "incomplete", "incomplete_details": {"reason": f"{KEY} {PROMPT}"}}])
def test_a_reason_written_by_the_service_is_not_repeated(answer, caplog):
    r = router()
    r.local._ok = False
    r.cloud._post = lambda payload: answer
    r.complete("rewrite", "s", PROMPT)
    assert r.cloud_failures == ["incomplete reply (unknown reason)"]
    clean(caplog.text)


def test_the_local_model_too(caplog):
    with fake_ollama() as (host, _):
        s = Settings({"llm": {"local": {"backend": "ollama", "model": "qwen3:8b", "host": host}, "cloud": {"backend": "none"}}})
        strict = LLMRouter(s, require_local=True)
        strict.local.api.chat = Mock(side_effect=leaky(500))
        for call in (lambda: strict.complete("score", "s", PROMPT), lambda: strict.complete_json("score", "s", PROMPT, {"type": "object"})):
            with pytest.raises(RuntimeError) as e:
                call()
            import traceback
            clean("".join(traceback.format_exception(e.value)))
    clean(caplog.text)


def test_a_failed_run_of_personal_writing_is_saved_without_it(tmp_path):
    models = Mock(models={})
    writer = PersonalWriter(Settings({"paths": {"output_dir": str(tmp_path)}}, root=tmp_path), models)
    writer.store.retrieve = lambda *a: [{"sample_id": "1", "text": "x"}]
    for error, want in ((leaky(), "AuthenticationError 401"), (None, "Invalid content response")):
        models.call = Mock(side_effect=error, return_value='{"missing_information": 1, "draft": ""}')
        out = writer.generate(WritingRequest(question="Why?", facts={"f": "x"}, source_text="I wrote reports.", target_words=50, max_words=80))
        assert out["status"] == "failed" and out["error"] == want
        clean(open(out["record_path"], encoding="utf-8").read())


def test_task_history_logs_and_errors(tmp_path):
    from accuratejob.ui.tasks import TaskManager
    tasks = TaskManager(tmp_path / "history.jsonl")
    write = tasks._persist
    tasks._persist = lambda t: (time.sleep(0.2), write(t))         # a slow disk: waiting for a task includes its history
    try:
        def job(task):
            logging.getLogger("accuratejob.x").warning("calling with %s", KEY)
            raise ValueError(f"failed with {KEY} at http://me:pw12@proxy:80/x")
        t = tasks.wait(tasks.submit("x", "X", job).id)
        assert t.status == "failed" and "calling with (hidden)" in "\n".join(t.logs)
        for text in (json.dumps(t.view()), (tmp_path / "history.jsonl").read_text()):
            assert KEY not in text and "pw12" not in text
    finally:
        tasks.close()


def test_cli_logs(capsys, monkeypatch):
    from accuratejob.cli import _setup_logging
    root = logging.getLogger()
    monkeypatch.setattr(root, "handlers", [])
    before, level = {n: logging.getLogger(n).level for n in ("anthropic", "openai", "httpx", "httpcore", "urllib3")}, root.level
    try:
        _setup_logging(True)
        logging.getLogger("anthropic._base_client").debug("Request options: %s", PROMPT)           # what the library does at debug level
        logging.getLogger("httpx").info("POST %s", PROMPT)
        try:
            raise ValueError(KEY)
        except ValueError:
            logging.getLogger("accuratejob").exception("failed Bearer abcdefgh12345678")
        err = capsys.readouterr().err
        clean(err)
        assert "ValueError: (hidden)" in err and "abcdefgh12345678" not in err
    finally:
        root.setLevel(level)
        for n, lv in before.items():
            logging.getLogger(n).setLevel(lv)


SETTINGS = f"""# mine
llm:
  local: {{backend: none}}
  cloud: {{backend: openai, model: m, api_key: "{KEY}x", organization: org-private}}
  writing_tier: cloud
embeddings: {{backend: tfidf}}
extra:
  OPENAI_API_KEY: other-made-up-value   # oops
  password: >
    many-made-up
    lines-made-up
  nothing: kept
paths: {{data_dir: data, output_dir: output, db_path: output/j.db}}
"""


def test_the_interface_never_shows_a_key_from_the_settings_file(tmp_path):
    from accuratejob.ui.api import ApiError, App
    (tmp_path / "config").mkdir()
    path = tmp_path / "config/settings.yaml"
    path.write_text(SETTINGS)
    app = App(tmp_path, probe_ollama=False)
    try:
        d = app.cloud_model()
        assert d["current"] == {"backend": "openai", "model": "m"} and d["key_configured"] is True and d["writing_tier"] == "cloud"
        shown = app.config()
        everything = json.dumps([d, shown, app.system(), app.architecture(), app.local_model(), app.search_form(), app.internships()], default=str)
        assert KEY not in everything and "made-up" not in everything
        assert "nothing: kept" in shown["text"] and "# mine" in shown["text"] and shown["parsed"]["extra"]["nothing"] == "kept"
        for text in (shown["text"], SETTINGS):                  # neither the masked text nor the key is written
            with pytest.raises(ApiError, match=".env"):
                app.save_config(text)
        assert path.read_text() == SETTINGS
        with pytest.raises(ApiError) as e:
            app.save_config(f"a: [1\napi_key: {KEY}: x")
        assert KEY not in str(e.value)
        path.write_text("llm: {local: {backend: none}}\npaths: {data_dir: data, output_dir: output, db_path: output/j.db}\n")
        app.use_cloud_model({"backend": "openai", "api_key": KEY})
        assert KEY not in path.read_text()
    finally:
        app.tasks.close()


def test_ordinary_settings_are_shown_as_they_are():
    from pathlib import Path
    text = (Path(__file__).resolve().parents[1] / "config/settings.yaml").read_text(encoding="utf-8")
    import yaml
    assert privacy.hide_settings(text) == text and privacy.hide_values(yaml.safe_load(text)) == yaml.safe_load(text)


def test_the_tuning_program_gets_no_keys_and_its_error_no_text(tmp_path, monkeypatch):
    from accuratejob import local_models, nightly
    (tmp_path / "optimize").mkdir()
    (tmp_path / "optimize/dspy_tune.py").write_text("x")
    (tmp_path / "output").mkdir()
    (tmp_path / "output/feedback.jsonl").write_text("{}\n" * 30)
    monkeypatch.setattr(nightly.importlib.util, "find_spec", lambda name: True)
    got = {}
    monkeypatch.setattr(local_models.Helpers, "run", lambda self, cmd, **kw: got.update(kw) or SimpleNamespace(returncode=1, stdout="", stderr=f"Traceback\nopenai.AuthError: {KEY} {PROMPT}"))
    steps = []
    nightly._step(steps, "tune", lambda: nightly._tune(Settings({"paths": {"output_dir": "output"}}, root=tmp_path)))
    assert steps[0]["detail"] == "RuntimeError: tuning stopped with exit code 1 (openai.AuthError)" and KEY not in json.dumps(got["env"]) and "PATH" in got["env"]


def test_a_key_that_can_not_be_sent_counts_as_missing_and_is_not_shown(monkeypatch, caplog):
    from accuratejob.llm import cloud_key, cloud_missing
    monkeypatch.setenv("OPENAI_API_KEY", "  sk-MARKKEY1234567890 \n")
    assert cloud_key("openai") == "sk-MARKKEY1234567890" and cloud_missing("openai") == ""
    for bad in ("sk-MARKKEY12\n34567890", "sk-MARKKEY12 34567890", "sk-MARKKEY\u200b1234567890"):
        monkeypatch.setenv("OPENAI_API_KEY", bad)
        assert cloud_key("openai") == "" and cloud_missing("openai") == "key"
    assert "OPENAI_API_KEY" in caplog.text and "MARKKEY" not in caplog.text


def test_init_makes_a_key_file_only_you_can_read(tmp_path, monkeypatch):
    from types import SimpleNamespace

    from accuratejob import cli
    data = tmp_path / "data"
    data.mkdir()
    for name in ("profile", "story_bank", "answer_bank"):
        (data / f"{name}.example.yaml").write_text("{}")
    (tmp_path / ".env.example").write_text("OPENAI_API_KEY=\n")
    monkeypatch.setattr(cli, "ROOT", tmp_path)
    cli.cmd_init(None, SimpleNamespace(data_dir=data))
    assert (tmp_path / ".env").stat().st_mode & 0o777 == 0o600 and (tmp_path / ".env").read_text() == "OPENAI_API_KEY=\n"


def test_programs_that_need_no_key_get_none(tmp_path, monkeypatch):
    """AJ-038 G10: every program this one starts, read from the source, with an environment of its own or none of your data to work on."""
    import re

    from accuratejob.config import ROOT
    from accuratejob.local_models import _child_env
    monkeypatch.setenv("OPENAI_API_KEY", KEY)
    monkeypatch.setenv("HTTPS_PROXY", "http://me:secretpw@proxy.example:8080")
    assert KEY not in str(_child_env()) and "secretpw" not in str(_child_env()) and _child_env()["PATH"]
    calls = [(p.name, m.group(0)) for p in (ROOT / "src").rglob("*.py") for m in re.finditer(r"(?:subprocess|[Hh]elpers(?:\(\))?)\.(?:run|Popen)\((?:[^()]|\((?:[^()]|\([^()]*\))*\))*\)", p.read_text(encoding="utf-8"))]
    without = [c for c in calls if "env=" not in c[1]]
    assert len(calls) >= 7 and all('"sysctl"' in c or '"open"' in c for _, c in without), without          # two tools of macOS that only read the memory size and show a folder
