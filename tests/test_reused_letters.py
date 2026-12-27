"""AJ-091 P0: a letter you edited, learned and confirmed for reuse was signed by this program. Written for the next company, it leaves without that name."""
import io
import json

import pytest
import yaml
from test_cloud_scope import JOB, Wire, down, person
from test_export import docx_text
from test_release_gate import NAME, ROOT, cloud, outside, run, workspace  # noqa: F401

from accuratejob import config
from accuratejob.checks import finalize
from accuratejob.export import export
from accuratejob.learn import learn
from accuratejob.tailoring.rewriter import ONLY_HERE
from accuratejob.tailoring.signature import added, mentions, unsigned
from accuratejob.ui.api import App

MARKS = NAME.split()
MINE = "I built a weekly sales report in SQL and checked every number by hand before the managers saw it."
LETTER = f"Dear Recruiting Team,\n\nI’m applying for the Clerk role at Oldco.\n\n{MINE}\n\nWhich number would you check first?\n\nBest regards,"
GOOD = f"Dear Hiring Team,\n\nI’m applying for the Analyst role at Acme.\n\n{MINE}\n\nWhich careful checks would you start with?\n\nBest regards,\n[Your Name]"
LONG = "Dear Hiring Team,\n\n" + "I built a weekly sales report in SQL for 12 store managers. " * 30 + "\n\nBest regards,\n[Your Name]"


# ------------------------------------------------------------ the whole way, over two runs (Codex's regression test)
@pytest.mark.parametrize("approved", [False, True])
def test_learned_letter_keeps_automatic_signature_local(tmp_path, monkeypatch, cloud, outside, approved):  # noqa: F811
    monkeypatch.setattr(config, "_load_dotenv", lambda *args: None)
    sent, state = cloud
    s = workspace(tmp_path, "http://127.0.0.1:9", None, state["provider"])
    s.raw["llm"]["local"] = {"backend": "none"}
    bank = s.data_dir / "answer_bank.yaml"
    answers = yaml.safe_load(bank.read_text(encoding="utf-8"))
    answers["answers"] = [a for a in answers["answers"] if a["question_type"] not in ("cover_letter", "letter_opening")]
    bank.write_text(yaml.safe_dump(answers), encoding="utf-8")
    jobs = json.loads((ROOT / "samples/jobs.json").read_text(encoding="utf-8"))
    sample = tmp_path / "input.json"
    sample.write_text(json.dumps(jobs[:1]), encoding="utf-8")
    run(s, sample=sample)
    assert sent and not any(m in r for r in sent for m in MARKS)
    letter = next(s.output_dir.rglob("cover_letter.md"))
    original = letter.read_text(encoding="utf-8")
    assert original.count(NAME) == 1
    final = "Dear Recruiting Team,\n\n" + original
    letter.write_text(final, encoding="utf-8")
    assert learn(s, letter.parent)["added_to_bank"] == 1
    answers = yaml.safe_load(bank.read_text(encoding="utf-8"))
    item = answers["answers"][-1]
    assert item["approved"] is False and item["learned_job_id"] and item["auto_signature"] == NAME
    item["approved"] = approved
    app = App(tmp_path, probe_ollama=False)
    try:
        monkeypatch.setattr(app, "settings", lambda: s)
        app.save_answers(answers)
    finally:
        app.tasks.close()
    sent.clear()
    sample.write_text(json.dumps(jobs[1:]), encoding="utf-8")
    run(s, sample=sample)
    packages = [json.loads(p.read_text(encoding="utf-8")) for p in s.output_dir.rglob("package.json")]
    used = [p for p in packages if (p.get("cover_letter") or {}).get("base_answer_id") == item["id"]]
    assert bool(used) is approved and sent and not outside
    assert not [(i, m) for i, r in enumerate(sent) for m in MARKS if m in r]
    kept = yaml.safe_load(bank.read_text(encoding="utf-8"))["answers"][-1]
    assert kept["answer"].strip() == final.strip() and kept["auto_signature"] == NAME and kept["approved"] is approved, "your final stays as you confirmed it"
    if approved:                             # a real reuse in the cloud, signed once here, and signed by the program again
        assert any("Dear Recruiting Team" in r and "[Your Name]" in r for r in sent)
        for p in used:
            assert p["cover_letter"]["text"].count(NAME) == 1 and p["cover_letter"]["auto_signature"] == NAME


