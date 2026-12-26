"""Writing with Claude: the request the API accepts, and what happens when a call fails. A fake SDK client; no network."""
from __future__ import annotations

import inspect
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from accuratejob import llm as llm_mod
from accuratejob.config import Settings
from accuratejob.llm import AnthropicBackend, CloudError, LLMRouter
from accuratejob.tailoring.style import private_style
from test_model_default import demo  # noqa: F401  (fixture)
from test_ui import app, root  # noqa: F401  (fixtures)

anthropic = pytest.importorskip("anthropic")


def reply(text="Hello there.", stop="end_turn"):
    return SimpleNamespace(stop_reason=stop, content=[SimpleNamespace(type="thinking", thinking=""), SimpleNamespace(type="text", text=text)])


@pytest.fixture
def create(monkeypatch):
    monkeypatch.setenv("ANTHROPIC_API_KEY", "test")
    fake = Mock(return_value=reply())
    monkeypatch.setattr(anthropic, "Anthropic", lambda **kw: SimpleNamespace(messages=SimpleNamespace(create=fake)))
    return fake


def make(local_text=None):
    r = LLMRouter(Settings({"llm": {"local": {"backend": "ollama", "model": "qwen3:8b", "host": "http://127.0.0.1:11434"},
                                    "cloud": {"backend": "anthropic", "model": "claude-haiku-5-5", "escalate_model": "claude-sonnet-5-5"},
                                    "writing_tier": "cloud"}}, root=Path(".")))
    r.local._ok = local_text is not None
    r.local.complete = Mock(return_value=local_text)
    return r


def test_request_has_only_what_the_api_accepts(create):
    from anthropic.resources.messages import Messages
    r = make()
    assert r.complete("rewrite", "sys", "prompt", temperature=0.4) == ("Hello there.", "anthropic:claude-haiku-5-5")
    assert r.complete("rewrite", "sys", "prompt", temperature=0.2, escalate=True)[1] == "anthropic:claude-sonnet-5-5"
    for call in create.call_args_list:
        assert not {"temperature", "top_p", "top_k"} & set(call.kwargs) and call.kwargs["max_tokens"] >= 4000
        inspect.signature(Messages.create).bind(None, **call.kwargs)
    assert r.cloud_failures == []


@pytest.mark.parametrize("bad", [reply("Half a lett", "max_tokens"), reply("", "refusal"), reply("  ")])
def test_unusable_replies_are_errors(create, bad):
    create.return_value = bad
    with pytest.raises(CloudError):
        AnthropicBackend("claude-haiku-5-5").complete("sys", "prompt")


def test_failed_call_falls_back_to_the_local_model(create):
    create.side_effect = type("BadRequestError", (Exception,), {"status_code": 400})("long body")
    r = make("Local draft.")
    assert r.complete("cover_letter", "sys", "prompt") == ("Local draft.", "ollama:qwen3:8b")
    assert r.cloud_failures == ["BadRequestError 400"] and r.usage == {"ollama:qwen3:8b": 1}
    r = make()
    assert r.complete("rewrite", "sys", "prompt") == (None, "error") and len(r.cloud_failures) == 1


def test_what_is_missing(monkeypatch):
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    assert llm_mod.cloud_missing() == "key"
    monkeypatch.setenv("ANTHROPIC_API_KEY", "test")
    assert llm_mod.cloud_missing() == "" and AnthropicBackend("m").available()
    monkeypatch.setattr(llm_mod.importlib.util, "find_spec", lambda name: None)
    assert llm_mod.cloud_missing() == "package" and not AnthropicBackend("m").available()


def _run(demo, monkeypatch):  # noqa: F811
    import accuratejob.pipeline as pipeline
    r = make()
    monkeypatch.setattr(pipeline, "LLMRouter", lambda *a, **k: r)
    demo.raw["embeddings"] = {"backend": "tfidf"}
    return r, pipeline.run(demo, sample=Path(__file__).resolve().parents[1] / "samples/jobs.json")


def test_style_profile_never_reaches_claude(create, demo, monkeypatch):  # noqa: F811
    from accuratejob.config import load_personal
    assert private_style(load_personal(demo).style) and not private_style({"banned_phrases": ["x"]})
    _, summary = _run(demo, monkeypatch)
    create.assert_not_called()
    assert "style profile stays on this computer" in summary["models"]["notice"]


