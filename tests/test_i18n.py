"""Interface language (ui/static/i18n.js + i18n.zh.js): English is the source and the default, Chinese is a table.

The translation logic runs in Node, or in JXA, the JavaScript that ships with macOS (skipped where neither is installed).
"""
import ast
import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
STATIC = ROOT / "src/accuratejob/ui/static"
HAN = re.compile(r"[\u4e00-\u9fff]")


def _table() -> dict[str, str]:
    src = (STATIC / "i18n.zh.js").read_text(encoding="utf-8")
    return {json.loads(f'"{k}"'): json.loads(f'"{v}"')
            for k, v in re.findall(r'^\s+"((?:[^"\\]|\\.)*)":\s*"((?:[^"\\]|\\.)*)",?\s*$', src, re.M)}


def test_table_is_complete_and_consistent():
    src, table = (STATIC / "i18n.zh.js").read_text(encoding="utf-8"), _table()
    rows = [x for x in src.splitlines() if re.match(r'\s+"', x)]
    assert len(rows) == len(table) > 1000, "duplicate key, or a row the parser can't read"
    bad = [k for k, v in table.items() if HAN.search(k) or k.count("{}") != v.count("{}")]
    assert not bad, bad


def test_source_is_in_english():
    """Chinese stays only where the program has to recognize Chinese text, and in the translation table."""
    allowed = {"src/accuratejob/resume_parse.py", "src/accuratejob/learn.py", "src/accuratejob/directory.py", "src/accuratejob/qa_import.py",
               "src/accuratejob/negation.py", "src/accuratejob/filters.py", "scripts/release.py",
               "src/accuratejob/ui/static/i18n.zh.js", "src/accuratejob/ui/static/i18n.js",
               "src/accuratejob/ui/static/index.html"}
    files = [p for d in ("src", "scripts", "optimize", "config") for p in (ROOT / d).rglob("*")
             if p.suffix in {".py", ".js", ".css", ".html", ".yaml", ".sh", ".command"} and "egg-info" not in str(p)]
    assert len(files) > 40
    found = [str(p.relative_to(ROOT)) for p in files if HAN.search(p.read_text(encoding="utf-8"))]
    assert set(found) <= allowed, sorted(set(found) - allowed)


# ---------------------------------------------------------------- running i18n.js
def _run(tmp_path, texts: list[str], lang: str | None) -> dict:
    script = tmp_path / "t.js"
    body = """
var window = {}; var localStorage = { getItem: () => %s, setItem: () => {} };
var document = { documentElement: {}, getElementById: () => null, body: null, title: "", addEventListener: () => {} };
var NodeFilter = {}; function MutationObserver() { this.observe = () => {}; this.disconnect = () => {}; }
window.confirm = () => true; window.alert = () => {}; window.prompt = () => "";
eval(read('%s')); eval(read('%s'));
var result = JSON.stringify({ lang: document.documentElement.lang, out: %s.map(window.tr) });
""" % (json.dumps(lang), STATIC / "i18n.zh.js", STATIC / "i18n.js", json.dumps(texts, ensure_ascii=False))
    if shutil.which("node"):
        script.write_text("const read = (p) => require('fs').readFileSync(p, 'utf8');" + body + "process.stdout.write(result);", encoding="utf-8")
        command = ["node", str(script)]
    else:
        script.write_text("ObjC.import('Foundation');\nconst read = (p) => $.NSString.stringWithContentsOfFileEncodingError(p, "
                          "$.NSUTF8StringEncoding, null).js;" + body + "result;", encoding="utf-8")
        command = ["osascript", "-l", "JavaScript", str(script)]
    out = subprocess.run(command, capture_output=True, text=True, encoding="utf-8", timeout=60)
    assert out.returncode == 0, out.stderr
    return json.loads(out.stdout)


needs_js = pytest.mark.skipif(not (shutil.which("node") or shutil.which("osascript")), reason="needs Node or macOS JXA to run JavaScript")


