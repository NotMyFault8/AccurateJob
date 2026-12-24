"""Edit search terms, company pages and filters in the settings file from a form.

Only the changed values are replaced in the text, so every other line and comment stays. The result is parsed again and must equal
the old settings with exactly these values changed; otherwise nothing is written and the file has to be edited by hand.
"""

from __future__ import annotations

from copy import deepcopy
from typing import Any

import yaml

from .config import Settings

SITES = ["indeed", "glassdoor", "google", "zip_recruiter"]      # LinkedIn stays a decision you make in the file itself
# form field → place in the settings file, default when it's missing
FIELDS: dict[str, tuple[tuple[str, ...], Any]] = {
    "sites": (("discovery", "sites"), ["indeed"]),
    "searches": (("discovery", "searches"), []),
    "hours_old": (("discovery", "hours_old"), 24),
    "ats_enabled": (("ats", "enabled"), False),
    "boards": (("ats", "boards"), []),
    "title_keywords": (("ats", "title_keywords"), []),
    "locations_any": (("ats", "locations_any"), []),
    "title_exclude": (("filters", "title_exclude"), []),
    "title_include_any": (("filters", "title_include_any"), []),
    "company_blocklist": (("filters", "company_blocklist"), []),
    "max_years_required": (("filters", "max_years_required"), 3),
    "include_internships": (("filters", "include_internships"), False),
}
WORDS = ("title_keywords", "locations_any", "title_exclude", "title_include_any", "company_blocklist")


class FormError(ValueError):
    pass


def read(settings: Settings) -> dict[str, Any]:
    out = {}
    for name, (path, default) in FIELDS.items():
        value = settings.get(".".join(path), default)
        out[name] = deepcopy(default if value is None else value)
    return out


def _words(value: Any) -> list[str]:
    if not isinstance(value, list) or any(not isinstance(x, (str, int, float)) or isinstance(x, bool) for x in value):
        raise FormError("Lists take one text per line")
    out = list(dict.fromkeys(s for x in value if (s := " ".join(str(x).split()))))
    if len(out) > 300 or any(len(x) > 120 for x in out):
        raise FormError("A list can have up to 300 lines of up to 120 characters")
    return out


def _searches(value: Any) -> list[dict[str, Any]]:
    if not isinstance(value, list) or len(value) > 50:
        raise FormError("Use up to 50 searches")
    out = []
    for row in value:
        if not isinstance(row, dict) or not (term := " ".join(str(row.get("term") or "").split())):
            raise FormError("Each search needs a search term")
        new = {**row, "term": term}                          # keeps options the form doesn't show, such as results
        if place := " ".join(str(row.get("location") or "").split()):
            new["location"] = place
        else:
            new.pop("location", None)
        if row.get("remote"):
            new["remote"] = True
        else:
            new.pop("remote", None)
        if any(not isinstance(v, (str, int, float, bool)) for v in new.values()):
            raise FormError("Edit this search in the settings file: it has options the form can't show")
        if new not in out:
            out.append(new)
    return out


def board_from_text(text: str) -> dict[str, Any]:
    """A careers page link → the entry for ats.boards."""
    from .ats import board_from_url
    b = board_from_url(text.strip())
    if b is None:
        raise FormError(f"This link isn't from a job system the program can read directly: {text.strip()[:200]}")
    return {k: v for k, v in (("ats", b.ats), ("board", b.board), ("url", b.url), ("region", b.region)) if v}


def _boards(value: Any) -> list[dict[str, Any]]:
    from .ats import Board
    if not isinstance(value, list) or len(value) > 300:
        raise FormError("Use up to 300 companies")
    out, seen = [], set()
    for row in value:
        if not isinstance(row, dict):
            raise FormError("Each company needs an ATS and a board name or URL")
        row = board_from_text(str(row["link"])) | ({"company": row["company"]} if row.get("company") else {}) if row.get("link") else dict(row)
        try:
            b = Board.from_cfg(row)
        except (ValueError, TypeError) as exc:
            raise FormError(str(exc)) from None
        if b.key not in seen or b.ats == "jsonld":           # several jsonld entries may read different pages of one site
            seen.add(b.key)
            out.append(row)
    return out


def _number(value: Any, low: int, high: int, name: str) -> int:
    if type(value) is not int or not low <= value <= high:
        raise FormError(f"{name} must be a whole number from {low} to {high}")
    return value


