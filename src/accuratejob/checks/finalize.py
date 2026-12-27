"""What may be handed over. A piece of text leaves with a record of how its facts were checked and a digest of exactly that text;
report.py and export.py ask gate() before they write a file, so a draft that missed the check can't reach one."""
from __future__ import annotations

from hashlib import sha256

PASS = "PASS"
VERIFIED, ORIGINAL, EXTRACTIVE, NEEDS_INPUT = "VERIFIED_DRAFT", "ORIGINAL", "EXTRACTIVE", "NEEDS_INPUT"
DELIVERABLE = {VERIFIED, ORIGINAL, EXTRACTIVE}
WITHHELD = "This draft wasn't checked sentence by sentence, so it was left out; run the job again or write it yourself"
CHECK_NOTES = {
    "model_unavailable": "The local model couldn't check the facts, so only what your own words prove was kept",
    "out_of_time": "Checking the facts took too long, so only what your own words prove was kept",
    "model_check_off": "The model's fact check is switched off, so only what your own words prove was kept",
    "protocol": "The local model's fact check came back incomplete, so only what your own words prove was kept",
}


def digest(text: str) -> str:
    return sha256((text or "").strip().encode()).hexdigest()


def record(text: str, delivery: str, summary: dict | None = None, **more) -> dict:
    s = summary or {}
    if not (text or "").strip():
        delivery = NEEDS_INPUT
    status = {ORIGINAL: "ORIGINAL", NEEDS_INPUT: "UNVERIFIED"}.get(delivery) or s.get("fact_status", PASS)
    return {"fact_status": status, "delivery_status": delivery, "verification_complete": bool(s.get("verification_complete", delivery != NEEDS_INPUT)),
            "fallback_reason": s.get("fallback_reason", ""), "source_revision": s.get("source_revision", ""), "text_sha256": digest(text), **more}


def check_note(summary: dict) -> list[str]:
    reason = summary.get("fallback_reason") or ""
    return [CHECK_NOTES.get(reason) or CHECK_NOTES["protocol"]] if reason else []


def deliverable(delivery: dict | None, text: str) -> bool:
    """The text was decided on, in exactly these words."""
    d = delivery or {}
    return d.get("delivery_status") in DELIVERABLE and d.get("fact_status") in {PASS, "ORIGINAL"} and d.get("text_sha256") == digest(text)


def gate(answer) -> bool:
    """Empties an answer whose text nobody decided on. Returns whether it could stay."""
    if not answer.text.strip() or deliverable(answer.delivery, answer.text):
        return True
    answer.text, answer.needs_review = "", True
    answer.delivery = record("", NEEDS_INPUT, {"fallback_reason": "not_checked"})
    if answer.check:
        answer.check.passed = False
        answer.check.problems.insert(0, WITHHELD)
    return False
