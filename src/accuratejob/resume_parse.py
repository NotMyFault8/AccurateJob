"""Resume upload → text → structured draft → word-for-word check → merge into profile.yaml (saved after you confirm).

Principle: the model only splits the structure, it never writes content.
  1. Extract text: PDF (pypdf) / DOCX (XML via the standard library) / TXT / MD / HTML
  2. Parse: the local model outputs JSON by schema; without a model, rules take over (email, phone, links, sections, bullets)
  3. Check: every field is traced back to the source text
       verbatim  appears word for word in the source
       snapped   the model changed the wording; replaced by the closest source line (similarity ≥ 0.80)
       missing   not found in the source → marked red in the interface and not saved by default
  4. Merge: only overwrites what a resume can provide (basics / education / experience / projects with tech / skills);
     rule fields such as work permit, relocation, salary and target roles keep your existing values
"""

from __future__ import annotations

import difflib
import io
import re
from copy import deepcopy
from functools import lru_cache
from pathlib import Path
from typing import Any

from .config import PLACEHOLDERS, strip_template
from .docx_read import DocxError, read_parts

MAX_BYTES = 10 * 1024 * 1024
SUPPORTED = (".pdf", ".docx", ".txt", ".md", ".markdown", ".html", ".htm")


class ResumeError(ValueError):
    pass


# ---------------------------------------------------------------- 1. extracting text
def extract_text(data: bytes, filename: str, *, uncertain: list[str] | None = None) -> str:
    if len(data) > MAX_BYTES:
        raise ResumeError("File is over 10 MB")
    name = (filename or "").lower()
    wrapped = False
    if name.endswith(".pdf") or data[:5] == b"%PDF-":
        text, wrapped = _pdf_text(data), True
    elif name.endswith(".docx") or data[:2] == b"PK":
        text = _docx_text(data)
    elif name.endswith((".html", ".htm")):
        from .ats import html_to_text
        text = html_to_text(_INLINE_GAP.sub(r"\1 \2", _decode(data)))
    elif name.endswith((".txt", ".md", ".markdown")) or not name:
        text = _decode(data)
    else:
        raise ResumeError(f"Unsupported format: {filename} (supported: {', '.join(SUPPORTED)})")
    text = normalize(text, wrapped=wrapped, uncertain=uncertain)
    if len(re.sub(r"\s", "", text)) < 40:
        raise ResumeError("No text found. If this is a scanned PDF (images), export a PDF with a text layer or save as DOCX/TXT")
    return text


# Two-column rows in HTML resumes: '<b>Lakeshore Retail Group</b><span>Mississauga, ON</span>' would read as 'GroupMississauga'.
# A space goes in only where a word ends and a capitalized word or number starts, so a word split across runs stays whole.
_INLINE_GAP = re.compile(r"([\w)])((?:</(?:b|i|em|strong|span|a|u)>\s*)+(?:<(?:b|i|em|strong|span|a|u)\b[^>]*>\s*)+(?=[A-Z0-9]))")


def _decode(data: bytes) -> str:
    for enc in ("utf-8-sig", "utf-16", "latin-1"):
        try:
            return data.decode(enc)
        except UnicodeDecodeError:
            continue
    return data.decode("utf-8", "replace")


def _pdf_text(data: bytes) -> str:
    try:
        from pypdf import PdfReader
    except ImportError as exc:
        raise ResumeError("Reading PDFs needs pypdf: .venv/bin/pip install pypdf") from exc
    try:
        reader = PdfReader(io.BytesIO(data))
        return "\n".join((p.extract_text() or "") for p in reader.pages)
    except Exception as exc:  # broken or encrypted PDF
        raise ResumeError(f"Couldn't read the PDF: {exc}") from exc


def _docx_text(data: bytes) -> str:
    try:
        xml = read_parts(data, "word/document.xml")[0].decode("utf-8")
    except DocxError as exc:
        raise ResumeError(str(exc)) from exc
    except UnicodeDecodeError as exc:
        raise ResumeError("Not a valid .docx file") from exc
    paras = []
    for p in re.findall(r"<w:p[ >].*?</w:p>", xml, re.S):
        # numbered / bulleted lists: direct numbering, or a list paragraph style (Word's "List Bullet", Google Docs' "ListParagraph")
        bullet = "- " if re.search(r"<w:numPr>|<w:pStyle w:val=\"(?:List(?:Bullet|Number|Paragraph|Continue)?\d*|Bullet\w*)\"", p) else ""
        # these stand between the text runs, so they are turned into runs of their own
        for tag, char in (("tab", "\t"), ("br", "\n"), ("cr", "\n"), ("noBreakHyphen", "-")):
            p = p.replace(f"<w:{tag}/>", f"<w:t>{char}</w:t>")
        runs = "".join(re.findall(r"<w:t(?: [^>]*)?>(.*?)</w:t>", p, re.S))
        import html
        paras.append(bullet + html.unescape(runs))
    return "\n".join(paras)


BULLET_RE = re.compile(r"^\s*(?:(?:[-*•●▪◦‣∙·–—]|||o\s)\s*)+")     # also removes doubled symbols such as '• • Built …'


# a previous line ending in one of these words / symbols means the sentence isn't finished
_DANGLING = re.compile(r"(?:\b(?:a|an|the|and|or|nor|of|to|with|for|in|on|by|from|into|onto|at|as|via|vs\.?|than|that|"
                       r"which|across|over|under|between|per|using|including|while|whose)|[,(/&+–—-])$", re.I)
_TERMINAL = re.compile(r"[.!?;:]$")


def _dangles(line: str) -> bool:
    """Ends with a word that needs more after it ('… and'); a province code ('Mississauga, ON') is not the word 'on'."""
    return bool(_DANGLING.search(line)) and not re.search(r"(?:,\s*|\b)(?:[A-Z]{2})\)?$", line)
_PAGE_MARK = re.compile(r"(?:page\s*)?\d{1,2}\s*(?:/|of)\s*\d{1,2}", re.I)


@lru_cache(maxsize=1)
def _dictionary() -> set[str]:
    try:
        with Path("/usr/share/dict/words").open(encoding="utf-8", errors="ignore") as f:
            return {line.strip().casefold() for line in f}
    except OSError:
        return set()


def _repair_breaks(text: str, uncertain: list[str] | None) -> str:
    words = set(re.findall(r"\b[a-z]+\b", text.casefold()))

    def repair(m):
        left, right = m.groups()
        joined = (left + right).casefold()
        if joined in words:
            return left + right
        dictionary = _dictionary()
        stem = re.sub(r"(?:ing|ed|s|ion)$", "", joined)
        if left.casefold() not in dictionary and {joined, stem, stem + "e"} & dictionary:
            return left + right
        compound = left + "-" + right
        if uncertain is not None and compound not in uncertain:
            uncertain.append(compound)
        return compound

    return re.sub(r"([A-Za-z]+)-\n([a-z][a-zA-Z]*)", repair, text)


