"""Resume and cover letter as Word or PDF files, ready to upload.

The content is what the run chose: your own bullets in the order picked for this job (package.json → resume), and the letter
as it stands in cover_letter.md with your edits. Nothing is reworded; a bullet you have since removed from your profile is
left out, and the export says so. Layout is one plain column with real headings, bullets and selectable text, so that
application systems can read it.

Files go to <package>/export/. A file you changed by hand is never overwritten: the new one gets a number.
"""

from __future__ import annotations

import io
import json
import re
import unicodedata
import zipfile
from hashlib import sha256
from pathlib import Path
from typing import Any
from xml.sax.saxutils import escape

from .checks.finalize import deliverable

FORMATS = ("docx", "pdf")
KINDS = ("resume", "cover_letter")
SECTIONS = ["education", "experience", "projects", "skills"]
Block = tuple[str, ...]          # (kind, text) or ("entry", left, right, second line)

# Usual spelling of names people type in lower case in the skills list
SPELLING = {x.casefold(): x for x in """Python SQL PostgreSQL MySQL SQLite MongoDB Redis Snowflake BigQuery Redshift Databricks Spark PySpark Hadoop
    Kafka Airflow dbt Docker Kubernetes Terraform Git GitHub GitLab Linux Bash AWS Azure GCP pandas NumPy SciPy scikit-learn XGBoost LightGBM
    PyTorch TensorFlow Keras Tableau Looker Excel Java JavaScript TypeScript React FastAPI Flask Django SAS SPSS MATLAB Scala
    Go Rust Julia ETL LLM RAG NLP MLflow Jenkins Jira Selenium Streamlit Plotly matplotlib seaborn""".split()}
SPELLING.update({x.casefold(): x for x in ("Power BI", "R", "C++", "C#", "A/B testing", "CI/CD", "Google Cloud", "GitHub Actions")})


class ExportError(ValueError):
    """The message is shown to the user."""


def _clean(value: Any) -> str:
    text = "" if value is None else str(value)
    text = text.translate({0x2011: "-", 0x2212: "-", 0x00A0: " ", 0x202F: " ", 0x2009: " ", 0x200B: None, 0xFEFF: None})
    return "".join(c for c in text if c in "\n\t" or unicodedata.category(c) != "Cc").strip()


def _month(value: Any) -> str:
    text = _clean(value)
    m = re.fullmatch(r"(\d{4})-(\d{1,2})(?:-\d{1,2})?", text)
    if m and 1 <= int(m[2]) <= 12:
        return f"{'Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec'.split()[int(m[2]) - 1]} {m[1]}"
    return text[:1].upper() + text[1:]


def _dates(start: Any, end: Any) -> str:
    return " – ".join(x for x in (_month(start), _month(end)) if x)


def _link(url: Any) -> str:
    return re.sub(r"^https?://(?:www\.)?|/+$", "", _clean(url))


def _join(*parts: Any, sep: str = ", ") -> str:
    return sep.join(x for x in (_clean(p) for p in parts) if x and x not in {"...", "…"})


def header(profile: dict[str, Any]) -> list[Block]:
    b = profile.get("basics") or {}
    name = _join(b.get("first_name"), b.get("last_name"), sep=" ")
    if not name or name == "YOUR_FIRST_NAME":
        raise ExportError("Add your name under “Resume & profile” first")
    contact = _join(_join(b.get("city"), b.get("province")), b.get("phone"), b.get("email"), _link(b.get("linkedin")), _link(b.get("github")),
                    _link(b.get("website")), sep="  |  ")
    return [("name", name), *([("contact", contact)] if contact else [])]


def _spelled(skill: str, own: str) -> str:
    """Your own capital letters win: from your bullets, then the usual spelling, then the list as written."""
    if skill != skill.lower():
        return skill
    if skill in SPELLING:
        return SPELLING[skill]
    found = re.search(rf"(?<!\w){re.escape(skill)}(?!\w)", own, re.I)
    return found.group() if found and found.group()[0].isupper() and not found.group().istitle() else skill


