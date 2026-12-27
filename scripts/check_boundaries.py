"""Which file belongs where, and what each part of the project may import. The rules and their reasons are in boundaries.toml.

    python scripts/check_boundaries.py        every tracked file, and new ones that Git doesn't ignore

Standard library only, no network and no model: the same files always give the same answer. Imports inside a function count too.
"""
from __future__ import annotations

import ast
import re
import subprocess
import sys
import tomllib
from fnmatch import fnmatchcase
from pathlib import Path
from typing import Any, Iterator

ROOT = Path(__file__).resolve().parents[1]


def matches(path: str, globs: list[str]) -> bool:
    """* stays within a folder, ** also goes into the ones below."""
    return any(re.fullmatch(re.escape(g).replace(r"\*\*", ".*").replace(r"\*", "[^/]*"), path) for g in globs)


def project_files(root: Path) -> list[str]:
    out = subprocess.run(["git", "ls-files", "-z", "--cached", "--others", "--exclude-standard"], cwd=root, check=True, capture_output=True, text=True).stdout
    return sorted({f for f in out.split("\0") if f and (root / f).is_file()})


def imported(tree: ast.Module, path: str) -> Iterator[tuple[int, str, bool]]:
    """(line, full name, whether it runs when the file is loaded). "from a import b" gives a.b, which covers a as well."""
    later = {id(n) for f in ast.walk(tree) if isinstance(f, (ast.FunctionDef, ast.AsyncFunctionDef, ast.Lambda))
             for part in (f.body if isinstance(f.body, list) else [f.body]) for n in ast.walk(part)}
    package = path.removeprefix("src/").removesuffix(".py").split("/")[:-1]
    for node in ast.walk(tree):
        names: list[str] = []
        if isinstance(node, ast.Import):
            names = [a.name for a in node.names]
        elif isinstance(node, ast.ImportFrom):
            above = package[:len(package) - node.level + 1] if node.level else []
            base = ".".join([*above, *([node.module] if node.module else [])])
            names = [f"{base}.{a.name}" for a in node.names]
        elif isinstance(node, ast.Call) and node.args and isinstance(node.args[0], ast.Constant) and isinstance(node.args[0].value, str):
            if (getattr(node.func, "id", "") or getattr(node.func, "attr", "")) in ("import_module", "__import__"):
                names = [node.args[0].value]
        for name in names:
            yield node.lineno, name, id(node) not in later


def covers(rule: str, name: str) -> bool:
    return name == rule or name.startswith(rule + ".") or ("*" in rule and fnmatchcase(name.split(".")[0], rule))


def problems(root: Path, rules: dict[str, Any], files: list[str] | None = None) -> list[str]:
    files = project_files(root) if files is None else files
    found: list[tuple[str, int, str]] = []
    places = sorted(rules["place"], key=lambda p: len(p["folder"]), reverse=True)
    for f in files:
        place = next(p for p in places if f.startswith(p["folder"]))
        name = f[len(place["folder"]):]
        if not matches(name, place["files"]) or matches(name, place.get("except", [])):
            found.append((f, 1, f"[place] {place['folder'] or 'the project folder'} doesn't take this file. {place['why']}"))
    trees = {f: ast.parse((root / f).read_text(encoding="utf-8")) for f in files if f.endswith(".py")}
    for rule in rules["imports"]:
        allowed, used = rule.get("allow", {}), set()
        for f in (f for f in trees if matches(f, rule["files"]) and not matches(f, rule.get("except", []))):
            siblings = {Path(x).stem for x in files if Path(x).parent == Path(f).parent}
            for line, name, at_load in imported(trees[f], f):
                if rule.get("only_stdlib"):
                    bad = at_load and name.split(".")[0] not in sys.stdlib_module_names | siblings
                else:
                    bad = any(covers(x, name) for x in rule["forbid"])
                if not bad:
                    continue
                if ok := [x for x in allowed.get(f, []) if covers(x, name)]:
                    used |= {(f, x) for x in ok}
                else:
                    found.append((f, line, f"[{rule['id']}] imports {name}. {rule['why']}"))
        found += [(f, 1, f"[{rule['id']}] no longer imports {x}: take the exception out of boundaries.toml")
                  for f, names in allowed.items() for x in names if (f, x) not in used]
    for rule in rules["text"]:
        for f in (f for f in files if matches(f, rule["files"])):
            text = (root / f).read_text(encoding="utf-8")
            if "forbid" in rule:
                found += [(f, text.count("\n", 0, m.start()) + 1, f"[{rule['id']}] names {m[0]}. {rule['why']}") for m in re.finditer(rule["forbid"], text)]
            elif not re.search(rule["need"], text):
                found.append((f, 1, f"[{rule['id']}] {rule['why']}"))
    return [f"{f}:{line}: {what}" for f, line, what in sorted(set(found))]


def main() -> int:
    files = project_files(ROOT)
    rules = tomllib.loads((ROOT / "boundaries.toml").read_text(encoding="utf-8"))
    found = problems(ROOT, rules, files)
    print("\n".join([*found, f"{len(found)} problems" if found else
                     f"ok: {len(files)} files, {len(rules['place'])} places, {len(rules['imports'])} import rules, {len(rules['text'])} text rules"]))
    return int(bool(found))


if __name__ == "__main__":
    raise SystemExit(main())
