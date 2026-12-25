"""Feedback loop: bring the final answers you edited back into the answer bank.

- edited finals → data/answer_bank.yaml, unconfirmed; once you confirm one there it can be the base for later applications,
  but it never counts as a sample of your own writing
- (draft, final) pairs → output/feedback.jsonl (training data for DSPy tuning / a future LoRA)
"""

from __future__ import annotations

import json
import hashlib
import fcntl
from tempfile import NamedTemporaryFile
import re
from datetime import date
from pathlib import Path

from .checks.style_metrics import retention
from .config import Settings, _load_yaml, save_yaml

SECTION = re.compile(r"^## Q: (?P<q>[^\n]+?)(?: ⚠️(?: Needs review|需人工))?\s*\n<!-- type: (?P<t>\S+) \| base: (?P<b>\S+) -->\s*\n"
                     r"(?P<body>.*?)(?=^## Q: |\Z)", re.S | re.M)


def parse_answers_md(path: Path) -> list[dict[str, str]]:
    return parse_answers_text(path.read_text(encoding="utf-8"))


def parse_answers_text(text: str) -> list[dict[str, str]]:
    return [{"question": m["q"].strip(), "question_type": m["t"], "base": m["b"],
             "text": m["body"].strip()} for m in SECTION.finditer(text)]


def learn(settings: Settings, package_dir: Path) -> dict[str, int]:
    settings.output_dir.mkdir(parents=True,exist_ok=True)
    with (settings.output_dir / ".learn.lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        return _learn(settings, package_dir)


def _learn(settings, package_dir):
    bank_path = settings.data_dir / "answer_bank.yaml"
    if not bank_path.exists():
        raise SystemExit("data/answer_bank.yaml not found: copy answer_bank.example.yaml there and fill it in.")
    pkg = json.loads((package_dir / "package.json").read_text(encoding="utf-8"))
    drafts = {a["question"]: a for a in pkg.get("answers", [])}
    cover = pkg.get("cover_letter")
    if cover:
        drafts[cover["question"]] = cover
    job = pkg["job"]

    bank = _load_yaml(bank_path)
    answers = bank.setdefault("answers", [])
    existing = {a.get("id") for a in answers}
    added = changed = 0
    fb_path = settings.output_dir / "feedback.jsonl"
    fb_path.parent.mkdir(parents=True, exist_ok=True)
    latest = {}
    if fb_path.exists():
        for line in fb_path.read_text(encoding="utf-8").splitlines():
            if line.strip():
                row = json.loads(line)
                if row.get("edited") and row.get("final","").strip() != row.get("draft","").strip():
                    latest[row["job_id"],row["question"]] = row
    items = parse_answers_md(package_dir / "answers.md") if (package_dir / "answers.md").is_file() else []
    if cover and (package_dir / "cover_letter.md").exists():
        items.append({"question": cover["question"], "question_type": "cover_letter",
                      "base": cover.get("base_answer_id"), "text": (package_dir / "cover_letter.md").read_text(encoding="utf-8").strip()})
    for item in items:
        original = drafts.get(item["question"])
        if original is None:
            continue
        item["question_type"] = original["question_type"]
        final, draft = item["text"], original["text"]
        if not final or final.startswith(("(No matching answer in the answer bank", "(预回答库")):
            continue
        edited = final.strip() != draft.strip()
        # Unchanged failed/offline drafts are not approved training data.
        if not edited:
            continue
        key = (job["id"], item["question"])
        if latest.get(key, {}).get("final") == final:
            continue
        changed += 1
        latest[key] = {
            "date": date.today().isoformat(), "job_id": job["id"], "company": job["company"],
            "title": job["title"], "question": item["question"], "question_type": item["question_type"],
            "hook": original.get("hook", ""), "source_ids": original.get("source_ids", []),
            "description": job.get("description", ""), "location": job.get("location", ""),
            "base_answer_id": original.get("base_answer_id"), "draft": draft, "final": final, "edited": edited,
            "draft_retention_in_final": retention(draft, final) if draft else None,
        }
        # who put the name under it; packages from before this was recorded don't say (tailoring.signature)
        signature = {"auto_signature": original["auto_signature"]} if "auto_signature" in original else {}
        digest = hashlib.sha256(f"{job['id']}|{item['question']}".encode()).hexdigest()[:12]
        new_id = f"{item['question_type']}_{digest}"
        if new_id in existing:
            previous = next(a for a in answers if a["id"] == new_id)
            if previous.get("learned_job_id") != job["id"] or previous["question"] != item["question"]:
                raise ValueError("Learned answer ID collision")
            previous.pop("auto_signature", None)
            previous.update(answer=final, approved=False, company=job["company"], role=job["title"], **signature)
            continue
        answers.append({"id": new_id, "question": item["question"], "question_type": item["question_type"],
                        "approved": False, "learned_job_id": job["id"], "company": job["company"], "role": job["title"], "source": f"learned {date.today()} · {job['company']}", **signature,
                        "answer": final})
        existing.add(new_id)
        added += 1
    if changed:
        with NamedTemporaryFile(dir=bank_path.parent, delete=False) as tmp:
            tmp_bank = Path(tmp.name)
        save_yaml(tmp_bank, bank)
        tmp_bank.replace(bank_path)
    content = "".join(json.dumps(row, ensure_ascii=False)+"\n" for row in latest.values())
    if fb_path.exists() and fb_path.read_text(encoding="utf-8") != content:
        # Keep a recoverable copy before compacting legacy feedback or replacing a revision.
        old = fb_path.read_bytes()
        backup = fb_path.parent/"feedback_history"/(hashlib.sha256(old).hexdigest()+".jsonl")
        backup.parent.mkdir(exist_ok=True)
        if not backup.exists():
            backup.write_bytes(old)
    if changed or fb_path.exists():
        with NamedTemporaryFile("w",dir=fb_path.parent,encoding="utf-8",delete=False) as tmp:
            tmp.write(content)
        Path(tmp.name).replace(fb_path)
    return {"added_to_bank": added, "edited_by_you": changed}
