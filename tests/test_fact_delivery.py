"""AJ-038 step 5, package D: what happens when the check can't be done, and that a draft nobody confirmed reaches no file."""
import json
from unittest.mock import Mock

import pytest
from fake_checker import agree, json_task, says
from test_export import docx_text
from test_invented_experience import BASE, INTENT, JOB, OWN, PROFILE, TRUE, model, setup

from accuratejob.checks import finalize
from accuratejob.config import PersonalData
from accuratejob.export import ExportError, export
from accuratejob.models import ApplicationPackage, FilterResult, MatchReport, TailoredAnswer
from accuratejob.report import write_package
from accuratejob.tailoring import AnswerBank, cover_letter_from_facts
from accuratejob.tailoring.rewriter import Rewriter

NEAR = OWN.replace("weekly report.", "weekly KPI report.")          # true, but the model must confirm it
BOARD = "The board praised it."


def answer(tmp_path, llm, base=BASE, **settings):
    s, emb = setup(tmp_path)
    s.raw["tailoring"] = settings
    pd = PersonalData(profile=PROFILE, answers=[base] if base else [])
    return Rewriter(s, pd, llm, AnswerBank(pd.answers, [], emb)).tailor("Tell us about a project.", "project", JOB, "build weekly KPI reports with SQL")


def letter(tmp_path, llm, profile=PROFILE):
    s, emb = setup(tmp_path)
    return cover_letter_from_facts(JOB, s, PersonalData(profile=profile), llm, AnswerBank([], [], emb),
                                   highlights=["Data Analyst Intern at Northwind"], hook="build weekly KPI reports with SQL")


def checked_by(checker, *replies):
    llm = model(*replies)
    llm.complete_json.side_effect = json_task(checker)
    return llm


def state(a):
    return a.delivery["delivery_status"], a.delivery["fact_status"], a.delivery["fallback_reason"]


def test_a_confirmed_draft_is_handed_over(tmp_path):
    out = answer(tmp_path, checked_by(agree, NEAR))
    assert out.text == NEAR and state(out) == ("VERIFIED_DRAFT", "PASS", "") and out.delivery["verification_complete"]
    assert out.check.grounding[0]["citations"] and finalize.deliverable(out.delivery, out.text) and not finalize.deliverable(out.delivery, out.text + " x")


@pytest.mark.parametrize("checker,reason", [
    (lambda p: None, "model_unavailable"),                                                  # D01 timeout, D02 empty, cut off or thinking only: the router returns nothing
    (lambda p: {"verdicts": []}, "protocol_no_verdicts"), (says("uncertain"), "")], ids=["D01-D02", "missing", "unsure"])
def test_d01_d02_no_answer_means_your_own_text(tmp_path, checker, reason):
    out = answer(tmp_path, checked_by(checker, NEAR))
    assert out.text == OWN and out.model == "none" and out.needs_review and state(out) == ("ORIGINAL", "ORIGINAL", reason)
    assert any(p.startswith("Not every sentence of the model's draft could be confirmed, so this is your own text") for p in out.check.problems)


def test_d02_the_router_gives_nothing_for_empty_cut_off_and_thinking_only():
    from accuratejob.config import Settings
    from accuratejob.llm import LLMRouter
    router = LLMRouter(Settings({}, root=None), force_offline=True)
    be = Mock(**{"available.return_value": True})
    be.name = "x"
    router._pick = lambda task: be
    for text in ("", None, '{"verdicts": [{"sentence_id"', "Let me think about each sentence.", '{"a": 1, "a": 2}'):
        be.complete.return_value = text
        assert router.complete_json("fact_check", "s", "p", {"type": "object", "required": ["verdicts"]}) is None


def test_d03_a_model_that_stops_half_way_confirms_nothing_more(tmp_path):
    bridges = " ".join(f"Clear reports help people decide on step {w}." for w in ("one", "two", "three", "four", "five", "six"))
    calls = []

    def first_only(prompt):
        calls.append(prompt)
        return agree(prompt) if len(calls) == 1 else None
    out = letter(tmp_path, checked_by(first_only, f"Dear Hiring Team,\n\n{INTENT} {TRUE} {bridges}\n\nBest regards,\nSam Example"))
    assert "step three" in out.text and "step four" not in out.text and "step six" not in out.text and TRUE in out.text
    assert not out.delivery["verification_complete"] and out.delivery["delivery_status"] == "EXTRACTIVE" and out.needs_review
    assert any("couldn't check the facts" in p for p in out.check.problems)


def test_d04_a_cloud_draft_needs_the_check_on_this_computer_too(tmp_path):
    llm = checked_by(lambda p: None, NEAR)
    llm.writing_tier, llm.goes_to.return_value, llm.from_cloud.return_value = "cloud", "cloud", True
    llm.complete.side_effect = lambda *a, **k: (NEAR, "anthropic:x")
    out = answer(tmp_path, llm)
    assert out.text == OWN and state(out)[0] == "ORIGINAL"
    assert {c.args[0] for c in llm.complete_json.call_args_list} == {"fact_check"}


def test_d04_the_fact_check_never_goes_to_a_cloud_service():
    from accuratejob.config import Settings
    from accuratejob.llm import LLMRouter
    r = LLMRouter(Settings({"llm": {"local": {"backend": "none"}, "cloud": {"backend": "anthropic"}, "writing_tier": "cloud"}}, root=None))
    assert r._pick("fact_check") is not r.cloud and r._pick("fact_check").name == "none"
# D05–D07 (a local draft after a cloud failure isn't sent out again; no signature phrases, samples or style profile in a cloud call): tests/test_cloud_scope.py


