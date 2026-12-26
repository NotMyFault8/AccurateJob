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
import unicodedata
from typing import Any

SIGN_HERE = re.compile(r"(?im)^\s*\[(?:your )?(?:full )?name\]\s*$")       # where a model or your own letter leaves room for your name
_CLOSING = (r"(?:(?:best|kind|warm|kindest|warmest)(?: regards| wishes)?|regards|(?:yours )?(?:sincerely|truly|faithfully)|sincerely yours|"
            r"(?:many )?thanks(?: again)?|thank you|cheers|respectfully)")
_SIGN_OFF = re.compile(rf"^{_CLOSING}\s*[,.!]?$", re.I)
_SIGNED_LINE = re.compile(rf"^(\s*{_CLOSING}\s*[,.!:–—-]+)\s*(\S.*)$", re.I)      # "Best regards, Alex Demo" on one line
_CAP = r"[^\W\d_a-z][\w'’.-]*"
_INTRODUCED = re.compile(rf"\b(?:[Mm]y name\b|(?:I(?: am|['’]m)|[Tt]his is),? {_CAP} {_CAP})|\u6211\u53eb|\u6211\u662f")          # also the Chinese for "I am called" and "I am"
_GREETING = re.compile(r"^(?:dear|hi|hello)\b[^.]*[,:]?$", re.I)
_PARTICLES = {"de", "da", "di", "do", "dos", "del", "der", "den", "la", "le", "van", "von", "bin", "al", "el", "y", "e"}         # Ana de la Cruz
_PAIR = re.compile(r"(?<![\w\[])(?=([^\W\d_a-z][^\W\d_A-Z][\w'’-]*),?\s+(?:(?:[A-Z]\.|de|da|di|del|der|la|van|von|bin|al|el)\s+)*[^\W\d_a-z][^\W\d_A-Z][\w'’-]*)")
_FIRST_WORDS = set("a an the my our your i we you it he she they in at on of for from to by with without as after before since while when where which what who how why this that these those "
                   "if and but or so then also both during using through under over about into each every all some many most more one two three because although though dear hi hello "
                   "best kind warm yours sincerely regards thanks thank".split())
_NO_NAME = re.compile(r"^(?:dear|hi|hello)\s+(?:the\s+)?(?:(?:hiring|recruiting|recruitment|talent|people|selection|hr)\s+)?(?:team|manager|committee|managers|recruiter)\b[^\w]*$", re.I)
_LAST_WORD = re.compile(rf"[,–—]\s*{_CAP}[.!]?$")                               # "Thanks, Alex"
_NAME_AT_THE_END = re.compile(rf"[,–—-]\s*{_CAP}(?: {_CAP})+$")               # "I look forward to hearing from you, Alex Demo."


def full_name(basics: dict[str, Any] | None) -> str:
    """The name in the profile, or "" while it is empty or still the template's."""
    name = " ".join(str((basics or {}).get(k) or "").strip() for k in ("first_name", "last_name")).strip()
    return "" if "YOUR_" in name else name


def _plain(text: str) -> str:
    """The same letters in one form: an editor may store an accent or an apostrophe another way than your profile does."""
    return unicodedata.normalize("NFKC", text).replace("’", "'")


def _parts(text: str) -> list[str]:
    return [w for w in (p.strip(".,;:!–—-()") for p in _plain(text).split()) if w]


def _in_full(text: str, name: str) -> bool:
    return bool(name) and " ".join(_plain(name).casefold().split()) in " ".join(_plain(text).casefold().split())


def mentions(text: str, name: str) -> bool:
    """Whether a part of this name is in the text. Capitals count, or "will" would be somebody called Will."""
    text = _plain(text)
    return any(re.search(rf"(?<!\w){re.escape(p)}(?!\w)", text, re.ASCII) if p.isascii() else p in text for p in _parts(name)) or _in_full(text, name)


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
    new = any(mentions(text, p) and not mentions(before, p) for p in _parts(name)) or _in_full(text, name) and not _in_full(before, name)
    return name if new else ""                 # in full too: May Grant is new under a letter about a grant in May


def _nothing_signed(text: str, bullets: bool = False) -> bool:
    """Every line is a greeting, a sentence, a sign-off without a name, or room for one, and nobody is introduced.
    bullets: lines above the sign-off may also be bullets, which have no full stop, unless they look like a name."""
    if _INTRODUCED.search(text):
        return False
    closed = False
    for line in filter(None, map(str.strip, text.splitlines())):
        if _SIGN_OFF.match(line):
            closed = True
        elif SIGN_HERE.match(line) or not closed and _GREETING.match(line):
            continue
        elif _SIGNED_LINE.match(line) or len(line.split()) < 4 or _NAME_AT_THE_END.search(line.rstrip(".?!:;")):
            return False
        elif line[-1] not in ".?!:;" and (closed or not bullets or all(not w[0].islower() or w in _PARTICLES for w in line.split())):
            return False
    return True


def _perhaps_a_name(text: str) -> bool:
    """Two words with capitals next to each other, an address, or a short last line. Your profile no longer has the name you had when this
    was written, so a product such as Google Sheets counts too: the text then stays here until you confirm it with [Your Name]."""
    lines = [x.strip() for x in text.splitlines() if x.strip() and not SIGN_HERE.match(x) and not _SIGN_OFF.match(x.strip()) and not _NO_NAME.match(x.strip())]
    pairs = (m for x in lines for m in _PAIR.finditer(x) if m[1].casefold() not in _FIRST_WORDS)
    return "@" in text or any(pairs) or len(lines) > 1 and len(lines[-1].split()) < 4 or bool(lines) and bool(_LAST_WORD.search(lines[-1]))


def unsigned(item: dict[str, Any], name: str) -> dict[str, Any]:
    """An answer bank entry as the base for another text. The entry itself, with the final you confirmed, isn't changed.
    A name the program added becomes [Your Name] again, and so does the one in your profile now, which you may have put in its place
    after you changed your name. only_here marks a text that may still hold a name."""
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
            if _is(line, auto) or _is(line, name):
                lines.append("[Your Name]")
            elif signed and (_is(signed[2], auto) or _is(signed[2], name)):
                lines += [signed[1].rstrip(), "[Your Name]"]
            else:
                lines.append(line)
        text = "\n".join(lines)
        return {**item, "answer": text, "only_here": mentions(text, auto) or mentions(text, name) or not _nothing_signed(text, bullets=True)}
    letter = item.get("question_type") == "cover_letter" or any(_SIGN_OFF.match(x.strip()) or _SIGNED_LINE.match(x) for x in text.splitlines())
    unclear = letter and not _nothing_signed(text) or bool(_INTRODUCED.search(text)) or mentions(text, name) or _perhaps_a_name(text)
    return {**item, "only_here": unclear}
