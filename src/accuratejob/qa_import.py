"""Import questions and answers you already prepared (behavioural questions and the like) into the answer bank.

Only DOCX, TXT and Markdown are read: their paragraphs come out exactly as written. PDF is not accepted because
its line breaks and columns often get lost, which would split questions and answers in the wrong place.

The file is split by rules, with no model and no rewording (only Markdown marks are removed). How questions are found,
in this order; the first one that occurs in the file is used for the whole file:
  labels    "Q: ..." / "Question 3: ..." / "问题：..." (with optional "A:" / "Answer:" lines)
  headings  Markdown # headings or Word heading styles
  wording   a paragraph that reads like an interview question; these entries are marked for checking

Nothing is saved here: the interface shows every entry, you correct and tick them, and only then they enter the form.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any
from xml.etree import ElementTree

from .docx_read import DocxError, read_parts

SUFFIXES = (".docx", ".txt", ".md", ".markdown")
MAX_BYTES = 10 * 1024 * 1024
MAX_LINE = 5000          # a longer paragraph is kept as plain text: it is no question, label or heading
MIN_ANSWER_WORDS, MAX_ANSWER_WORDS = 20, 450


class QAImportError(ValueError):
    """The file can't be read reliably; the message is shown to the user."""


@dataclass
class Para:
    text: str
    heading: bool = False
    lost: bool = False          # something visible here (image, symbol, formula...) has no text to copy


# ---------------------------------------------------------------- reading the file
def read_paragraphs(data: bytes, filename: str) -> list[Para]:
    suffix = Path(filename or "").suffix.lower()
    if suffix not in SUFFIXES:
        raise QAImportError("Only DOCX, TXT and Markdown are supported here. Save a PDF or DOC file as DOCX first")
    if len(data) > MAX_BYTES:
        raise QAImportError("File is over 10 MB")
    if suffix == ".docx":
        return _docx(data)
    text = _decode(data).replace("\r\n", "\n").replace("\r", "\n")
    out, fenced = [], False
    for line in text.split("\n"):
        if suffix != ".txt" and len(line) <= MAX_LINE:
            if re.match(r"\s*(?:```|~~~)", line):
                fenced = not fenced
            m = None if fenced else re.match(r"\s{0,3}#{1,6}\s+(\S.*)$", line)
            if m:
                title = m[1].rstrip()
                start, _, end = title.rpartition(" ")
                if start and not end.strip("#"):              # "## Title ##"
                    title = start.rstrip()
                out.append(Para(_unmark(title), heading=True))
                continue
            line = line if fenced else _unmark(line)
        out.append(Para(line.rstrip()))
    return out


def _decode(data: bytes) -> str:
    """A wrong guess would save garbled text, so only encodings that can be recognized for certain are accepted."""
    try:
        if data[:2] in (b"\xff\xfe", b"\xfe\xff"):
            return data.decode("utf-16")
        text = data.decode("utf-8-sig")
    except UnicodeDecodeError as exc:
        raise QAImportError("Unknown text encoding. Save the file as UTF-8 and try again") from exc
    if "\0" in text:
        raise QAImportError("This is not a text file")
    return text


def _unmark(line: str) -> str:
    """Remove Markdown emphasis and escapes; the words stay as they are."""
    line = re.sub(r"(\*\*|__)(?=\S)(.+?)(?<=\S)\1", r"\2", line)
    line = re.sub(r"(?<![\w*])\*(?=[^\s*])([^*]+?)(?<=\S)\*(?![\w*])", r"\1", line)
    return re.sub(r"\\([*_#\[\]().!`-])", r"\1", line)


W = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
# deleted / moved-away text and the second copy of text boxes are not part of what Word shows
_HIDDEN = {W + "del", W + "moveFrom", "{http://schemas.openxmlformats.org/markup-compatibility/2006}Fallback"}
_CHARS = {W + "tab": "\t", W + "ptab": "\t", W + "br": "\n", W + "cr": "\n", W + "noBreakHyphen": "-"}
_NO_TEXT = {W + x for x in ("sym", "drawing", "pict", "object", "footnoteReference", "endnoteReference")} | {
    "{http://schemas.openxmlformats.org/officeDocument/2006/math}oMath"}