def resume_blocks(profile: dict[str, Any], plan: dict[str, Any], sections: list[str] | None = None) -> tuple[list[Block], list[str]]:
    """The one-column resume for one job, and what you should know about it."""
    notices: list[str] = []
    roles = [e for e in profile.get("experience") or [] if isinstance(e, dict)]
    projects = [p for p in profile.get("projects") or [] if isinstance(p, dict)]
    dropped = 0

    def chosen(planned: list[dict], item: dict) -> list[Block]:
        nonlocal dropped
        current = {_clean(b) for b in item.get("bullets") or []}
        keep = [_clean(b.get("text")) for b in planned if b.get("keep", True)]
        dropped += sum(b not in current for b in keep)
        return [("bullet", b) for b in keep if b in current]

    def education() -> list[Block]:
        out: list[Block] = []
        for e in profile.get("education") or []:
            if isinstance(e, dict) and _clean(e.get("school")):
                out.append(("entry", _clean(e["school"]), _dates(e.get("start"), e.get("graduated") or e.get("end")), _join(e.get("degree"), e.get("major"))))
        return out

    def experience() -> list[Block]:
        out: list[Block] = []
        planned = list(plan.get("sections") or [])
        for e in roles:                       # your order: roles stay chronological
            s = next((s for s in planned if s.get("title") == e.get("title", "") and s.get("company") == e.get("company", "")
                      and s.get("dates") == f"{e.get('start', '')} – {e.get('end', '')}".strip(" –")), None)
            if s:
                planned.remove(s)
                out.append(("entry", _join(e.get("title"), e.get("company")), _dates(e.get("start"), e.get("end")), _clean(e.get("location"))))
                out += chosen(s.get("bullets") or [], e)
        return out

    def project() -> list[Block]:
        out: list[Block] = []
        for p in plan.get("projects") or []:
            mine = next((x for x in projects if (x.get("name") or x.get("title", "")) == p.get("title")), None)
            if mine and p.get("selected", True):
                out.append(("entry", _clean(p["title"]), "", _join(*(mine.get("tech") or []))))
                out += chosen(p.get("bullets") or [], mine)
        return out

    def skills() -> list[Block]:
        own = "\n".join(str(b) for x in [*roles, *projects] for b in [*(x.get("bullets") or []), *(x.get("tech") or [])])
        listed = {str(g if isinstance(g, str) else (g or [""])[0]) for g in profile.get("skills") or [] if g}
        names = [_spelled(_clean(s), own) for s in plan.get("skills_order") or [] if s in listed]
        return [("para", ", ".join(dict.fromkeys(names)))] if names else []

    made = {"education": ("Education", education), "experience": ("Experience", experience),
            "projects": ("Projects", project), "skills": ("Skills", skills)}
    out = header(profile)
    for key in sections or SECTIONS:
        title, build = made[key]
        body = build()
        if body:
            out += [("heading", title), *body]
    if not any(b[0] == "bullet" for b in out):
        raise ExportError("There are no experience or project bullets to put on the resume")
    if dropped:
        notices.append(f"{dropped} bullet(s) chosen for this job are no longer in your profile and were left out; run the job again to choose new ones")
    return out, notices


def letter_blocks(profile: dict[str, Any], text: str) -> tuple[list[Block], list[str]]:
    text = _clean(re.sub(r"<!--.*?-->", "", text or "", flags=re.S))
    if not text:
        raise ExportError("The cover letter is empty")
    notices = []
    slots = list(dict.fromkeys(re.findall(r"\[[^\]\n]{1,40}\]", text)))
    if slots:
        notices.append("Still to fill in: " + ", ".join(slots))
    return [*header(profile), ("space", ""), *(("para", " ".join(p.split()) if "\n" not in p else p) for p in re.split(r"\n\s*\n", text))], notices


