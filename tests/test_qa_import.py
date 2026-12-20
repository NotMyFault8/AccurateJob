"""Importing prepared Q&A files into the answer bank. All offline; Sam Example is fictional."""
import io
import zipfile

import pytest

from accuratejob.config import ROOT
from accuratejob.qa_import import QAImportError, guess_type, parse_file
from accuratejob.ui.api import ApiError, App

LONG = ("I checked the pipeline one step at a time and found that a nightly job had skipped two files. "
        "I reran it, compared the totals, and added an alert.")


def docx(paras, styles=True, extra=""):
    body = "".join(f'<w:p>{f"<w:pPr><w:pStyle w:val=%s/></w:pPr>" % chr(34).join(["", s, ""]) if s else ""}<w:r><w:t>{t}</w:t></w:r></w:p>'
                   for s, t in paras)
    ns = 'xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"'
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        z.writestr("word/document.xml", f"<w:document {ns}><w:body>{body}{extra}</w:body></w:document>")
        if styles:
            z.writestr("word/styles.xml", f'<w:styles {ns}><w:style w:styleId="berschrift1"><w:name w:val="heading 1"/></w:style></w:styles>')
    return buf.getvalue()


def test_labels_keep_the_answer_verbatim_and_join_wrapped_questions():
    text = f"My prep notes\n\nQ1: Tell me about a time\nyou made a mistake.\nA: {LONG}\n\nSecond paragraph — it's unchanged.\n\nQuestion 2: Why should we hire you?\nAnswer: {LONG}"
    r = parse_file(text.encode(), "bq.txt")
    a, b = r["items"]
    assert r["mode"] == "labels" and r["ignored"] == ["My prep notes"]
    assert a["question"] == "Tell me about a time you made a mistake."
    assert a["answer"] == f"{LONG}\n\nSecond paragraph — it's unchanged."
    assert (a["question_type"], b["question_type"]) == ("failure", "strength") and a["issues"] == b["issues"] == []


def test_markdown_headings_with_star_parts_and_section_titles():
    text = f"# Behavioural\n\n## 1. Describe a conflict with a teammate\n### Situation\n{LONG}\n### Result\n**We** shipped it.\n\n## Why are you interested in this role?\n"
    r = parse_file(text.encode(), "bq.md")
    first, second = r["items"]
    assert r["ignored"] == ["Behavioural"]
    assert first["question"] == "Describe a conflict with a teammate" and first["question_type"] == "teamwork"
    assert first["answer"] == f"Situation\n{LONG}\nResult\nWe shipped it."
    assert "section labels" in first["issues"][0]
    assert second["issues"] == ["No answer found under this question"]


def test_docx_headings_by_style_name_and_deleted_text_is_left_out():
    deleted = "<w:p><w:del><w:r><w:t>OLD</w:t></w:r></w:del><w:r><w:t>Kept &amp; visible.</w:t></w:r></w:p>"
    r = parse_file(docx([("berschrift1", "Tell us about a project you are proud of."), ("", LONG)], extra=deleted), "bq.docx")
    assert r["mode"] == "headings" and r["items"][0]["answer"] == f"{LONG}\nKept & visible."


def test_wording_only_entries_are_marked_for_checking():
    text = f"1. Tell me about a hard problem you solved.\n{LONG}\n\n2. What is your greatest strength?\n{LONG}"
    r = parse_file(text.encode(), "bq.txt")
    assert [x["question"] for x in r["items"]] == ["Tell me about a hard problem you solved.", "What is your greatest strength?"]
    assert all(any("recognized by its wording" in i for i in x["issues"]) for x in r["items"])


def test_suspicious_entries_are_marked():
    r = parse_file(f"Q: One?\nA: Too short.\nQ: Two?\nA: {LONG}\nWhat is your greatest weakness?\n{LONG}\nQ: 三？\nA: 我检查了整个流程，发现有两个文件被跳过。".encode(), "x.txt")
    short, joined, chinese = (x["issues"] for x in r["items"])
    assert "Very short" in short[0] and "another question" in joined[0] and "Not in English" in chinese[0]


@pytest.mark.parametrize("data,name,message", [
    (b"%PDF-1.7", "bq.pdf", "Only DOCX"), (b"x", "bq.doc", "Only DOCX"), (b"not a zip", "bq.docx", "Not a valid"),
    ("Q: é".encode("latin-1"), "bq.txt", "UTF-8"), (b"Just some notes.", "bq.txt", "No questions found"),
])
def test_unreliable_files_are_refused(data, name, message):
    with pytest.raises(QAImportError, match=message):
        parse_file(data, name)


