"""Add project details from the READMEs of your own public GitHub repositories.

Steps (as with resumes: review first, then save):
  1. fetch: list your non-fork repositories with GitHub's public API and read each README (read-only, api.github.com only);
  2. candidates: split READMEs into candidate sentences by rules, skipping install / usage / license sections, code blocks, badges and tables;
     sentences are verbatim from the README (only Markdown marks are removed), with no model and no rewording;
  3. to_draft: you tick sentences in the interface and choose an existing project to merge into (or a new project);
     the result goes through resume_parse.merge_into_profile into the profile form; profile.yaml is written only when you click "Save profile".

READMEs are external text: treated as data, never put in a prompt, rendered only with textContent.
"""
from __future__ import annotations

import hashlib
import re
from datetime import datetime
from typing import Any

from .config import Explained
from .matching import COMMON_SKILLS, _mentions

API = "https://api.github.com"
USER_RE = re.compile(r"^[A-Za-z0-9](?:[A-Za-z0-9-]{0,37}[A-Za-z0-9])?$")
MAX_REPOS = 30
MAX_CANDIDATES = 25
# These sections say how to install, run or cite, not what the project did.
SKIP_SECTION = re.compile(
    r"(?i)^\W*(?:install|installation|setup|set ?up|usage|how to (?:use|run)|getting started|quick ?start|requirements?|"
    r"dependencies|prerequisites|environment|license|licen[cs]ing|contribut|acknowledg|citation|cite|references?|"
    r"contact|authors?|table of contents|contents|toc|(?:folder|project|directory|file|repo(?:sitory)?) structure|"
    r"running|run(?:ning)? (?:the )?(?:code|project|app)|reproduc|commands?|scripts?|api reference)\b")
COMMAND = re.compile(r"^(?:\$|>|pip3? |python3? |conda |cd |git |npm |yarn |docker |make |bash |sh |uv |poetry )")


def parse_user(value: str) -> str:
    """Accepts a username, github.com/username or a full link. Returns a valid username or raises."""
    v = (value or "").strip().rstrip("/")
    v = re.sub(r"(?i)^(?:https?://)?(?:www\.)?github\.com/", "", v).split("/")[0].split("?")[0]
    if not USER_RE.match(v):
        raise Explained("Enter a GitHub username or profile link, e.g. github.com/your-name")
    return v


def strip_md(text: str) -> str:
    t = re.sub(r"!\[[^\]]*\]\([^)]*\)", "", text)                  # images
    t = re.sub(r"\[([^\]]+)\]\([^)]*\)", r"\1", t)                 # links: keep the text
    t = re.sub(r"<[^>]+>", "", t)                                   # HTML tags
    t = re.sub(r"(\*\*|__)(.+?)\1", r"\2", t)
    t = re.sub(r"(?<![\w*])\*(?!\s)([^*]+?)(?<!\s)\*(?![\w*])", r"\1", t)
    t = t.replace("`", "")
    return re.sub(r"\s+", " ", t).strip()


def _sentences(paragraph: str) -> list[str]:
    return [s.strip() for s in re.split(r"(?<=[.!?])\s+(?=[A-Z0-9(\"“])", paragraph) if s.strip()]


def candidates(readme: str) -> list[dict[str, Any]]:
    """README → candidate sentences (one per list item, or per sentence of text), each with its section and the tools it mentions."""
    units: list[tuple[str, str]] = []
    section, skip, fence, para = "", False, False, []

    def flush():
        if para and not skip:
            units.extend((s, section) for s in _sentences(strip_md(" ".join(para))))
        para.clear()

    for raw in readme.splitlines():
        s = raw.strip()
        if s.startswith(("```", "~~~")):
            flush()
            fence = not fence
            continue
        if fence or raw.startswith(("    ", "\t")) and not re.match(r"\s*(?:[-*+]|\d+[.)])\s", raw):
            continue
        heading = re.match(r"^#{1,6}\s+(.*)", s)
        if heading:
            flush()
            section = strip_md(heading[1]).strip("# ")
            skip = bool(SKIP_SECTION.match(section))
            continue
        if not s or s.startswith(("|", "<", "![", "[![")) or re.fullmatch(r"[-=*_ ]{3,}", s):
            flush()
            continue
        item = re.match(r"^(?:[-*+]|\d+[.)])\s+(?:\[[ xX]\]\s+)?(.*)", s)
        if item:
            flush()
            if not skip:
                units.append((strip_md(item[1]), section))
            continue
        para.append(s)
    flush()

    out, seen = [], set()
    for text, sec in units:
        n = len(re.findall(r"[A-Za-z][\w'’/-]*", text))
        # text separated by " · " is navigation or a file index, not a sentence.
        if not 6 <= n <= 60 or text.endswith(":") or COMMAND.match(text) or "http" in text.lower() or " · " in text:
            continue
        key = text.casefold()
        if key in seen:
            continue
        seen.add(key)
        out.append({"text": text, "section": sec, "tools": [t for t in COMMON_SKILLS if _mentions(text, t)]})
    return out[:MAX_CANDIDATES]


