"""The company directory: official career pages that come with the program (companies.json), so a first run has places to look.

Each entry: {"company", "ats", "board" or "url", "size": "large" | "medium" | "small", "careers": the company's own careers page,
"confidence": "verified" | "medium"}.
Only boards that ats.py can read through a public job API or the employer's own page belong here, never job sites.

  load()    the entries as board settings for ats.BoardRegistry (setting: ats.directory)
  merge()   add a list from someone else (JSON or CSV): each row is turned into a board, checked and deduplicated.
            Nothing is guessed: a row without a readable board, or that nobody has confirmed, is reported and left out.
            The file is replaced as a whole or not at all, and an entry is never overwritten: to change one, edit the file.
"""
from __future__ import annotations

import csv
import json
import os
import re
import unicodedata
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit

from .ats import SITES, Board, board_from_url, workday_site
from .identity import is_job_site

FILE = Path(__file__).parent / "reference/companies.json"
SIZES = ("large", "medium", "small")
# Column names in lists other people (or agents) collect → ours. "region" there is where the company is, not Lever's EU region
_NAMES = {"name": "company", "公司名": "company", "公司": "company", "规模": "size", "官网招聘页url": "careers", "官网招聘页": "careers",
          "招聘页url": "careers", "careers_url": "careers", "career_url": "careers", "board_url": "url", "ats类型": "ats", "ats_type": "ats",
          "确信度": "confidence", "置信度": "confidence", "地区": "place", "region": "place", "lever_region": "region"}
_SIZE = {"大": "large", "中": "medium", "小": "small", "大型": "large", "中型": "medium", "小型": "small", "mid": "medium"}
_UNSURE = {"low", "低"}
# any other word, or none, means nobody has confirmed the row
_SURE = {"high": "verified", "verified": "verified", "高": "verified", "确信": "verified", "已验证": "verified",
         "medium": "medium", "mid": "medium", "中": "medium"}
# "确信（官网招聘页链接Ashby；API当前返回0职位）": the word with a remark in one pair of brackets after it, unless the remark takes the word back
_REMARK = re.compile(r"(?P<word>[^（()）]+?)\s*(?:（(?P<cn>(?:[^（）]|（[^（）]*）)*)）|\((?P<en>(?:[^()]|\([^()]*\))*)\))")
# "Flex（租金支付）": which of several companies the list means. No part of the name, which goes into letters
_WHICH = re.compile(r"(?:\s*(?:（[^（）]*）|\([^()]*[\u4e00-\u9fff][^()]*\)))+\s*$")
_DOUBT = re.compile(r"待(?:验证|核验|核实|确认|查|定)|[未没](?:经|能|有)?(?:验证|核验|核实|确认|找到|发现)|(?:无法|不能|难以)(?:验证|核验|核实|确认|访问|打开)|不(?:确定|确信|确认|一致|匹配|对应|是官方)|尚未|存疑|疑似|可能|也许|大概|猜测|推测|估计|"
                    r"失效|已停用|已关闭|已迁移|旧(?:链接|版|站)|错误|低置信|低确信|40[134]|410|[?？]|\b(?:un(?:verified|confirmed|certain|sure|clear)|(?:not|never|yet to be|to be|isn['’]t|wasn['’]t|couldn['’]t|cannot|can['’]t) "
                    r"(?:be |been |yet |fully )*(?:verif\w+|confirm\w+|check\w+|official|reach\w*|open\w*)|maybe|perhaps|probably|likely|guess\w*|assum\w+|doubt\w*|broken|dead link|outdated|low|pending|tbd|tbc|todo)\b", re.I)
_FIELDS = ("company", "ats", "board", "region", "url", "link_pattern", "size", "careers")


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


def _normalize(row: dict[str, Any]) -> dict[str, Any]:
    r = {}
    for k, v in row.items():
        k = str(k or "").strip().lower().replace(" ", "_")
        v = v.strip() if isinstance(v, str) else v
        if v not in (None, ""):
            r[k if k == "region" and v == "eu" else _NAMES.get(k, k)] = v
    return r