def test_utf16_with_a_byte_order_mark_is_read():
    assert parse_file(f"Q: Why us?\nA: {LONG}".encode("utf-16"), "bq.txt")["items"][0]["question"] == "Why us?"


def test_question_types():
    assert guess_type("Why do you want to work at our company?") == "why_company"
    assert guess_type("Tell me about a time you disagreed with a coworker") == "teamwork"
    assert guess_type("Anything else?") == "other"


def test_backend_marks_duplicates_and_writes_nothing():
    app = App(ROOT, "demo", probe_ollama=False)
    bank = ROOT / "samples/demo_data/answer_bank.yaml"
    before = bank.read_bytes()
    try:
        r = app.import_answers(f"Q: tell us about a project you are proud of\nA: {LONG}\nQ: New one?\nA: {LONG}".encode(), "bq.txt")
        assert [x["duplicate"] for x in r["items"]] == [True, False] and bank.read_bytes() == before
        with pytest.raises(ApiError, match="DOCX"):
            app.import_answers(b"", "bq.pdf")
    finally:
        app.tasks.close()


def test_linkedin_is_off_by_default():
    import yaml
    assert "linkedin" not in yaml.safe_load((ROOT / "config/settings.yaml").read_text(encoding="utf-8"))["discovery"]["sites"]


def test_star_labels_keep_the_whole_answer():
    star = f"S: The nightly numbers were wrong.\nT: Find out why.\nA: {LONG}\nR: No repeats since."
    for data, name in ((f"Q: Tell me about a time\nyou solved a problem.\n{star}".encode(), "x.txt"),
                       (docx([("", x) for x in ["Q: Tell me about a time you solved a problem.", *star.split("\n")]]), "x.docx")):
        item, = parse_file(data, name)["items"]
        assert item["question"] == "Tell me about a time you solved a problem." and item["answer"] == star
        assert any("section labels" in i for i in item["issues"])               # so it is not ticked by default


def test_star_words_after_an_answer_label_are_marked_too():
    item, = parse_file(f"Q: Why?\nA: Situation: {LONG}\nTask: Find out why.".encode(), "x.txt")["items"]
    assert item["answer"].startswith("Situation:") and any("section labels" in i for i in item["issues"])


@pytest.mark.parametrize("line", ["Q" + " " * 200_000 + "x", "Q" + " " * 4000 + "x", "A" + " " * 4000 + "x", "问" + " " * 4000 + "x",
                                  "# " + "a " * 2400 + "x", "# a" + " " * 4000 + "# x", "**a " * 1200])
def test_odd_lines_are_read_quickly(line):
    import time
    start = time.perf_counter()
    r = parse_file(f"Q: Why?\nA: {LONG}\n{line}\n".encode(), "x.md")
    assert len(r["items"]) >= 1 and time.perf_counter() - start < 1


def test_markdown_heading_keeps_a_final_sharp():
    r = parse_file(f"## Why C#? ##\n{LONG}\n## Why do you like C#\n{LONG}".encode(), "x.md")
    assert [x["question"] for x in r["items"]] == ["Why C#?", "Why do you like C#"]


def test_docx_special_characters_are_kept_and_lost_ones_are_marked():
    run = lambda x: f"<w:p><w:r>{x}</w:r></w:p>"
    q = "<w:p><w:r><w:t>Q: Why?</w:t></w:r></w:p>"
    r = parse_file(docx([], extra=q + run(f"<w:t>A: My co</w:t><w:noBreakHyphen/><w:t>op. {LONG}</w:t>")
                        + q + run(f"<w:t>A: {LONG}</w:t><w:sym w:font='Wingdings' w:char='F0E0'/>")), "x.docx")
    kept, lost = r["items"]
    assert kept["answer"].startswith("My co-op.") and kept["issues"] == []
    assert "can't be copied as text" in lost["issues"][0]


@pytest.mark.parametrize("big", ["word/document.xml", "word/styles.xml"])
def test_docx_that_unpacks_too_large_is_refused(big, monkeypatch):
    import accuratejob.docx_read as reader
    from accuratejob.resume_parse import ResumeError, extract_text
    monkeypatch.setattr(reader, "MAX_XML", 200_000)
    parts = {"word/document.xml": "<a/>", "word/styles.xml": "<a/>", big: "<a>" + " " * 400_000 + "</a>"}
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        for name, xml in parts.items():
            z.writestr(name, xml)
    assert len(buf.getvalue()) < 5000
    with pytest.raises(QAImportError, match="too large"):
        parse_file(buf.getvalue(), "x.docx")
    if big == "word/document.xml":                                 # résumés and writing samples share the reader
        with pytest.raises(ResumeError, match="too large"):
            extract_text(buf.getvalue(), "cv.docx")
