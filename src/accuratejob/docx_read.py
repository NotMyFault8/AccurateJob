"""Bounded reading of .docx files, shared by the resume, writing sample and Q&A imports.

A .docx is a zip, so a small file can unpack to gigabytes. The sizes written in the zip are only claims; what is
counted here is what actually comes out.
"""

from __future__ import annotations

import io
import zipfile
import zlib

MAX_XML = 30 * 1024 * 1024          # all parts read from one file together


class DocxError(ValueError):
    """The message is shown to the user."""


def read_parts(data: bytes, required: str, *optional: str, limit: int | None = None) -> list[bytes]:
    """The named XML parts; a missing optional part comes back empty."""
    left = MAX_XML if limit is None else limit
    out = []
    try:
        with zipfile.ZipFile(io.BytesIO(data)) as z:
            names = set(z.namelist())
            for name in (required, *optional):
                if name != required and name not in names:
                    out.append(b"")
                    continue
                with z.open(name) as f:
                    part = f.read(left + 1)
                if len(part) > left:
                    raise DocxError("The document's text is too large to read safely. Split it into smaller files")
                if b"<!DOCTYPE" in part[:4096]:           # Word never writes one; it is how XML entity bombs start
                    raise DocxError("Not a valid .docx file")
                left -= len(part)
                out.append(part)
    except (zipfile.BadZipFile, KeyError, RuntimeError, NotImplementedError, EOFError, zlib.error) as exc:
        raise DocxError("Not a valid .docx file") from exc
    return out
