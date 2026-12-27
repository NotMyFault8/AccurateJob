"""Interface backend + resume parsing: all offline (no Ollama, no network)."""

from __future__ import annotations

import io
import json
import shutil
import threading
import time
import urllib.error
import urllib.request
import zipfile
from pathlib import Path

import pytest
import yaml

from accuratejob.config import ROOT
from accuratejob.resume_parse import (ResumeError, drop_missing, extract_text, merge_into_profile, parse_resume,
                                   rule_parse, verify)
from accuratejob.ui.api import ApiError, App
from accuratejob.ui.server import make_server
from accuratejob.ui.tasks import TaskManager

RESUME = ROOT / "samples/demo_data/resume/alex_demo_resume.txt"


@pytest.fixture
def root(tmp_path: Path) -> Path:
    """Temporary project root: main workspace = a copy of the demo data; demo workspace = a copy under samples/."""
    raw = yaml.safe_load((ROOT / "samples/demo_settings.yaml").read_text(encoding="utf-8"))
    raw["routing"]["focus_min_score"] = 3  # lower the cutoff so answer editing and learning are covered too
    unparsed = shutil.ignore_patterns(".parsed")        # these tests start without parsed resumes
    shutil.copytree(ROOT / "samples/demo_data", tmp_path / "data", ignore=unparsed)
    shutil.copytree(ROOT / "samples/demo_data", tmp_path / "samples/demo_data", ignore=unparsed)
    shutil.copy(ROOT / "samples/jobs.json", tmp_path / "samples/jobs.json")
    (tmp_path / "samples/demo_settings.yaml").write_text(yaml.safe_dump(raw), encoding="utf-8")
    main = dict(raw, paths={"data_dir": "data", "output_dir": "output", "db_path": "output/jobs.sqlite"})
    (tmp_path / "config").mkdir()
    (tmp_path / "config/settings.yaml").write_text(yaml.safe_dump(main), encoding="utf-8")
    return tmp_path


@pytest.fixture
def app(root: Path):
    a = App(root, "main", probe_ollama=False)
    yield a
    a.tasks.close()


# ---------------------------------------------------------------- resume parsing
def _docx(paragraphs: list[tuple[str, bool]]) -> bytes:
    body = "".join(
        f'<w:p>{"<w:pPr><w:numPr><w:ilvl w:val=\"0\"/></w:numPr></w:pPr>" if bullet else ""}<w:r><w:t>{t}</w:t></w:r></w:p>'
        for t, bullet in paragraphs)
    xml = ('<?xml version="1.0"?><w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">'
           f"<w:body>{body}</w:body></w:document>")
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        z.writestr("word/document.xml", xml)
    return buf.getvalue()


def _pdf(lines: list[str]) -> bytes:
    """A minimal one-page text PDF (no generator library needed)."""
    esc = [l.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)") for l in lines]
    ops = "BT /F1 9 Tf 20 770 Td 11 TL " + " ".join(f"({l}) Tj T*" for l in esc) + " ET"
    objs = ["<< /Type /Catalog /Pages 2 0 R >>", "<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
            "<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Contents 4 0 R /Resources << /Font << /F1 5 0 R >> >> >>",
            f"<< /Length {len(ops)} >>\nstream\n{ops}\nendstream", "<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>"]
    out, offsets = b"%PDF-1.4\n", []
    for i, o in enumerate(objs, 1):
        offsets.append(len(out))
        out += f"{i} 0 obj\n{o}\nendobj\n".encode()
    xref = len(out)
    out += f"xref\n0 {len(objs) + 1}\n0000000000 65535 f \n".encode()
    out += b"".join(f"{o:010d} 00000 n \n".encode() for o in offsets)
    out += f"trailer << /Size {len(objs) + 1} /Root 1 0 R >>\nstartxref\n{xref}\n%%EOF".encode()
    return out