def _ui_strings() -> set[str]:
    """Texts in app.js that reach the page: string arguments with a capital letter and a space, outside of code."""
    src = re.sub(r"^\s*//.*$", "", (STATIC / "app.js").read_text(encoding="utf-8"), flags=re.M)
    found = set()
    for a, b in re.findall(r'"((?:[^"\\\n]|\\.)*)"|`((?:[^`\\]|\\.)*)`', src):
        x = re.sub(r"\$\{(?:[^{}]|\{[^{}]*\})*\}", "{}", a or b).replace("\\n", "\n").replace('\\"', '"').strip()
        if (re.match(r"[A-Z][a-z]+ [a-z]+", x) or re.fullmatch(r"[A-Z][a-z]+(?: \{\})?", x)) and not re.search(r"[<>]", x):
            found.add(x)
    return found


@needs_js
def test_every_ui_text_has_a_chinese_version(tmp_path):
    texts = sorted(_ui_strings())
    assert len(texts) > 200
    got = _run(tmp_path, [t.replace("{}", "7") for t in texts], "zh")["out"]
    missing = [t for t, g in zip(texts, got) if not HAN.search(g)]
    assert not missing, "\n".join(missing)


def _backend_messages() -> set[str]:
    """Messages the interface shows: errors, warnings, problems, plan lines and report text."""
    out = set()
    shown = ["ui/api.py", "ui/tasks.py", "ui/server.py", "ui/catalog.py", "routing.py", "filters.py", "report.py", "resume.py",
             "qa_import.py", "docx_read.py", "resume_parse.py", "github_import.py", "pipeline.py", "learn.py", "ats.py", "discovery.py", "matching.py",
             "profile_rules.py", "checks/__init__.py", "checks/grounding.py", "tailoring/__init__.py", "checks/facts.py", "tailoring/rewriter.py", "tailoring/letters.py", "tailoring/voice.py"]
    for name in shown:
        tree = ast.parse((STATIC.parents[1] / name).read_text(encoding="utf-8"))
        skip = {id(n.value) for n in ast.walk(tree) if isinstance(n, ast.Expr) and isinstance(n.value, ast.Constant)}
        skip |= {id(v) for n in ast.walk(tree) if isinstance(n, ast.JoinedStr) for v in n.values}
        for n in ast.walk(tree):
            if id(n) in skip:
                continue
            if isinstance(n, ast.JoinedStr):
                text = "".join(v.value if isinstance(v, ast.Constant) else "{}" for v in n.values)
            elif isinstance(n, ast.Constant) and isinstance(n.value, str):
                text = n.value
            else:
                continue
            for part in re.split(r"\n|\*\*|`|\|", text) if len(text) < 400 else []:
                part = re.sub(r"^\s*(?:#+ |> |- (?:\[ \] )?)", "", part).strip()
                if re.match(r"[A-Z][a-z]+ [a-z]+ [a-z]", part):
                    out.add(part)
    return out


# Text that never appears in the interface in the current language: model prompts, terminal output, files on disk
NOT_SHOWN = (
    # model prompts
    "Add or adapt", "Answer directly", "Avoid unrelated", "Continue after", "Expand this", "For this passage", "From the job", "Give one",
    "Give up", "Include one short", "It failed", "Keep length", "Lead with", "Move from", "Never invent", "Return only", "Shorten to",
    "Treat the", "Use an observed", "Use neutral", "Use one", "You verify", "Paraphrase the posting in", "Please accept this",
    "Your mission truly", "Aim for", "Shown by evidence",
    # application questions and answers stay in English, the language of the application
    "Describe ", "Tell us", "What ", "Why ", "Is there anything",
    # the queue's README.md, which is only a file on disk
    "Full version in [resume.md]", "How to apply ·", "Jobs already handled", "No materials yet", "Possible earlier duplicate",
    "The closer to 1", "The rules can't tell", "Untiered or older", "Open the apply link",
)


