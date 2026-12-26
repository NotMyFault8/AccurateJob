"""What may back a statement about you: your own confirmed words, each with a number the checking model can cite.

In: your profile, story bank, the answer being adapted, your years of experience. Never in: the posting, a draft, a model's remarks, your writing samples,
what the matching infers. May be used for writing and may be sent to a cloud service are two questions: every unit is local_only."""
from __future__ import annotations

from dataclasses import dataclass
from hashlib import sha256

from .facts import STOP, _stem, tokens, years_line

_BUDGET = 6000


@dataclass(frozen=True)
class EvidenceUnit:
    fact_id: str
    source_type: str                  # skills | education | role | experience | project_name | project | story | answer | years
    source_ref: str
    owner_id: str
    text: str
    source_revision: str = ""         # of all your materials together: a changed profile makes an earlier check void
    approved: bool = True
    permission: str = "ALLOW"
    privacy: str = "local_only"


def collect(pd, own: str = "") -> list[EvidenceUnit]:
    """own: the answer or letter being adapted, as you wrote it (before a job's names are filled in)."""
    from ..matching import evidence_units
    from .grounding import split_sentences
    rows = list(evidence_units(pd))
    for st in pd.stories:
        rows += [("story", str(st.get("title") or "story"), st[k]) for k in ("situation", "task") if isinstance(st.get(k), str)]
    rows += [("answer", "Your answer", s) for s in split_sentences(own)]
    rows.append(("years", "Your profile", years_line(pd.profile)))
    return number(rows)


def number(rows) -> list[EvidenceUnit]:
    """rows: (source type, owner, text)."""
    rows = [(kind, owner, " ".join(text.split())) for kind, owner, text in rows if isinstance(text, str) and text.strip() and text.strip() not in {"...", "…"}]
    revision = sha256("\n".join("\t".join(r) for r in rows).encode()).hexdigest()[:12]
    count: dict[tuple[str, str], int] = {}
    out = []
    for kind, owner, text in dict.fromkeys(rows):
        n = count[kind, owner] = count.get((kind, owner), -1) + 1
        out.append(EvidenceUnit(f"F{len(out) + 1:03d}", kind, f"{kind}:{owner}[{n}]", owner, text, revision))
    return out


def relevant(sentences: list[str], evidence: list[EvidenceUnit], first: set[str], budget: int = _BUDGET) -> list[EvidenceUnit]:
    """The units one request shows the model: first those the program matched (whatever their place in your materials), then by shared words."""
    wanted = {_stem(w) for s in sentences for w in tokens(s) if w not in STOP}
    ranked = sorted(evidence, key=lambda u: (u.text not in first, -len(wanted & {_stem(w) for w in tokens(u.text)})))
    out, left = [], budget
    for u in ranked:
        if len(u.text) <= left or u.text in first:
            out.append(u)
            left -= len(u.text)
    keep = {u.fact_id for u in out}
    return [u for u in evidence if u.fact_id in keep]