def test_rule_parse_demo_resume_is_fully_verbatim():
    text = extract_text(RESUME.read_bytes(), RESUME.name)
    res = parse_resume(RESUME.read_bytes(), RESUME.name)
    assert res["method"] == "rules" and res["summary"]["missing"] == 0
    d = res["draft"]
    assert d["basics"]["email"] == "alex.demo@example.com" and d["basics"]["city"] == "Toronto"
    assert d["experience"][0]["start"] == "2025-05" and d["experience"][0]["end"] == "2025-08"
    # bullets broken over lines are rejoined, and every bullet is found word for word in the source
    assert "Walked operations managers through delay trends in a weekly review meeting" in d["experience"][0]["bullets"]
    assert all(c["status"] == "verbatim" for c in res["checks"])
    assert "XGBoost" in d["skills"] and len(text) > 200


def test_verify_snaps_reworded_bullets_and_flags_invented_ones():
    text = RESUME.read_text(encoding="utf-8")
    draft = {"basics": {"first_name": "Alex"}, "education": [{"school": "Demo University", "graduated": "Jun 2026"}],
             "experience": [{"title": "Data Analyst Intern", "company": "Demo Logistics Co.", "start": "May 2025",
                             "end": "Aug 2025", "bullets": [
                                 "Built weekly SQL reports about shipment delays for the operations team",   # one word changed
                                 "Led a team of 5 engineers to migrate the warehouse"]}],                 # invented
             "projects": [], "skills": ["Languages: Python, SQL", "Kubernetes"]}
    d, checks = verify(draft, text)
    by = {c["path"]: c for c in checks}
    assert by["experience[0].bullets[0]"]["status"] == "snapped"
    assert d["experience"][0]["bullets"][0] == "Built weekly SQL reports on shipment delays for the operations team"
    assert by["experience[0].bullets[1]"]["status"] == "missing"
    assert d["education"][0]["graduated"] == "2026-06" and by["education[0].graduated"]["status"] == "verbatim"
    assert d["skills"] == ["Python", "SQL", "Kubernetes"] and by["skills.Kubernetes"]["status"] == "missing"
    kept = drop_missing(d, checks)
    assert len(kept["experience"][0]["bullets"]) == 1 and "Kubernetes" not in kept["skills"]


def test_model_output_with_wrong_shapes_falls_back_to_rules():
    class FakeLLM:
        def complete_json(self, *a, **k):
            return {"basics": None, "education": "oops", "projects": [],
                    "experience": [{"title": "Data Analyst Intern", "company": "Demo Logistics Co.",
                                    "bullets": "Cleaned GPS trip data in pandas and flagged bad records"}],
                    "skills": ["Python"]}
    res = parse_resume(RESUME.read_bytes(), "r.txt", FakeLLM())
    assert res["method"] == "local_model" and res["summary"]["missing"] == 0
    assert res["draft"]["basics"]["first_name"] == "Alex"            # the model missed it, the rules filled it in
    assert res["draft"]["education"][0]["school"] == "Demo University"
    assert res["draft"]["experience"][0]["bullets"] == ["Cleaned GPS trip data in pandas and flagged bad records"]


def test_extract_docx_pdf_and_rejects_bad_files():
    docx = _docx([("Alex Demo", False), ("EXPERIENCE", False), ("Data Analyst Intern | Demo Logistics Co.", False),
                  ("Built weekly SQL reports on shipment delays", True)])
    t = extract_text(docx, "r.docx")
    assert "- Built weekly SQL reports on shipment delays" in t
    pytest.importorskip("pypdf")
    pdf = extract_text(_pdf(["Alex Demo", "alex.demo@example.com", "Built weekly SQL reports on shipment delays"]), "r.pdf")
    assert "alex.demo@example.com" in pdf and "shipment delays" in pdf
    with pytest.raises(ResumeError):
        extract_text(b"x", "r.exe")
    with pytest.raises(ResumeError):
        extract_text(b"too short", "r.txt")


def test_merge_keeps_rule_fields_and_existing_basics():
    profile = {"basics": {"first_name": "Existing", "email": "you@example.com"},
               "work_authorization": {"canada": "pgwp"}, "skills": [["sql", "postgresql"]]}
    draft = rule_parse(RESUME.read_text(encoding="utf-8"))
    out = merge_into_profile(profile, draft)
    assert out["basics"]["first_name"] == "Existing"                 # filled-in values aren't overwritten
    assert out["basics"]["email"] == "alex.demo@example.com"         # placeholder values are replaced
    assert out["work_authorization"] == {"canada": "pgwp"}
    assert ["sql", "postgresql"] in out["skills"] and ["Python"] in out["skills"]       # the resume's spelling is kept
    assert sum("sql" in g for g in out["skills"]) == 1               # existing alias groups aren't repeated