def normalize(text: str, wrapped: bool = False, *, uncertain: list[str] | None = None) -> str:
    """Normalize whitespace and bullet symbols and rejoin bullets broken over several lines. With wrapped=True (PDF) line width is also used to detect continuation."""
    text = text.replace("\r\n", "\n").replace("\r", "\n").replace("\u00a0", " ").replace("\u200b", "")
    lines = []
    for line in text.split("\n"):
        line = re.sub(r"[ \t]+", " ", line).strip()
        if _PAGE_MARK.fullmatch(line):          # page numbers like '1 / 3' or 'Page 2 of 3' would cut a bullet in two
            continue
        if BULLET_RE.match(line) and len(BULLET_RE.sub("", line)) > 2:
            line = "- " + BULLET_RE.sub("", line)
        lines.append(line)
    # Fix this before the with-symbol and without-symbol parsing paths split; verify uses the same text.
    lines = _repair_breaks("\n".join(lines), uncertain).split("\n")
    lines = _join_wrapped_dates(lines)
    lengths = sorted(len(l) for l in lines if l)
    wide = 0.8 * lengths[int(len(lengths) * 0.9)] if wrapped and lengths else float("inf")
    merged: list[str] = []
    last = ""                                   # the previous physical line (not the whole rejoined bullet)
    for line in lines:
        if merged and line and merged[-1].startswith("- ") and not line.startswith("- ") \
                and not _is_heading(line) and _continues(last, line, wide):
            joiner = "" if re.search(r"\w[-/]$", last) else " "      # corrupt-↵artifact → corrupt-artifact
            merged[-1] += joiner + line
        else:
            merged.append(line)
        last = line
    return re.sub(r"\n{3,}", "\n\n", "\n".join(merged)).strip()


def _join_wrapped_dates(lines: list[str]) -> list[str]:
    """'Sep 2020 – Jun' ↵ '2025' and 'May 2024 –' ↵ 'Aug 2024' are one date range: a narrow column wraps it."""
    out: list[str] = []
    for line in lines:
        if out and line and _DATE_OPEN.search(out[-1]) and _DATE_REST.match(line):
            out[-1] += " " + line
        else:
            out.append(line)
    return out


def _continues(prev: str, line: str, wide: float) -> bool:
    """Is line a continuation of the bullet on the previous line?"""
    if line[:1].islower():
        return True
    if RANGE_RE.search(line):                  # a line with a date range is the heading of a new entry
        return False
    if _dangles(prev):                         # '… backfill and' ↵ 'Docker/GitHub Actions CI.'
        return True
    words = line.split()
    titleish = len(words) >= 3 and sum(w[:1].isupper() for w in words) >= 0.8 * len(words)
    return len(prev) >= wide and not _TERMINAL.search(prev) and not titleish


# ---------------------------------------------------------------- 2a. rule-based parsing (fallback without a model)
SECTIONS = {
    "education": r"education|academic background|学历|教育|教育背景|教育经历",
    "experience": r"(?:work |professional |relevant )?experience|employment(?: history)?|work history|工作经历|实习经历",
    "projects": r"(?:selected |academic |personal |technical )?projects?|项目经历|项目",
    "skills": "(?:technical )?skills|skills? (?:&|and) (?:tools|technologies)|technologies|tools|技能|专业技能",
    "other": r"awards?|honou?rs|certifications?|publications?|leadership|volunteer(?:ing)?|activities|interests|languages|summary|profile|objective",
}
EMAIL_RE = re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+")
PHONE_RE = re.compile(r"(?:\+?\d{1,3}[\s.-]?)?\(?\d{3}\)?[\s.-]?\d{3}[\s.-]?\d{4}")
URL_RE = re.compile(r"(?:https?://)?(?:www\.)?(linkedin\.com/in/[\w-]+|github\.com/[\w-]+)[/\w-]*", re.I)
MONTHS = "jan feb mar apr may jun jul aug sep oct nov dec".split()     # exactly 12; sept maps to sep through [:3]
DATE_RE = re.compile(r"(?:(?P<m>jan(?:uary)?|feb(?:ruary)?|mar(?:ch)?|apr(?:il)?|may|june?|july?|aug(?:ust)?|sep(?:t(?:ember)?)?|"
                     r"oct(?:ober)?|nov(?:ember)?|dec(?:ember)?)\.?\s+|(?P<mm>\d{1,2})[/.-])?(?P<y>(?:19|20)\d{2})", re.I)
_DATE_CORE = re.sub(r"\(\?P<\w+>", "(?:", DATE_RE.pattern)
RANGE_RE = re.compile(rf"(?P<a>{_DATE_CORE})\s*(?:-|–|—|to|~)\s*(?P<b>{_DATE_CORE}|present|current|now|today|至今)", re.I)
_MONTH = (r"(?:jan(?:uary)?|feb(?:ruary)?|mar(?:ch)?|apr(?:il)?|may|june?|july?|aug(?:ust)?|sep(?:t(?:ember)?)?|"
          r"oct(?:ober)?|nov(?:ember)?|dec(?:ember)?)")
_DATE_OPEN = re.compile(rf"(?:{_DATE_CORE})\s*(?:-|–|—|to|~)(?:\s*{_MONTH}\.?)?$", re.I)    # a range cut off after its dash or month
_DATE_REST = re.compile(rf"(?:{_MONTH}\.?\s+)?(?:19|20)\d{{2}}\b|(?:present|current|now|today)\b|至今", re.I)
DEGREE_RE = re.compile(
    r"\b(?:(?:Honou?rs\s+)?(?:Bachelor|Master|Doctor)(?:'s)?(?:\s+of\s+(?:Applied\s+)?(?:Science|Arts|Engineering|Commerce|"
    r"Mathematics|Computer Science|Technology|Philosophy|Business Administration))?|H?B\.?Sc|B\.?A|B\.?Eng|B\.?S|"
    r"B\.?Com|B\.?Math|M\.?Sc|M\.?S|M\.?Eng|M\.?A|MBA|Ph\.?D|Diploma)\b\.?(?:\s*\(Hons?\.?\))?", re.I)
SCHOOL_RE = re.compile(r"universit|college|institut|school|polytechni|academy|大学|学院", re.I)
ROLE_RE = re.compile(
    r"\b(?:intern(?:ship)?|co-?op|analyst|engineer|developer|scientist|manager|assistant|associate|researcher|"
    r"consultant|specialist|lead|coordinator|officer|director|architect|administrator|technician|fellow|tutor|"
    r"instructor|representative|designer|programmer|volunteer|founder|president|advisor|strategist|statistician|"
    r"biostatistician|economist|accountant|auditor|editor|writer|trainee|apprentice)s?\b", re.I)