# ------------------------------------------------------------ one letter, every way it can go
@pytest.fixture(params=["openai", "anthropic"])
def wire(request, monkeypatch, tmp_path):
    return lambda **kw: Wire(request.param, monkeypatch, tmp_path, **kw)


def reuse(w, answer, now=NAME, **fields):
    pd = person()
    first, _, last = now.partition(" ")
    pd.profile["basics"] = {"first_name": first, "last_name": last}
    pd.answers = [{"id": "l", "question": "Cover letter", "question_type": "cover_letter", "approved": True, "learned_job_id": "old", "company": "Oldco", "role": "Clerk",
                   "source": "learned 2026-01-01 · Oldco", "answer": answer, **fields}]
    before = json.dumps(pd.answers)
    out = w.rewriter(pd).tailor("Cover letter", "cover_letter", JOB, "careful checks of every number")
    assert json.dumps(pd.answers) == before and finalize.deliverable(out.delivery, out.text)
    return out


SIGNED = {"under it": f"{LETTER}\n\n{NAME}", "on the same line": f"{LETTER} {NAME}", "on two lines": f"{LETTER}\nMARKFIRST\nMARKLAST", "the first name only": f"{LETTER}\nMARKFIRST",
          "with a dash and a P.S.": f"{LETTER}\n— {NAME}\n\nP.S. I can start in the first week of May.", "twice": f"{LETTER}\n{NAME}\n\n{NAME}"}


@pytest.mark.parametrize("how", SIGNED)
@pytest.mark.parametrize("then", ["retries", "cloud fails", "nothing works"])
def test_the_name_the_program_added_stays_here(wire, how, then):
    w = wire(**{"retries": {"replies": [LONG, LONG, GOOD]}, "cloud fails": {"replies": [LONG, down()], "local": GOOD}, "nothing works": {"replies": [down()]}}[then])
    out = reuse(w, SIGNED[how], auto_signature=NAME)
    assert w.sent and MINE in w.sent[0] and not [m for r in w.sent for m in MARKS if m in r]
    assert then != "retries" or "strong" in w.sent[-1] and len(w.sent) == 3
    assert out.text.count("MARKFIRST") == out.text.count("MARKLAST") == 1 and out.text.count(NAME) == 1 and out.auto_signature == NAME and ONLY_HERE not in out.check.problems


def test_after_you_changed_your_name_the_letter_has_the_new_one(wire):
    w = wire(replies=[LONG, LONG, GOOD])
    out = reuse(w, SIGNED["under it"], now="NEWFIRST NEWLAST", auto_signature=NAME)
    assert len(w.sent) == 3 and not [m for r in w.sent for m in (*MARKS, "NEWFIRST", "NEWLAST") if m in r]
    assert out.text.endswith("NEWFIRST NEWLAST") and not mentions(out.text, NAME) and out.auto_signature == "NEWFIRST NEWLAST"


NEW = "NEWFIRST NEWLAST"


@pytest.mark.parametrize("line", [NEW, f"— {NEW}", f"{NEW}\n{NAME}", "NEWFIRST"])
def test_your_new_name_in_place_of_the_old_signature(wire, line):
    """AJ-106: the program signed with your old name, you changed your name in the profile and under the letter, and confirmed it."""
    w = wire(replies=[LONG, LONG, GOOD])
    out = reuse(w, f"{LETTER}\n\n{line}", now=NEW, auto_signature=NAME)
    assert len(w.sent) == 3 and not [m for r in w.sent for m in (*MARKS, *NEW.split()) if m in r]
    assert out.text.count(NEW) == 1 and out.auto_signature == NEW and ONLY_HERE not in out.check.problems