@needs_js
def test_backend_messages_have_a_chinese_version(tmp_path):
    texts = sorted(x for x in _backend_messages() if not x.startswith(NOT_SHOWN))
    assert len(texts) > 120
    # "Label:" is shown alone before bold text, or has a value joined on
    got = _run(tmp_path, [t.replace("{}", "7") + end for t in texts for end in ("", " y")], "zh")["out"]
    missing = [t for i, t in enumerate(texts) if not HAN.search(got[2 * i] + (got[2 * i + 1] if t.endswith(":") else ""))]
    assert not missing, "\n".join(missing)


@needs_js
def test_english_is_the_default(tmp_path):
    assert _run(tmp_path, ["Stop"], None) == {"lang": "en", "out": ["Stop"]}
    assert _run(tmp_path, ["Stop"], "zh") == {"lang": "zh-CN", "out": ["停止"]}


@needs_js
def test_chinese_rules(tmp_path):
    cases = {
        "  Stop  ": "  停止  ",                                          # surrounding spaces stay
        "Filtered: 4": "已过滤: 4",
        "Title has an excluded word: senior; Requires 7+ years (limit 3)": "标题含排除词：senior；要求 7+ 年经验（上限 3）",
        "Before you apply: Application page not read; can't tell whether sign-in or a CAPTCHA is needed":
            "投递前注意：" + _table()["Application page not read; can't tell whether sign-in or a CAPTCHA is needed"],
        # two table texts that each contain "; ", joined with "; "
        "Checking the facts took too long, so only what your own words prove was kept; No job-specific detail beyond the base answer; please check by hand":
            "事实核查用时过长，所以只保留了你的原文能证明的内容；未找到区别于底稿的岗位细节，请人工核对",
        "Skill order: pandas, sql, machine learning, scikit-learn": "技能排序：pandas, sql, machine learning, scikit-learn",
        "Ran the old export by hand every Monday  <!-- Over the bullet limit · 0.15 -->": "Ran the old export by hand every Monday  <!-- 超出条数上限 · 0.15 -->",
        "I wrote weekly SQL reports.": "I wrote weekly SQL reports.",     # your text isn't in the table, so it stays as written
        "x" * 500: "x" * 500,
    }
    assert dict(zip(cases, _run(tmp_path, list(cases), "zh")["out"])) == cases


@needs_js
def test_your_own_text_is_not_translated(tmp_path):
    same = ["Run monthly reports", "Score tracking for a league", "Save time on weekly audits", "Model rental demand by hour", "Posted rates to the ledger",
            "Built a dashboard for 3 teams"]
    assert _run(tmp_path, same, "zh")["out"] == same
    cases = {"Role “Run {} jobs” has no dates": "经历「Run {} jobs」没有日期", "Merge into “Run monthly reports”": "并进“Run monthly reports”",
             "Run weekly ETL jobs  <!-- originally #2 · 0.75 -->": "Run weekly ETL jobs  <!-- 原第 2 条 · 0.75 -->",
             "Tips for “Stop”": "写“停止”的提示", "Run accuratejob": "运行 accuratejob"}
    assert dict(zip(cases, _run(tmp_path, list(cases), "zh")["out"])) == cases


def test_user_and_job_text_is_kept_out_of_the_translation():
    """Every place that shows a name, title or sentence from you or a posting is marked no-i18n."""
    app = (STATIC / "app.js").read_text(encoding="utf-8")
    for field in ("x.title || x.id", "a.question || a.id", "st.description", "c.value", "c.model_text", "r.requirement", "item.bullets[i]",
                  "`${j.company} · ${j.title}`", "f.preview", "r.description", "plan.highlights", "x.label"):
        uses = [m.start() for m in re.finditer(re.escape(field), app)]
        assert any(re.search(r"raw\(|RAW|no-i18n", app[max(0, i - 60):i + 60]) for i in uses), field