_LOC_TAIL = re.compile(r"([A-Z][\w.'-]*(?: [A-Z][\w.'-]*)*), ?(?:[A-Z]{2}|Canada|USA|United States|UK|China)\)?$")
_LOC_PRE = re.compile(r"(?:\b(?:Remote|Hybrid|On-?site) ?[(,–—-]? ?|\( ?)$", re.I)
_LOC_ONLY = re.compile(r"\(?(?:remote|hybrid|on-?site|toronto|vancouver|montreal|ottawa|waterloo|calgary|canada|usa)\)?", re.I)
_CITY_PREFIX = {"new", "san", "los", "las", "saint", "st", "fort", "port", "salt", "santa", "north", "south", "east",
                "west", "thunder", "prince", "red", "grand", "mount", "niagara", "white", "el", "la", "le"}
# 'GitHub project' / 'Source code' are always link labels; a bare 'Demo' / 'Link' only with a separator or brackets
# ('Model Serving Demo' is a name, 'Model Serving | Demo' and 'Model Serving [Demo]' are not)
_LINK_LABEL = re.compile(r"\s*[|·–—-]?\s*[\[(]?\b(?:github(?: project| repo(?:sitory)?)?|source code|repo(?:sitory)?|live demo)\b[\])]?\s*$"
                         r"|\s*(?:[|·–—-]\s*[\[(]?|[\[(])(?:code|demo|link|website)[\])]?\s*$", re.I)
_EDU_DETAIL = re.compile(r"^(?:majors?|minors?|gpa|cgpa|relevant coursework|coursework|courses|thesis|awards?)\b", re.I)


_SECTION_LAST_WORD = {"experience": "experience", "employment": "experience", "projects": "projects",
                      "project": "projects", "skills": "skills", "education": "education", "awards": "other",
                      "certifications": "other", "publications": "other", "activities": "other", "involvement": "other",
                      "honors": "other", "honours": "other", "interests": "other", "summary": "other"}
_SMALL_WORDS = {"and", "&", "of", "in", "for", "the"}


def _is_heading(line: str) -> str | None:
    s = re.sub(r"[:：|]+$", "", line.strip()).strip()
    if not s or len(s) > 40 or s.startswith("- "):
        return None
    for name, pat in SECTIONS.items():
        if re.fullmatch(pat, s, re.I):
            return name
    # 'SELECTED ENGINEERING PROJECTS' / 'Relevant Work Experience': qualifier + section name, all caps or every word capitalized.
    # With initial capitals a singular 'Project' doesn't count ('Capstone Project' is probably a project name, not a heading)
    words = s.split()
    last = words[-1].lower()
    if 2 <= len(words) <= 5 and s.isupper():
        return _SECTION_LAST_WORD.get(last)
    if 2 <= len(words) <= 5 and last != "project" and all(w[:1].isupper() or w.lower() in _SMALL_WORDS for w in words):
        return _SECTION_LAST_WORD.get(last)
    return None


def ym(token: str | None) -> str:
    """'Sep 2025' / '09/2025' / '2025' → '2025-09' / '2025'; present → 'present'."""
    if not token:
        return ""
    t = token.strip().lower()
    if t in {"present", "current", "now", "today", "至今"}:
        return "present"
    if re.fullmatch(r"(?:19|20)\d{2}(?:-(?:0[1-9]|1[0-2]))?", t):     # already in the standard format
        return t
    m = DATE_RE.search(t)
    if not m:
        return ""
    if m["m"]:
        mon = MONTHS.index(m["m"][:3]) + 1
        return f"{m['y']}-{mon:02d}"
    if m["mm"]:
        return f"{m['y']}-{int(m['mm']):02d}"
    return m["y"]


def split_sections(text: str) -> dict[str, list[str]]:
    out: dict[str, list[str]] = {"header": []}
    cur = "header"
    for line in text.split("\n"):
        h = _is_heading(line)
        if h:
            cur = h
            out.setdefault(cur, [])
            continue
        if line:
            out.setdefault(cur, []).append(line)
    return out


def _is_entry_head(line: str) -> bool:
    return bool(RANGE_RE.search(line) or re.search(r"\s\|(?:\s|$)", line))


# Bullets usually open with a verb: past tense for earlier roles, present tense for the current one
_VERB_START = re.compile(
    r"^(?:[A-Z][a-z]{2,}ed|Built|Wrote|Led|Ran|Made|Grew|Won|Taught|Drove|Set|Cut|Took|Gave|Kept|Met|Sold|Held|Began|Found|"
    r"Rebuilt|Rewrote|Oversaw|Shipped|Drew|Chose|Spent|Put|Split|Sent|Brought|Spoke|Understood|Dealt|"
    r"(?:Build|Develop|Lead|Manage|Analy[sz]e|Create|Write|Maintain|Collaborate|Automate|Implement|Deliver|Prepare|Conduct|"
    r"Monitor|Deploy|Migrate|Coordinate|Improve|Reduce|Increase|Mentor|Optimi[sz]e|Visuali[sz]e)s?)\b")


def _title_like(line: str) -> bool:
    """An entry heading line: a name, company, place or tech list. Mostly capitalized words, no final period, not a verb-led sentence."""
    if _TERMINAL.search(line) or len(line) > 110 or line.startswith("- "):
        return False
    words = [w for w in re.findall(r"[^\s,|·•()]+", line) if w.lower() not in _SMALL_WORDS]
    if not words or len(words) > 14:
        return False
    caps = sum(not w[:1].isalpha() or w[:1].isupper() for w in words)
    return caps >= 0.7 * len(words)


def _paragraphs(lines: list[str], wrapped: bool = True) -> list[str]:
    """Layouts without bullet symbols (some PDFs draw dots as graphics, so no text comes out; DOCX paragraphs without list markup).
    Lines with a date range or ' | ', and name-like lines (a company, a place, a project name, a tech list) are entry headings;
    every other line is a bullet. A bullet continues on the next line only when that line starts in lower case, the bullet
    ends with a dangling word (and, of, with …), or, in a PDF, when it fills the line and the next one doesn't open with a verb.
    Paragraphs that already have bullet symbols are returned as is."""
    if any(l.startswith("- ") for l in lines):
        return lines
    body = [l for l in lines if not _is_entry_head(l) and not _title_like(l)]
    if not body or len(body) == len(lines):
        return lines
    wide = 0.85 * max(len(l) for l in body) if wrapped else float("inf")
    out: list[str] = []
    mode = last = ""
    for line in lines:
        if mode == "head" and (out[-1].endswith("|") or _dangles(out[-1])):
            out[-1] = f"{out[-1]} {line}"       # '… | Remote (Ottawa, ON) |' ↵ 'Feb 2023 – Nov 2023'
        elif mode == "body" and (line[:1].islower() or _dangles(out[-1])
                                 or (len(last) >= wide and not _TERMINAL.search(last) and not _VERB_START.match(line)
                                     and not _is_entry_head(line) and not _title_like(line))):
            out[-1] += ("" if re.search(r"\w[-/]$", out[-1]) else " ") + line
        elif _is_entry_head(line) or _title_like(line):
            out.append(line)
            mode = "head"
        else:
            out.append("- " + line)
            mode = "body"
        last = line
    return out


