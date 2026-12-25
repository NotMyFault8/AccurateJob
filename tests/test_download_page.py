"""docs/download: a static page in two languages that says the same as the README and asks visitors for nothing."""
import hashlib
import re
import shutil
import subprocess
from html.parser import HTMLParser

import pytest

from accuratejob import __version__, directory
from accuratejob.config import ROOT

PAGES = {"en": ("index.html", "README.md"), "zh-CN": ("index.zh-CN.html", "README.zh-CN.md")}
GITHUB = "https://github.com/NotMyFault8/AccurateJob"


class Page(HTMLParser):
    def __init__(self, name):
        super().__init__()
        self.path = ROOT / "docs" / "download" / name
        self.source = self.path.read_text(encoding="utf-8")
        self.tags, self.code, self.words, self.inside = [], [], [], []
        self.feed(self.source)
        self.text = "".join(self.words)

    def handle_starttag(self, tag, attrs):
        self.tags.append((tag, dict(attrs)))
        if tag not in ("meta", "img", "link", "br"):
            self.inside.append(tag)
        if tag == "code":
            self.code.append("")

    def handle_endtag(self, tag):
        assert self.inside.pop() == tag, tag

    def handle_data(self, data):
        if "code" in self.inside:
            self.code[-1] += data
        if "style" not in self.inside:
            self.words.append(data)


@pytest.fixture(params=PAGES)
def page(request):
    found = Page(PAGES[request.param][0])
    found.lang, found.readme = request.param, (ROOT / PAGES[request.param][1]).read_text(encoding="utf-8")
    return found


def test_the_page_collects_nothing_and_loads_nothing_from_elsewhere(page):
    names = {tag for tag, _ in page.tags}
    assert not names & {"script", "form", "input", "button", "iframe", "link", "object", "embed", "video", "audio", "base", "textarea"}
    assert not re.search(r"url\(|@import|\bon\w+=|javascript:", page.source)
    policy = next(a["content"] for t, a in page.tags if a.get("http-equiv") == "Content-Security-Policy")
    assert "default-src 'none'" in policy and "http" not in policy and "script" not in policy and "form-action 'none'" in policy
    for _, a in page.tags:
        assert "ping" not in a and not re.match(r"(?:https?:)?//", a.get("src", ""))


def test_its_facts_are_those_of_the_readme(page):
    companies = re.findall(r"(\d+) (?:companies|家公司)", page.text)
    assert companies == [str(len(directory.load()))] and re.search(rf"\b{companies[0]} (?:companies|家)", page.readme)
    for fact in ("macOS 14", "Python 3.12", "PolyForm Noncommercial 1.0.0", "Qwen3 8B", "Windows"):
        assert fact in page.text and fact in page.readme, fact
    assert re.search(r"```bash\n(git clone .*?)\n```", page.readme, re.S).group(1) in page.code
    assert set(re.findall(r"\d+\.\d+\.\d+", page.text)) == {__version__, "1.0.0"}


def test_every_link_leads_somewhere(page):
    ids = {a["id"] for _, a in page.tags if "id" in a}
    for tag, a in page.tags:
        link = a.get("href") or a.get("src")
        if not link:
            continue
        if link.startswith("https:"):
            assert link.startswith(GITHUB), link
            if "/blob/main/" in link:
                name, _, part = link.split("/blob/main/")[1].partition("#")
                assert (ROOT / name).is_file(), link
                heads = [h.lower().replace(" ", "-") for h in re.findall(r"(?m)^#+ (.+)$", (ROOT / name).read_text(encoding="utf-8"))]
                assert not part or part in heads, link
        elif link.startswith("#"):
            assert link[1:] in ids
        else:
            assert (page.path.parent / link).is_file(), link
        assert tag != "img" or a["alt"]


def test_both_languages_have_the_same_parts():
    a, b = (Page(name) for name, _ in PAGES.values())
    assert [t for t, _ in a.tags] == [t for t, _ in b.tags] and a.code == b.code
    assert re.search(r"<style>.*</style>", a.source, re.S).group() == re.search(r"<style>.*</style>", b.source, re.S).group()
    assert [x["id"] for _, x in a.tags if "id" in x] == [x["id"] for _, x in b.tags if "id" in x]


def test_the_file_name_is_the_one_the_build_writes(page):
    build = (ROOT / "scripts" / "build_app.py").read_text(encoding="utf-8")
    assert 'f"{NAME}-{version()}-macos-{platform.machine()}.zip"' in build
    assert f"AccurateJob-{__version__}-macos-arm64.zip" in page.code


@pytest.mark.skipif(not shutil.which("shasum"), reason="shasum comes with macOS and Perl")
def test_the_commands_of_the_check_find_a_damaged_file(page, tmp_path):
    command = next(c for c in page.code if "shasum" in c)
    name = f"AccurateJob-{__version__}-macos-arm64.zip"
    folder = tmp_path / "Downloads"
    folder.mkdir()
    (folder / name).write_bytes(b"the app")
    (folder / "SHA256SUMS").write_text("".join(f"{hashlib.sha256(text).hexdigest()}  {file}\n" for text, file in ((b"the app", name), (b"other", "AccurateJob-other.zip"))))
    def check():
        return subprocess.run(["bash", "-c", command], env={"HOME": str(tmp_path), "PATH": "/usr/bin:/bin", "LC_ALL": "C"}, capture_output=True, text=True)
    fine = check()
    assert fine.returncode == 0 and fine.stdout.strip() == f"{name}: OK"
    (folder / name).write_bytes(b"the app, changed")
    assert check().returncode != 0 and "FAILED" in check().stdout
