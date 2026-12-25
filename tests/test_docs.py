"""The two READMEs and the two AGENTS files say the same: same sections, commands, settings and numbers in both languages."""
import re

import pytest

from accuratejob import directory
from accuratejob.config import ROOT, Settings, load_settings
from accuratejob.local_models import RECOMMENDED


def parts(name):
    text = (ROOT / name).read_text(encoding="utf-8")
    prose = re.sub(r"```.*?```", "", text, flags=re.S)
    return text, {
        "headings": [len(h) for h in re.findall(r"(?m)^(#+) ", prose)],
        "commands": [[re.split(r"\s{2,}|\s#", line.strip())[0] for line in b.splitlines() if re.match(r"\s*(?:accuratejob|\.venv|git|cd|python|ollama)", line)]
                     for b in re.findall(r"```(?:bash|sh)\n(.*?)```", text, flags=re.S)],
        "command table": re.findall(r"(?m)^\| `accuratejob ([\w-]+)", text),
        "links": sorted(set(re.findall(r"\]\((https?://[^)]+)\)", text))),
        "tables": [len(t.strip().splitlines()) for t in re.findall(r"(?m)(?:^ *\|.*\n)+", prose)],
        "settings": sorted(set(re.findall(r"`((?:tailoring|matching|resume|nightly|tracking|embeddings|queue|ats)\.\w+)", text))),
    }


@pytest.mark.parametrize("english,chinese", [("README.md", "README.zh-CN.md"), ("AGENTS.md", "AGENTS.zh-CN.md")])
def test_both_languages_say_the_same(english, chinese):
    a, b = parts(english)[1], parts(chinese)[1]
    for what in a:
        assert a[what] == b[what], what


@pytest.mark.parametrize("name", ["README.md", "README.zh-CN.md"])
def test_what_a_public_release_has_to_say(name):
    text = parts(name)[0]
    for needed in ("PolyForm Noncommercial 1.0.0", "Qwen3 8B", "`qwen3:8b`", "ANTHROPIC_API_KEY", "OPENAI_API_KEY", "LinkedIn", "`local`"):
        assert needed in text, needed
    assert ("Quality is not guaranteed with other models" if name == "README.md" else "使用其他模型不保证生成质量") in text
    assert ("subscription is not an API key" if name == "README.md" else "订阅不等于 API key") in text
    assert re.search(rf"\b{len(directory.load())} (?:companies|家)", text), "the number of companies in the directory"
    assert not re.search(r"JobSpy|`offline`", text)
    assert "qwen3:8b" in RECOMMENDED and "Noncommercial License 1.0.0" in (ROOT / "LICENSE").read_text(encoding="utf-8")


def test_every_setting_the_readme_names_exists():
    settings: Settings = load_settings(ROOT / "config" / "settings.yaml")
    text = (ROOT / "config" / "settings.yaml").read_text(encoding="utf-8")
    for name in parts("README.md")[1]["settings"]:
        assert settings.get(name, None) is not None or re.search(rf"\b{name.split('.')[1]}\b", text), name


def test_every_command_in_the_table_exists():
    source = (ROOT / "src" / "accuratejob" / "cli.py").read_text(encoding="utf-8")
    for name in parts("README.md")[1]["command table"]:
        assert re.search(rf'add_parser\("{name}"', source), name