# ---------------------------------------------------------------- Word
_W = 'xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"'
_HEAD = '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n'
_TEXT_WIDTH = 12240 - 2 * 1080            # Letter paper, 0.75 inch margins, in twentieths of a point


def _style(sid: str, name: str, ppr: str = "", rpr: str = "", based: str = "Normal") -> str:
    base = f'<w:basedOn w:val="{based}"/>' if sid != "Normal" else ""
    default = ' w:default="1"' if sid == "Normal" else ""
    return (f'<w:style w:type="paragraph"{default} w:styleId="{sid}"><w:name w:val="{name}"/>{base}<w:qFormat/>'
            f"<w:pPr>{ppr}</w:pPr><w:rPr>{rpr}</w:rPr></w:style>")


STYLES = f"""{_HEAD}<w:styles {_W}><w:docDefaults><w:rPrDefault><w:rPr><w:rFonts w:ascii="Calibri" w:hAnsi="Calibri" w:cs="Calibri"/><w:sz w:val="21"/><w:szCs w:val="21"/><w:lang w:val="en-CA"/></w:rPr></w:rPrDefault></w:docDefaults>
{_style("Normal", "Normal", '<w:spacing w:after="0" w:line="252" w:lineRule="auto"/>')}
{_style("Title", "Title", '<w:spacing w:after="20"/><w:jc w:val="center"/>', '<w:b/><w:sz w:val="34"/><w:szCs w:val="34"/>')}
{_style("Contact", "Contact", '<w:spacing w:after="60"/><w:jc w:val="center"/>', '<w:sz w:val="19"/><w:szCs w:val="19"/>')}
{_style("Heading1", "heading 1", '<w:keepNext/><w:pBdr><w:bottom w:val="single" w:sz="6" w:space="1" w:color="808080"/></w:pBdr><w:spacing w:before="180" w:after="60"/><w:outlineLvl w:val="0"/>', '<w:b/><w:sz w:val="23"/><w:szCs w:val="23"/>')}
{_style("Heading2", "heading 2", f'<w:keepNext/><w:tabs><w:tab w:val="right" w:pos="{_TEXT_WIDTH}"/></w:tabs><w:spacing w:before="80"/><w:outlineLvl w:val="1"/>', '<w:b/>')}
{_style("Detail", "Detail", '<w:keepNext/>', '<w:i/>')}
{_style("ListBullet", "List Bullet", '<w:numPr><w:ilvl w:val="0"/><w:numId w:val="1"/></w:numPr><w:spacing w:after="20"/><w:ind w:left="284" w:hanging="227"/>')}
{_style("BodyText", "Body Text", '<w:spacing w:after="160"/>')}
</w:styles>"""
NUMBERING = (f'{_HEAD}<w:numbering {_W}><w:abstractNum w:abstractNumId="0"><w:multiLevelType w:val="hybridMultilevel"/><w:lvl w:ilvl="0"><w:start w:val="1"/>'
             '<w:numFmt w:val="bullet"/><w:lvlText w:val="•"/><w:lvlJc w:val="left"/><w:pPr><w:ind w:left="284" w:hanging="227"/></w:pPr></w:lvl></w:abstractNum>'
             '<w:num w:numId="1"><w:abstractNumId w:val="0"/></w:num></w:numbering>')


def _run(text: str, rpr: str = "") -> str:
    parts = "<w:br/>".join(f'<w:t xml:space="preserve">{escape(line)}</w:t>' for line in text.split("\n"))
    return f"<w:r>{f'<w:rPr>{rpr}</w:rPr>' if rpr else ''}{parts}</w:r>"


