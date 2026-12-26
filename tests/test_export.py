import io
import json
import zipfile
import xml.etree.ElementTree as ET

import pytest

from accuratejob.export import ExportError, export, letter_blocks, resume_blocks
from accuratejob.models import Job
from accuratejob.resume import tailor_resume
from test_ui import root

PROFILE = {
    "basics": {"first_name": "Zoé", "last_name": "Test", "email": "zoe@example.com", "city": "Toronto", "province": "ON", "github": "https://github.com/zoe/"},
    "education": [{"school": "Test U", "degree": "BSc", "major": "Physics", "graduated": "2025-06"}],
    "experience": [{"title": "Analyst", "company": "R&D <Labs>", "start": "2024-05", "end": "present",
                    "bullets": ["Wrote SQL reports", "Watered the plants", "Cleaned data in pandas", "Filed paper forms"]}],
    "projects": [{"name": "Taxi", "tech": ["Python", "XGBoost"], "bullets": ["Trained a model on 4M rows"]}],
    "skills": [["sql"], ["python"], ["obscuretool"]],
}


class Emb:
    backend = "tfidf"

    def similarity(self, q, c):
        import numpy as np
        return np.ones((len(q), len(c)))


@pytest.fixture
def package(tmp_path):
    plan = tailor_resume(Job("1", "Analyst", "Ünïcode Co", "Toronto", "", "SQL and pandas and Python"), PROFILE, Emb())
    (tmp_path / "package.json").write_text(json.dumps({"job": {"company": "Ünïcode Co"}, "resume": plan}), encoding="utf-8")
    (tmp_path / "cover_letter.md").write_text("Dear team,\n\nI like [company] & data.\n\nThanks,\nZoé", encoding="utf-8")
    return tmp_path


def docx_text(path):
    with zipfile.ZipFile(path) as z:
        for n in z.namelist():
            ET.fromstring(z.read(n))
        root = ET.fromstring(z.read("word/document.xml"))
    w = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
    return ["".join(t.text or "" for t in p.iter(w + "t")) for p in root.iter(w + "p")]


def test_resume_has_your_words_in_the_planned_order(package):
    out = export(package, PROFILE, "resume", "docx")
    text = docx_text(out["path"])
    assert out["path"].name == "Zoe_Test_Resume_Unicode_Co.docx" and not out["notices"]
    assert text[0] == "Zoé Test" and "github.com/zoe" in text[1]
    assert "Analyst, R&D <Labs>May 2024 – Present" in text
    assert text.index("Wrote SQL reports") < text.index("Trained a model on 4M rows")
    bullets = [b for b in PROFILE["experience"][0]["bullets"] if b in text]
    assert len(bullets) == 3 and "Cleaned data in pandas" in bullets          # the limit per role applies
    assert text[-1] == "SQL, Python, obscuretool"


def test_pdf_text_can_be_read(package):
    pypdf = pytest.importorskip("pypdf")
    out = export(package, PROFILE, "resume", "pdf")
    text = pypdf.PdfReader(io.BytesIO(out["path"].read_bytes())).pages[0].extract_text()
    assert out["pages"] == 1 and "Zoé Test" in text and "• Wrote SQL reports" in text.replace("•\n", "• ") and "R&D <Labs>" in text


def test_a_bullet_removed_from_the_profile_is_left_out(package):
    plan = json.loads((package / "package.json").read_text())["resume"]
    mine = {**PROFILE, "experience": [{**PROFILE["experience"][0], "bullets": ["Watered the plants", "Filed paper forms", "Cleaned data in pandas"]}]}
    blocks, notices = resume_blocks(mine, plan)
    assert ("bullet", "Wrote SQL reports") not in blocks and "1 bullet(s)" in notices[0]


def test_letter_uses_the_edited_file_and_names_open_slots(package):
    out = export(package, PROFILE, "cover_letter", "docx")
    assert "I like [company] & data." in docx_text(out["path"]) and out["notices"] == ["Still to fill in: [company]", "You edited this letter, so the earlier fact check no longer covers it"]
    assert export(package, PROFILE, "cover_letter", "pdf")["pages"] == 1
    with pytest.raises(ExportError):
        letter_blocks(PROFILE, " <!-- x --> ")


def test_a_file_you_changed_is_never_overwritten(package):
    first = export(package, PROFILE, "resume", "docx")["path"]
    assert export(package, PROFILE, "resume", "docx")["path"] == first
    first.write_bytes(b"mine")
    second = export(package, PROFILE, "resume", "docx")["path"]
    assert second.name.endswith("_2.docx") and first.read_bytes() == b"mine"


def test_refuses_what_it_cannot_do(package):
    for args in (("photo", "docx"), ("resume", "odt")):
        with pytest.raises(ExportError):
            export(package, PROFILE, *args)
    with pytest.raises(ExportError):
        export(package, PROFILE, "resume", "docx", sections=["hobbies"])
    with pytest.raises(ExportError):
        export(package, {"basics": {"first_name": "YOUR_FIRST_NAME"}}, "resume", "docx")
    with pytest.raises(ExportError, match="No font"):
        export(package, {**PROFILE, "basics": {"first_name": "\U0001F9A9"}}, "resume", "pdf")


def test_interface_exports_from_the_demo(root):
    import base64
    from accuratejob.ui.api import ApiError, App
    app = App(root, workspace="demo", probe_ollama=False)
    try:
        app.tasks.wait(app.run_pipeline({"mode": "sample", "sample": "samples/jobs.json"})["task"])
        jid = next(r["id"] for r in app.queue()["rows"] if r["tier"] == "focus")
        out = app.export_file(jid, {"kind": "resume", "format": "docx"})
        assert base64.b64decode(out["data"])[:2] == b"PK" and out["name"].startswith("Alex_Demo_Resume_") and "/export/" in out["path"]
        for bad in ("../../etc/passwd", "config/settings.yaml"):
            with pytest.raises(ApiError):
                app.reveal_export(bad)
        with pytest.raises(ApiError):
            app.export_file("nope", {"kind": "resume", "format": "docx"})
        with pytest.raises(ApiError):
            app.check_open()
    finally:
        app.tasks.close()
