"""AJ-038 G20: one whole run, from postings to files, with marked private data. What leaves for the cloud is read from the requests,
what is kept is read from the files, and any other connection fails the test."""
import json
import logging
import shutil
import socket
from types import SimpleNamespace

import pytest
import yaml
from fake_ollama import fake_ollama
from test_export import docx_text

from accuratejob.config import ROOT, load_personal, load_settings
from accuratejob.export import ExportError, export
from accuratejob.llm import CloudError, OpenAIBackend
from accuratejob.model_profiles import apply_profile
from accuratejob.nightly import night_settings
from accuratejob.pipeline import run

KEY = "sk-MARKKEY0123456789abcdef"
NEVER = ["MARKMAIL", "MARKPHONE", "MARKSALARY", "MARKSTATUS", "MARKFREESTORY", "MARKSAMPLE", "MARKPHRASE", "MARKSTYLE", KEY]
NAME = "MARKFIRST MARKLAST"          # only in the profile; your letter leaves room for it
INVENTED = "I led 40 MARKLIE engineers and the board praised it."


def workspace(tmp_path, host, style, provider="openai"):
    data = tmp_path / "data"
    shutil.copytree(ROOT / "samples" / "demo_data", data)
    profile = yaml.safe_load((data / "profile.yaml").read_text(encoding="utf-8"))
    profile["basics"].update(first_name="MARKFIRST", last_name="MARKLAST", email="MARKMAIL@example.com", phone="MARKPHONE")
    profile["salary_expectation"] = {"default": "MARKSALARY"}
    profile["work_authorization"]["us"] = "MARKSTATUS"
    (data / "profile.yaml").write_text(yaml.safe_dump(profile), encoding="utf-8")
    answers = (data / "answer_bank.yaml").read_text(encoding="utf-8")
    assert answers.count("Alex Demo") == 1
    (data / "answer_bank.yaml").write_text(answers.replace("Alex Demo", "[Your Name]"), encoding="utf-8")
    bank = yaml.safe_load((data / "story_bank.yaml").read_text(encoding="utf-8"))
    bank["stories"].append({"id": "free", "title": "Free story", "action": "MARKFREESTORY SQL Python data analyst reports dashboards", "tags": ["sql", "python"], "approved": True})
    (data / "story_bank.yaml").write_text(yaml.safe_dump(bank), encoding="utf-8")
    for f in (data / "writing_samples").glob("*.*"):
        f.write_text("MARKSAMPLE " + f.read_text(encoding="utf-8"), encoding="utf-8")
    (data / "style_profile.yaml").unlink()
    if style:
        (data / "style_profile.yaml").write_text(yaml.safe_dump(style), encoding="utf-8")
    raw = yaml.safe_load((ROOT / "samples" / "demo_settings.yaml").read_text(encoding="utf-8"))
    raw["llm"] = {"local": {"backend": "ollama", "model": "qwen3:8b", "host": host}, "cloud": {"backend": provider, "model": "small", "escalate_model": "strong"}, "writing_tier": "cloud"}
    raw["embeddings"] = {"backend": "tfidf"}
    raw["paths"] = {"data_dir": str(data), "output_dir": str(tmp_path / "out"), "db_path": str(tmp_path / "out" / "jobs.sqlite")}
    raw["active_model_profile"] = "custom"
    raw["model_profiles"] = {"custom": {"llm": raw["llm"], "embeddings": raw["embeddings"]}}
    path = tmp_path / "settings.yaml"
    path.write_text(yaml.safe_dump(raw), encoding="utf-8")
    return load_settings(path)


@pytest.fixture(params=["openai", "anthropic"])
def cloud(request, monkeypatch):
    """Each request as it would be sent. The answer is your own text with an invented sentence, or your text alone for a retry."""
    sent, state = [], {"fail_from": None, "honest": False, "provider": request.param}

    def answer(payload, prompt):
        sent.append(json.dumps(payload, ensure_ascii=False))
        if state["fail_from"] is not None and len(sent) > state["fail_from"]:
            raise CloudError("HTTP 503") if request.param == "openai" else type("Down", (Exception,), {"status_code": 503})("down")
        base = prompt.partition("BASE ANSWER (edit this, minimally):\n")[2].split("\n\nYOUR PREVIOUS DRAFT")[0]
        return base if state["honest"] and "YOUR PREVIOUS DRAFT" in prompt else f"{INVENTED}\n{base}" if "[Your Name]" in base else f"{base} {INVENTED}".strip()
    if request.param == "openai":
        monkeypatch.setenv("OPENAI_API_KEY", KEY)
        monkeypatch.setattr(OpenAIBackend, "_post", lambda self, payload: {"status": "completed", "output": [
            {"type": "message", "content": [{"type": "output_text", "text": answer(payload, payload["input"])}]}]})
    else:
        anthropic = pytest.importorskip("anthropic")
        monkeypatch.setenv("ANTHROPIC_API_KEY", KEY)

        def create(**payload):
            return SimpleNamespace(stop_reason="end_turn", content=[SimpleNamespace(type="text", text=answer(payload, payload["messages"][0]["content"]))])
        monkeypatch.setattr(anthropic, "Anthropic", lambda **kw: SimpleNamespace(messages=SimpleNamespace(create=create)))
    return sent, state