# ---------------------------------------------------------------- background tasks
def test_task_manager_logs_per_thread_and_exclusive():
    import logging
    tm = TaskManager()
    gate = threading.Event()

    def slow(task):
        logging.getLogger("accuratejob.test").info("hello from %s", task.id)
        gate.wait(5)
        return 42
    t = tm.submit("run", "slow", slow)
    with pytest.raises(RuntimeError):
        tm.submit("discover", "second", lambda task: 1)
    other = tm.submit("resume", "not exclusive", lambda task: "ok")    # non-exclusive tasks may run in parallel
    assert tm.wait(other.id, 5).result == "ok"
    gate.set()
    done = tm.wait(t.id, 5)
    assert done.status == "done" and done.result == 42
    assert any("hello from" in l for l in done.logs) and not any("hello from" in l for l in other.logs)
    failed = tm.wait(tm.submit("run", "boom", lambda task: 1 / 0).id, 5)
    assert failed.status == "failed" and "ZeroDivisionError" in failed.error
    assert any("Traceback" in l for l in failed.logs)                   # a bug keeps its traceback
    tm.close()


def test_explained_failures_have_no_traceback_and_tasks_stay_in_their_workspace(app: App):
    from accuratejob.ui.tasks import TaskFailed

    def bad(task):
        raise TaskFailed("No jobs imported: example.com/job is not a job page")
    t = app.tasks.wait(app.tasks.submit("run", "import", bad).id, 5)
    assert t.status == "failed" and t.error == "No jobs imported: example.com/job is not a job page"
    assert not any("Traceback" in l for l in t.logs)
    assert [x["id"] for x in app.tasks.list("main")] == [t.id] and app.overview()["tasks"][0]["id"] == t.id
    app.set_workspace("demo")
    assert app.tasks.list("demo") == [] and app.overview()["tasks"] == []
    assert len(app.tasks.list()) == 1                                    # nothing is lost, only shown where it ran


def test_link_import_names_the_line_that_is_not_a_link(app: App):
    with pytest.raises(ApiError, match=r"Line 2 is not a job link .*: www\.example\.com/jobs/1"):
        app.run_pipeline({"mode": "urls", "urls": "https://example.com/jobs/9\nwww.example.com/jobs/1\n\nnot a link"})
    with pytest.raises(ApiError, match="1 more lines like this"):
        app.run_pipeline({"mode": "urls", "urls": "https://example.com/jobs/9\nwww.example.com/jobs/1\n\nnot a link"})


# ---------------------------------------------------------------- API
def test_answers_roundtrip_validation_and_backup(app: App, root: Path):
    data = app.answers()
    assert not data["is_example"] and data["answers"] and set(data["types"]) >= {"why_role", "cover_letter"}
    items = [{k: v for k, v in a.items() if not k.startswith("_")} for a in data["answers"]]
    items.append({"id": "why_company_new", "question": "Why us?", "question_type": "why_company",
                  "approved": True, "answer": "I like teams that write things down."})
    r = app.save_answers({"answers": items})
    assert r["saved"] == len(items) and r["backup"] and (root / r["backup"]).exists()
    again = app.answers()
    assert again["coverage"]["why_company"] >= 1
    assert any(a["id"] == "why_company_new" and a["approved"] for a in again["answers"])
    with pytest.raises(ApiError):
        app.save_answers({"answers": items + [dict(items[0])]})                       # duplicate id
    with pytest.raises(ApiError):
        app.save_answers({"answers": [{"id": "x y!", "question_type": "why_role", "answer": "a"}]})
    with pytest.raises(ApiError):
        app.save_answers({"answers": [{"id": "ok_id", "question_type": "nonsense", "answer": "a"}]})


def test_analyze_answer_flags_unsupported_numbers_and_cliches(app: App):
    r = app.analyze_answer({"text": "I am passionate about data. I improved revenue by 47% at my last job.",
                            "question_type": "why_role"})
    msgs = " ".join(h["msg"] for h in r["hints"])
    assert "47%" in msgs and "passionate about" in msgs and "Short" in msgs
    assert sum("passionate about" in h["msg"] for h in r["hints"]) == 1
    ok = app.analyze_answer({"text": "Trained an XGBoost rental model on about 2 million bike rentals.",
                             "question_type": "project"})
    assert not [h for h in ok["hints"] if h["level"] == "error"]


