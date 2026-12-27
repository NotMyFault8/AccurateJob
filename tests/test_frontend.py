"""Static constraints on the frontend. Checks the source; needs no running interface or network."""
import json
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


def test_menu_has_four_closed_sections_with_your_materials_last():
    source = JS.read_text()
    nav = source[source.index("const NAV = ["):source.index("const PAGES")]
    sections = re.findall(r'\["([^"]+)", \[\[', nav)
    assert sections == ["Start", "Applications", "Backend", "Your materials"]
    assert re.search(r'\["Start", \[\["overview", "Dashboard"\]', nav)            # the first page is the dashboard
    pages = set(re.findall(r'\["([a-z]+)", "[^"]+"\]', nav))
    assert len(pages) == 12 and all(f"PAGES.{p} = " in source for p in pages)
    assert "g.list.hidden = !on" in source and "aria-expanded" in source


def test_places_are_never_split_at_commas():
    """The filters hold ", on" for Ontario: joined and split at commas it would become "on", which is in every other location."""
    source = JS.read_text()
    words = source[source.index("function wordTags("):source.index("async function startRun(")]
    assert ".split(" not in words and ".join(" not in words
    assert 'words("locations_any"' in source and 'words("title_keywords"' in source


BROWSERLESS = r"""
const src = require("fs").readFileSync(process.argv[1], "utf8");
const from = src.indexOf("function runHero("), to = src.indexOf("// How the last run", from);
class El { constructor() { this.style = {}; this.firstChild = null; this.classList = { on: new Set(), toggle: (c, x) => x ? this.classList.on.add(c) : this.classList.on.delete(c) }; } }
const h = (tag, props, ...kids) => { const e = new El(); e.kids = kids.flat(9); for (const k of e.kids) if (k instanceof El) k.parentNode = e; return e; };
const progress = () => { const e = new El(); e.firstChild = new El(); e.firstChild.style.width = "0%"; bars.push(e); return e; };
const bars = []; let feed;
const taskConsole = (id, o) => { feed = o.onLine; return new El(); }, api = 0, act = 0, toast = 0, route = 0;
eval(src.slice(from, to) + "; runHero('x')");
for (const line of JSON.parse(process.argv[2])) { feed(line); console.log(bars.map(b => b.firstChild.style.width).join(" ")); }
"""


@pytest.mark.skipif(not shutil.which("node"), reason="Node is not installed")
def test_progress_follows_the_log_and_never_goes_back():
    lines = ["08:58:03 INFO accuratejob.ats · Read 500 of 1000 companies", "08:58:03 INFO accuratejob.pipeline · Scoring job 3 of 4",
             "08:58:03 INFO accuratejob.ats · Read 600 of 1000 companies", "08:58:04 INFO accuratejob.pipeline · Preparing job 2 of 2"]
    out = subprocess.run(["node", "-e", BROWSERLESS, str(JS), json.dumps(lines)], check=True, capture_output=True, text=True).stdout.split("\n")
    assert out[0] == "50% 0% 0%"
    assert out[1] == "100% 50% 0%"
    assert out[2].startswith("100% ") and out[3] == "100% 100% 50%"