def test_joined_text_has_its_spaces():
    """"Label:" + value and "text" + "(note)" need the space written out."""
    app = (STATIC / "app.js").read_text(encoding="utf-8")
    assert not re.findall(r"""[A-Za-z][:,;](?:\$\{|["`] \+)[^\n]{0,40}""", re.sub(r"https?:\S+", "", app))
    assert not re.findall(r"""\+ \(?[^"`\n]{0,40}["`]\([a-z][^\n]{0,40}""", app)


@needs_js
def test_records_from_chinese_versions_show_in_english(tmp_path):
    cases = {
        "需人工确认": "Needs your confirmation",                           # package.json: derived_fields
        "不写": "None",                                                    # package.json: letter_state
        "没有 Cover Letter 栏": "No cover letter field",
        "3 分钟前": "3 min ago",
        "标题含排除词：senior；要求 7+ 年经验（上限 3）": "Title has an excluded word: senior; Requires 7+ years (limit 3)",
        "Alex Demo 写的原话": "Alex Demo 写的原话",
        "x" * 500 + "中": "x" * 500 + "中",
    }
    assert dict(zip(cases, _run(tmp_path, list(cases), None)["out"])) == cases


@needs_js
def test_the_descriptions_of_the_profiles_have_a_chinese_version(tmp_path):
    from accuratejob.model_profiles import BUILTIN
    texts = [p["description"] for p in BUILTIN.values()]
    assert [t for t, zh in zip(texts, _run(tmp_path, texts, "zh")["out"]) if not HAN.search(zh)] == []


@needs_js
def test_the_progress_of_a_run_has_a_chinese_version(tmp_path):
    lines = [f"12:00:01 INFO    accuratejob.pipeline \u00b7 {what} job 2 of 6: Data Analyst \u00b7 Maple Freight" for what in ("Scoring", "Preparing")]
    for got in _run(tmp_path, lines, "zh")["out"]:
        assert HAN.search(got) and "Data Analyst \u00b7 Maple Freight" in got and " of " not in got


@needs_js
def test_model_notices_have_a_chinese_version(tmp_path):
    from accuratejob.model_profiles import cloud_failure_notice
    failed = cloud_failure_notice(["AuthenticationError 401", "incomplete reply (max_tokens)"])
    partial = ("Partly without a model: your style profile stays on this computer, so without a local model the drafts are your own text; "
               "the anthropic package isn't installed, so Claude wrote nothing.")
    offline = ("No model was used: scores come from rules and the materials are your own text, unchanged. The local model qwen3:8b isn't reachable "
               "and the anthropic package isn't installed. Set up a local model under System → Local model, or run accuratejob setup-model, then run again.")
    away = offline.replace("isn't reachable", "doesn't run on this computer, so nothing was sent to it", 1)
    part_away = ("Partly without a model: the local model doesn't run on this computer, so nothing was sent to it, and scoring and fact checks used rules; "
                 "the anthropic package isn't installed, so Claude wrote nothing.")
    got = _run(tmp_path, [failed, partial + "\n" + failed, offline, away, part_away], "zh")["out"]
    assert got[0] == "Claude 调用失败 2 次（回复不完整（max_tokens））。这些草稿改由本地模型写，或保留了你的原文。"
    assert got[1].endswith("\n" + got[0]) and "style profile" not in got[1] and "package" not in got[1]
    assert "package" not in got[2] and HAN.search(got[2])
    assert all("不在这台电脑上运行" in x and "computer" not in x and "package" not in x for x in got[3:])


@needs_js
def test_the_progress_of_reading_companies_is_translated(tmp_path):
    out = _run(tmp_path, ["12:00:01 INFO    accuratejob.ats \u00b7 Reading the career pages of 397 companies, about 47 minutes", "12:00:01 INFO    accuratejob.ats \u00b7 Read 20 of 397 companies"], "zh")["out"]
    assert "正在读取 397 家公司的招聘页，大约需要 47 分钟" in out[0] and "已读取 20 家，共 397 家公司" in out[1]
