""""Local" means a model on this computer. Another computer's Ollama and Ollama's cloud models must never get your materials."""
import json
from pathlib import Path
from unittest.mock import Mock

import pytest

from accuratejob import local_models as lm
from accuratejob.config import PersonalData, Settings
from accuratejob.embeddings import Embedder
from accuratejob.llm import LLMRouter, OpenAILocalBackend
from accuratejob.model_profiles import model_mode
from accuratejob.models import Job
from accuratejob.ollama_api import OllamaAPI
from accuratejob.personal_writing import LocalModels
from fake_ollama import fake_ollama

HOME = "http://localhost:4321"
SECRET = "Wrote Snowflake SQL at Northwind"


@pytest.fixture
def wire(monkeypatch):
    """Every request that would leave through the Ollama client; wire.remote names the models that only forward to the cloud."""
    log = Mock(requests=[], remote=())

    def request(self, endpoint, payload=None, timeout=0):
        log.requests.append((self.host, endpoint, json.dumps(payload)))
        if endpoint == "/api/tags":
            names = ("qwen3:8b", "nextcloud/helper:8b", "gpt-oss:120b-cloud", "glm-4.6:cloud", "GPT-OSS:120B-Cloud", "mine:latest", "nomic-embed-text")
            return {"models": [{"name": n, **({"remote_host": "https://ollama.com:443"} if n in log.remote else {})} for n in names]}
        if endpoint == "/api/embed":
            return {"embeddings": [[1.0, 2.0]] * len(payload["input"])}
        return {"message": {"content": '{"unsupported": []}'}, "done": True} if endpoint == "/api/chat" else {}
    monkeypatch.setattr(OllamaAPI, "request", request)
    log.sent = lambda: [r for r in log.requests if SECRET in r[2]]
    return log


def config(host=HOME, model="qwen3:8b", **more):
    return Settings({"llm": {"local": {"backend": "ollama", "model": model, "host": host}, "cloud": {"backend": "none"}, "writing_tier": "local"},
                     "embeddings": {"backend": "ollama", "model": "nomic-embed-text"}, **more}, root=Path("."))


def ask_everything(settings):
    llm = LLMRouter(settings)
    for task in ("score", "fact_check", "resume_parse", "hook", "skill_evidence"):
        llm.complete_json(task, "s", SECRET, {"type": "object"})
    for task in ("rewrite", "cover_letter", "voice_letter", "style_describe"):
        llm.complete(task, "s", SECRET)
    return llm


@pytest.mark.parametrize("host", ["http://localhost:4321", "http://127.0.0.1:4321", "http://[::1]:4321", "http://LOCALHOST:4321"])
def test_a_model_on_this_computer_works(wire, host):
    ask_everything(config(host))
    assert len(wire.sent()) == 9
    assert Embedder(config(host)).backend == "ollama"
    assert lm.set_local_model("", {"backend": "ollama", "model": "qwen3:8b", "host": host})


def test_cloud_in_a_model_name_is_no_cloud_model(wire):
    ask_everything(config(model="nextcloud/helper:8b"))
    assert len(wire.sent()) == 9 and lm.set_local_model("", {"backend": "ollama", "model": "nextcloud/helper:8b"})


@pytest.mark.parametrize("host", ["http://192.0.2.9:11434", "https://ollama.com", "http://localhost.evil.example:4321", "http://0.0.0.0:4321"])
def test_another_computer_gets_nothing(wire, host):
    settings = config(host)
    llm, emb = ask_everything(settings), Embedder(settings)
    emb.similarity(["job"], [SECRET])
    assert not [r for r in wire.requests if r[0] == host], "not even a list of models is asked for"
    assert not llm.local.available()
    with pytest.raises(lm.SetupError, match="this computer"):
        lm.set_local_model("", {"backend": "ollama", "model": "qwen3:8b", "host": host})
    with pytest.raises(lm.SetupError, match="this computer"):
        lm.pull(host, "qwen3:8b")


@pytest.mark.parametrize("model", ["gpt-oss:120b-cloud", "glm-4.6:cloud", "GPT-OSS:120B-Cloud"])
def test_ollama_cloud_models_get_nothing(wire, model):
    settings = config(model=model)
    assert not ask_everything(settings).local.available() and not wire.sent()
    assert Embedder(settings).backend == "ollama", "the embedding model still runs here"
    for backend in ("ollama", "openai_local"):
        with pytest.raises(lm.SetupError, match="cloud"):
            lm.set_local_model("", {"backend": backend, "model": model})
    with pytest.raises(lm.SetupError, match="cloud"):
        lm.pull(HOME, model)


def test_a_cloud_model_under_another_name_gets_nothing(wire):
    wire.remote = ("mine:latest",)
    for name in ("mine", "Mine:Latest", "library/mine", "registry.ollama.ai/library/mine:latest"):
        with pytest.raises(RuntimeError, match="doesn't run on this computer"):
            OllamaAPI(HOME).chat(name, "s", SECRET)
    assert not ask_everything(config(model="mine")).local.available() and not wire.sent()


def test_a_cloud_embedding_model_gets_nothing(wire):
    wire.remote = ("nomic-embed-text",)
    emb = Embedder(config())
    emb.similarity(["job"], [SECRET])
    assert emb.backend == "tfidf" and not wire.sent()