def test_d08_without_a_letter_of_yours_the_program_quotes_your_resume(tmp_path):
    out = letter(tmp_path, checked_by(agree, f"Dear Hiring Team,\n\n{INTENT} {BOARD}\n\nBest regards,\nSam Example"))
    assert out.model == "extractive" and TRUE in out.text and BOARD not in out.text and state(out)[:2] == ("EXTRACTIVE", "PASS")


def test_d09_nothing_of_yours_means_nothing_written(tmp_path):
    for out in (answer(tmp_path, checked_by(agree, "I built rockets."), base=None), letter(tmp_path, checked_by(agree, "I built rockets."), {**PROFILE, "experience": []})):
        assert out.text == "" and out.needs_review and state(out)[0] == "NEEDS_INPUT"


def package(tmp_path, a, l=None):
    pkg = ApplicationPackage(job=JOB, filter=FilterResult(True), match=MatchReport(5, 0, {}, [], []), answers=[a], cover_letter=l)
    return write_package(pkg, tmp_path / "queue")


def test_d10_a_rejected_draft_reaches_no_file(tmp_path):
    a = answer(tmp_path, checked_by(agree, OWN + " " + BOARD))
    text = f"Dear Hiring Team,\n\n{INTENT} {TRUE} {BOARD}\n\nBest regards,\nSam Example"
    folder = package(tmp_path, a, letter(tmp_path, checked_by(agree, text)))
    meta = json.loads((folder / "package.json").read_text())
    assert BOARD not in meta["answers"][0]["text"] + meta["cover_letter"]["text"]
    for name in ("answers.md", "cover_letter.md"):
        assert BOARD not in (folder / name).read_text()
    docx = export(folder, PROFILE, "cover_letter", "docx")
    assert TRUE in " ".join(docx_text(docx["path"])) and BOARD not in " ".join(docx_text(docx["path"]))
    assert export(folder, PROFILE, "cover_letter", "pdf")["pages"] == 1
    assert "Facts: your own text" in (folder / "report.md").read_text()          # the report says what was left out and why


def test_a_text_nobody_decided_on_is_withheld(tmp_path):
    stray = TailoredAnswer("Why?", "why_role", "I led a team of forty.", "x", model="ollama:x")
    changed = answer(tmp_path, checked_by(agree, NEAR))
    changed.text += " " + BOARD                                                  # changed after the check
    folder = package(tmp_path, stray, changed)
    assert "forty" not in (folder / "answers.md").read_text() and not (folder / "cover_letter.md").exists()
    assert stray.needs_review and stray.delivery["delivery_status"] == "NEEDS_INPUT"


def test_letters_from_before_this_check_are_not_exported_until_you_edit_them(tmp_path):
    folder = package(tmp_path, answer(tmp_path, checked_by(agree, NEAR)), letter(tmp_path, checked_by(agree, f"Dear Hiring Team,\n\n{INTENT} {TRUE}\n\nBest regards,\nSam Example")))
    meta = json.loads((folder / "package.json").read_text())
    del meta["cover_letter"]["delivery"]
    (folder / "package.json").write_text(json.dumps(meta))
    with pytest.raises(ExportError, match="sentence by sentence"):
        export(folder, PROFILE, "cover_letter", "docx")
    (folder / "cover_letter.md").write_text((folder / "cover_letter.md").read_text() + "\nMy own line.")
    out = export(folder, PROFILE, "cover_letter", "docx")
    assert any("You edited this letter" in n for n in out["notices"])


def test_with_the_check_switched_off_only_proven_text_leaves(tmp_path):
    llm = checked_by(agree, NEAR)
    assert answer(tmp_path, llm, llm_fact_check=False).text == OWN and not [c for c in llm.complete_json.call_args_list if c.args[0] == "fact_check"]
    moved = OWN.replace("Then I presented", "I then presented")
    out = answer(tmp_path, checked_by(agree, moved), llm_fact_check=False)
    assert out.text == moved and state(out) == ("VERIFIED_DRAFT", "PASS", "model_check_off")


def test_the_expand_command_checks_too(tmp_path):
    from test_voice_habits import habits

    from accuratejob.tailoring.voice import expand_text
    units = [("experience", "Data Analyst Intern at Northwind", b) for b in PROFILE["experience"][0]["bullets"]]
    added = "Clear totals help every reader trust the weekly numbers."
    for checker, there in ((agree, True), (lambda p: None, False)):
        out = expand_text(OWN, facts=[u[2] for u in units], units=units, llm=checked_by(checker, f"{OWN} {added} {BOARD}"), habits=habits(), target=(5, 90), n=1, allowed=added)
        assert (added in out.text) is there and BOARD not in out.text and out.text.startswith(OWN)
        assert finalize.deliverable(out.delivery, out.text)


def test_personal_writing_checks_draft_and_voice_by_themselves(tmp_path):
    from test_personal_writing import TEXT, Models, request, writer
    near = TEXT.replace("reporting tool", "small reporting tool")
    assert writer(tmp_path, Models(draft=near)).generate(request())["status"] == "needs_review"       # "small" is in nothing you wrote
    ok = writer(tmp_path, Models()).generate(request())
    assert ok["content_facts"]["fact_status"] == "PASS" and all(c["facts"]["fact_status"] == "PASS" for c in ok["candidates"])


def test_your_numbers_change_so_the_old_check_is_told_apart():
    from accuratejob.checks.evidence import collect
    one, two = PersonalData(profile=PROFILE), PersonalData(profile={**PROFILE, "skills": ["SQL"]})
    assert collect(one)[0].source_revision == collect(one)[0].source_revision != collect(two)[0].source_revision