def _edu_groups(lines: list[str]) -> list[list[str]]:
    """Education: only a new school name starts a new entry; Major / Coursework and their wrapped lines belong to the current school."""
    groups: list[list[str]] = []
    for line in lines:
        line = line[2:].strip() if line.startswith("- ") else line
        new_school = SCHOOL_RE.search(line) and not _EDU_DETAIL.match(line)
        if not groups or (new_school and any(SCHOOL_RE.search(x) and not _EDU_DETAIL.match(x) for x in groups[-1])):
            groups.append([line])
        else:
            groups[-1].append(line)
    return groups


def _skill_lines(lines: list[str]) -> list[str]:
    """Wrapped skill lines: '…, boosted trees (ToolA, ToolB,' ↵ 'ToolC), ToolD' are rejoined before splitting."""
    out: list[str] = []
    for line in lines:
        if out and not re.match(r"^[^:]{1,40}:", line) and (line[:1].islower() or _DANGLING.search(out[-1])):
            out[-1] += " " + line
        else:
            out.append(line)
    return out


def _entries(lines: list[str]) -> list[dict[str, Any]]:
    """Experience / projects: a non-bullet line starts a new entry; bullets belong to the current one."""
    entries: list[dict[str, Any]] = []
    for line in lines:
        if line.startswith("- "):
            if not entries:
                entries.append({"head": [], "bullets": []})
            entries[-1]["bullets"].append(line[2:].strip())
        elif entries and not entries[-1]["bullets"] and len(entries[-1]["head"]) < 3:
            entries[-1]["head"].append(line)
        else:
            entries.append({"head": [line], "bullets": []})
    return entries


def _split_location(seg: str) -> tuple[str, str]:
    """'Data Analyst Intern Toronto, ON' → ('Data Analyst Intern', 'Toronto, ON');
    'Research Assistant Remote (Ottawa, ON)' → ('Research Assistant', 'Remote (Ottawa, ON)')."""
    seg = seg.strip()
    if _LOC_ONLY.fullmatch(seg):
        return "", seg
    m = _LOC_TAIL.search(seg)
    if m:
        words = m.group(1).split()
        n = 2 if len(words) > 1 and (words[-2].lower().rstrip(".") in _CITY_PREFIX or words[-1] == "City") else 1
        start = m.end(1) - len(" ".join(words[-n:]))
        pre = _LOC_PRE.search(seg[:start])
        start = pre.start() if pre else start
        return seg[:start].strip(" ,|·–—-"), seg[start:].strip()
    m = re.search(r"\s\(?(Remote|Hybrid|On-?site)\)?$", seg, re.I)
    if m:
        return seg[:m.start()].strip(" ,|·–—-"), m.group(0).strip()
    return seg, ""


def _segments(line: str) -> list[str]:
    return [p.strip(" ,|·–—-") for p in re.split(r"\s+[|·•]\s+|\s+[–—]{1,2}\s+|\s+-\s+|\s{2,}|\|", line) if p.strip(" ,|·–—-")]


def _dates(lines: list[str]) -> tuple[str, str, list[str]]:
    """Take the date range from an entry heading; returns (start, end, line without the dates)."""
    joined = " | ".join(lines)
    rng = RANGE_RE.search(joined)
    if rng:
        return ym(rng["a"]), ym(rng["b"]), [RANGE_RE.sub(" ", l).strip() for l in lines]
    single = DATE_RE.search(joined)
    if single:
        return "", ym(single.group(0)), [l.replace(single.group(0), " ").strip() for l in lines]
    return "", "", lines


def _head_fields(head: list[str]) -> dict[str, str]:
    """Experience entries: company or title may come first (decided by job words); a location at the end of the line is split off."""
    start, end, lines = _dates(head)
    names, loc = [], ""
    for line in lines:
        for seg in _segments(line):
            rest, l = _split_location(seg)
            loc = loc or l
            if rest:
                names.append(rest)
    roles = [n for n in names if ROLE_RE.search(n)]
    title = roles[0] if roles else (names[0] if names else "")
    company = next((n for n in names if n != title), "")
    return {"title": title, "company": company, "location": loc, "start": start, "end": end}


def _inline_tech(line: str, vocab: set[str] = frozenset()) -> tuple[str, str] | None:
    """'NYC Taxi Fare Prediction Python, XGBoost, pandas' → ('NYC Taxi Fare Prediction', 'Python, XGBoost, pandas'):
    a tech list right after the name with no separator. The list's first item is the last word before the first comma,
    or the last two words when they are one known tool ('Apache Airflow', 'Power BI')."""
    parts = line.split(",")
    if len(parts) < 3 or _TERMINAL.search(line) or not all(1 <= len(p.split()) <= 3 for p in parts[1:]):
        return None
    words = parts[0].split()
    k = 2 if len(words) >= 4 and " ".join(words[-2:]).casefold() in vocab else 1
    name, first = " ".join(words[:-k]), " ".join(words[-k:])
    if len(name.split()) < 2:
        return None
    return name, ",".join([first, *parts[1:]])


def _tech_vocab(extra=()) -> set[str]:
    from .skill_evidence import ALIASES, BUILTIN
    known = {*BUILTIN, *(a for v in BUILTIN.values() for a in v), *(a for v in ALIASES.values() for a in v)}
    return {str(x).casefold() for x in [*known, *extra]}


def _project_name(head: list[str], vocab: set[str] = frozenset()) -> str:
    _, _, lines = _dates(head[:1])
    segs = _segments(lines[0]) if lines else []
    name = segs[0] if segs else (head[0] if head else "")
    inline = _inline_tech(name, vocab) if len(segs) == 1 else None
    if inline:
        name = inline[0]
    cleaned = _LINK_LABEL.sub("", name).strip(" ,|·–—-")
    return cleaned if len(cleaned.split()) >= 2 else name


_TECH_LABEL = re.compile(r"^(?:tech(?:nolog(?:y|ies))?|tech stack|stack|tools|built with)\s*[:：]", re.I)