def test_demo_workspace_is_read_only(root: Path):
    a = App(root, "demo", probe_ollama=False)
    before = (root / "samples/demo_data/answer_bank.yaml").read_text(encoding="utf-8")
    for call in (lambda: a.save_answers({"answers": []}), lambda: a.save_profile({"profile": {}}),
                 lambda: a.save_stories({"stories": []}), lambda: a.save_config("a: 1"), lambda: a.init_personal()):
        with pytest.raises(ApiError) as e:
            call()
        assert e.value.status == 403
    assert (root / "samples/demo_data/answer_bank.yaml").read_text(encoding="utf-8") == before
    r = a.parse_resume(RESUME.read_bytes(), "alex.txt", mode="rules")              # parsing is allowed, but the file isn't saved
    t = a.tasks.wait(r["task"], 10)
    assert t.status == "done" and not (root / "samples/demo_data/resume/alex.txt").exists()
    a.tasks.close()


def test_resume_upload_task_saves_file_and_merged_draft(app: App, root: Path):
    r = app.parse_resume(RESUME.read_bytes(), "../../evil name.txt", mode="rules")
    t = app.tasks.wait(r["task"], 10)
    assert t.status == "done", t.error
    assert (root / "data/resume/evil name.txt").exists() and not (root / "evil name.txt").exists()
    merged = t.result["merged"]
    assert merged["experience"][0]["company"] == "Demo Logistics Co."
    assert "work_authorization" in merged                                     # rule fields are kept
    saved = app.save_profile({"profile": merged})
    assert saved["backup"] and app.profile()["profile"]["experience"][0]["start"] == "2025-05"
    with pytest.raises(ApiError):
        app.parse_resume(b"\x00\x01", "x.exe")


def test_config_save_is_validated(app: App, root: Path):
    path = root / "config/settings.yaml"
    before = path.read_text(encoding="utf-8")
    with pytest.raises(ApiError):
        app.save_config("matching:\n  weights: {skills: 0, semantic: 0, llm: 1}\n")
    with pytest.raises(ApiError):
        app.save_config("a: [unclosed\n")
    assert path.read_text(encoding="utf-8") == before
    r = app.save_config(before.replace("min_retention: 0.7", "min_retention: 0.75"))
    assert r["backup"] and "0.75" in path.read_text(encoding="utf-8")


def test_file_reader_and_package_paths_are_guarded(app: App, root: Path):
    for bad in ("../../etc/passwd", "data/profile.yaml", "config/settings.yaml", ".env"):
        with pytest.raises(ApiError):
            app.read_file(bad)
    with pytest.raises(ApiError):
        app.delete_writing("../profile.yaml")


def test_menu_shows_the_name_from_the_profile(app: App, root: Path):
    assert app.workspace_info()["person"] == "Alex Demo"
    profile = root / "data/profile.yaml"
    for text, name in (("basics: {first_name: YOUR_FIRST_NAME, last_name: YOUR_LAST_NAME}", ""), ("basics: {first_name: Kim}", "Kim"), ("basics: [", ""), ("- x", "")):
        profile.write_text(text, encoding="utf-8")
        app._person_seen = (None, "")
        assert app.workspace_info()["person"] == name
    profile.unlink()
    assert app.workspace_info()["person"] == ""