def _confidence(r: dict[str, Any]) -> str:
    """The agreed word that somebody confirmed the row; ValueError for anything else, nothing included.

    A remark after the word is fine when the row's own link is a job board this program reads: the link is then the evidence, and the remark only
    says how it was found. A remark that takes the word back ("确信（待验证）") is a doubt, and so is anything not in one pair of brackets."""
    said = " ".join(str(r.get("confidence", "")).lower().split())
    if not said:
        raise ValueError("no confidence given; nobody has confirmed this row")
    word, remark = said, ""
    if m := _REMARK.fullmatch(said):
        word, remark = m["word"], (m["cn"] or m["en"] or "").strip()
    if word in _UNSURE:
        raise ValueError("marked as low confidence; check it by hand")
    if word not in _SURE:
        raise ValueError(f"not verified yet (confidence: {said})")
    if _DOUBT.search(remark):
        raise ValueError(f"the remark takes the word {word!r} back; check it by hand: {remark}")
    if remark and not any(board_from_url(str(r[k])) for k in ("url", "careers") if r.get(k)):
        raise ValueError(f"the confidence has a remark, and the link is no job board that could back it; check it by hand: {remark}")
    return _SURE[word]


def _company(r: dict[str, Any]) -> dict[str, Any]:
    """Company, board and size of a row, whoever confirmed it or not."""
    company = _WHICH.sub("", str(r.get("company") or ""))
    if not company:
        raise ValueError("no company name")
    links = [str(r[k]) for k in ("url", "careers") if r.get(k)]
    if any(is_job_site(u) for u in links):
        raise ValueError("links to a job site, not to the company")
    if any(urlsplit(u).scheme != "https" for u in links):
        raise ValueError("links must start with https://")
    found = [b for b in (board_from_url(u, company) for u in links) if b]
    said = str(r.get("ats", "")).lower()
    if found:                                             # the link itself is the best evidence
        b = found[0]
        if (len({x.key for x in found}) > 1 or said not in ("", b.ats)
                or b.board and str(r.get("board") or b.board).lower() != b.board.lower()):
            raise ValueError("the link, the ATS and the board contradict each other")
        spec = {k: v for k, v in vars(b).items() if v and k != "source"}
    else:
        spec = {k: r[k] for k in ("ats", "board", "region", "url", "link_pattern") if r.get(k)}
        spec["ats"] = said
    if spec["ats"] in ("workday", "jsonld", *SITES) and not spec.get("url"):
        raise ValueError("the careers link is not a page this program can read")
    board = Board.from_cfg(spec)                          # raises on an unsupported or incomplete board
    if board.ats == "workday":
        spec["url"] = workday_site(board.url).url
    elif board.ats in SITES:                              # as from_cfg has tidied it
        spec |= {"url": board.url} | ({"board": board.board} if board.board else {})
    size = str(r.get("size") or "").lower()
    size = _SIZE.get(size, size)
    if size and size not in SIZES:
        raise ValueError(f"size must be one of {', '.join(SIZES)}")
    careers = str(r.get("careers") or "")
    if board_from_url(careers):                           # the board again, not a page of its own
        careers = ""
    out = {**spec, "company": company, "size": size, "careers": careers}
    return {k: out[k] for k in _FIELDS if out.get(k)}


def entry(row: dict[str, Any]) -> dict[str, Any]:
    """One row → a directory entry; ValueError says what is wrong with it."""
    r = _normalize(row)
    out = _company(r)
    return {**out, "confidence": _confidence(r)}


def _key(e: dict[str, Any]) -> str:
    return Board.from_cfg(e).key


def _clash(old: dict[str, Any], new: dict[str, Any]) -> str:
    """Why two entries for one board can't both be right; "" when they say the same."""
    if old["company"].casefold() != new["company"].casefold():
        return f"this board is already used by {old['company']}"
    differs = [k for k in ("size", "careers", "region", "link_pattern", "confidence") if old.get(k) != new.get(k)]
    return f"another entry for this board has a different {', '.join(differs)}" if differs else ""


def _approved(rows: list[dict[str, Any]]) -> dict[str, str]:
    """Board → company of the list somebody approved. It has to be readable as a whole."""
    out: dict[str, str] = {}
    for n, row in enumerate(rows, 1):
        try:
            e = _company(_normalize(row))
        except (ValueError, TypeError) as exc:
            raise ValueError(f"approved list, row {n}: {exc}") from None
        if out.setdefault(_key(e), e["company"]).casefold() != e["company"].casefold():
            raise ValueError(f"approved list, row {n}: this board is already used by {out[_key(e)]}")
    return out