INSTEAD = ["NEWFIRST NEWLAST", "NEWFIRST N.", "Newfirst de la Newlast", "Newfirst Newlast, MSc", "Newfirst Newlast\nToronto", "Jos\u00e9 N\u00fa\u00f1ez"]


@pytest.mark.parametrize("line", INSTEAD)
@pytest.mark.parametrize("local", [GOOD, None])
def test_a_name_from_between_two_changes_stays_here(wire, line, local):
    """The signature the program recorded is gone, the one in its place is neither that nor the name of today."""
    w = wire(local=local)
    out = reuse(w, f"{LETTER}\n\n{line}", now="THIRD PERSON", auto_signature=NAME)
    assert w.sent == [] and ONLY_HERE in out.check.problems and out.auto_signature is None


def test_a_letter_of_bullets_still_goes(wire):
    w = wire(replies=[GOOD])
    reuse(w, f"Dear Team,\n\n{MINE}\nCleaned GPS trip data in pandas and flagged bad records\nBuilt weekly SQL reports\u0020on delays\n\nBest regards,\n{NAME}", auto_signature=NAME)
    assert w.sent and "Cleaned GPS trip data" in w.sent[0] and not [m for r in w.sent for m in MARKS if m in r]


@pytest.mark.parametrize("stored,typed", [("NFC", "NFD"), ("NFD", "NFC")])
def test_an_accent_stored_another_way_is_the_same_name(stored, typed):
    import unicodedata
    name = "Jos\u00e9 O'N\u00fa\u00f1ez"
    auto, text = unicodedata.normalize(stored, name), unicodedata.normalize(typed, name).replace("'", "\u2019")
    out = unsigned({"id": "a", "learned_job_id": "1", "question_type": "cover_letter", "auto_signature": auto, "answer": f"{LETTER}\n{text}"}, "")
    assert out["answer"].endswith("[Your Name]") and text not in out["answer"] and out["only_here"] is False and mentions(text, auto)


UNCLEAR = {"learned before this was recorded": ({}, SIGNED["under it"], NAME), "and your name changed since": ({}, SIGNED["under it"], "NEWFIRST NEWLAST"),
           "on one line": ({}, SIGNED["on the same line"], "NEWFIRST NEWLAST"), "nobody can say": ({"auto_signature": None}, SIGNED["under it"], NAME),
           "in a sentence too": ({"auto_signature": NAME}, LETTER.replace(MINE, f"I’m MARKFIRST. {MINE}") + f"\n{NAME}", NAME),
           "in the greeting": ({}, LETTER.replace("Dear Recruiting Team,", f"Hello, this is {NAME} writing to you,"), "NEWFIRST NEWLAST"),
           "at the end of a sentence": ({}, LETTER.replace(MINE, f"{MINE} I look forward to hearing from you, {NAME}."), "NEWFIRST NEWLAST"),
           "introduced": ({}, LETTER.replace(MINE, f"My name is {NAME}. {MINE}"), "NEWFIRST NEWLAST")}


@pytest.mark.parametrize("case", UNCLEAR)
@pytest.mark.parametrize("local", [GOOD, None])
def test_when_nobody_can_tell_the_letter_is_only_used_here(wire, case, local):
    fields, answer, now = UNCLEAR[case]
    w = wire(local=local)
    out = reuse(w, answer, now=now, **fields)
    assert w.sent == [] and ONLY_HERE in out.check.problems and out.needs_review and out.text
    assert out.auto_signature is None, "and what comes of it isn't sent next time either"
    assert (out.model.startswith("ollama:")) is bool(local)