def _project_tech(head: list[str], vocab: set[str] = frozenset()) -> list[str]:
    """Tech stack on the line below the project name (or after | on the same line, or straight after the name): 'PySpark, Databricks, Delta Lake' → list.
    Only lines that look like a list count: labelled Tech: / Stack:, or comma-separated short phrases without a final period."""
    _, _, lines = _dates(head)
    first = _segments(lines[0]) if lines else []
    inline = _inline_tech(first[0], vocab) if len(first) == 1 else None
    cands = ([inline[1]] if inline else first[1:]) + lines[1:]
    for c in cands:
        items = split_skills(c)
        listlike = (len(items) >= 2 and "," in c and not _TERMINAL.search(c)
                    and all(len(i.split()) <= 4 for i in items) and sum(map(len, items)) / len(items) <= 25)
        if items and (_TECH_LABEL.match(c) or listlike):
            return items
    return []


def _education(head: list[str]) -> dict[str, str]:
    _, end, lines = _dates(head)
    detail = " | ".join(l for l in lines if _EDU_DETAIL.match(l))
    segs = [seg for l in lines if not _EDU_DETAIL.match(l) for seg in _segments(l)]
    school = next((x for x in segs if SCHOOL_RE.search(x)), "")
    degree = major = ""
    for seg in segs:
        m = DEGREE_RE.search(seg)
        if m and seg != school:
            degree = m.group(0).strip()
            after = re.match(r"\s*(?:,|in\b|[–—-]|of\b)?\s*([A-Z][\w&'() -]{2,60}?)\s*(?:[,;|]|$)", seg[m.end():])
            major = after.group(1).strip() if after else ""
            break
    if not school:
        school = next((x for x in segs if not DEGREE_RE.search(x)), "")
    school = _split_location(school)[0] or school          # 'University of Toronto Scarborough Toronto, ON' → without the city
    if not major:
        m = re.search(r"\bMajors?\s*[:：]\s*([^;|]+)", detail, re.I)
        major = m.group(1).strip(" .") if m else ""
    return {"school": school, "degree": degree, "major": major, "graduated": end}


def split_skills(line: str) -> list[str]:
    """'Languages: Java, SQL (MySQL, SQLite), Go' → Java, SQL, MySQL, SQLite, Go.
    Don't split at commas in brackets; 'ETL/ELT' becomes two, short forms like 'CI/CD' stay whole."""
    line = re.sub(r"^- ", "", str(line).strip())
    if ":" in line[:40]:
        line = line.split(":", 1)[1]
    parts, cur, depth = [], "", 0
    for ch in line:
        if ch in "([":
            depth += 1
        elif ch in ")]" and depth:
            depth -= 1
        if depth == 0 and ch in ",;|•·":
            parts.append(cur)
            cur = ""
        else:
            cur += ch
    parts.append(cur)
    out: list[str] = []
    for part in parts:
        part = part.strip(" .")
        m = re.fullmatch(r"(.+?)\s*[(\[](.+)[)\]]", part)
        items = [m.group(1)] + re.split(r"[,;]", m.group(2)) if m else [part]
        for item in items:
            item = item.strip(" .")
            pieces = item.split("/")
            if len(pieces) > 1 and all(len(x.strip()) >= 3 and re.fullmatch(r"[\w .+#-]+", x.strip()) for x in pieces):
                out += [x.strip() for x in pieces]
            elif item:
                out.append(item)
    return [s for s in out if (1 < len(s) <= 40 or s in {"R", "C"}) and s.lower() not in {"and", "etc"}]


def rule_parse(text: str, wrapped: bool = True) -> dict[str, Any]:
    """wrapped: the text comes from a PDF, where long bullets wrap onto the next line; DOCX and TXT give one line per paragraph."""
    sec = split_sections(text)
    header = sec.get("header", [])
    name = next((l for l in header[:3] if 1 < len(l.split()) <= 4 and not EMAIL_RE.search(l)
                 and not any(c.isdigit() for c in l)), "")
    name = name.title() if name.isupper() else name          # 'SAM EXAMPLE' → 'Sam Example'
    first, _, last = name.partition(" ")
    links = {m.group(1).split("/")[0].split(".")[0].lower(): "https://" + m.group(0).split("://")[-1].removeprefix("www.")
             for m in URL_RE.finditer(text)}
    phone = PHONE_RE.search(text)
    basics = {"first_name": first, "last_name": last, "email": (EMAIL_RE.search(text) or [""])[0],
              "phone": phone.group(0).strip() if phone else "", "linkedin": links.get("linkedin", ""),
              "github": links.get("github", "")}
    place = re.search(r"(?:^|[|•·]\s*)([A-Z][a-zA-Z .'-]{2,30}),\s*([A-Z]{2})\b", "\n".join(header[:4]), re.M)
    if place:
        basics["city"], basics["province"] = place.group(1).strip(), place.group(2)
    skills = [s for line in _skill_lines(sec.get("skills", [])) for s in split_skills(line)]
    vocab = _tech_vocab(skills)
    experience = []
    for e in _entries(_paragraphs(sec.get("experience", []), wrapped)):
        f = _head_fields(e["head"])
        experience.append({**f, "bullets": e["bullets"]})
    projects = [{"name": _project_name(e["head"], vocab), "tech": _project_tech(e["head"], vocab), "bullets": e["bullets"]}
                for e in _entries(_paragraphs(sec.get("projects", []), wrapped))]
    education = [_education(g) for g in _edu_groups(sec.get("education", []))]
    return {"basics": basics, "education": education, "experience": experience, "projects": projects,
            "skills": list(dict.fromkeys(skills))}


# ---------------------------------------------------------------- 2b. local model parsing
_STR = {"type": "string"}
SCHEMA = {
    "type": "object",
    "properties": {
        "basics": {"type": "object", "properties": {k: _STR for k in (
            "first_name", "last_name", "email", "phone", "city", "province", "country", "linkedin", "github")},
            "required": ["first_name", "last_name", "email"]},
        "education": {"type": "array", "items": {"type": "object", "properties": {
            "school": _STR, "degree": _STR, "major": _STR, "graduated": _STR}, "required": ["school"]}},
        "experience": {"type": "array", "items": {"type": "object", "properties": {
            "title": _STR, "company": _STR, "location": _STR, "start": _STR, "end": _STR,
            "bullets": {"type": "array", "items": _STR}}, "required": ["title", "company", "bullets"]}},
        "projects": {"type": "array", "items": {"type": "object", "properties": {
            "name": _STR, "tech": {"type": "array", "items": _STR},
            "bullets": {"type": "array", "items": _STR}}, "required": ["name", "bullets"]}},
        "skills": {"type": "array", "items": _STR},
    },
    "required": ["basics", "education", "experience", "projects", "skills"],
}
SYSTEM = (
    "You convert a resume into JSON. You are a parser, not a writer.\n"
    "- Copy every bullet EXACTLY as written in the resume (same words, same numbers). Do not rephrase, merge, "
    "shorten or fix grammar.\n"
    "- Never invent anything. If a field is not in the resume, use an empty string.\n"
    "- Dates: 'YYYY-MM' if a month is given, 'YYYY' if only a year, 'present' for current roles.\n"
    "- experience: title is the role (e.g. 'Data Analyst Intern'), company is the organization; copy the location "
    "if one is shown next to the job.\n"
    "- Project names: drop link labels such as 'GitHub project' or 'Demo'.\n"
    "- projects.tech: the tools listed for that project (often the line right under its name), each copied exactly; "
    "[] if none.\n"
    "- skills: individual tool/skill names exactly as listed (e.g. 'Python', 'SQL', 'scikit-learn').\n"
    "- Internships and jobs go to experience; course/personal/research projects go to projects."
)


