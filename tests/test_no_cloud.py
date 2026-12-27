"""AJ-082 P0-02 and P1-06: when nothing may go to a cloud service, no profile, setting or failure opens a way there; and one failure is one request."""
from types import SimpleNamespace
from unittest.mock import patch

import pytest
import yaml
from fake_ollama import fake_ollama
from test_release_gate import NEVER, workspace

from accuratejob import nightly as N
from accuratejob.config import ROOT, load_personal, load_settings
from accuratejob.llm import AnthropicBackend, LLMRouter, OpenAIBackend
from accuratejob.model_profiles import apply_profile, without_cloud
from accuratejob.pipeline import run
from accuratejob.tailoring import AnswerBank
from accuratejob.tailoring.rewriter import Rewriter

NAMES = ["auto", "hybrid", "cloud", "local", "mine", "offline"]


@pytest.fixture
def calls(monkeypatch):
    sent = []
    monkeypatch.setenv("OPENAI_API_KEY", "synthetic")
    monkeypatch.setenv("ANTHROPIC_API_KEY", "synthetic")
    monkeypatch.setattr("accuratejob.llm.cloud_missing", lambda backend="anthropic": "")
    monkeypatch.setattr(OpenAIBackend, "complete", lambda self, system, prompt, **k: sent.append(("openai", k.get("model"))) or "OK")
    monkeypatch.setattr(AnthropicBackend, "complete", lambda self, system, prompt, **k: sent.append(("anthropic", k.get("model"))) or "OK")
    return sent


def load(tmp_path, name, provider, **more):
    """Every built-in profile and one of your own, each overridden to write in the cloud."""
    llm = {"local": {"backend": "ollama", "model": "my-model", "host": "http://127.0.0.1:9"},
           "cloud": {"backend": provider, "model": "small", "escalate_model": "strong"}, "writing_tier": "cloud"}
    path = tmp_path / "s.yaml"
    path.write_text(yaml.safe_dump({"active_model_profile": name, "llm": llm, "cloud_model": {"backend": provider},
                                    "model_profiles": {n: {"llm": llm} for n in NAMES if n != "offline"}, **more}), encoding="utf-8")
    return load_settings(path)


def ask(settings, local):
    llm = LLMRouter(settings)
    llm.local._ok = local != "down"
    llm.local.complete = lambda *a, **k: "OK" if local == "works" else (_ for _ in ()).throw(RuntimeError("stopped"))
    for task in ("rewrite", "cover_letter"):
        llm.complete(task, "s", "p")
        llm.complete(task, "s", "p", escalate=True)
    return llm


@pytest.mark.parametrize("provider", ["openai", "anthropic"])
@pytest.mark.parametrize("name", NAMES)
@pytest.mark.parametrize("local", ["works", "down", "fails"])
def test_the_night_never_writes_in_the_cloud_without_your_word(tmp_path, calls, provider, name, local):
    for allow in (False, None, "false", "yes", 1):
        settings = N.night_settings(apply_profile(load(tmp_path, name, provider, nightly={"allow_cloud": allow}), None))
        llm = ask(settings, local)
        assert calls == [] and llm.local.model == "my-model", allow


@pytest.mark.parametrize("provider", ["openai", "anthropic"])
@pytest.mark.parametrize("name", NAMES)
@pytest.mark.parametrize("local", ["works", "down", "fails"])
def test_local_means_local_and_the_others_may_still_write_in_the_cloud(tmp_path, calls, provider, name, local):
    settings = load(tmp_path, name, provider, nightly={"allow_cloud": True})
    for s in (apply_profile(settings, None), N.night_settings(apply_profile(settings, None))):
        calls.clear()
        ask(s, local)
        assert (calls == []) if name in {"local", "offline"} else len(calls) == 4 and {c[0] for c in calls} == {provider}
    calls.clear()
    ask(apply_profile(settings, "local"), local)
    assert calls == []


def test_without_cloud_changes_nothing_else(tmp_path):
    s = load(tmp_path, "mine", "openai")
    out = without_cloud(s)
    assert out.raw["llm"] == {"local": s.raw["llm"]["local"], "cloud": {"backend": "none"}, "writing_tier": "local"}
    assert {k: v for k, v in out.raw.items() if k != "llm"} == {k: v for k, v in s.raw.items() if k != "llm"} and s.raw["llm"]["writing_tier"] == "cloud"


