"""从本人公开的 GitHub 仓库 README 里补充项目资料。

流程（和简历导入一样，先审后存）：
  1. fetch：用 GitHub 公开 API 列出本人的非 fork 仓库，读取每个仓库的 README（只读、只访问 api.github.com）；
  2. candidates：按规则把 README 拆成候选句——跳过安装 / 用法 / 许可证等章节、代码块、徽章、表格；
     候选句逐字来自 README（只去掉 Markdown 符号），不经过模型，不改写；
  3. to_draft：本人在界面里勾选候选句，并选择并进哪个已有项目（或作为新项目）；
     结果交给 resume_parse.merge_into_profile 填进资料表单，本人点“保存资料”后才写入 profile.yaml。

README 是外部文本：只当数据，不进任何提示词，前端只用 textContent 渲染。
"""
from __future__ import annotations

import hashlib
import re
from datetime import datetime
from typing import Any

from .matching import COMMON_SKILLS, _mentions

API = "https://api.github.com"
USER_RE = re.compile(r"^[A-Za-z0-9](?:[A-Za-z0-9-]{0,37}[A-Za-z0-9])?$")
MAX_REPOS = 30
MAX_CANDIDATES = 25
# 这些章节讲怎么装、怎么跑、怎么引用，不是项目做了什么。
SKIP_SECTION = re.compile(
    r"(?i)^\W*(?:install|installation|setup|set ?up|usage|how to (?:use|run)|getting started|quick ?start|requirements?|"
    r"dependencies|prerequisites|environment|license|licen[cs]ing|contribut|acknowledg|citation|cite|references?|"
    r"contact|authors?|table of contents|contents|toc|(?:folder|project|directory|file|repo(?:sitory)?) structure|"
    r"running|run(?:ning)? (?:the )?(?:code|project|app)|reproduc|commands?|scripts?|api reference)\b")
COMMAND = re.compile(r"^(?:\$|>|pip3? |python3? |conda |cd |git |npm |yarn |docker |make |bash |sh |uv |poetry )")


def parse_user(value: str) -> str:
    """接受用户名、github.com/用户名、完整链接。只返回合法的用户名，否则报错。"""
    v = (value or "").strip().rstrip("/")
    v = re.sub(r"(?i)^(?:https?://)?(?:www\.)?github\.com/", "", v).split("/")[0].split("?")[0]
    if not USER_RE.match(v):
        raise ValueError("请填 GitHub 用户名或主页链接，例如 github.com/your-name")
    return v


def strip_md(text: str) -> str:
    t = re.sub(r"!\[[^\]]*\]\([^)]*\)", "", text)                  # 图片
    t = re.sub(r"\[([^\]]+)\]\([^)]*\)", r"\1", t)                 # 链接留文字
    t = re.sub(r"<[^>]+>", "", t)                                   # HTML 标签
    t = re.sub(r"(\*\*|__)(.+?)\1", r"\2", t)
    t = re.sub(r"(?<![\w*])\*(?!\s)([^*]+?)(?<!\s)\*(?![\w*])", r"\1", t)
    t = t.replace("`", "")
    return re.sub(r"\s+", " ", t).strip()


def _sentences(paragraph: str) -> list[str]:
    return [s.strip() for s in re.split(r"(?<=[.!?])\s+(?=[A-Z0-9(\"“])", paragraph) if s.strip()]


def candidates(readme: str) -> list[dict[str, Any]]:
    """README → 候选句（列表项按条，正文按句），每条带所在章节和提到的工具。"""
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
        # " · " 分隔的是导航或文件索引，不是一句话。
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
    """按名称和描述的词重合猜这个仓库对应资料里的哪个项目；没把握就返回空串（作为新项目）。"""
    mine = _words(" ".join([repo.get("name", ""), repo.get("title", ""), repo.get("description") or ""]))
    best, score = "", 0
    for p in projects:
        shared = len(mine & _words(p.get("name", "")))
        if shared >= 2 and shared > score:
            best, score = p.get("name", ""), shared
    return best


def fetch(user: str, http, *, now: str | None = None) -> dict[str, Any]:
    """读取公开仓库和 README。http 需提供 json(url) 和 request(url, accept=...)（ats.Http）。"""
    import urllib.error

    user = parse_user(user)
    repos = http.json(f"{API}/users/{user}/repos?per_page=100&type=owner&sort=pushed")
    if not isinstance(repos, list):
        raise ValueError("GitHub 没有返回仓库列表")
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
    """picks: [{"repo": 仓库名, "items": [候选序号], "project": 资料里已有的项目名或空串}] → 简历草稿格式。"""
    repos = {r["name"]: r for r in record.get("repos") or []}
    projects = []
    for pick in picks:
        repo = repos.get(pick.get("repo"))
        if repo is None:
            raise ValueError(f"没有这个仓库：{pick.get('repo')}")
        items = pick.get("items") or []
        if not all(isinstance(i, int) and 0 <= i < len(repo["candidates"]) for i in items):
            raise ValueError(f"{repo['name']} 的候选序号无效")
        if not items:
            continue
        chosen = [repo["candidates"][i] for i in items]
        tools = list(dict.fromkeys(t for c in chosen for t in c["tools"]))
        name = (pick.get("project") or "").strip() or repo["title"] or repo["name"]
        projects.append({"name": name, "tech": tools, "bullets": [c["text"] for c in chosen], "url": repo["url"]})
    return {"projects": projects}