def test_pipeline_task_feeds_every_page(app: App, root: Path):
    r = app.run_pipeline({"mode": "sample", "sample": "samples/jobs.json", "allow_sample": True})
    t = app.tasks.wait(r["task"], 120)
    assert t.status == "done", t.error + "\n".join(t.logs[-5:])
    assert t.result["tailored"] >= 1 and any("Model" in l for l in t.logs)
    with pytest.raises(ApiError):
        app.run_pipeline({"mode": "sample", "sample": "../config/settings.yaml"})
    ov = app.overview()
    assert ov["funnel"][0]["n"] == t.result["new"] and ov["queue"] >= 1
    charts = app.analysis()                        # the charts show the same numbers as the database, the funnel and each job page
    assert [(r["stage"], r["n"]) for r in charts["stages"]] == [(r["stage"], r["n"]) for r in ov["funnel"]]
    assert charts["scored"] == sum(r["n"] for r in charts["scores"]) > 0
    for group in charts["scores"]:
        for j in group["jobs"]:
            full = app.job(j["id"])
            assert full["score"] == group["score"]
            assert sum(p["value"] * p["share"] for p in full["score_parts"]) == pytest.approx(full["raw_score"], abs=0.002)
    arch = app.architecture()
    assert {s["id"] for s in arch["stages"]} >= {"discover", "ats", "bronze", "dedupe", "score", "tailor", "checks", "queue"}
    assert all(a in {s["id"] for s in arch["stages"]} for e in arch["edges"] for a in e)
    jobs = app.jobs()["jobs"]
    assert any(j["status"] == "filtered_out" and j["filter"] for j in jobs)
    q = app.queue()["rows"]
    detail = app.job(q[0]["id"])
    assert {"python", "sql"} <= set(q[0]["skills"])          # shown on the job card, read from the stored match
    assert q[0]["tier"] == detail["package"]["meta"]["route"]["tier"] == "focus"
    assert "resume_file" in q[0] and detail["package"]["meta"]["route"]["channel"]["auto_submit"] is False
    assert detail["package"]["files"]["answers.md"] and detail["observations"]
    assert detail["package"]["meta"]["answers"][0]["metrics"]
    runs = app.bronze_runs()
    assert runs and app.bronze_run(runs[0]["run_id"])["jobs"]
    # answers.md: editing the text is fine, breaking the question structure is rejected
    text = detail["package"]["files"]["answers.md"]
    app.save_package_file(q[0]["id"], "answers.md", text.replace("I ", "I really ", 1))
    with pytest.raises(ApiError):
        app.save_package_file(q[0]["id"], "answers.md", "# nothing")
    with pytest.raises(ApiError):
        app.save_package_file(q[0]["id"], "package.json", "{}")
    app.set_status(q[0]["id"], "applied")
    assert app.status_counts(app.settings())["applied"] == 1


# ---------------------------------------------------------------- HTTP layer
def _http(port, path, token=None, body=None, raw=None, host=None, method=None):
    data = raw if raw is not None else (json.dumps(body).encode() if body is not None else None)
    req = urllib.request.Request(f"http://127.0.0.1:{port}{path}", data=data, method=method)
    if token:
        req.add_header("X-AccurateJob-Token", token)
    if host:
        req.add_header("Host", host)
    try:
        with urllib.request.urlopen(req, timeout=20) as r:
            return r.status, r.headers, r.read()
    except urllib.error.HTTPError as e:
        return e.code, e.headers, e.read()


def test_http_server_token_host_and_static(app: App):
    server, token = make_server(app, 0)
    port = server.server_address[1]
    threading.Thread(target=server.serve_forever, daemon=True).start()
    try:
        st, headers, body = _http(port, "/")
        assert st == 200 and token.encode() in body and "frame-ancestors 'none'" in headers["Content-Security-Policy"]
        assert _http(port, "/app.js")[0] == 200
        assert _http(port, "/../api.py")[0] == 404
        assert _http(port, "/api/overview")[0] == 403                               # no token
        assert _http(port, "/api/overview", token="wrong")[0] == 403
        assert _http(port, "/api/overview", token=token, host=f"evil.test:{port}")[0] == 421
        st, _, body = _http(port, "/api/overview", token=token)
        assert st == 200 and "checklist" in json.loads(body)
        assert _http(port, "/api/nope", token=token)[0] == 404
        st, _, body = _http(port, "/api/resume/parse?filename=r.txt&mode=rules", token=token, raw=RESUME.read_bytes())
        task = json.loads(body)["task"]
        assert app.tasks.wait(task, 10).status == "done"
        st, _, body = _http(port, f"/api/tasks/{task}?since=0", token=token)
        assert json.loads(body)["result"]["summary"]["missing"] == 0
        st, _, body = _http(port, "/api/answers", token=token, body={"answers": "nope"})
        assert st == 400 and "list" in json.loads(body)["error"]
    finally:
        server.shutdown()
        server.server_close()


