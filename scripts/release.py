"""What a release needs besides the app. Standard library only; .github/workflows/release.yml runs it.

    python scripts/release.py check v0.1.0          the tag, the version everywhere and the texts fit together
    python scripts/release.py contents FILE.zip     the app holds the starting files it should and nobody's own files
    python scripts/release.py notes v0.1.0          the text of the page on GitHub, in both languages
"""
from __future__ import annotations

import posixpath
import re
import sys
import tomllib
import zipfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from build_app import ROOT, STARTER, version  # noqa: E402

GITHUB = "https://github.com/NotMyFault8/AccurateJob"
NOTES = ("docs/release-notes.md", "docs/release-notes.zh-CN.md")
PUBLIC = ("README.md", "README.zh-CN.md", "CHANGELOG.md", "CHANGELOG.zh-CN.md", *NOTES, "docs/download/index.html", "docs/download/index.zh-CN.html")
NOT_YET = re.compile(r"not (?:published|released) yet|\(draft\)|还没有发布|尚未发布|（草稿）", re.I)
# Files with somebody's own data: none of these may be in the app, wherever they are
OWN = re.compile(r"(?:^|/)(?:\.env|output|output_demo|\.backups|\.runtime|\.git|handoff\.md)(?:/|$)|\.(?:sqlite3?|docx|log)$", re.I)


def problems(tag: str, root: Path = ROOT) -> list[str]:
    def read(name: str) -> str:
        return (root / name).read_text(encoding="utf-8")
    number = tag.removeprefix("v")
    found = [] if re.fullmatch(r"v\d+\.\d+\.\d+", tag) else [f"{tag}: a tag is v and three numbers"]
    package = next(p for p in tomllib.loads(read("uv.lock"))["package"] if p["name"] == "accuratejob")
    versions = {"pyproject.toml": tomllib.loads(read("pyproject.toml"))["project"]["version"], "uv.lock": package["version"],
                "__init__.py": re.search(r'__version__ = "(.+)"', read("src/accuratejob/__init__.py"))[1]}
    found += [f"{name} says {v}" for name, v in versions.items() if v != number]
    for name in PUBLIC:
        text = read(name)
        found += [f"{name}: {m[0]!r}" for m in NOT_YET.finditer(text)]
        if number not in text:
            found.append(f"{name} doesn't name {number}")
    dates = [re.search(rf"^## {re.escape(number)} ?[(（](\d{{4}}-\d\d-\d\d)[)）]", read(n), re.M) for n in ("CHANGELOG.md", "CHANGELOG.zh-CN.md")]
    if not all(dates) or dates[0][1] != dates[1][1]:
        found.append("the changelogs don't have the same date")
    return found


def unexpected(names: list[str]) -> list[str]:
    """Files in the app that shouldn't be there, and starting files that are missing."""
    folders = {str(p) for s in STARTER for p in Path(s).parents}
    inside = {n.split("/starter/", 1)[1].rstrip("/") for n in names if "/starter/" in n} - {""}
    return sorted([f"unexpected: {n}" for n in inside - set(STARTER) - folders] + [f"missing: {n}" for n in set(STARTER) - inside]
                  + [f"unexpected: {n}" for n in names if OWN.search(n)])


def notes(tag: str, root: Path = ROOT) -> str:
    """Relative links lead nowhere on the release page, so they become links to the files of this very version."""
    def page(name: str) -> str:
        text = (root / name).read_text(encoding="utf-8")
        text = re.sub(r"\A# .+\n+.*release-notes.*\n+", "", text)             # the page has its own title, and both languages
        return re.sub(r"\]\((?!https?:|#)([^)]+)\)", lambda m: f"]({GITHUB}/blob/{tag}/{posixpath.normpath('docs/' + m[1])})", text).strip()
    return "[简体中文](#zh)\n\n{}\n\n---\n\n<a name=\"zh\"></a>\n\n{}\n".format(*map(page, NOTES))


def main(args: list[str]) -> None:
    if len(args) != 2 or args[0] not in {"check", "contents", "notes"}:
        raise SystemExit(__doc__)
    if args[0] == "notes":
        return print(notes(args[1]), end="")
    if args[0] == "check":
        found = problems(args[1])
    else:
        with zipfile.ZipFile(args[1]) as z:
            names = z.namelist()
        if args[1].rsplit("/", 1)[-1] != f"AccurateJob-{version()}-macos-arm64.zip":
            print(f"note: {args[1]} is not the file that a release offers")
        print(f"{len(names)} entries, {len(STARTER)} starting files expected")
        found = unexpected(names)
    if found:
        raise SystemExit("\n".join(["FAILED", *found]))
    print("ok")


if __name__ == "__main__":
    main(sys.argv[1:])