def to_docx(blocks: list[Block], title: str) -> bytes:
    def par(style: str, *runs: str) -> str:
        return f'<w:p><w:pPr><w:pStyle w:val="{style}"/></w:pPr>{"".join(runs)}</w:p>'
    letter = any(b[0] == "space" for b in blocks)
    body = []
    for kind, *t in blocks:
        if kind == "entry":
            tail = ["<w:r><w:tab/></w:r>", _run(t[1], "<w:b w:val=\"0\"/>")] if t[1] else []
            body.append(par("Heading2", _run(t[0]), *tail))
            if t[2]:
                body.append(par("Detail", _run(t[2])))
        else:
            style = {"name": "Title", "contact": "Contact", "heading": "Heading1", "bullet": "ListBullet", "space": "Normal"}.get(
                kind, "BodyText" if letter else "Normal")
            body.append(par(style, *([_run(t[0])] if t[0] else [])))
    document = (f'{_HEAD}<w:document {_W}><w:body>{"".join(body)}<w:sectPr><w:pgSz w:w="12240" w:h="15840"/>'
                '<w:pgMar w:top="864" w:right="1080" w:bottom="864" w:left="1080" w:header="432" w:footer="432" w:gutter="0"/></w:sectPr></w:body></w:document>')
    rel = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
    ct = "application/vnd.openxmlformats-officedocument.wordprocessingml"
    parts = {
        "[Content_Types].xml": f'{_HEAD}<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types"><Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
                               f'<Default Extension="xml" ContentType="application/xml"/><Override PartName="/word/document.xml" ContentType="{ct}.document.main+xml"/>'
                               f'<Override PartName="/word/styles.xml" ContentType="{ct}.styles+xml"/><Override PartName="/word/numbering.xml" ContentType="{ct}.numbering+xml"/>'
                               '<Override PartName="/docProps/core.xml" ContentType="application/vnd.openxmlformats-package.core-properties+xml"/></Types>',
        "_rels/.rels": f'{_HEAD}<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Id="rId1" Type="{rel}/officeDocument" Target="word/document.xml"/>'
                       '<Relationship Id="rId2" Type="http://schemas.openxmlformats.org/package/2006/relationships/metadata/core-properties" Target="docProps/core.xml"/></Relationships>',
        "word/_rels/document.xml.rels": f'{_HEAD}<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Id="rId1" Type="{rel}/styles" Target="styles.xml"/>'
                                        f'<Relationship Id="rId2" Type="{rel}/numbering" Target="numbering.xml"/></Relationships>',
        "word/document.xml": document, "word/styles.xml": STYLES, "word/numbering.xml": NUMBERING,
        "docProps/core.xml": f'{_HEAD}<cp:coreProperties xmlns:cp="http://schemas.openxmlformats.org/package/2006/metadata/core-properties" xmlns:dc="http://purl.org/dc/elements/1.1/"><dc:title>{escape(title)}</dc:title><dc:creator>{escape(blocks[0][1])}</dc:creator></cp:coreProperties>',
    }
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        for name, text in parts.items():
            z.writestr(zipfile.ZipInfo(name, (2020, 1, 1, 0, 0, 0)), text.encode("utf-8"), zipfile.ZIP_DEFLATED)      # same input, same bytes
    return buf.getvalue()


# ---------------------------------------------------------------- PDF
FONT_FILES = ["/System/Library/Fonts/Supplemental/Arial Unicode.ttf", "/Library/Fonts/Arial Unicode.ttf",
              "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", "/usr/share/fonts/truetype/wqy/wqy-zenhei.ttc", "C:/Windows/Fonts/arial.ttf"]


def _fonts(text: str) -> tuple[str, str, str]:
    """Regular, bold, italic. The built-in Helvetica covers Western European text; anything else needs a font on this computer."""
    try:
        text.encode("cp1252")
        return "Helvetica", "Helvetica-Bold", "Helvetica-Oblique"
    except UnicodeEncodeError:
        pass
    from reportlab.pdfbase import pdfmetrics
    from reportlab.pdfbase.ttfonts import TTFont
    needed = {ord(c) for c in text if not c.isspace()}
    for file in FONT_FILES:
        if Path(file).is_file():
            try:
                font = TTFont("Body-" + Path(file).stem.replace(" ", ""), file)
            except Exception:                 # a broken or unsupported font file
                continue
            if needed <= set(font.face.charToGlyph):
                pdfmetrics.registerFont(font)
                return (font.fontName,) * 3
    odd = "".join(sorted({c for c in text if ord(c) > 255 and not _western(c)}))[:20]
    raise ExportError(f"No font on this computer can show these characters in a PDF: {odd}. Use the Word file, or replace them")