def _sanitize(raw: dict[str, Any]) -> dict[str, Any]:
    """The shape of model output can't be trusted: a field of the wrong type counts as empty."""
    fields = SCHEMA["properties"]
    basics = raw.get("basics")
    out: dict[str, Any] = {"basics": {k: v for k, v in basics.items()
                                      if k in fields["basics"]["properties"] and isinstance(v, str)}
                           if isinstance(basics, dict) else {}}
    for sect in ("education", "experience", "projects"):
        items = raw.get(sect) if isinstance(raw.get(sect), list) else []
        allowed = fields[sect]["items"]["properties"]
        out[sect] = [{k: v for k, v in x.items() if k in allowed and
                      (allowed[k]["type"] == "array" or isinstance(v, str))}
                     for x in items if isinstance(x, dict)]
        for x in out[sect]:
            if "bullets" in x and not isinstance(x["bullets"], list):
                x["bullets"] = [str(x["bullets"])] if x["bullets"] else []
            if "tech" in x and not isinstance(x["tech"], list):
                x["tech"] = [str(x["tech"])] if x["tech"] else []
    out["skills"] = [str(x) for x in raw.get("skills") or [] if isinstance(x, (str, int, float))] \
        if isinstance(raw.get("skills"), list) else []
    return out


def llm_parse(text: str, llm) -> dict[str, Any] | None:
    res = llm.complete_json("resume_parse", SYSTEM, "RESUME:\n" + text[:12000], SCHEMA)
    return res if isinstance(res, dict) else None


# ---------------------------------------------------------------- 3. word-for-word check
def _canon(s: str) -> str:
    s = s.casefold().replace("’", "'").replace("–", "-").replace("—", "-")
    return re.sub(r"\s+", " ", re.sub(r"[^\w%$+#.@/'-]+", " ", s)).strip()


class Source:
    def __init__(self, text: str):
        self.text = text
        self.canon = _canon(text)
        self.lines = [BULLET_RE.sub("", l).strip() for l in text.split("\n") if l.strip()]
        self.canon_lines = [_canon(l) for l in self.lines]

    def contains(self, value: str) -> bool:
        v = _canon(value)
        return bool(v) and re.search(rf"(?<!\w){re.escape(v)}(?!\w)", self.canon) is not None

    def closest_line(self, value: str) -> tuple[str, float]:
        v = _canon(value)
        best, score = "", 0.0
        for raw, c in zip(self.lines, self.canon_lines):
            r = difflib.SequenceMatcher(None, v, c, autojunk=False).ratio()
            if r > score:
                best, score = raw, r
        return best, score


def verify(draft: dict[str, Any], text: str, snap_at: float = 0.80) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    """Returns (checked draft, field-by-field table). Bullets are replaced with the source line; anything without a source is marked missing."""
    src = Source(text)
    d = deepcopy(draft)
    checks: list[dict[str, Any]] = []
    # Models often copy dates as written ('Jun 2026'); normalize to YYYY-MM, then check (the source must still contain it)
    for e in d.get("education") or []:
        if e.get("graduated"):
            e["graduated"] = ym(str(e["graduated"])) or str(e["graduated"])
    for e in d.get("experience") or []:
        for k in ("start", "end"):
            if e.get(k):
                e[k] = ym(str(e[k])) or str(e[k])

    def check_str(path: str, value: Any, kind: str = "text") -> None:
        value = "" if value is None else str(value).strip()
        if not value:
            return
        if kind == "date":
            ok = value == "present" and re.search(r"\b(?:present|current|now|today)\b|至今", text, re.I) or _date_in(value, text)
            checks.append({"path": path, "value": value, "status": "verbatim" if ok else "missing"})
            return
        if kind == "url":
            ok = src.contains(value.split("://")[-1].removeprefix("www.").rstrip("/"))
            checks.append({"path": path, "value": value, "status": "verbatim" if ok else "missing"})
            return
        checks.append({"path": path, "value": value, "status": "verbatim" if src.contains(value) else "missing"})

    b = d.setdefault("basics", {})
    for k in ("first_name", "last_name"):                 # turn an all-caps name into initial capitals (the check ignores case)
        if isinstance(b.get(k), str) and len(b[k]) > 1 and b[k].isupper():
            b[k] = b[k].title()
    for k in ("first_name", "last_name", "email", "phone", "city", "province", "country"):
        check_str(f"basics.{k}", b.get(k))
    for k in ("linkedin", "github"):
        if isinstance(b.get(k), str) and b[k].strip() and "://" not in b[k]:
            b[k] = "https://" + b[k].strip().removeprefix("www.")
        check_str(f"basics.{k}", b.get(k), "url")
    for i, e in enumerate(d.get("education") or []):
        for k in ("school", "degree", "major"):
            check_str(f"education[{i}].{k}", e.get(k))
        check_str(f"education[{i}].graduated", e.get("graduated"), "date")
    for sect, name_key in (("experience", "title"), ("projects", "name")):
        for i, e in enumerate(d.get(sect) or []):
            keys = ("title", "company", "location") if sect == "experience" else ("name",)
            for k in keys:
                check_str(f"{sect}[{i}].{k}", e.get(k))
            for k in ("start", "end") if sect == "experience" else ():
                check_str(f"{sect}[{i}].{k}", e.get(k), "date")
            fixed = []
            for bullet in e.get("bullets") or []:
                bullet = str(bullet).strip()
                if not bullet:
                    continue
                path = f"{sect}[{i}].bullets[{len(fixed)}]"
                if src.contains(bullet):
                    checks.append({"path": path, "value": bullet, "status": "verbatim"})
                    fixed.append(bullet)
                    continue
                line, score = src.closest_line(bullet)
                if score >= snap_at:
                    checks.append({"path": path, "value": line, "status": "snapped", "model_text": bullet,
                                   "similarity": round(score, 3)})
                    fixed.append(line)
                else:
                    checks.append({"path": path, "value": bullet, "status": "missing", "closest": line,
                                   "similarity": round(score, 3)})
                    fixed.append(bullet)
            e["bullets"] = fixed
            if sect == "projects" and "tech" in e:      # project tech: each item is checked against the source, like skills
                tech: list[str] = []
                for raw in e.get("tech") or []:
                    for t in split_skills(str(raw)):
                        if t not in tech:
                            checks.append({"path": f"projects[{i}].tech.{t}", "value": t,
                                           "status": "verbatim" if src.contains(t) else "missing"})
                            tech.append(t)
                e["tech"] = tech
    skills = []
    for raw in d.get("skills") or []:
        for s in split_skills(str(raw)):              # 'Languages: Python, SQL (PostgreSQL)' → Python, SQL, PostgreSQL
            if s not in skills:
                checks.append({"path": f"skills.{s}", "value": s, "status": "verbatim" if src.contains(s) else "missing"})
                skills.append(s)
    d["skills"] = skills
    return d, checks