def _write(path: Path, entries: list[dict[str, Any]]) -> None:
    """The whole new file or the old one, never half of it."""
    tmp = path.with_name(f".{path.name}.{os.getpid()}.tmp")
    try:
        with tmp.open("w", encoding="utf-8") as f:
            f.write(json.dumps({"companies": entries}, ensure_ascii=False, indent=1) + "\n")
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp, path)
    finally:
        tmp.unlink(missing_ok=True)


# (company in the collected list, board) pairs where the board is real but belongs to somebody else with the same name. Seen on the boards
# themselves on 2026-12-25: the list means the Canadian company
_NAMESAKES = {
    ("fable", "ashby:fable"): "a US security company",
    ("lightspeed", "ashby:lightspeed"): "LightSpeed Build Technologies, construction robots in Illinois",
    ("nomic ai", "ashby:nomic"): "Nomic Bio, protein measurement",
    ("ritual", "greenhouse:ritual"): "an AI blockchain company",
    ("solace", "ashby:solace"): "a US healthcare service",
    ("super.com", "greenhouse:super"): "Super Technologies, sports and gaming in Europe",
}


# The names above when the list says which company it means, and that is the one whose board it is. Another remark doesn't open the board
_SAID_WHO = {("ritual（加密ai）", "greenhouse:ritual"), ("solace（医疗导航）", "ashby:solace")}


_CANADIAN = r"(?:ca|on|bc|ab|qc|ontario|toronto|ottawa|waterloo|british columbia|vancouver|alberta|calgary|edmonton|qu[ée]bec|montr[ée]al)"


def _bare(name: str) -> str:
    """A name without what a list says behind it to tell which company it is, in any language, however often and with any sign between them:
    "Super.com (Canada)", "Super.com—Canada", "Solace/Canadian software". Only for the lists below, together with the board: "Coca-Cola" may lose its half here."""
    plain = "".join(c for c in unicodedata.normalize("NFKC", re.sub("[™®©℠]", " ", str(name))) if unicodedata.category(c) != "Cf")
    plain = " ".join("".join(c if c in ".+&'’" or unicodedata.category(c)[0] in "LNM" else " " if c.isspace() else "|" for c in plain).split())          # any sign there is, not a list of some
    plain = re.sub(r"(?<!\S)[.+&'’]+(?=\w)|(?<!\S)[.+&'’]+(?!\S)|(?<=\w)['’](?:s\b)?(?!\w)", "|", plain)          # "Super.com & Canada", "Super.com's …"; "CIMA+" keeps its sign
    plain = re.sub(r"(?<=\w)\.+(?=\s|\||$|[+&])", "", plain)                                 # "Super.com. (Canada)", "Super.com.+Canada"
    plain = re.sub(rf"(?<=\w)[+&]+\s*(?=canad|加拿大|{_CANADIAN}(?!\w))", "|", plain, flags=re.I)              # "Super.com+Canada", "Solace+Toronto"; "AT&T" stays whole
    bare = re.split(r"[\s|]*\|[\s|]*|[\s.]+(?:canad\w*|加拿大)|(?=加拿大)", plain.strip("| "), flags=re.I)[0].casefold()
    return re.sub(r"(?:\s+(?:usa?|ca|can|inc|ltd|corp|llc|in|of|the|and|for)\.?)+$", "", bare)


def _namesake(name: str, key: str) -> str:
    """Whose board this is, when the name is one that several companies share and nothing says that it is the right one."""
    said = "".join(str(name).casefold().split()).replace("(", "（").replace(")", "）")
    if (said, key) in _SAID_WHO:
        return ""
    return _NAMESAKES.get((_bare(name).rstrip("+& "), key), "")


# Companies that belong to another one and use its board: (company, board) → whose board it is. Any other shared board is a clash and stops the list
_SHARED = {("dbt labs", "greenhouse:fivetran"): "Fivetran",
           ("beckman coulter", "workday:https://danaher.wd1.myworkdayjobs.com/danaherjobs"): "Danaher"}