def check(form: dict[str, Any], current: dict[str, Any]) -> dict[str, Any]:
    """The validated values of the fields in the form."""
    if unknown := set(form) - set(FIELDS):
        raise FormError(f"Unknown fields: {', '.join(sorted(unknown))}")
    out: dict[str, Any] = {}
    for name, value in form.items():
        if name in WORDS:
            out[name] = _words(value)
        elif name == "searches":
            out[name] = _searches(value)
        elif name == "boards":
            out[name] = _boards(value)
        elif name == "sites":
            allowed = [*SITES, *(x for x in current["sites"] if x not in SITES)]        # what the file already has may stay
            if not isinstance(value, list) or any(x not in allowed for x in value):
                raise FormError(f"Choose job sites from: {', '.join(allowed)}")
            out[name] = list(dict.fromkeys(value))
        elif name == "hours_old":
            out[name] = _number(value, 1, 24 * 60, "Posted within the last hours")
        elif name == "max_years_required":
            out[name] = _number(value, 0, 50, "Most years of experience")
        elif type(value) is not bool:
            raise FormError(f"{name} must be on or off")
        else:
            out[name] = value
    return out


# ---------------------------------------------------------------- changing the text
def _flow(value: Any) -> str:
    text = yaml.safe_dump(value, default_flow_style=True, allow_unicode=True, sort_keys=False, width=10**9).strip()
    return text.removesuffix("\n...").strip()


def _block(rows: list[Any], indent: int) -> str:
    return ("\n" + " " * indent).join(f"- {_flow(r)}" for r in rows)


def _end(node: yaml.Node) -> int:
    """Where a node's own text ends. PyYAML ends a block list or mapping at the next token, after the comments that follow it."""
    if isinstance(node, yaml.CollectionNode) and not node.flow_style and node.value:
        last = node.value[-1]
        return _end(last[1] if isinstance(last, tuple) else last)
    return node.end_mark.index


def _replace(text: str, path: tuple[str, ...], value: Any) -> str:
    node = yaml.compose(text) if text.strip() else None
    parent, key_node = None, None
    for depth, key in enumerate(path):
        pair = next(((k, v) for k, v in node.value if k.value == key), None) if isinstance(node, yaml.MappingNode) else None
        if pair is None:
            return _insert(text, node, path[depth:], value)
        parent, (key_node, node) = node, pair
    rows = isinstance(value, list) and value and isinstance(value[0], dict)
    start, end = node.start_mark.index, _end(node)
    own_line = "\n" in text[key_node.end_mark.index:start]                 # a block list below its key
    if rows and not parent.flow_style:
        indent = node.start_mark.column if own_line else key_node.start_mark.column + 2
        new = _block(value, indent)
        if own_line:
            return text[:start] + new + text[end:]
        rest, _, after = text[end:].partition("\n")                        # `boards: []   # note` keeps its note on that line
        return text[:start].rstrip(" ") + rest + "\n" + " " * indent + new + "\n" + after
    new = _flow(value)
    if own_line:                                                           # `key:   # note` + block list → `key: [..]   # note`
        colon = text.index(":", key_node.end_mark.index) + 1
        between = text[colon:start].rstrip(" \n")
        return text[:colon] + f" {new}" + between + text[end:]
    gap = "" if text[start - 1:start] in (" ", "\n") else " "              # `key:` with no value
    return text[:start] + gap + new + text[end:]


def _insert(text: str, node: yaml.Node | None, path: tuple[str, ...], value: Any) -> str:
    for key in reversed(path[1:]):
        value = {key: value}
    line = f"{path[0]}: {_flow(value)}"
    if node is None or isinstance(node, yaml.ScalarNode) or not node.value:
        raise FormError("This part of the settings file is empty")
    if node.start_mark.column == 0 and not node.flow_style:
        return text.rstrip("\n") + f"\n\n{line}\n"
    if node.flow_style:
        return text[:node.start_mark.index + 1] + line + ", " + text[node.start_mark.index + 1:]
    at = node.start_mark
    return text[:at.index] + line + "\n" + " " * at.column + text[at.index:]


def apply(text: str, changes: dict[str, Any]) -> str:
    """The settings text with these form fields changed."""
    want = yaml.safe_load(text) or {}
    for name, value in changes.items():
        path, _ = FIELDS[name]
        text = _replace(text, path, value)
        node = want
        for key in path[:-1]:
            if not isinstance(node.get(key), dict):
                node[key] = {}
            node = node[key]
        node[path[-1]] = value
    try:
        same = yaml.safe_load(text) == want
    except yaml.YAMLError:
        same = False
    if not same:
        raise FormError("The settings file is written in a way the form can't change safely. Edit it under System → Config files")
    return text
