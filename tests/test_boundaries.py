"""scripts/check_boundaries.py with boundaries.toml: the project keeps to its rules, and each rule finds what it is for."""
import importlib.util
import re
import subprocess
import tomllib
from types import SimpleNamespace

import pytest
from test_no_telemetry import REACHES_OUT

from accuratejob.config import ROOT


def load(name):
    spec = importlib.util.spec_from_file_location(name, ROOT / "scripts" / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


check = load("check_boundaries")
RULES = tomllib.loads((ROOT / "boundaries.toml").read_text(encoding="utf-8"))
NEW = {**RULES, "imports": [{**r, "allow": {}} for r in RULES["imports"]]}          # without the exceptions for files that aren't in a small example
SRC = "src/accuratejob/"


def found(root, rules=NEW, **files):
    for name, text in files.items():
        (root / name).parent.mkdir(parents=True, exist_ok=True)
        (root / name).write_text(text, encoding="utf-8")
    return check.problems(root, rules, sorted(files))


@pytest.mark.skipif(not (ROOT / ".git").exists(), reason="Needs Git to know which files belong to the project")
def test_the_project_keeps_to_its_rules():
    assert check.problems(ROOT, RULES) == []


@pytest.mark.parametrize("name", ["data/profile.yaml", "data/notes.txt", "data/writing_samples/mine.md", "config/mine.yaml", ".env", "output/jobs.sqlite", "reports/run.py", "reports/experiments/voice/results.json",
                                  SRC + "more.json", SRC + "reference/load.py", SRC + "ui/static/data.json", "tests/cases.csv", "tests/test_aj999.py", "tests/reviews/test_other.py", "tests/frozen_benchmark/new.py",
                                  "docs/list.csv", "scripts/data.json", "new/file.py", "notes.md"])
def test_a_file_in_the_wrong_place(tmp_path, name):
    out = found(tmp_path, **{name: ""})
    assert len(out) == 1 and out[0].startswith(f"{name}:1: [place] "), out


@pytest.mark.parametrize("rule,name,line", [
    ("network", SRC + "export.py", "import json, socket"), ("network", SRC + "export.py", "from urllib import request"), ("network", SRC + "ui/api.py", "import http.client as c"),
    ("network", SRC + "report.py", 'importlib.import_module("requests")'),
    ("interface-on-top", SRC + "report.py", "from .ui import tasks"), ("interface-on-top", SRC + "tailoring/style.py", "from ..ui.api import App"), ("interface-on-top", SRC + "db.py", "from . import ui"),
    ("checks-alone", SRC + "checks/facts.py", "from ..llm import LLMRouter"), ("checks-alone", SRC + "checks/facts.py", "from accuratejob import tailoring"),
    ("scoring-alone", SRC + "matching.py", "from .db import JobDB"), ("scoring-alone", SRC + "filters.py", "import random"),
    ("product-without-tests", SRC + "llm.py", "from fake_checker import agree"), ("product-without-tests", SRC + "nightly.py", "import dspy"),
    ("tools-without-tests", "optimize/dspy_tune.py", "import benchmark"), ("tools-without-tests", "scripts/check_app.py", "from test_ui import root"),
    ("benchmark-offline", "tests/frozen_benchmark/benchmark.py", "from accuratejob.llm import LLMRouter"),
])
def test_an_import_that_is_not_allowed(tmp_path, rule, name, line):
    """At the top of the file or inside a function, whichever way it is written."""
    for text, at in ((line, 1), (f"def f():\n    {line}\n", 2)):
        out = found(tmp_path, **{name: text})
        assert len(out) == 1 and out[0].startswith(f"{name}:{at}: [{rule}] imports "), out


def test_what_is_allowed_stays_allowed(tmp_path):
    fine = {SRC + "ats.py": "import urllib.request", SRC + "cli.py": "from .ui import server", SRC + "export.py": "from urllib.parse import quote\nfrom .uimodel import x", "tests/test_x.py": "import fake_ollama",
            SRC + "checks/facts.py": "from ..matching import x\nfrom . import relations", "scripts/release.py": "import build_app\ndef f():\n    import AppKit", "scripts/build_app.py": "import tomllib"}
    assert found(tmp_path, **fine) == []


@pytest.mark.parametrize("text", ["import yaml", "if True:\n    import yaml", "try:\n    import yaml\nexcept ImportError:\n    pass", "class A:\n    import yaml", 'yaml = __import__("yaml")',
                                  'def f(x=__import__("yaml")):\n    pass'])
def test_the_release_tools_need_nothing_installed(tmp_path, text):
    """Whatever runs when the file is loaded counts, however deep it is."""
    out = found(tmp_path, **{"scripts/release.py": text})
    assert len(out) == 1 and "[release-stdlib] imports yaml" in out[0], out


@pytest.mark.parametrize("text", ["def f():\n    if True:\n        import yaml", "async def f():\n    import yaml", "class A:\n    def f(self):\n        import yaml", 'f = lambda: __import__("yaml")'])
def test_what_a_release_tool_imports_later_is_fine(tmp_path, text):
    assert found(tmp_path, **{"scripts/release.py": text}) == []


def test_an_exception_covers_one_file_and_goes_when_it_is_not_needed(tmp_path):
    rules = {**RULES, "imports": [r for r in RULES["imports"] if r["id"] == "interface-on-top"]}
    used = {SRC + "nightly.py": "from .ui.tasks import TaskManager", SRC + "tailoring/rewriter.py": "from ..ui import catalog"}
    assert found(tmp_path, rules, **used) == []
    assert ["no longer imports" in x for x in found(tmp_path, rules, **{**used, SRC + "nightly.py": ""})] == [True]
    assert ["imports accuratejob.ui.api" in x for x in found(tmp_path, rules, **{**used, SRC + "nightly.py": used[SRC + "nightly.py"] + "\nfrom .ui.api import App"})] == [True]


@pytest.mark.parametrize("name", ["optimize/dspy_tune.py", SRC + "filters.py", "scripts/run_nightly.sh"])
def test_nothing_reads_the_frozen_cases(tmp_path, name):
    out = found(tmp_path, **{name: '# one\nX = "tests/frozen_benchmark/x"\n'})
    assert len(out) == 1 and out[0].startswith(f"{name}:2: [benchmark-unseen] ")


def test_a_published_report_is_about_the_demo_person(tmp_path):
    name = "reports/examples/report.json"
    assert "[reports-fictional]" in found(tmp_path, **{name: '{"persona": "data/*.yaml"}'})[0]
    assert found(tmp_path, **{name: (ROOT / name).read_text(encoding="utf-8")}) == []


def test_only_a_demo_run_is_published():
    run = load("run_examples")
    assert run.is_demo(SimpleNamespace(data_dir=ROOT / "samples/demo_data")) and not run.is_demo(SimpleNamespace(data_dir=ROOT / "data"))


@pytest.mark.skipif(not (ROOT / ".git").exists(), reason="Needs Git")
def test_git_leaves_personal_files_out():
    own = ["data/profile.yaml", "data/notes.txt", "data/resume/cv.txt", "data/github/x.md", "data/writing_samples/mine.md", "config/mine.yaml", "config/.backups/settings.yaml", "output/x", ".env", "reports/experiments/voice/results.json"]
    templates = ["data/new.example.yaml", "data/writing_samples/README.md", "config/settings.yaml"]
    out = subprocess.run(["git", "check-ignore", "--no-index", *own, *templates], cwd=ROOT, capture_output=True, text=True).stdout.split()
    assert out == own


def test_the_network_rule_and_the_list_of_reasons_name_the_same_files():
    rule = next(r for r in RULES["imports"] if r["id"] == "network")
    assert {f.removeprefix(SRC) for f in rule["except"]} == set(REACHES_OUT)


@pytest.mark.parametrize("name", ["docs/path-boundaries.md", "docs/path-boundaries.zh-CN.md"])
def test_the_document_has_every_rule(name):
    text = (ROOT / name).read_text(encoding="utf-8")
    assert set(re.findall(r"(?m)^\| `([a-z-]+)` \|", text)) == {r["id"] for r in [*RULES["imports"], *RULES["text"]]}