def _date_in(value: str, text: str) -> bool:
    m = re.fullmatch(r"((?:19|20)\d{2})(?:-(\d{2}))?", value)
    if not m:
        return False
    year, mon = m.group(1), m.group(2)
    if not mon:
        return bool(re.search(rf"(?<!\d){year}(?!\d)", text))
    if not 1 <= int(mon) <= 12:
        return False
    if re.search(rf"(?<!\d){year}\s*[/.-]\s*0?{int(mon)}(?!\d)", text):
        return True
    return any(ym(m.group()) == value for m in DATE_RE.finditer(text)
               if (m["m"] or m["mm"]) and (not m.start() or not text[m.start()-1].isalnum())
               and (m.end() == len(text) or not text[m.end()].isdigit()))


def structure_warnings(draft: dict[str, Any], uncertain=()) -> list[str]:
    """A word-for-word check only proves the sentence is in the source, not that it's in the right field. This looks for suspicious structure and shows it to you."""
    w = [f"Possibly a line-break hyphen: {word}" for word in uncertain]
    for i, e in enumerate(draft.get("experience") or []):
        title, company = str(e.get("title") or ""), str(e.get("company") or "")
        label = company or title or f"entry {i + 1}"
        if title.isupper() and len(title.split()) >= 2:
            w.append(f"Role “{label}”: the job title looks like a section heading; another section may have been merged into experience")
        if not title or not company:
            w.append(f"Role “{label}” is missing: {'title' if not title else 'company'}")
        elif not ROLE_RE.search(title) and ROLE_RE.search(company):
            w.append(f"Role “{label}”: title and company may be swapped")
        if not e.get("start") and not e.get("end"):
            w.append(f"Role “{label}” has no dates")
        if not e.get("bullets"):
            w.append(f"Role “{label}” has no bullets")
    for i, p in enumerate(draft.get("projects") or []):
        name = str(p.get("name") or "")
        if not name or len(name) > 90 or name.endswith("."):
            w.append(f"Project {i + 1}: the name “{name[:40]}” reads like a sentence; a line break may have been missed")
        if not p.get("bullets"):
            w.append(f"Project “{name[:40]}” has no bullets")
    for i, ed in enumerate(draft.get("education") or []):
        if not ed.get("school"):
            w.append(f"Education {i + 1} has no school name")
        elif not SCHOOL_RE.search(str(ed["school"])) and DEGREE_RE.search(str(ed["school"])):
            w.append(f"Education “{ed['school']}” looks like a degree, not a school")
        if ed.get("degree") and not DEGREE_RE.search(str(ed["degree"])):
            w.append(f"Education “{ed.get('school') or i + 1}”: “{ed['degree']}” doesn't look like a degree (maybe a minor or course)")
        if not ed.get("graduated"):
            w.append(f"Education “{ed.get('school') or i + 1}” has no graduation date")
    if not draft.get("experience") and not draft.get("projects"):
        w.append("No experience or projects found: check the resume's section headings (e.g. EXPERIENCE / PROJECTS)")
    if not draft.get("skills"):
        w.append("No skills found")
    return w


def _fill_from_rules(raw: dict[str, Any], rules: dict[str, Any]) -> None:
    """Models often leave out locations / dates: match entries by company or title with the rule-based parse and fill the gaps (still checked word for word afterwards)."""
    for e in raw.get("experience") or []:
        matches = []
        for candidate in rules.get("experience") or []:
            shared = [k for k in ("company", "title") if e.get(k) and candidate.get(k)]
            if shared and all(_canon(e[k]) == _canon(candidate[k]) for k in shared):
                matches.append(candidate)
        r = matches[0] if len(matches) == 1 else None
        for k in ("location", "start", "end"):
            if r and r.get(k) and not str(e.get(k) or "").strip():
                e[k] = r[k]
        if r and r.get("start") and r.get("end"):          # dates: the rules read them from the range on the same line, which is more reliable than the model
            e["start"], e["end"] = r["start"], r["end"]
    projects = {_canon(r["name"]): r for r in rules.get("projects") or [] if r.get("name")}
    for e in raw.get("projects") or []:
        r = projects.get(_canon(str(e.get("name") or "")))
        if r and r.get("tech") and not e.get("tech"):
            e["tech"] = list(r["tech"])
    schools = {_canon(r["school"]): r for r in rules.get("education") or [] if r.get("school")}
    for e in raw.get("education") or []:
        r = schools.get(_canon(str(e.get("school") or "")))
        for k in ("degree", "major", "graduated"):
            if r and r.get(k) and not str(e.get(k) or "").strip():
                e[k] = r[k]
        if r and r.get("graduated"):                       # models often take the start date for the graduation date ('Sep 2022 – Oct 2026' → 2022-09)
            e["graduated"] = r["graduated"]
        if r and r.get("degree") and e.get("degree") and not DEGREE_RE.search(str(e["degree"])):
            e["degree"] = r["degree"]                      # 'Minors' isn't a degree


def summarize(checks: list[dict[str, Any]]) -> dict[str, int]:
    out = {"verbatim": 0, "snapped": 0, "missing": 0}
    for c in checks:
        out[c["status"]] = out.get(c["status"], 0) + 1
    return out


# ---------------------------------------------------------------- 4. merging into the profile


def _blank(v: Any) -> bool:
    return v is None or (isinstance(v, str) and v.strip() in PLACEHOLDERS) or v == [] or v == ["..."]


def drop_missing(draft: dict[str, Any], checks: list[dict[str, Any]]) -> dict[str, Any]:
    """Fields not found in the source are not saved by default (you can add them back by hand in the interface)."""
    d = deepcopy(draft)
    missing = {c["path"] for c in checks if c["status"] == "missing"}
    for key in list(d.get("basics") or {}):
        if f"basics.{key}" in missing:
            del d["basics"][key]
    for sect in ("education", "experience", "projects"):
        for i, e in enumerate(d.get(sect) or []):
            for key in list(e):
                if f"{sect}[{i}].{key}" in missing:
                    del e[key]
            if sect == "education":
                continue
            e["bullets"] = [b for j, b in enumerate(e.get("bullets") or []) if f"{sect}[{i}].bullets[{j}]" not in missing]
            if sect == "projects" and "tech" in e:
                e["tech"] = [t for t in e.get("tech") or [] if f"projects[{i}].tech.{t}" not in missing]
    d["skills"] = [s for s in d.get("skills") or [] if f"skills.{s}" not in missing]
    return d