def _words(text: str) -> set[str]:
    parts = re.sub(r"([a-z])([A-Z])", r"\1 \2", text or "")
    return {w for w in re.findall(r"[a-z0-9]+", parts.lower()) if len(w) > 2 and w not in {"the", "and", "for", "with"}}


def suggest_project(repo: dict[str, Any], projects: list[dict[str, Any]]) -> str:
    """Guess which project in the profile this repository matches by word overlap in name and description; empty when unsure (new project)."""
    mine = _words(" ".join([repo.get("name", ""), repo.get("title", ""), repo.get("description") or ""]))
    best, score = "", 0
    for p in projects:
        shared = len(mine & _words(p.get("name", "")))
        if shared >= 2 and shared > score:
            best, score = p.get("name", ""), shared
    return best


def fetch(user: str, http, *, now: str | None = None) -> dict[str, Any]:
    """Read public repositories and READMEs. http must provide json(url) and request(url, accept=...) (ats.Http)."""
    import urllib.error

    user = parse_user(user)
    repos = http.json(f"{API}/users/{user}/repos?per_page=100&type=owner&sort=pushed")
    if not isinstance(repos, list):
        raise Explained("GitHub returned no repository list")
    rows = []
    for r in [r for r in repos if isinstance(r, dict) and not r.get("fork")][:MAX_REPOS]:
        name = str(r.get("name") or "")
        if not re.fullmatch(r"[\w.-]{1,100}", name):
            continue
        try:
            readme = http.request(f"{API}/repos/{user}/{name}/readme", accept="application/vnd.github.raw")
        except urllib.error.HTTPError as exc:
            if exc.code != 404:
                raise
            readme = ""
        title = next((strip_md(m[1]) for m in re.finditer(r"(?m)^#\s+(.+)$", readme)), "")
        rows.append({"name": name, "title": title, "url": f"https://github.com/{user}/{name}",
                     "description": r.get("description") or "", "language": r.get("language") or "",
                     "topics": [t for t in r.get("topics") or [] if isinstance(t, str)],
                     "pushed_at": r.get("pushed_at") or "", "archived": bool(r.get("archived")),
                     "readme_sha256": hashlib.sha256(readme.encode()).hexdigest() if readme else "",
                     "readme_words": len(readme.split()), "candidates": candidates(readme)})
    return {"user": user, "fetched_at": now or datetime.now().isoformat(timespec="seconds"), "repos": rows}


def to_draft(record: dict[str, Any], picks: list[dict[str, Any]]) -> dict[str, Any]:
    """picks: [{"repo": repository name, "items": [candidate numbers], "project": existing project name or empty}] → resume draft format."""
    repos = {r["name"]: r for r in record.get("repos") or []}
    projects = []
    for pick in picks:
        repo = repos.get(pick.get("repo"))
        if repo is None:
            raise Explained(f"No such repository: {pick.get('repo')}")
        items = pick.get("items") or []
        if not all(isinstance(i, int) and 0 <= i < len(repo["candidates"]) for i in items):
            raise Explained(f"Invalid candidate number for {repo['name']}")
        if not items:
            continue
        chosen = [repo["candidates"][i] for i in items]
        tools = list(dict.fromkeys(t for c in chosen for t in c["tools"]))
        name = (pick.get("project") or "").strip() or repo["title"] or repo["name"]
        projects.append({"name": name, "tech": tools, "bullets": [c["text"] for c in chosen], "url": repo["url"]})
    return {"projects": projects}
