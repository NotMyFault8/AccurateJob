"""Static constraints on the frontend. Checks the source; needs no running interface or network."""
import re
import shutil
import subprocess

import pytest
from accuratejob.ui.server import RESUME_UPLOAD, STATIC, routes

JS = STATIC / "app.js"


@pytest.mark.skipif(not shutil.which("node"), reason="Node is not installed")
def test_js_syntax():
    subprocess.run(["node", "--check", str(JS)], check=True)


def assert_safe_html(source):
    start = source.index("function md(text) {")
    end = source.index("\n}", start)
    for m in re.finditer(r"\binnerHTML\b", source):
        rhs = source[m.end():]
        if re.match(r'\s*=\s*(?:""|\'\')\s*;', rhs):
            continue
        assert start < m.start() < end and re.match(r'\s*=\s*out\.join\("\\n"\);', rhs), rhs[:80]


def test_html_only_clears_or_renders_markdown():
    source = JS.read_text()
    assert_safe_html(source)
    with pytest.raises(AssertionError):
        assert_safe_html(source + "\nel.innerHTML = text;")


def test_registered_routes():
    table = routes(None)
    paths = re.findall(r'''\bapi\(\s*["'`](/api/[^"'`?]+)''', JS.read_text())
    assert len(paths) > 30
    for path in paths:
        path = re.sub(r"\$\{[^}]+\}", "example", path)
        assert path == RESUME_UPLOAD or any(pat.fullmatch(path) for _, pat, _ in table), path
