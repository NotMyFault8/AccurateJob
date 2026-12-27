import numpy as np
import pytest

from accuratejob.config import Settings
from accuratejob.embeddings import MAX_CHARS, Embedder
from accuratejob.ollama_api import OllamaAPI, OllamaError, context_size
from fake_ollama import fake_ollama


def settings(host, model="nomic-embed-text"):
    return Settings(raw={"embeddings": {"backend": "ollama", "model": model}, "llm": {"local": {"host": host}}})


def test_vectors_come_from_the_model_in_batches_and_long_text_is_cut():
    with fake_ollama() as (host, seen):
        e = Embedder(settings(host), require_local=True)
        got = e.encode(["text " * i for i in range(1, 20)] + ["x" * 9000, None])
        assert e.backend == "ollama" and got.shape == (21, 3) and np.allclose(np.linalg.norm(got, axis=1), 1)
        batches = [d["input"] for p, d in seen if p == "/api/embed"][1:]                  # after the first ping
        assert [len(b) for b in batches] == [16, 5] and len(batches[1][3]) == MAX_CHARS and e.calls == 2
        assert e.similarity(["a", "b"], ["c"]).shape == (2, 1) and e.similarity(["a"], []).shape == (1, 0)


@pytest.mark.parametrize("bad", [lambda t: [[0.0, 0.0]] * len(t), lambda t: [[1.0]] * (len(t) + 1), lambda t: [[]] * len(t)])
def test_useless_vectors_fall_back_to_word_counts(bad):
    with fake_ollama(embed=bad) as (host, _):
        assert Embedder(settings(host)).backend == "tfidf"
        with pytest.raises(OllamaError):
            Embedder(settings(host), require_local=True)


def test_a_failure_in_the_middle_switches_or_stops():
    broken = []

    def embed(texts):
        return [[0.0]] * len(texts) if broken else [[1.0, 2.0]] * len(texts)
    with fake_ollama(embed=embed) as (host, _):
        loose, strict = Embedder(settings(host)), Embedder(settings(host), require_local=True)
        broken.append(1)
        assert loose.encode(["sql reports", "python"]).shape[0] == 2 and (loose.backend, loose.wanted) == ("tfidf", "ollama")
        with pytest.raises(OllamaError, match="Required"):
            strict.encode(["a"])


def test_word_counts_without_a_model():
    e = Embedder(settings("http://127.0.0.1:1"), force_offline=True)
    same, other = e.similarity(["weekly sql reports"], ["weekly sql reports", "gardening"])[0]
    assert same == pytest.approx(1) and other == 0
    assert e.encode(["the", "of"]).shape == (2, 1) and e.encode([]).shape == (0, 0)      # only stop words, nothing at all
    with pytest.raises(OllamaError):
        Embedder(settings("http://10.0.0.5:11434"), require_local=True)


def test_ollama_answers_are_checked():
    for host in ("ftp://x", "http://user:pw@localhost", "http://localhost/path"):
        with pytest.raises(ValueError):
            OllamaAPI(host)
    with fake_ollama() as (host, seen):
        api = OllamaAPI(host)
        with pytest.raises(OllamaError, match="not installed"):
            api.require_model("other")
        assert api.chat("qwen3:8b", "s", "p", max_tokens=5) == "Plain and direct."
        sent = seen[-1][1]
        assert sent["think"] is False and sent["options"]["num_predict"] == 5
    replies = [{"done": False, "message": {"content": "x"}}, {"done": True, "done_reason": "length", "message": {"content": "x"}},
               {"done": True, "message": {"content": " "}}, {"done": True, "message": {"content": "x"}, "prompt_eval_count": 8000, "eval_count": 500}]
    for reply in replies:
        api.request = lambda *a, reply=reply, **k: {"models": [{"name": "qwen3:8b"}], **reply}
        with pytest.raises(OllamaError):
            api.chat("m", "s", "p")
    assert context_size("", "x" * 3000) == 8192 and context_size("", "x" * 10**6) == 32768


def test_a_model_that_always_reasons_keeps_it_out_of_the_answer():
    with fake_ollama(("qwen3:4b",), thinking=[True]) as (host, seen):
        OllamaAPI(host).chat("qwen3:4b", "s", "p", max_tokens=768)
        sent = seen[-1][1]
        assert sent["think"] is True and sent["options"]["num_predict"] == 768 + 4096
    with fake_ollama(thinking=[False, True], write=lambda s, p: "Let me think.</think>\nI wrote reports.") as (host, seen):
        api = OllamaAPI(host)
        assert api.chat("qwen3:8b", "s", "p") == "I wrote reports." and api.chat("qwen3:8b", "s", "p")
        assert seen[-1][1]["think"] is False and [p for p, _ in seen].count("/api/show") == 1
        for reply, message in (({"done": True, "done_reason": "length", "eval_count": 768, "message": {"content": "x"}}, "cut off at its limit of 768"),
                               ({"done": True, "message": {"content": "", "thinking": "hm"}}, "only reasoning"),
                               ({"done": True, "message": {"content": "<think>\nThey want"}}, "only reasoning"), ({"done": True, "message": {}}, "no text")):
            api.request = lambda *a, reply=reply, **k: {"models": [{"name": "qwen3:8b"}], **reply}
            with pytest.raises(OllamaError, match=message):
                api.chat("qwen3:8b", "s", "p")