def test_a_run_reports_failed_calls(create, demo, monkeypatch):  # noqa: F811
    (demo.data_dir / "style_profile.yaml").unlink()
    create.side_effect = type("AuthenticationError", (Exception,), {"status_code": 401})("no")
    r, summary = _run(demo, monkeypatch)
    n = len(r.cloud_failures)
    assert n and f"Claude calls failed: {n} (AuthenticationError 401)" in summary["models"]["notice"]
    reports = [p.read_text(encoding="utf-8") for p in Path(summary["index"]).parent.glob("*/report.md")]
    assert any("Claude calls failed" in x for x in reports)


# ---------------------------------------------------------------- OpenAI
def openai_reply(text="Hello there.", status="completed", kind="output_text"):
    return {"status": status, "incomplete_details": {"reason": "max_output_tokens"} if status == "incomplete" else None,
            "output": [{"type": "reasoning", "summary": []}, {"type": "message", "content": [{"type": kind, "text": text}]}]}


def openai_router():
    r = LLMRouter(Settings({"llm": {"cloud": {"backend": "openai", "model": "small", "escalate_model": "strong"}, "writing_tier": "cloud"}}, root=Path(".")))
    r.local.available, r.local.complete, r.local.name = (lambda: True), Mock(return_value="Local draft."), "ollama"
    return r


def test_openai_writes_with_your_key(monkeypatch):
    r = openai_router()
    assert not r.cloud.available() and llm_mod.cloud_missing("openai") == "key"
    monkeypatch.setenv("OPENAI_API_KEY", "test")
    r.cloud._post = Mock(return_value=openai_reply())
    assert r.complete("rewrite", "sys", "prompt") == ("Hello there.", "openai:small")
    assert r.complete("rewrite", "sys", "prompt", escalate=True)[1] == "openai:strong"
    sent = r.cloud._post.call_args.args[0]
    assert sent["store"] is False and "temperature" not in sent and (sent["instructions"], sent["input"]) == ("sys", "prompt")
    r.cloud._post.reset_mock()
    r.complete("voice_letter", "style", "samples")                    # private tasks never reach it
    r.complete("fact_check", "s", "p")
    r.cloud._post.assert_not_called()


@pytest.mark.parametrize("bad,why", [(openai_reply("Half", "incomplete"), "max_output_tokens"), (openai_reply("  "), "empty"),
                                     (openai_reply(kind="refusal"), "declined"), ({"status": "failed"}, "failed")])
def test_unusable_openai_replies_fall_back(monkeypatch, bad, why):
    monkeypatch.setenv("OPENAI_API_KEY", "test")
    r = openai_router()
    r.cloud._post = Mock(return_value=bad)
    assert r.complete("rewrite", "sys", "prompt")[0] == "Local draft." and why in r.cloud_failures[0]


def test_openai_errors_carry_no_text(monkeypatch):
    import io
    from urllib.error import HTTPError
    monkeypatch.setenv("OPENAI_API_KEY", "secret-key")

    def refuse(req, **kw):
        assert req.full_url == "https://api.openai.com/v1/responses" and req.get_header("Authorization") == "Bearer secret-key"
        raise HTTPError(req.full_url, 401, "no", {}, io.BytesIO(b"secret-key prompt"))
    monkeypatch.setattr("urllib.request.urlopen", refuse)
    r = openai_router()
    assert r.complete("rewrite", "sys", "prompt")[0] == "Local draft." and r.cloud_failures == ["HTTP 401"]


def test_choosing_the_cloud_service(app, root):  # noqa: F811
    from accuratejob.ui.api import ApiError
    d = app.cloud_model()
    assert [s["missing"] for s in d["services"]] == ["key", "key"] and d["current"]["backend"] == "anthropic"
    r = app.use_cloud_model({"backend": "openai"})
    assert r["backup"] and r["current"]["backend"] == "openai" and app.settings().get("llm.cloud.backend") == "openai"
    for bad in ({"backend": "other"}, {"backend": "openai", "model": "sk-abc"}):
        with pytest.raises(ApiError):
            app.use_cloud_model(bad)