# (company, board) pairs where the board also has the jobs of the owner's other brands. All jobs of a board get the name in the directory,
# so a letter for one of those jobs would name the wrong company
_MIXED = {("tim hortons", "workday:https://rbi.wd3.myworkdayjobs.com/rbi_external_career_site"): "Restaurant Brands International"}

# (company, board) pairs where nothing on the board shows that it is this company's. Bolt's was seen on 2026-12-25: only the name, no website, no jobs
_UNPROVEN = {("bolt", "ashby:bolt")}

# (company, board) pairs that robots.txt shuts out although the link is right. api.smartrecruiters.com lets in LinkedIn's bot and nobody else
# (seen on 2026-12-25), so none of its boards is listed; one that a user adds to the settings is still read
_CLOSED_KINDS = {"smartrecruiters"}
_CLOSED = {
    ("abbvie", "smartrecruiters:abbvie"),
    ("aecom", "smartrecruiters:aecom2"),
    ("aecon", "smartrecruiters:aeconconstructiongroupinc"),
    ("assent", "smartrecruiters:assent"),
    ("cima+", "smartrecruiters:cima2"),
    ("indigo", "smartrecruiters:indigobooksmusic"),
    ("intuitive surgical", "smartrecruiters:intuitive"),
    ("northwestern medicine", "smartrecruiters:northwesternmedicine"),
    ("reitmans canada", "smartrecruiters:reitmanscanadalteltd"),
}


def merge(rows: list[dict[str, Any]], path: Path | None = None, *, approved: list[dict[str, Any]] | None = None,
          dry_run: bool = False) -> dict[str, Any]:
    """Add rows to the directory file: all of them or nothing.

    Without an approved list, a single row left out stops the write. With one, the rows that pass the checks must be exactly
    the approved companies; other rows may be left out. Two entries that disagree about a board always stop it.
    """
    path = path or FILE
    listed = load(path) if path.exists() else []
    have = {_key(e): e for e in listed}
    if len(have) != len(listed):
        raise ValueError(f"{path.name} lists a board twice")
    before, problems, refused, clashes, passed = len(have), [], {}, 0, {}
    for n, row in enumerate(rows, 1):
        r, key = _normalize(row), ""
        try:
            e = _company(r)
            key = _key(e)
            name = _bare(e["company"])
            if other := _namesake(r["company"], key):
                raise ValueError(f"this board belongs to another company of the same name ({other})")
            if other := _SHARED.get((name, key)):
                raise ValueError(f"its jobs are on the board of {other}, which is read once under that name")
            if other := _MIXED.get((name, key)):
                raise ValueError(f"this is the board of {other}, with the jobs of its other brands, too; list it under that name")
            if (name, key) in _UNPROVEN:
                raise ValueError("nothing on this job board shows that it belongs to this company")
            if e["ats"] in _CLOSED_KINDS or (name, key) in _CLOSED:
                raise ValueError("the robots.txt of this job board shuts out programs like this one")
            e["confidence"] = _confidence(r)
            if key in have and (why := _clash(have[key], e)):
                clashes += 1
                raise ValueError(why)
        except (ValueError, TypeError) as exc:
            problems.append(f"row {n} ({r.get('company', '?')}): {exc}")
            refused[key] = str(exc)
            continue
        passed[key] = have.setdefault(key, e)
    differences = []
    if approved is not None:
        want = _approved(approved)
        differences = [f"{name}: approved, but {refused.get(k, 'not in the list')}" for k, name in want.items() if k not in passed]
        differences += [f"{e['company']}: not approved" for k, e in passed.items() if k not in want]
        differences += [f"{e['company']}: approved as {want[k]}" for k, e in passed.items()
                        if k in want and want[k].casefold() != e["company"].casefold()]
    ready = not clashes and not (problems if approved is None else differences)
    done = sorted(have.values(), key=lambda e: (e["company"].casefold(), _key(e)))
    write = ready and not dry_run
    if write and done != listed:
        _write(path, done)
    return {"added": len(have) - before, "total": len(have), "problems": problems, "differences": differences,
            "sizes": {s: sum(e.get("size") == s for e in done) for s in SIZES}, "ready": ready, "written": write}