def _docx(data: bytes) -> list[Para]:
    try:
        document, style_xml = read_parts(data, "word/document.xml", "word/styles.xml")
        root = ElementTree.fromstring(document)
        styles = _heading_styles(style_xml) if style_xml else set()
    except DocxError as exc:
        raise QAImportError(str(exc)) from exc
    except ElementTree.ParseError as exc:
        raise QAImportError("Not a valid .docx file") from exc
    out: list[Para] = []

    def text_of(el) -> str:
        if el.tag in _HIDDEN or el.tag == W + "p":
            return ""
        if el.tag == W + "t":
            return el.text or ""
        if el.tag in _CHARS:
            return _CHARS[el.tag]
        return "".join(text_of(c) for c in el)

    def lost(el) -> bool:
        if el.tag in _HIDDEN:
            return False
        if el.tag in _NO_TEXT:
            return next(el.iter(W + "txbxContent"), None) is None      # the text of a text box is read by walk()
        return any(c.tag != W + "p" and lost(c) for c in el)

    def walk(el) -> None:
        if el.tag in _HIDDEN:
            return
        if el.tag == W + "p":
            style = el.find(f"{W}pPr/{W}pStyle")
            heading = style is not None and style.get(W + "val") in styles
            body = "".join(text_of(c) for c in el if c.tag != W + "pPr")
            missing = lost(el)
            out.extend(Para(x.rstrip(), heading, missing) for x in body.split("\n"))
        for c in el:
            walk(c)
    try:
        walk(root)
    except RecursionError as exc:
        raise QAImportError("Not a valid .docx file") from exc
    return out


def _heading_styles(xml: bytes) -> set[str]:
    """Style IDs whose name is "heading N" or "Title" (IDs are translated in non-English Word, names are not)."""
    return {s.get(W + "styleId") for s in ElementTree.fromstring(xml).iter(W + "style")
            if (n := s.find(W + "name")) is not None and re.match(r"(?:heading \d|title$)", n.get(W + "val") or "", re.I)}


# ---------------------------------------------------------------- splitting
# Whitespace is always tied to the sign or number after it: "\s*#?\s*\d*\s*" takes seconds on a line full of spaces.
_Q = re.compile(r"^\s*(?:[-*•]\s+)?(?:(?:BQ|Q|Question)(?:\s*#)?(?:\s*\d+)?\s*[:：.)、]|"
                r"(?:BQ|Q|Question)(?:\s*#)?\s*\d+(?:\s*[-–—])?\s+|"
                r"(?:问题|问)(?:\s*\d+)?\s*[:：.、])\s*(?P<t>.*)$", re.I)
_A = re.compile(r"^\s*(?:[-*•]\s+)?(?:A|Answer|My answer|答案|回答|答)(?:\s*\d+)?\s*[:：]\s*(?P<t>.*)$", re.I)
# "S: ..." or "Task: ..." before any answer label: the answer is in STAR form, so a later "A:" means Action
_STAR_START = re.compile(r"^\W*(?:STAR|S|T|Situation|Background|Context|Task|情境|背景|任务)\s*(?:[:：]|[-–—]\s)", re.I)
_STAR_LABEL = re.compile(r"^\W*(?:(?:STAR|S|T|A|R|Situations?|Background|Context|Tasks?|Actions?|Results?|情境|背景|任务|行动|结果)\s*(?:[:：]|[-–—]\s)|"
                         r"(?:Situations?|Tasks?|Actions?|Results?|情境|背景|任务|行动|结果)\W*$)", re.I)
_NUMBER = re.compile(r"^\s*(?:[-*•]\s+|\(?\d{1,3}[.)、]\s*)")
_STAR = re.compile(r"^\W*(?:STAR|S|T|A|R|L|Situation|Background|Context|Task|Action|Actions|Result|Results|Outcome|Learning|"
                   r"Learnings|Lesson|Reflection|Takeaways?|情境|背景|任务|行动|结果|反思)\W*$", re.I)
_ASKS = re.compile(r"^(?:(?:can|could|would) you (?:please )?)?(?:please )?(?:tell (?:me|us)|describe|give (?:me|us)? ?an? example|"
                   r"share|walk (?:me|us)|talk about|explain|why|what|how|when|where|who|which|have you|do you|are you|"
                   r"introduce yourself)\b|^(?:请|介绍|描述|说说|讲|分享|为什么|什么|如何|怎么|你)", re.I)


def _reads_like_question(text: str) -> bool:
    t = _NUMBER.sub("", text).strip()
    if not t or len(t.split()) > 45 or len(t) > 320 or not _ASKS.match(t):
        return False
    return t.endswith(("?", "？")) or (len(re.findall(r"[.!。！](?:\s|$)", t)) <= 1 and
                                      not re.match(r"(?:why|what|how|when|where|who|which|你|什么|如何|怎么)", t, re.I))