def _western(c: str) -> bool:
    try:
        c.encode("cp1252")
        return True
    except UnicodeEncodeError:
        return False


def to_pdf(blocks: list[Block], title: str) -> tuple[bytes, int]:
    from reportlab.lib.colors import HexColor
    from reportlab.lib.enums import TA_CENTER, TA_RIGHT
    from reportlab.lib.pagesizes import letter
    from reportlab.lib.styles import ParagraphStyle
    from reportlab.platypus import HRFlowable, KeepTogether, Paragraph, SimpleDocTemplate, Spacer, Table
    from reportlab.pdfbase import pdfmetrics
    from reportlab.pdfbase.ttfonts import TTFont
    if "Vera" not in pdfmetrics.getRegisteredFontNames():         # comes with reportlab; embedded, so the bullet is copied and read as "•"
        pdfmetrics.registerFont(TTFont("Vera", "Vera.ttf"))
    joined = "\n".join(x for b in blocks for x in b[1:])
    regular, bold, italic = _fonts(joined)
    wrap = "CJK" if re.search(r"[\u3040-\u30ff\u3400-\u9fff\uac00-\ud7af]", joined) else None
    is_letter = any(b[0] == "space" for b in blocks)

    def style(name: str, font: str = regular, size: float = 10.5, **kw: Any) -> ParagraphStyle:
        return ParagraphStyle(name, fontName=font, fontSize=size, leading=size * 1.25, wordWrap=wrap, **kw)
    styles = {"name": style("name", bold, 17, alignment=TA_CENTER, spaceAfter=2), "contact": style("contact", size=9.5, alignment=TA_CENTER, spaceAfter=4),
              "heading": style("heading", bold, 11.5, spaceBefore=8), "bullet": style("bullet", leftIndent=14, bulletIndent=3, spaceAfter=1.5, bulletFontName="Vera"),
              "para": style("para", spaceAfter=8 if is_letter else 0), "left": style("left", bold), "right": style("right", alignment=TA_RIGHT),
              "detail": style("detail", italic)}

    def p(text: str, s: str, **kw: Any) -> Paragraph:
        return Paragraph(escape(text).replace("\n", "<br/>"), styles[s], **kw)
    buf = io.BytesIO()
    doc = SimpleDocTemplate(buf, pagesize=letter, leftMargin=54, rightMargin=54, topMargin=43, bottomMargin=43, title=title, author=blocks[0][1],
                            invariant=1)
    flow: list[Any] = []
    group: list[Any] = []                     # a heading or role stays on the page of its first bullet

    def flush() -> None:
        if group:
            flow.append(KeepTogether(list(group)))
            group.clear()
    for kind, *t in blocks:
        if kind == "heading":
            flush()
            group += [p(t[0], "heading"), HRFlowable(width="100%", thickness=0.6, color=HexColor("#808080"), spaceBefore=1, spaceAfter=3)]
        elif kind == "entry":
            if group and not isinstance(group[-1], HRFlowable):
                flush()
            row = Table([[p(t[0], "left"), p(t[1], "right")]], colWidths=[doc.width - 12 - 130, 130]) if t[1] else p(t[0], "left")
            if t[1]:
                row.setStyle([("LEFTPADDING", (0, 0), (-1, -1), 0), ("RIGHTPADDING", (0, 0), (-1, -1), 0), ("TOPPADDING", (0, 0), (-1, -1), 3),
                              ("BOTTOMPADDING", (0, 0), (-1, -1), 0), ("VALIGN", (0, 0), (-1, -1), "TOP")])
            group += [row, *([p(t[2], "detail")] if t[2] else [])]
        elif kind == "space":
            flush()
            flow.append(Spacer(1, 12))
        else:
            item = p(t[0], kind, bulletText="•") if kind == "bullet" else p(t[0], kind)
            if group:
                group.append(item)
                flush()
            else:
                flow.append(item)
    flush()
    doc.build(flow)
    return buf.getvalue(), doc.page


