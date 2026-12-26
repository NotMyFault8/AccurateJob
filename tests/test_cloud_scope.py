"""AJ-038 P04, P05: what a cloud service gets, read from the requests themselves, and that a piece of writing never goes back to it after a failure."""
import json
from concurrent.futures import ThreadPoolExecutor
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from accuratejob.config import PersonalData, Settings
from accuratejob.llm import LLMRouter
from accuratejob.models import Job
from accuratejob.tailoring import AnswerBank, cover_letter_from_facts
from accuratejob.tailoring.rewriter import Rewriter
from accuratejob.tailoring.scope import Writing

BASE = "I built a weekly sales report in SQL and checked every number by hand before the managers saw it. MARKBASE"
JOB = Job("j", "Analyst", "Acme", "Toronto", "u", "You write SQL reports for our store teams. We value careful checks of every number. MARKJOB")
PRIVATE = ["MARKOTHER", "MARKPROFILE", "MARKSTORYFREE", "MARKPHRASE", "MARKBANNED", "MARKSAMPLE", "MARKHABIT", "MARKSCHOOL"]


def person(style=None):
    return PersonalData(
        profile={"basics": {"first_name": "Ada", "last_name": "Lee"}, "skills": ["SQL", "MARKPROFILE"], "education": [{"degree": "BSc", "major": "Math", "school": "MARKSCHOOL"}],
                 "experience": [{"title": "Analyst", "company": "Northwind", "bullets": ["Built a weekly sales report in SQL for 12 store managers. MARKBULLET"]}]},
        stories=[{"id": "linked", "title": "Report", "action": "Checked numbers MARKLINKED", "tags": ["sql"]}, {"id": "free", "title": "SQL reports", "action": "MARKSTORYFREE", "tags": ["sql"]}],
        answers=[{"id": "a", "question": "Why this role?", "question_type": "why_role", "approved": True, "answer": BASE, "story_ids": ["linked"]},
                 {"id": "b", "question": "Another?", "question_type": "why_role", "approved": True, "answer": "MARKOTHER I like SQL reports for store teams.", "story_ids": ["free"]},
                 {"id": "c", "question": "Project?", "question_type": "project", "approved": True, "answer": "MARKOTHER I like SQL reports."}],
        style=style or {})


class Wire:
    """Every cloud request as it would be sent, and what the local model was asked."""
    def __init__(self, provider, monkeypatch, tmp_path, replies=None, local=None):
        self.sent, self.local = [], []
        key = {"openai": "OPENAI_API_KEY", "anthropic": "ANTHROPIC_API_KEY"}[provider]
        monkeypatch.setenv(key, "sk-test")
        self.settings = Settings({"llm": {"local": {"backend": "ollama", "model": "qwen3:8b", "host": "http://127.0.0.1:4321"},
                                          "cloud": {"backend": provider, "model": "small", "escalate_model": "strong"}, "writing_tier": "cloud"},
                                  "tailoring": {"max_retries": 2, "min_retention": 0.7}, "paths": {"output_dir": str(tmp_path)}}, root=tmp_path)
        self.llm = LLMRouter(self.settings)
        replies = iter(replies or [])

        def next_reply():
            r = next(replies, BASE + " I have led 40 engineers.")
            if isinstance(r, Exception):
                raise r
            return r
        if provider == "openai":
            def post(payload):
                self.sent.append(json.dumps(payload))
                return {"status": "completed", "output": [{"type": "message", "content": [{"type": "output_text", "text": next_reply()}]}]}
            self.llm.cloud._post = post
        else:
            anthropic = pytest.importorskip("anthropic")

            def create(**payload):
                self.sent.append(json.dumps(payload))
                return SimpleNamespace(stop_reason="end_turn", content=[SimpleNamespace(type="text", text=next_reply())])
            monkeypatch.setattr(anthropic, "Anthropic", lambda **kw: SimpleNamespace(messages=SimpleNamespace(create=create)))
        self.llm.local._ok = local is not None

        def ask(system, prompt, **kw):
            self.local.append(system + prompt)
            return json.dumps({"unsupported": ["MARKPROFILE was not shown"]}) if kw.get("json_schema") else local
        self.llm.local.complete = ask

    def rewriter(self, pd):
        emb = Mock(**{"similarity.side_effect": lambda q, d: __import__("numpy").array([[.9 - i / 100 for i in range(len(d))] for _ in q])})
        self.bank = AnswerBank(pd.answers, pd.stories, emb)
        return Rewriter(self.settings, pd, self.llm, self.bank)


@pytest.fixture(params=["openai", "anthropic"])
def wire(request, monkeypatch, tmp_path):
    return lambda **kw: Wire(request.param, monkeypatch, tmp_path, **kw)


def test_the_cloud_gets_one_answer_and_the_posting(wire):
    w = wire(local="unused")
    out = w.rewriter(person({"banned_phrases": ["leverage", "MARKBANNED"], "banned_phrases_custom": ["MARKBANNED"]})).tailor("Why this role?", "why_role", JOB, "careful checks of every number")
    assert len(w.sent) == 3 and "strong" in w.sent[-1], "first draft, retry and the stronger model"
    for request in w.sent:
        assert not [m for m in PRIVATE if m in request]
        assert "MARKBASE" in request and "MARKLINKED" in request and "careful checks" in request
    assert "It failed these checks" in w.sent[1] and "40 engineers" in w.sent[1]          # it may see what is wrong with its own text
    assert out.source_ids == ["a"] and out.story_ids == ["linked"] and out.text == BASE and out.needs_review