def split(paras: list[Para]) -> dict[str, Any]:
    def match(pattern, text):
        return pattern.match(text) if len(text) <= MAX_LINE else None

    if any(match(_Q, p.text) for p in paras):
        mode = "labels"
    elif any(p.heading and not _STAR.match(p.text) for p in paras):
        mode = "headings"
    else:
        mode = "wording"
    entries: list[dict[str, Any]] = []
    ignored: list[str] = []
    cur: dict[str, Any] | None = None
    for p in paras:
        text = p.text
        m = match(_Q, text) if mode == "labels" else None
        starts = bool(m) or (mode == "headings" and p.heading and not _STAR.match(text)) or (
            mode == "wording" and _reads_like_question(text))
        if starts:
            cur = {"question": (m["t"] if m else _NUMBER.sub("", text)).strip(), "lines": [], "labelled": False, "lost": p.lost}
            entries.append(cur)
            continue
        if cur is None:
            if text.strip():
                ignored.append(text.strip())
            continue
        cur["lost"] = cur["lost"] or p.lost
        if not cur["labelled"] and cur["question"] and match(_STAR_START, text):
            cur["labelled"] = True                        # the answer starts here, label and all
            cur["question"] = " ".join(x for x in [cur["question"], *map(str.strip, cur["lines"])] if x)
            cur["lines"] = [text]
            continue
        a = None if cur["labelled"] else match(_A, text)
        if a:
            # with an "A:" label, everything between it and "Q:" still belongs to the question
            cur["question"] = " ".join(x for x in [cur["question"], *map(str.strip, cur["lines"])] if x)
            cur["lines"], cur["labelled"] = [a["t"]], True
        elif not cur["question"] and text.strip():
            cur["question"] = text.strip()                # "Q1:" alone on its line
        else:
            cur["lines"].append(text)
    items = []
    for e in entries:
        answer = re.sub(r"\n{3,}", "\n\n", "\n".join(e["lines"])).strip()
        if mode == "headings" and not answer and not _reads_like_question(e["question"]):
            ignored.append(e["question"])                 # a section title, not a question
            continue
        items.append({"question": e["question"], "answer": answer, "question_type": guess_type(e["question"]),
                      "issues": _issues(e["question"], answer, mode, e["lost"])})
    return {"mode": mode, "items": items, "ignored": ignored}


def _issues(question: str, answer: str, mode: str, lost: bool = False) -> list[str]:
    out = []
    if lost:
        out.append("The Word file has something here that can't be copied as text (image, symbol, formula or footnote): compare with the original")
    if not question:
        out.append("No question found")
    if not answer:
        return out + ["No answer found under this question"]
    han = len(re.findall(r"[\u3400-\u9fff]", answer))
    n = len(answer.split())
    if han > 0.2 * len(answer):
        out.append("Not in English: applications are written in English, so translate it yourself first")
    elif n < MIN_ANSWER_WORDS:
        out.append(f"Very short answer: {n} words")
    if n > MAX_ANSWER_WORDS:
        out.append(f"Long answer: {n} words; several answers may have been joined")
    if mode == "wording":
        out.append("No label or heading: the question was recognized by its wording, so check where it was split")
    elif any(_reads_like_question(x) and x.strip().endswith(("?", "？")) for x in answer.split("\n")):
        out.append("The answer contains a line that looks like another question")
    if any(_STAR_LABEL.match(x) for x in answer.split("\n")):
        out.append("The answer has section labels (Situation, Task…): remove them if you don't want them in an application")
    return out


_TYPES = [
    ("cover_letter", r"cover letter|求职信"),
    ("why_company", r"why (?:do you want to (?:work|join)|us\b|our|this company)|about our company|为什么.*公司"),
    ("why_role", r"why (?:are you interested|this (?:role|job|position)|did you apply)|interest\w* in (?:this|the) (?:role|position|job)|为什么.*(?:岗位|职位)"),
    ("failure", r"\b(?:fail\w*|mistakes?|regret|setback|went wrong)\b|失败|错误"),
    ("teamwork", r"\b(?:team\w*|conflict|disagree\w*|coworkers?|colleagues?|stakeholders?|non-technical|collaborat\w*|communicat\w*)\b|团队|冲突|沟通"),
    ("learning", r"\b(?:learn\w*|unfamiliar|new (?:tool|skill|technology))\b|学习"),
    ("challenge", r"\b(?:challeng\w*|difficult|hard(?:est)?|obstacle|tight deadline|pressure|solved?)\b|困难|挑战|难题"),
    ("project", r"\b(?:projects?|proud\w*|accomplish\w*|achievements?)\b|项目|成就"),
    ("strength", r"\b(?:strengths?|about yourself|introduce yourself|why should we hire)\b|优势|自我介绍"),
]


def guess_type(question: str) -> str:
    return next((t for t, pattern in _TYPES if re.search(pattern, question[:1000], re.I)), "other")


def parse_file(data: bytes, filename: str) -> dict[str, Any]:
    result = split(read_paragraphs(data, filename))
    if not result["items"]:
        raise QAImportError("No questions found. Start each question with “Q:” or make it a heading, then try again")
    return {"filename": Path(filename).name, **result}
