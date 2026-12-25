"""Your name under a letter. The program puts it there on this computer, after the last request, so it has to come off again before a
letter you confirmed for reuse becomes the base for the next one. A name you typed into a text yourself is part of that text.

auto_signature goes with a text from the draft through learn into the answer bank:
  a name    the program (or a model here) added this name; you never typed it
  ""        nothing was added
  None      nobody can say, also for finals learned before this was recorded: such a text is only used on this computer, unless
            nothing in it can be a signature
"""
from __future__ import annotations

import re
from typing import Any

SIGN_HERE = re.compile(r"(?im)^\s*\[(?:your )?(?:full )?name\]\s*$")       # where a model or your own letter leaves room for your name
_CLOSING = (r"(?:(?:best|kind|warm|kindest|warmest)(?: regards| wishes)?|regards|(?:yours )?(?:sincerely|truly|faithfully)|sincerely yours|"
            r"(?:many )?thanks(?: again)?|thank you|cheers|respectfully)")
_SIGN_OFF = re.compile(rf"^{_CLOSING}\s*[,.!]?$", re.I)
_SIGNED_LINE = re.compile(rf"^(\s*{_CLOSING}\s*[,.!:–—-]+)\s*(\S.*)$", re.I)      # "Best regards, Alex Demo" on one line
_INTRODUCED = re.compile(r"\b(?:[Mm]y name\b|I(?: am|['’]m),? [A-Z]\w+ [A-Z])|\u6211\u53eb|\u6211\u662f")          # also the Chinese for "I am called" and "I am"
_GREETING = re.compile(r"^(?:dear|hi|hello)\b[^.]*[,:]?$", re.I)


def full_name(basics: dict[str, Any] | None) -> str:
    """The name in the profile, or "" while it is empty or still the template's."""
    name = " ".join(str((basics or {}).get(k) or "").strip() for k in ("first_name", "last_name")).strip()
    return "" if "YOUR_" in name else name


def _parts(text: str) -> list[str]:
    return [w for w in (p.strip(".,;:!–—-()") for p in text.split()) if w]


def mentions(text: str, name: str) -> bool:
    """Whether a part of this name is in the text. Capitals count, or "will" would be somebody called Will."""
    return any(re.search(rf"(?<!\w){re.escape(p)}(?!\w)", text, re.ASCII) if p.isascii() else p in text for p in _parts(name)) or \
        bool(name) and " ".join(name.casefold().split()) in " ".join(text.casefold().split())


def _is(line: str, name: str) -> bool:
    words, own = [w.casefold() for w in _parts(line)], {w.casefold() for w in _parts(name)}
    return bool(words) and set(words) <= own


def sign_letter(text: str, basics: dict[str, Any]) -> str:
    """Your name where the letter leaves room for it. Only for text that stays here: a draft that may go back to a cloud service is never signed."""
    name = full_name(basics)
    if not text or not name:
        return text
    if name in (line.strip() for line in text.splitlines()):                 # you signed it already
        return SIGN_HERE.sub("", text)
    first = SIGN_HERE.sub(lambda _: "\n" + name, text, count=1)
    return SIGN_HERE.sub("", first)


def added(text: str, base: dict[str, Any], name: str) -> str | None:
    """auto_signature of a text that was written from this base."""
    if base.get("only_here"):
        return None
    before = str(base.get("answer") or "")
    return name if any(mentions(text, p) and not mentions(before, p) for p in _parts(name)) else ""


def _nothing_signed(text: str) -> bool:
    """Every line is a greeting, a sentence, a sign-off without a name, or room for one."""
    for line in filter(None, map(str.strip, text.splitlines())):
        if _SIGN_OFF.match(line) or _GREETING.match(line) or SIGN_HERE.match(line):
            continue
        if _SIGNED_LINE.match(line) or len(line.split()) < 4 or line[-1] not in ".?!:;":
            return False
    return True


def unsigned(item: dict[str, Any], name: str) -> dict[str, Any]:
    """An answer bank entry as the base for another text. The entry itself, with the final you confirmed, isn't changed.
    A name the program added becomes [Your Name] again; only_here marks a text that may still hold one."""
    from .retrieval import from_final
    if not from_final(item):
        return item
    text, auto = str(item["answer"]), item.get("auto_signature")
    if isinstance(auto, str):
        if not auto:
            return item
        lines = []
        for line in text.splitlines():
            signed = _SIGNED_LINE.match(line)
            if _is(line, auto):
                lines.append("[Your Name]")
            elif signed and _is(signed[2], auto):
                lines += [signed[1].rstrip(), "[Your Name]"]
            else:
                lines.append(line)
        text = "\n".join(lines)
        return {**item, "answer": text, "only_here": mentions(text, auto)}
    letter = item.get("question_type") == "cover_letter" or any(_SIGN_OFF.match(x.strip()) or _SIGNED_LINE.match(x) for x in text.splitlines())
    unclear = letter and not _nothing_signed(text) or bool(_INTRODUCED.search(text)) or bool(name) and mentions(text, name)
    return {**item, "only_here": unclear}