@pytest.mark.parametrize("name", ["auto", "local", "custom"])
@pytest.mark.parametrize("allow", [False, True])
def test_a_whole_night(tmp_path, monkeypatch, calls, name, allow):
    """With your materials, a model on this computer and a key in place; nothing is scheduled."""
    monkeypatch.setattr(N, "_style", lambda s: (_ for _ in ()).throw(N.Skip("no writing samples yet")))       # a style profile would keep the cloud out by itself
    with fake_ollama() as (host, seen):
        s = workspace(tmp_path, host, None)
        s.raw["model_profiles"] = {n: s.raw["model_profiles"]["custom"] for n in ("auto", "local", "custom")}
        s.raw.update(active_model_profile=name, nightly={"allow_cloud": allow})
        out = N.nightly(apply_profile(s, None), run=lambda s: run(s, sample=ROOT / "samples" / "jobs.json"))
    assert out["status"] == "done" and out["summary"]["tailored"] >= 2 and [d for path, d in seen if path == "/api/chat"]
    assert bool(calls) is (allow and name != "local")


# ---------------------------------------------------------------- one failure, one request
@pytest.mark.parametrize("status", [408, 409, 429, 500, 503, "no connection"])
def test_the_anthropic_package_does_not_send_it_again(monkeypatch, status):
    anthropic, httpx2 = pytest.importorskip("anthropic"), pytest.importorskip("httpx2")
    monkeypatch.setenv("ANTHROPIC_API_KEY", "synthetic")
    sent, real = [], anthropic.Anthropic

    def respond(request):
        sent.append(request.content)
        if status == "no connection":
            raise httpx2.ConnectError("mock")
        return httpx2.Response(status, json={"error": {"type": "api_error", "message": "mock"}})
    with httpx2.Client(transport=httpx2.MockTransport(respond), trust_env=False) as client, patch("time.sleep"):
        monkeypatch.setattr(anthropic, "Anthropic", lambda **kw: real(**{**kw, "http_client": client, "base_url": "https://provider.example"}))
        with pytest.raises(anthropic.APIError):
            AnthropicBackend("fake").complete("s", "p")
        assert len(sent) == 1


def test_after_that_one_request_the_draft_stays_here_and_another_may_go(tmp_path, monkeypatch):
    """The real package on a fake line: the first text fails there, its later drafts and remarks stay here, the next text is sent again."""
    from test_cloud_scope import BASE, JOB, person
    anthropic, httpx2 = pytest.importorskip("anthropic"), pytest.importorskip("httpx2")
    monkeypatch.setenv("ANTHROPIC_API_KEY", "synthetic")
    sent, asked, real = [], [], anthropic.Anthropic

    def respond(request):
        sent.append(request.content.decode())
        if len(sent) == 1:
            return httpx2.Response(503, json={"error": {"type": "api_error", "message": "mock"}})
        return httpx2.Response(200, json={"id": "m", "type": "message", "role": "assistant", "model": "x", "stop_reason": "end_turn", "stop_sequence": None,
                                          "content": [{"type": "text", "text": BASE}], "usage": {"input_tokens": 1, "output_tokens": 1}})
    settings = load(tmp_path, "mine", "anthropic", tailoring={"max_retries": 2}, paths={"output_dir": str(tmp_path)})
    llm, pd = LLMRouter(settings), person()
    llm.local._ok = True
    llm.local.complete = lambda system, prompt, **k: asked.append(prompt) or ('{"unsupported": []}' if k.get("json_schema") else BASE + " I have led 41 engineers.")
    emb = SimpleNamespace(similarity=lambda q, d: __import__("numpy").array([[.5] * len(d) for _ in q]))
    rw = Rewriter(settings, pd, llm, AnswerBank(pd.answers, pd.stories, emb))
    with httpx2.Client(transport=httpx2.MockTransport(respond), trust_env=False) as client, patch("time.sleep"):
        monkeypatch.setattr(anthropic, "Anthropic", lambda **kw: real(**{**kw, "http_client": client, "base_url": "https://provider.example"}))
        rw.tailor("Why this role?", "why_role", JOB, "careful checks of every number")
        assert len(sent) == 1 and sum("41 engineers" in p for p in asked) >= 2
        rw.tailor("Why this role?", "why_role", JOB, "careful checks of every number")
    assert len(sent) >= 2 and not any("41 engineers" in x for x in sent)


def test_the_marks_used_above_are_real(tmp_path):
    s = workspace(tmp_path, "http://127.0.0.1:9", None)
    assert "MARKMAIL" in NEVER and "MARKMAIL" in load_personal(s).profile["basics"]["email"]