@pytest.mark.parametrize("style", [{"signature_phrases": ["MARKPHRASE"]}, {"habits": {}, "stats": {"words": 5}, "signature_phrases": ["MARKPHRASE"]}, {"description": "MARKHABIT"}, {"stats": {"MARKSAMPLE": 1}}])
def test_any_part_of_a_style_profile_keeps_writing_here(wire, style):
    w = wire(local=BASE)
    out = w.rewriter(person(style)).tailor("Why this role?", "why_role", JOB, "careful checks of every number")
    assert w.sent == [] and out.model.startswith("ollama:")
    assert any("MARKOTHER" in p for p in w.local), "the local model may still learn from your other answers"


@pytest.mark.parametrize("kind", ["cover_letter", "facts"])
def test_letters_too(wire, kind):
    w = wire(replies=["Dear Hiring Team,\n\n" + "I built a weekly sales report in SQL for 12 store managers. " * 30 + "\n\nBest regards,\nAda Lee"] * 3, local="unused")
    pd = person()
    rw = w.rewriter(pd)
    if kind == "facts":
        cover_letter_from_facts(JOB, w.settings, pd, w.llm, w.bank, [], hook="careful checks of every number")
    else:
        pd.answers.append({"id": "l", "question": "Cover letter", "question_type": "cover_letter", "approved": True, "answer": "Dear Hiring Team,\nI build reports. MARKBASE\nBest regards,\nAda Lee"})
        rw.bank.answers = pd.answers
        rw.tailor("Cover letter", "cover_letter", JOB, "careful checks of every number")
    assert len(w.sent) >= 2
    for request in w.sent:
        assert not [m for m in PRIVATE if m in request and not (kind == "facts" and m == "MARKSCHOOL")], "a letter from resume facts is based on your education too"
        assert ("MARKBULLET" if kind == "facts" else "MARKBASE") in request


# ---------------------------------------------------------------- P05
def down():
    return type("Down", (Exception,), {"status_code": 503})("down")


def test_after_a_failure_nothing_goes_back(wire):
    w = wire(replies=[down()], local=BASE + " I have led 41 engineers.")
    out = w.rewriter(person()).tailor("Why this role?", "why_role", JOB, "careful checks of every number")
    drafts = [p for p in w.local if "BASE ANSWER" in p]
    assert len(w.sent) == 1 and len(drafts) == 3 and not any("41 engineers" in x for x in w.sent)
    assert out.text == BASE and out.model == "none" and len(w.llm.cloud_failures) == 1


def test_a_failure_later_on_locks_too(wire):
    w = wire(replies=[BASE + " I have led 40 engineers.", down()], local=BASE + " I have led 41 engineers.")
    w.rewriter(person()).tailor("Why this role?", "why_role", JOB, "careful checks of every number")
    assert len(w.sent) == 2 and sum("BASE ANSWER" in p for p in w.local) == 2


def test_no_local_model_either_keeps_your_text(wire):
    w = wire(replies=[down()], local=None)
    out = w.rewriter(person()).tailor("Why this role?", "why_role", JOB, "careful checks of every number")
    assert len(w.sent) == 1 and out.text == BASE and out.needs_review


def test_shortening_a_letter_stays_here_after_a_failure(wire):
    long = "Dear Hiring Team,\n\n" + "I built a weekly sales report in SQL for 12 store managers. " * 30 + "\n\nBest regards,\nAda Lee"
    w = wire(replies=[down()], local=long)
    pd = person()
    w.rewriter(pd)
    cover_letter_from_facts(JOB, w.settings, pd, w.llm, w.bank, [], hook="careful checks of every number")
    assert len(w.sent) == 1 and any("Shorten to at most" in p for p in w.local)


def test_two_jobs_do_not_share_a_state(wire):
    """One job's failure says nothing about the other's."""
    w = wire(replies=[down()] + ["fine"] * 50, local="local text")
    first, others = Writing(w.llm, "rewrite"), [Writing(w.llm, "rewrite") for _ in range(8)]
    first.complete("s", "p0")
    assert first.record() == {"initial_backend": "cloud", "effective_backend": "local", "allowed_destinations": ["local"], "fallback_reason": "cloud_unavailable"}

    def work(x):
        return [x.complete("s", "p")[1] for _ in range(3)]
    with ThreadPoolExecutor(4) as pool:
        mine, theirs = pool.submit(work, first), list(pool.map(work, others))
    assert all(m.startswith("ollama:") for m in mine.result()) and not any(m.startswith("ollama:") for row in theirs for m in row)
    assert all(x.allowed_destinations == ["cloud", "local"] for x in others)


def test_remarks_for_the_cloud_quote_only_what_it_knows(wire):
    w = wire(local="x")
    problems = ["Model said unsupported, but a source was found: MARKPROFILE; please check", "Number without a source: 40", "Skill without a source: Spark", "Answer is empty"]
    s = Writing(w.llm, "rewrite")
    assert s.remarks(problems, "I led 40 people") == ["Model said unsupported, but a source was found", "Number without a source: 40", "Skill without a source", "Answer is empty"]
    s.cloud = False
    assert s.remarks(problems, "") == problems