def test_the_client_itself_refuses(wire):
    """The last gate, whoever calls: a backend that was marked as available earlier, or code that skips the router."""
    llm = LLMRouter(config("http://192.0.2.9:11434"))
    llm.local._ok = True
    assert llm.complete("rewrite", "s", SECRET) == (None, "error")
    for api, model in ((OllamaAPI("http://192.0.2.9:11434"), "qwen3:8b"), (OllamaAPI(HOME), "glm-4.6:cloud")):
        with pytest.raises(RuntimeError):
            api.chat(model, "s", SECRET)
        with pytest.raises(RuntimeError):
            api.embed(model, [SECRET])
    assert not wire.sent()


def test_ollama_as_an_openai_style_server_is_checked_too(wire, monkeypatch):
    calls = []
    monkeypatch.setattr(OpenAILocalBackend, "_call", lambda self, endpoint, payload=None, timeout=0: calls.append(str(payload)) or {
        "data": [{"id": "glm-4.6:cloud"}, {"id": "mine"}, {"id": "qwen3:8b"}], "choices": [{"message": {"content": "{}"}, "finish_reason": "stop"}]})
    wire.remote = ("mine:latest",)
    for model, n in (("glm-4.6:cloud", 0), ("mine", 0), ("qwen3:8b", 9)):
        settings = config(model=model)
        settings.raw["llm"]["local"].update(backend="openai_local", read_style=True)
        calls.clear()
        ask_everything(settings)
        assert sum(SECRET in c for c in calls) == n, model


@pytest.mark.parametrize("host,model", [("http://192.0.2.9:11434", "qwen3:8b"), (HOME, "gpt-oss:120b-cloud")])
def test_when_the_cloud_fails_your_text_stays_and_nothing_goes_elsewhere(wire, tmp_path, host, model):
    from accuratejob.tailoring import AnswerBank
    from accuratejob.tailoring.rewriter import Rewriter
    settings = config(host, model, paths={"output_dir": str(tmp_path)})
    base = {"id": "a", "question": "Q", "question_type": "project", "approved": True, "answer": SECRET + " and checked every join by hand."}
    llm = LLMRouter(settings)
    llm.writing_tier = "cloud"
    llm.cloud = Mock(**{"available.return_value": True, "complete.side_effect": RuntimeError("down")})
    llm.cloud.name = "openai"
    pd = PersonalData(profile={"experience": [{"title": "Analyst", "company": "Northwind", "bullets": [SECRET]}]}, answers=[base])
    emb = Mock(**{"similarity.side_effect": lambda q, d: [[.5] * len(d) for _ in q]})
    out = Rewriter(settings, pd, llm, AnswerBank(pd.answers, [], emb)).tailor(
        "Tell us about a project", "project", Job("j", "Analyst", "Acme", "Toronto", "u", "You write SQL reports."), "")
    assert llm.cloud.complete.called and out.text == base["answer"]
    assert out.model == "none" and out.needs_review and len(llm.cloud_failures) == 1 and not wire.sent()


@pytest.mark.parametrize("role", ["content", "voice"])
def test_personal_writing_refuses_cloud_models(wire, role):
    with pytest.raises(ValueError, match="this computer"):
        LocalModels(config(personal_writing={role: {"model": "gpt-oss:120b-cloud"}}))
    with pytest.raises(ValueError, match="this computer"):
        LocalModels(config(model="glm-4.6:cloud"))
    wire.remote = ("mine:latest",)
    hidden = LocalModels(config(personal_writing={role: {"model": "mine"}}))
    with pytest.raises(RuntimeError, match="this computer"):
        hidden.call(role, "s", {"draft": SECRET})
    assert not wire.sent()


def test_strict_mode_refuses_cloud_models(wire):
    with pytest.raises(RuntimeError, match="this computer"):
        LLMRouter(config(model="glm-4.6:cloud"), require_local=True)


def test_a_run_says_why_the_model_was_not_used(wire):
    settings = config("http://192.0.2.9:11434")
    mode = model_mode(LLMRouter(settings), Embedder(settings))
    assert mode["mode"] == "none" and "doesn't run on this computer, so nothing was sent to it" in mode["notice"]


def test_detection_asks_only_this_computer_and_lists_no_cloud_models(tmp_path, monkeypatch):
    asked = []

    def get(url, timeout, opener=None):
        asked.append(url)
        return {"models": [{"name": "qwen3:8b"}, {"name": "glm-4.6:cloud"}, {"name": "mine:latest", "remote_host": "https://ollama.com:443"}]}
    monkeypatch.setattr(lm, "_get_json", get)
    assert lm.detect(tmp_path, "http://192.0.2.9:11434", servers=())["ollama"]["running"] is False and not asked
    assert [m["name"] for m in lm.detect(tmp_path, HOME, servers=())["ollama"]["models"]] == ["qwen3:8b"]


def test_the_real_client_still_works():
    with fake_ollama() as (host, seen):
        llm = LLMRouter(config(host))
        assert llm.complete("rewrite", "s", "p")[1] == "ollama:qwen3:8b" and [p for p, _ in seen].count("/api/chat") == 1