def test_unverified_resume_fields_and_blank_bullets():
    from accuratejob.resume_parse import _sanitize
    raw = _sanitize({"basics": {"first_name": "Sam", "city": "Paris", "extra": "invented"},
                     "education": [{"school": "Fake University"}],
                     "experience": [{"company": "Acme", "end": "present", "salary": "invented",
                                     "bullets": [" ", "Managed nine teams", "Presented reports"]}]})
    draft, checks = verify(raw, "Sam\nAcme\nPresented reports")
    clean = drop_missing(draft, checks)
    assert clean["basics"] == {"first_name": "Sam"}
    assert clean["education"] == [{}]
    assert clean["experience"] == [{"company": "Acme", "bullets": ["Presented reports"]}]


def test_demo_rejects_status_and_material_changes(app):
    app.set_workspace("demo")
    for fn in (lambda: app.set_status("x", "applied"), lambda: app.save_package_file("x", "answers.md", "")):
        with pytest.raises(ApiError) as err:
            fn()
        assert err.value.status == 403


def test_revision_after_bank_save_and_header_integrity(app):
    task = app.tasks.wait(app.run_pipeline({"allow_sample": True})["task"])
    assert task.status == "done"
    jid = app.queue()["rows"][0]["id"]
    files = app.job(jid)["package"]["files"]
    for key in ("## Q: ", "type: ", "base: "):
        with pytest.raises(ApiError):
            app.save_package_file(jid, "answers.md", files["answers.md"].replace(key, key + "changed", 1))
    app.save_package_file(jid, "cover_letter.md", "First approved revision")
    assert app.learn(jid)["result"]["added_to_bank"] == 1
    app.save_answers(app.answers())
    app.save_package_file(jid, "cover_letter.md", "Second approved revision")
    assert app.learn(jid)["result"]["edited_by_you"] == 1
    learned = [a for a in app.answers()["answers"] if a.get("learned_job_id") == jid]
    assert len(learned) == 1 and learned[0]["answer"].strip() == "Second approved revision"


@pytest.mark.parametrize('other', [{}, {'include_internships': False}])
@pytest.mark.parametrize('filters_text', [
    'filters: # keep limits\n  max_years_required: 3\n',
    'filters: {max_years_required: 3}\n',
    'filters: {max_years_required: 3,}\n',
    'filters: {}\n',
    'filters: # defaults\n',
    '',
    '"filters":\n  max_years_required: 3\n  include_internships: off # keep comment\n',
    'filters:\n  max_years_required: 3\n  include_internships: on\n',
])
def test_internship_toggle_preserves_existing_filters(app, filters_text, other):
    path = app.root / 'config/settings.yaml'
    original = yaml.safe_load(path.read_text())
    original.pop('filters', None)
    original['other'] = other
    path.write_text(yaml.safe_dump(original) + filters_text)
    before = yaml.safe_load(path.read_text())
    for enabled in (True, False):
        app.set_internships({'enabled': enabled})
        expected = dict(before)
        expected['filters'] = dict(before.get('filters') or {}, include_internships=enabled)
        assert yaml.safe_load(path.read_text()) == expected
        for line in filters_text.splitlines():
            if '#' in line:
                assert line[line.index('#'):] in path.read_text()


@pytest.mark.parametrize("part", [
    {"projects": [{"name": "Trip times", "tech": ["Python"], "bullets": ["Built a model that predicts taxi trip times"]}]},
    {"skills": [["Python"], ["SQL"]]},
    {"education": [{"school": "University of Toronto", "degree": "BSc"}]},
    {"experience": [{"title": "Analyst", "company": "Pinebrook", "bullets": ["Built a weekly report"]}]},
])
def test_a_resume_without_work_experience_gets_through_the_first_steps(app: App, part):
    def done():
        return next(c for c in app.overview()["checklist"] if c["id"] == "resume")["done"]
    shutil.copy(ROOT / "data/profile.example.yaml", app.root / "data/profile.example.yaml")
    (app.root / "data/profile.yaml").unlink(missing_ok=True)
    assert not done()                                        # the example isn't somebody's resume
    basics = {"first_name": "Riley", "last_name": "Sample"}
    app.save_profile({"profile": {"basics": basics}})
    assert not done()
    app.save_profile({"profile": {"basics": basics, **part}})
    assert done()