OLD_NAME = "Jane Oldname"            # what the profile said when these were learned; it says NAME now
OLD_FINALS = {"answer, last line": ("why_company", f"{MINE}\n\n{OLD_NAME}"), "a dash": ("why_company", f"{MINE}\n— {OLD_NAME}"), "end of the line": ("why_role", f"{MINE} I look forward to it, {OLD_NAME}."),
              "first name": ("why_role", f"{MINE}\n\nJane"), "in Chinese": ("why_company", "我做过报表。\n张三"), "signed": ("why_company", f"{MINE} Signed, {OLD_NAME}."), "above": ("why_company", f"{OLD_NAME}: why Oldco\n{MINE}"),
              "with a degree": ("why_company", f"{MINE}\n{OLD_NAME}, BSc (Hons), Toronto."), "a letter with a title": ("cover_letter", f"{LETTER}\n{OLD_NAME}, Data Analyst at Northwind Traders."),
              "in a sentence": ("cover_letter", LETTER.replace(MINE, f"As {OLD_NAME} I built reports for twelve stores. {MINE}")), "a subject": ("cover_letter", f"Subject: Application of {OLD_NAME} for the Clerk role.\n\n{LETTER}"),
              "an address": ("cover_letter", LETTER.replace(MINE, f"{MINE} Write to me at jane.oldname@example.com."))}


@pytest.mark.parametrize("case", OLD_FINALS)
def test_a_name_from_before_you_changed_it_stays_here_in_every_kind_of_answer(case):
    kind, text = OLD_FINALS[case]
    item = {"id": "a", "learned_job_id": "1", "question_type": kind, "answer": text}
    assert unsigned(item, NAME)["only_here"] is True and unsigned({**item, "auto_signature": None}, NAME)["only_here"] is True
    assert unsigned({"id": "a", "question_type": kind, "answer": text}, NAME) == {"id": "a", "question_type": kind, "answer": text}, "your own entry is yours to send"


@pytest.mark.parametrize("kind,text", [("why_company", MINE), ("why_company", f"{MINE}\n\nI would like to do the same work for your stores."), ("cover_letter", GOOD),
                                       ("why_role", "In my last job I wrote SQL every day. At night I read about Python.")])
def test_an_old_answer_without_a_name_still_goes(kind, text):
    assert unsigned({"id": "a", "learned_job_id": "1", "question_type": kind, "answer": text}, NAME)["only_here"] is False


@pytest.mark.parametrize("answer", [LETTER, f"{LETTER}\n[Your Name]"])
def test_an_old_final_without_a_name_may_go(wire, answer):
    w = wire(replies=[GOOD])
    out = reuse(w, answer)
    assert len(w.sent) == 1 and MINE in w.sent[0] and "MARK" not in w.sent[0] and out.text.count(NAME) == 1


def test_a_name_you_typed_yourself_is_part_of_your_text(wire):
    """As docs/network.md says. The program added nothing to this one, and the letter isn't signed twice."""
    w = wire(replies=[GOOD.replace("[Your Name]", NAME)])
    out = reuse(w, SIGNED["under it"], auto_signature="")
    assert len(w.sent) == 1 and NAME in w.sent[0] and out.text.count(NAME) == 1 and out.auto_signature == ""


def test_the_files_have_the_name_once(wire, tmp_path):
    pypdf = pytest.importorskip("pypdf")
    out = reuse(wire(replies=[LONG, GOOD]), SIGNED["under it"], auto_signature=NAME)
    folder = tmp_path / "job"
    folder.mkdir()
    (folder / "cover_letter.md").write_text(out.text, encoding="utf-8")
    (folder / "package.json").write_text(json.dumps({"job": {"company": "Acme", "title": "Analyst"}, "resume": {}, "cover_letter": {"text": out.text, "delivery": out.delivery}}), encoding="utf-8")
    profile = {"basics": {"first_name": "MARKFIRST", "last_name": "MARKLAST"}}
    word = "\n".join(docx_text(export(folder, profile, "cover_letter", "docx")["path"]))
    pdf = pypdf.PdfReader(io.BytesIO(export(folder, profile, "cover_letter", "pdf")["path"].read_bytes())).pages[0].extract_text()
    for text in (word, pdf):
        assert text.rstrip().endswith(NAME) and text.count("MARKLAST") >= 1 and "[Your Name]" not in text