@pytest.fixture
def outside(monkeypatch):
    asked, real = [], socket.getaddrinfo

    def look(host, *a, **k):
        if host not in {"127.0.0.1", "localhost", None}:
            asked.append(host)
            raise OSError("offline")
        return real(host, *a, **k)
    for name in ("http_proxy", "https_proxy", "HTTP_PROXY", "HTTPS_PROXY", "ALL_PROXY", "all_proxy"):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setattr(socket, "getaddrinfo", look)
    return asked


def written(tmp_path):
    """Everything the run left on disk except the raw postings: {file: text}, the database included."""
    return {str(p.relative_to(tmp_path)): p.read_bytes().decode("utf-8", "replace") for p in (tmp_path / "out").rglob("*") if p.is_file()}


@pytest.mark.parametrize("case", ["cloud works", "cloud stops half way", "no local model", "style profile", "a piece of a style profile", "remote local model", "cloud model as local", "honest retry", "night without the cloud"])
def test_a_whole_run_keeps_private_data_and_inventions_in(case, tmp_path, cloud, outside, caplog):
    sent, state = cloud
    style = {"style profile": {"description": "MARKSTYLE", "habits": {"topic_terms": ["MARKSTYLE"]}}, "a piece of a style profile": {"signature_phrases": ["MARKPHRASE"]}}.get(case)
    state["honest"] = case == "honest retry"
    state["fail_from"] = 1 if case == "cloud stops half way" else None
    caplog.set_level(logging.DEBUG)
    with fake_ollama(models=() if case == "no local model" else ("qwen3:8b", "qwen3:8b-cloud")) as (host, seen):
        s = workspace(tmp_path, "http://192.0.2.7:11434" if case == "remote local model" else host, style, state["provider"])
        if case == "cloud model as local":
            for llm in (s.raw["llm"], s.raw["model_profiles"]["custom"]["llm"]):
                llm["local"]["model"] = "qwen3:8b-cloud"
        if case == "night without the cloud":
            s = night_settings(apply_profile(s, None))
        summary = run(s, sample=ROOT / "samples" / "jobs.json")
        assert summary["tailored"] >= 2 and outside == []
        if style:
            assert sent == [], "with any part of a style profile nothing goes to the cloud"
        elif case == "night without the cloud":
            assert sent == [] and summary["models"]["cloud"] is None
        else:
            assert sent
            if case == "cloud stops half way":              # each new text may try the cloud once more, but no draft goes back to it
                assert not any("YOUR PREVIOUS DRAFT" in request for request in sent[2:])
        for request in sent:
            assert not [m for m in (*NEVER, "MARKFIRST", "MARKLAST") if m in request], case
        if case in {"cloud works", "honest retry"}:
            assert any("YOUR PREVIOUS DRAFT" in r and "[Your Name]" in r for r in sent), "a letter went back for a second try"
        if case == "cloud model as local":
            assert not [d for path, d in seen if path in {"/api/chat", "/api/embed"}]
        files, exported = written(tmp_path), []
        letters = [n for n in files if n.endswith("cover_letter.md")]
        for n in letters:
            assert files[n].count(NAME) == 1 and "[Your Name]" not in files[n], files[n]
        assert letters and not [n for n, t in files.items() if KEY in t], "the key is in no file"
        assert KEY not in caplog.text and not [m for m in NEVER if m in caplog.text]
        shown = {n: t for n, t in files.items() if "MARKLIE" in t}
        assert all(n.endswith(("package.json", "report.md")) for n in shown), list(shown)       # only where the report says what was left out
        for n, text in files.items():
            if n.endswith("package.json"):
                p = json.loads(text)
                for a in [*(p.get("answers") or []), *([p["cover_letter"]] if p.get("cover_letter") else [])]:
                    assert "MARKLIE" not in a["text"]
                folder = tmp_path / n.rpartition("/")[0]
                for kind in ("resume", "cover_letter"):
                    try:
                        path = export(folder, load_personal(s).profile, kind, "docx")["path"]
                    except ExportError:
                        continue
                    exported.append(kind)
                    text_ = "\n".join(docx_text(path))
                    assert "MARKLIE" not in text_ and not [m for m in NEVER if m in text_ and m not in {"MARKMAIL", "MARKPHONE"}]
        for n, text in shown.items():
            if n.endswith("report.md"):
                assert all("Sentence without a source" in line or "Couldn't be confirmed" in line for line in text.splitlines() if "MARKLIE" in line), text
        assert "resume" in exported


def test_habits_that_are_cut_off_are_left_out_and_stay_private():
    from accuratejob.config import HABITS, usable_style
    from accuratejob.tailoring.style import private_style, style_notes
    from accuratejob.tailoring.voice import habit_card, learn_habits
    whole = learn_habits("I like careful work. However, I check numbers. " * 5)
    assert usable_style({"habits": whole}) == {"habits": whole} and habit_card(whole)
    for key in HABITS:
        cut = usable_style({"habits": {k: v for k, v in whole.items() if k != key}})
        assert "habits" not in cut and private_style(cut) and isinstance(style_notes(cut), str)
    assert usable_style(["x"]) == {} and private_style(usable_style({"habits": "x"}))
