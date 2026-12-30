"""The two READMEs and the two AGENTS files say the same: same sections, commands, settings and numbers in both languages."""
import html
import re

import pytest

from accuratejob import __version__, directory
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


@pytest.mark.parametrize("name", ["README.md", "README.zh-CN.md"])
def test_the_commands_in_boxes_run_as_written(name):
    """Without the path of the .venv a shell answers "command not found", and options of the program go before the command."""
    text = parts(name)[0]
    boxes = "\n".join(re.findall(r"```bash\n(.*?)```", text, flags=re.S))
    assert not re.findall(r"(?m)^\s*accuratejob .*", boxes) and "source .venv/bin/activate" in text
    assert not re.search(r"accuratejob [a-z][\w-]* [^`\n]*--(?:profile|config) ", text)


def test_every_command_in_the_table_exists():
    source = (ROOT / "src" / "accuratejob" / "cli.py").read_text(encoding="utf-8")
    for name in parts("README.md")[1]["command table"]:
        assert re.search(rf'add_parser\("{name}"', source), name


@pytest.mark.parametrize("name", ["CHANGELOG", "docs/network", "docs/release-notes", "docs/release-checklist", "docs/path-boundaries"])
def test_release_documents_match_in_both_languages(name):
    a, b = parts(f"{name}.md")[1], parts(f"{name}.zh-CN.md")[1]
    for what in a:
        assert a[what] == b[what], what
    for file in (f"{name}.md", f"{name}.zh-CN.md"):
        text = parts(file)[0]
        for link in re.findall(r"\]\((?!https?:)([^)#]+)", text):
            assert ((ROOT / file).parent / link).exists(), (file, link)
        for number in re.findall(r"(\d{3,}) (?:companies|家公司)", text):
            assert int(number) == len(directory.load()), file
        assert not re.search(r"accuratejob/\d", text) or f"accuratejob/{__version__} " in text, file


def test_every_site_the_program_can_ask_is_listed():
    """A new address in the code has to be explained in docs/network.md."""
    known = {"api.anthropic.com": "Anthropic", "api.openai.com": "OpenAI", "api.github.com": "GitHub", "boards-api.greenhouse.io": "Greenhouse", "job-boards.greenhouse.io": "Greenhouse", "api.smartrecruiters.com": "SmartRecruiters",
             "jobs.smartrecruiters.com": "SmartRecruiters", "danaher.wd1.myworkdayjobs.com": "Workday", "rbi.wd3.myworkdayjobs.com": "Workday", "api.ashbyhq.com": "Ashby", "apply.workable.com": "Workable", "ollama.com": "Ollama", "github.com": "GitHub",
             "huggingface.co": "Hugging Face", "modelscope.cn": "ModelScope"}
    never_asked = {"linkedin.com", "platform.openai.com", "platform.claude.com", "purl.org", "base.google.com", "schemas.openxmlformats.org", "localhost", "127.0.0.1", "www.w3.org"}
    listed = parts("docs/network.md")[0]
    for path in sorted((ROOT / "src").rglob("*.py")):
        for host in re.findall(r"https?://([a-z0-9][a-z0-9.-]*\.[a-z]{2,}|localhost)(?![\w.{])", path.read_text(encoding="utf-8")):
            if host not in never_asked and not re.search(r"(?:^|\.)example(?:\.|$)", host):
                assert host in known and known[host] in listed, f"{path.name}: {host}"


# What each public page has to say, in both languages: (English, Chinese)
SAID = {"version": ("0.2.0", "0.2.0"), "systems": ("macOS or Linux|macOS and Linux", "macOS 和 Linux|macOS 或 Linux"), "not on": ("Windows", "Windows"), "python": (r"Python 3\.12 or later", r"Python 3\.12 或更高版本"),
        "app": ("macOS 14 or later", "macOS 14 或更高版本"), "model": (r"Qwen3 4B is (?:the )?recommended|recommended model is Qwen3 4B", "推荐 Qwen3 4B"), "other models": ("without a promise about quality|Quality is not guaranteed", "不保证(?:生成)?质量"),
        "key": ("your own (?:Claude or OpenAI )?API key", "自己的 (?:Claude 或 OpenAI )?API key"), "subscription": ("subscription is not an API key", "订阅不等于 API key"), "licence": (r"PolyForm Noncommercial 1\.0\.0", r"PolyForm Noncommercial 1\.0\.0"),
        "commercial": ("[Cc]ommercial use is not allowed", "不允许商业使用"), "job sites": ("LinkedIn, Indeed|LinkedIn and Indeed", "LinkedIn、Indeed"), "where": ("AccurateJob/releases", "AccurateJob/releases"), "sums": ("SHA256SUMS", "SHA256SUMS")}


@pytest.mark.parametrize("english,chinese", [("README.md", "README.zh-CN.md"), ("docs/release-notes.md", "docs/release-notes.zh-CN.md"), ("docs/download/index.html", "docs/download/index.zh-CN.html")])
def test_the_public_pages_say_the_same_about_installing(english, chinese):
    for n, name in enumerate((english, chinese)):
        text = html.unescape((ROOT / name).read_text(encoding="utf-8"))
        plain = re.sub(r"</?(?:strong|code|a)\b[^>]*>|\*\*", "", text)
        for what, words in SAID.items():
            assert re.search(words[n], plain) or re.search(words[n], text), (name, what)
        for box in ('git clone https://github.com/NotMyFault8/AccurateJob.git\ncd AccurateJob\npython3.12 -m venv .venv\n.venv/bin/pip install -e ".[dev,ui,cloud]"\n.venv/bin/accuratejob ui --demo',
                    f"cd ~/Downloads\ngrep AccurateJob-{__version__}-macos-arm64.zip SHA256SUMS | shasum -a 256 -c"):
            assert box in text, (name, box[:30])