# ------------------------------------------------------------ what is recorded
def test_what_was_added():
    base = {"answer": "Best regards,\n[Your Name]"}
    assert added("Best regards,\nAda Lee", base, "Ada Lee") == "Ada Lee" and added("Bye,\nAda", base, "Ada Lee") == "Ada Lee"
    assert added("Bye,\nAda Lee", {"answer": "I'm Ada Lee."}, "Ada Lee") == "" and added("Bye,", base, "Ada Lee") == "" and added("Bye,\nAda", base, "") == ""
    assert added("Bye,\nAda Lee", {"answer": "x", "only_here": True}, "Ada Lee") is None


def test_a_name_that_is_also_a_word():
    grant = "In May I was given a Grant award."
    assert added(f"{grant}\nThanks,\nMay Grant", {"answer": f"{grant}\nThanks,\n[Your Name]"}, "May Grant") == "May Grant"
    mine = {"id": "a", "answer": "I will check it and grant access.\n\nThanks,\nWill Grant", "learned_job_id": "1", "auto_signature": "Will Grant"}
    out = unsigned(mine, "Will Grant")
    assert out["answer"].startswith("I will check it and grant access.") and out["answer"].endswith("Thanks,\n[Your Name]") and out["only_here"] is False
    assert unsigned({**mine, "answer": "我是张三，做过报表。\n此致\n张三", "auto_signature": "张三"}, "张三")["only_here"] is True


def test_your_own_entries_are_never_touched():
    mine = {"id": "a", "answer": "Best regards,\nAda Lee", "approved": True}
    assert unsigned(mine, "Ada Lee") is mine


@pytest.mark.parametrize("value", [NAME, "", None, "missing"])
def test_learning_and_saving_keep_the_record(tmp_path, monkeypatch, value):
    s = workspace(tmp_path, "http://127.0.0.1:9", None)
    folder = tmp_path / "job"
    folder.mkdir()
    cover = {"question": "Cover letter", "question_type": "cover_letter", "text": "draft", "base_answer_id": "facts"} | ({} if value == "missing" else {"auto_signature": value})
    (folder / "package.json").write_text(json.dumps({"job": {"id": "1", "company": "Acme", "title": "Analyst"}, "cover_letter": cover}), encoding="utf-8")
    bank = s.data_dir / "answer_bank.yaml"
    app = App(tmp_path, probe_ollama=False)
    monkeypatch.setattr(app, "settings", lambda: s)
    try:
        for final in ("first final", "second final"):
            (folder / "cover_letter.md").write_text(final, encoding="utf-8")
            learn(s, folder)
            for _ in range(2):
                item = yaml.safe_load(bank.read_text(encoding="utf-8"))["answers"][-1]
                assert item["answer"].strip() == final and item.get("auto_signature", "missing") == value
                app.save_answers({"answers": [{k: v for k, v in a.items() if not k.startswith("_")} for a in app.answers()["answers"]]})
        cover.pop("auto_signature", None)                 # the package is written again by an older version: nothing is known any more
        (folder / "package.json").write_text(json.dumps({"job": {"id": "1", "company": "Acme", "title": "Analyst"}, "cover_letter": cover}), encoding="utf-8")
        (folder / "cover_letter.md").write_text("third final", encoding="utf-8")
        learn(s, folder)
        assert "auto_signature" not in yaml.safe_load(bank.read_text(encoding="utf-8"))["answers"][-1]
    finally:
        app.tasks.close()
