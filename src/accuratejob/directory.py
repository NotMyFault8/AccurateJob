"""The company directory: official career pages that come with the program (companies.json), so a first run has places to look.

Each entry: {"company", "ats", "board" or "url", "size": "large" | "medium" | "small", "careers": the company's own careers page}.
Only boards that ats.py can read through a public job API or the employer's own page belong here, never job sites.

  load()    the entries as board settings for ats.BoardRegistry (setting: ats.directory)
  merge()   add a list from someone else (JSON or CSV): each row is turned into a board, checked and deduplicated.
            Nothing is guessed: a row without a readable board is reported and left out.
"""
from __future__ import annotations

import csv
import json
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit

from .ats import Board, board_from_url

FILE = Path(__file__).with_name("companies.json")
SIZES = ("large", "medium", "small")
JOB_SITES = ("linkedin.com", "indeed.com", "glassdoor.com", "glassdoor.ca", "ziprecruiter.com", "monster.com")
# Column names in lists other people (or agents) collect → ours. "region" there is where the company is, not Lever's EU region
_NAMES = {"name": "company", "公司名": "company", "公司": "company", "规模": "size", "官网招聘页url": "careers", "官网招聘页": "careers",
          "招聘页url": "careers", "careers_url": "careers", "career_url": "careers", "board_url": "url", "ats类型": "ats", "ats_type": "ats",
          "确信度": "confidence", "置信度": "confidence", "地区": "place", "region": "place", "lever_region": "region"}
_SIZE = {"大": "large", "中": "medium", "小": "small", "大型": "large", "中型": "medium", "小型": "small", "mid": "medium"}
_UNSURE = {"low", "低"}
_SURE = {"high", "medium", "mid", "verified", "高", "中", "确信", "已验证"}      # any other word means nobody has confirmed the row
_FIELDS = ("company", "ats", "board", "region", "url", "link_pattern", "size", "careers")


def is_job_site(url: str) -> bool:
    host = (urlsplit(url or "").hostname or "").lower()
    return any(host == s or host.endswith("." + s) for s in JOB_SITES)


def load(path: Path = FILE) -> list[dict[str, Any]]:
    return json.loads(path.read_text(encoding="utf-8"))["companies"]


def read_rows(path: Path) -> list[dict[str, Any]]:
    if path.suffix.lower() == ".csv":
        with path.open(encoding="utf-8-sig", newline="") as f:
            return list(csv.DictReader(f))
    data = json.loads(path.read_text(encoding="utf-8"))
    rows = data.get("companies") if isinstance(data, dict) else data
    if not isinstance(rows, list) or not all(isinstance(r, dict) for r in rows):
        raise ValueError("Expected a list of companies, or {\"companies\": [...]}")
    return rows


def entry(row: dict[str, Any]) -> dict[str, Any]:
    """One row → a directory entry; ValueError says what is wrong with it."""
    r = {}
    for k, v in row.items():
        k = str(k or "").strip().lower().replace(" ", "_")
        v = v.strip() if isinstance(v, str) else v
        if v not in (None, ""):
            r[k if k == "region" and v == "eu" else _NAMES.get(k, k)] = v
    company = str(r.get("company") or "")
    if not company:
        raise ValueError("no company name")
    confidence = str(r.get("confidence", "")).lower()
    if confidence in _UNSURE:
        raise ValueError("marked as low confidence; check it by hand")
    if confidence and confidence not in _SURE:
        raise ValueError(f"not verified yet (confidence: {confidence})")
    links = [str(r[k]) for k in ("url", "careers") if r.get(k)]
    if any(is_job_site(u) for u in links):
        raise ValueError("links to a job site, not to the company")
    found = next((b for b in (board_from_url(u, company) for u in links) if b), None)
    if found:                                             # the link itself is the best evidence
        spec = {k: v for k, v in vars(found).items() if v and k != "source"}
    else:
        spec = {k: r[k] for k in ("ats", "board", "region", "url", "link_pattern") if r.get(k)}
        spec["ats"] = str(spec.get("ats", "")).lower()
    if any(urlsplit(u).scheme != "https" for u in links):
        raise ValueError("links must start with https://")
    if spec.get("ats") in ("workday", "jsonld") and not spec.get("url"):
        raise ValueError("the careers link is not a page this program can read")
    Board.from_cfg(spec)                                  # raises on an unsupported or incomplete board
    size = str(r.get("size") or "").lower()
    size = _SIZE.get(size, size)
    if size and size not in SIZES:
        raise ValueError(f"size must be one of {', '.join(SIZES)}")
    careers = str(r.get("careers") or "")
    out = {**spec, "company": company, "size": size, "careers": careers}
    return {k: out[k] for k in _FIELDS if out.get(k)}


def merge(rows: list[dict[str, Any]], path: Path = FILE) -> dict[str, Any]:
    """Add rows to the directory file. Returns how many are new, and the problems by row."""
    have = {Board.from_cfg(e).key: e for e in load(path)} if path.exists() else {}
    before, problems = len(have), []
    for n, row in enumerate(rows, 1):
        try:
            e = entry(row)
        except (ValueError, TypeError) as exc:
            problems.append(f"row {n} ({next((v for k, v in row.items() if _NAMES.get(str(k).strip().lower(), str(k).strip().lower()) == 'company'), '?')}): {exc}")
            continue
        have[Board.from_cfg(e).key] = e
    done = sorted(have.values(), key=lambda e: e["company"].casefold())
    path.write_text(json.dumps({"companies": done}, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    return {"added": len(have) - before, "total": len(have), "problems": problems,
            "sizes": {s: sum(e.get("size") == s for e in done) for s in SIZES}}