# ---------------------------------------------------------------- files
def _ascii(text: str) -> str:
    plain = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode()
    return re.sub(r"[^A-Za-z0-9]+", "_", plain).strip("_")


def file_name(profile: dict[str, Any], company: str, kind: str, fmt: str) -> str:
    b = profile.get("basics") or {}
    parts = [_ascii(str(b.get("first_name") or "")), _ascii(str(b.get("last_name") or "")), "Resume" if kind == "resume" else "Cover_Letter", _ascii(company)[:30]]
    return "_".join(x for x in parts if x) + "." + fmt


def _place(folder: Path, name: str, data: bytes) -> Path:
    """Replace our own earlier file; keep one that was changed by hand and use the next number."""
    if folder.is_symlink():
        raise ExportError("The export folder is a link; remove it first")
    folder.mkdir(parents=True, exist_ok=True)
    record = folder / ".made.json"
    try:
        made = json.loads(record.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        made = {}
    path, n = folder / name, 2
    while path.is_symlink() or (path.exists() and sha256(path.read_bytes()).hexdigest() not in {made.get(path.name), sha256(data).hexdigest()}):
        path = folder / f"{Path(name).stem}_{n}{Path(name).suffix}"
        n += 1
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_bytes(data)
    tmp.replace(path)
    made[path.name] = sha256(data).hexdigest()
    record.write_text(json.dumps(made, indent=1), encoding="utf-8")
    return path


def export(package: Path, profile: dict[str, Any], kind: str, fmt: str, *, sections: list[str] | None = None) -> dict[str, Any]:
    """One file for one job's package. Returns its path and what to check before sending it."""
    if kind not in KINDS or fmt not in FORMATS:
        raise ExportError("Choose resume or cover_letter, and docx or pdf")
    if sections is not None and (not isinstance(sections, list) or not sections or set(sections) - set(SECTIONS) or len(set(sections)) != len(sections)):
        raise ExportError(f"resume.sections in the settings can only list {', '.join(SECTIONS)}, each once")
    try:
        meta = json.loads((package / "package.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        raise ExportError("This job has no materials yet") from None
    company = str((meta.get("job") or {}).get("company") or "")
    if kind == "resume":
        if not meta.get("resume"):
            raise ExportError("This job has no resume order yet; run it again")
        blocks, notices = resume_blocks(profile, meta["resume"], sections)
    else:
        letter = package / "cover_letter.md"
        if letter.is_symlink() or not letter.is_file():
            raise ExportError("This job has no cover letter")
        text = letter.read_text(encoding="utf-8")
        blocks, notices = letter_blocks(profile, text)
        made = (meta.get("generated_sha256") or {}).get("cover_letter.md")
        if made != sha256(text.encode()).hexdigest():
            notices.append("You edited this letter, so the earlier fact check no longer covers it")
        elif not deliverable((meta.get("cover_letter") or {}).get("delivery"), text):
            raise ExportError("The facts in this letter weren't checked sentence by sentence. Run the job again, or edit the letter yourself")
        elif (meta.get("cover_letter") or {}).get("needs_review"):
            notices.append("This letter is marked for review and hasn't been edited yet")
    title = f"{blocks[0][1]} - {'Resume' if kind == 'resume' else 'Cover letter'}"
    pages = None
    if fmt == "pdf":
        data, pages = to_pdf(blocks, title)
        if pages > 2 or (kind == "cover_letter" and pages > 1):
            notices.append(f"The file has {pages} pages")
    else:
        data = to_docx(blocks, title)
    path = _place(package / "export", file_name(profile, company, kind, fmt), data)
    return {"path": path, "notices": notices, "pages": pages}
