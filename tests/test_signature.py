"""AJ-082 P0-01: your name from the profile is put under a letter here, after the last request. No draft that goes back to a cloud service has it."""
import io
import json

import pytest
from test_cloud_scope import BASE, JOB, Wire, down, person
from test_export import docx_text

from accuratejob.checks import finalize
from accuratejob.export import export
from accuratejob.tailoring import cover_letter_from_facts
from accuratejob.tailoring.rewriter import sign_letter
from accuratejob.tailoring.scope import Writing

HOOK = "careful checks of every number"
NAME = "MARKFIRST MARKLAST"
MINE = "I built a weekly sales report in SQL and checked every number by hand before the managers saw it."
LONG = "Dear Hiring Team,\n\n" + "I built a weekly sales report in SQL for 12 store managers. " * 30 + "\n\nBest regards,\n[Your Name]"
GOOD = (f"Dear Hiring Team,\n\nI’m applying for the Analyst role at Acme.\n\n{MINE}\n\n"
        "Which careful checks would you start with?\n\nBest regards,\n[Your Name]")


@pytest.fixture(params=["openai", "anthropic"])
def wire(request, monkeypatch, tmp_path):
    return lambda **kw: Wire(request.param, monkeypatch, tmp_path, **kw)


def write(w, kind="cover_letter", basics=None, ending="Best regards,"):
    pd = person()
    pd.profile["basics"] = {"first_name": "MARKFIRST", "last_name": "MARKLAST"} if basics is None else basics
    rw = w.rewriter(pd)
    if kind == "facts":
        return cover_letter_from_facts(JOB, w.settings, pd, w.llm, w.bank, [], hook=HOOK)
    pd.answers.append({"id": "l", "question": "Cover letter", "question_type": "cover_letter", "approved": True,
                       "answer": f"Dear Hiring Team,\n\nI’m applying for the [role] role at [company].\n\n{MINE}\n\nWhich number would you check first?\n\n{ending}"})
    rw.bank.answers = pd.answers
    return rw.tailor("Cover letter", "cover_letter", JOB, HOOK)


def bound(out):
    return finalize.deliverable(out.delivery, out.text)


@pytest.mark.parametrize("kind", ["cover_letter", "facts"])
@pytest.mark.parametrize("then", ["cloud goes on", "cloud fails"])
def test_no_request_has_the_name(wire, kind, then):
    w = wire(replies=[LONG, LONG, LONG] if then == "cloud goes on" else [LONG, down()], local=LONG)
    out = write(w, kind)
    assert len(w.sent) >= 2 and not [r for r in w.sent if "MARKFIRST" in r or "MARKLAST" in r]
    assert "DRAFT:" in w.sent[1] and "for 12 store managers" in w.sent[1], "the follow-up has the draft"
    assert out.text.count(NAME) == 1 and out.text.endswith(NAME) and bound(out)


def test_a_good_draft_is_signed_once_and_that_text_is_handed_over(wire):
    w = wire(replies=[GOOD], local=None)
    out = write(w)
    assert out.text.endswith("Best regards,\n\n" + NAME) and out.text.count("MARKLAST") == 1 and "[" not in out.text
    assert out.model != "none" and bound(out) and "MARKLAST" not in "".join(w.sent)


def test_a_second_draft_is_signed_too(wire):
    w = wire(replies=[LONG, GOOD], local=None)
    out = write(w)
    assert len(w.sent) == 2 and "MARKLAST" not in "".join(w.sent) and out.attempts == 2
    assert out.text.endswith("\n" + NAME) and out.text.count(NAME) == 1 and bound(out)


def test_a_letter_you_signed_yourself_is_not_signed_again(wire):
    w = wire(replies=[GOOD.replace("[Your Name]", f"{NAME}\n[Your Name]")], local=None)
    out = write(w, ending=f"Best regards,\n{NAME}")
    assert out.text.count(NAME) == 1 and out.text.endswith(NAME) and bound(out)


@pytest.mark.parametrize("basics", [{}, {"first_name": "", "last_name": None}, {"first_name": "YOUR_FIRST_NAME", "last_name": "YOUR_LAST_NAME"}])
def test_without_a_name_the_gap_stays_visible(wire, basics):
    out = write(wire(replies=[GOOD] * 3, local=None), basics=basics)
    assert "[Your Name]" in out.text and any("placeholder" in p for p in out.check.problems) and "YOUR_" not in out.text


def test_your_own_letter_keeps_its_words_and_gets_your_name_where_you_left_room(wire):
    kept = write(wire(replies=[down()], local=None))
    assert kept.model == "none" and kept.text.endswith("\n\nBest regards,") and bound(kept)
    signed = write(wire(replies=[down()], local=None), ending="Best regards,\n[name]")
    assert signed.text.endswith("Best regards,\n\n" + NAME) and MINE in signed.text and bound(signed)


def test_the_local_model_takes_over_and_the_letter_is_still_signed(wire):
    w = wire(replies=[down()], local=GOOD)
    out = write(w)
    assert len(w.sent) == 1 and out.model.startswith("ollama:") and out.text.endswith("\n" + NAME) and bound(out)


def test_the_files_have_the_name_once(wire, tmp_path):
    pypdf = pytest.importorskip("pypdf")
    out = write(wire(replies=[LONG, GOOD], local=None))
    folder = tmp_path / "job"
    folder.mkdir()
    (folder / "cover_letter.md").write_text(out.text, encoding="utf-8")
    (folder / "package.json").write_text(json.dumps({"job": {"company": "Acme", "title": "Analyst"}, "resume": {}, "cover_letter": {"text": out.text, "delivery": out.delivery}}), encoding="utf-8")
    profile = {"basics": {"first_name": "MARKFIRST", "last_name": "MARKLAST"}}
    word = "\n".join(docx_text(export(folder, profile, "cover_letter", "docx")["path"]))
    pdf = pypdf.PdfReader(io.BytesIO(export(folder, profile, "cover_letter", "pdf")["path"].read_bytes())).pages[0].extract_text()
    for text in (word, pdf):
        assert text.rstrip().endswith(NAME) and MINE[:40] in " ".join(text.split()) and "[Your Name]" not in text


def test_signing_changes_only_the_gap():
    me = {"first_name": "Ada", "last_name": "Lee"}
    assert sign_letter("Hi,\nI am [name] here.\nBye,\n[Full Name]\n[Your name]", me).strip() == "Hi,\nI am [name] here.\nBye,\n\nAda Lee"
    assert sign_letter("Bye,\nAda Lee", me) == "Bye,\nAda Lee" and sign_letter("", me) == "" and sign_letter("Bye,\n[name]", {}) == "Bye,\n[name]"


def test_remarks_leave_the_name_here(wire):
    s = Writing(wire(local="x").llm, "rewrite", private=["Al", "Lee", ""])
    assert s.remarks(["Too personal", "Al uses a banned word", "Not in your materials: Best regards, Al Lee", "Too long"], BASE) == ["Too personal", "Not in your materials", "Too long"]
    assert s.remarks(["Al uses a banned word"], "Best regards, Al") == ["Al uses a banned word"]