_NAME_STOP = {"and", "the", "of", "a", "an", "for", "to", "in", "on", "with", "model", "models", "system", "systems",
              "project", "platform", "pipeline"}


def _norm_key(s: Any) -> str:
    return re.sub(r"[^a-z0-9]+", " ", str(s or "").casefold()).strip()


def _name_tokens(s: Any) -> set[str]:
    return {w for w in _norm_key(s).split() if w not in _NAME_STOP and len(w) > 1}


def same_project(a: Any, b: Any) -> bool:
    """The same project often has another name in another resume version: 'Churn Default Risk Model' ≈ 'Churn Risk and Model
    Stability Platform'. They count as one with at least two shared content words covering over half of the shorter name."""
    ta, tb = _name_tokens(a), _name_tokens(b)
    common = ta & tb
    return bool(ta and tb) and len(common) >= min(2, len(ta), len(tb)) and len(common) / min(len(ta), len(tb)) >= 0.5


def _same_experience(a: dict, b: dict) -> bool:
    if not _norm_key(a.get("company")) or _norm_key(a.get("company")) != _norm_key(b.get("company")):
        return False
    sa, sb = str(a.get("start") or ""), str(b.get("start") or "")
    return not sa or not sb or sa == sb or _norm_key(a.get("title")) == _norm_key(b.get("title"))


def _near_dup(a: str, b: str, at: float = 0.95) -> bool:
    ca, cb = _canon(a), _canon(b)
    return ca == cb or difflib.SequenceMatcher(None, ca, cb, autojunk=False).ratio() >= at


def _union_list(old: list, new: list, same) -> list:
    out = list(old)
    for x in new:
        if not any(same(x, y) for y in out):
            out.append(x)
    return out


def _union_item(dst: dict, src: dict) -> None:
    """Same role / project: fill empty fields, union the bullets (of near-identical sentences the first one stays) and union the tech."""
    for k, v in src.items():
        if k in ("bullets", "tech"):
            continue
        if v and _blank(dst.get(k)):
            dst[k] = v
    if "bullets" in dst or "bullets" in src:
        dst["bullets"] = _union_list([b for b in dst.get("bullets") or [] if isinstance(b, str)],
                                     [b for b in src.get("bullets") or [] if isinstance(b, str)], _near_dup)
    if dst.get("tech") or src.get("tech"):
        dst["tech"] = _union_list(list(dst.get("tech") or []), list(src.get("tech") or []), _same_term)


def _same_school(a: dict, b: dict) -> bool:
    """Same school: merged into one unless both entries have real, different degrees (bachelor + master); split-off entries like 'Minors' are folded back."""
    if not _norm_key(a.get("school")) or _norm_key(a.get("school")) != _norm_key(b.get("school")):
        return False
    da, db = str(a.get("degree") or ""), str(b.get("degree") or "")
    return not (DEGREE_RE.search(da) and DEGREE_RE.search(db)) or _norm_key(da) == _norm_key(db)


def _same_term(x: Any, y: Any) -> bool:
    """'Airflow' and 'Apache Airflow', or 'sklearn' and 'sklearn', count as the same tech term."""
    a, b = str(x).casefold().strip(), str(y).casefold().strip()
    return a == b or bool(re.search(rf"(?<![\w+#.]){re.escape(a)}(?![\w+#])", b) or re.search(rf"(?<![\w+#.]){re.escape(b)}(?![\w+#])", a))


SAME_ITEM = {"experience": _same_experience,
             "projects": lambda a, b: same_project(a.get("name"), b.get("name")),
             "education": lambda a, b: _same_school(a, b)}


def merge_into_profile(profile: dict[str, Any], draft: dict[str, Any], overwrite_basics: bool = False,
                       union: bool = False) -> dict[str, Any]:
    """Merge a parsed draft into the profile. union=False: sections in the draft replace the whole section (used while the profile is still the template; duplicates
    inside the draft are still merged, e.g. when the model splits a minor into its own education entry);
    union=True: merge with the existing profile (several resume versions): the same role / project / school becomes one entry,
    bullets and tech are unioned, and one of any near-identical sentences is kept. The first name seen wins."""
    out = strip_template(profile)
    basics = out.setdefault("basics", {})
    for k, v in (draft.get("basics") or {}).items():
        if v and (overwrite_basics or _blank(basics.get(k))):
            basics[k] = v
    for sect in ("education", "experience", "projects"):
        items = [deepcopy(x) for x in draft.get(sect) or [] if any(v for v in x.values())]
        if not items:
            continue
        merged = [] if not union else [x for x in out.get(sect) or [] if isinstance(x, dict)]
        for x in items:
            hit = next((m for m in merged if SAME_ITEM[sect](m, x)), None)
            if hit is None:
                merged.append(x)
            else:
                _union_item(hit, x)
        out[sect] = merged
    groups = [([g] if isinstance(g, str) else list(g)) for g in out.get("skills") or [] if g]
    known = {a.casefold() for g in groups for a in g}
    for s in draft.get("skills") or []:
        s = str(s).strip()
        if s and s.casefold() not in known:          # compare without case, keep the resume's spelling (XGBoost, not xgboost)
            groups.append([s])
            known.add(s.casefold())
    out["skills"] = groups
    return out


def parse_resume(data: bytes, filename: str, llm=None) -> dict[str, Any]:
    """The whole process (without saving): returns the source text, method used, checked draft and check table."""
    uncertain = []
    text = extract_text(data, filename, uncertain=uncertain)
    method, raw = "rules", None
    if llm is not None:
        raw = llm_parse(text, llm)
        if raw is not None:
            method = "local_model"
    rules = rule_parse(text, wrapped=filename.lower().endswith(".pdf") or data[:5] == b"%PDF-")
    if raw is None:
        raw = rules
    else:   # fields the model missed are filled from the rule-based result (both go through the same word-for-word check)
        raw = _sanitize(raw)
        basics = raw["basics"]
        for k, v in rules["basics"].items():
            if v and not str(basics.get(k) or "").strip():
                basics[k] = v
        for sect in ("education", "experience", "projects", "skills"):
            if not raw.get(sect) and rules.get(sect):
                raw[sect] = rules[sect]
        _fill_from_rules(raw, rules)
    draft, checks = verify(raw, text)
    return {"text": text, "method": method, "draft": draft, "checks": checks, "summary": summarize(checks),
            "warnings": structure_warnings(draft, uncertain), "rules_draft": rules if method != "rules" else None}
