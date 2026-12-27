"""Setup progress: which of your files are filled in."""
from __future__ import annotations

from typing import Any

from .config import Settings, load_personal
from .tailoring.retrieval import is_placeholder, reusable


def checklist(s: Settings, ollama: dict[str, Any]) -> list[dict[str, Any]]:
    """What is set up and what is still missing, for the overview page and `accuratejob doctor`. ollama: {"running", "missing"}."""
    pd = load_personal(s)
    basics = pd.profile.get("basics", {}) or {}
    bullets = [b for part in ("experience", "projects") for e in pd.profile.get(part) or [] for b in e.get("bullets") or [] if not is_placeholder(b)]
    # somebody without work experience has a resume, too
    resume = bullets or pd.profile.get("skills") or [e for e in pd.profile.get("education") or [] if e.get("school") not in (None, "", "SCHOOL")]
    answers = [a for a in pd.answers if reusable(a)]
    types = {a.get("question_type") for a in answers}
    stories = [x for x in pd.stories if not is_placeholder(x.get("action")) and not is_placeholder(x.get("result"))]
    words = sum(len(p.read_text(encoding="utf-8", errors="ignore").split())
                for p in (s.data_dir / "writing_samples").glob("*") if p.suffix in {".txt", ".md"} and p.name != "README.md") \
        if (s.data_dir / "writing_samples").exists() else 0
    resume_files = ([f for f in (s.data_dir / "resume").iterdir() if f.is_file() and not f.name.startswith(".")]
                    if (s.data_dir / "resume").exists() else [])      # leave out .parsed / .backups
    items = [
        ("profile", "Basic profile", "profile" not in pd.using_examples and basics.get("first_name") not in ("", None, "YOUR_FIRST_NAME"),
         "Fill in name and contact details", "profile"),
        ("resume", "Upload and parse resume", bool(resume) and "profile" not in pd.using_examples, f"{len(bullets)} resume bullets" + (f" · {len(resume_files)} uploaded" if resume_files else ""), "profile"),
        ("rules", "Work permit / relocation / salary", str((pd.profile.get("work_authorization") or {}).get("canada", "FILL_IN")) != "FILL_IN",
         "Rule fields are confirmed by you; the model never guesses them", "profile"),
        ("answers", "Own answers for ≥ 4 question types", len(types) >= 4 and "cover_letter" in types,
         f"{len(answers)} answers · {len(types)} types covered" + ("" if "cover_letter" in types else " · no general cover letter"), "answers"),
        ("stories", "Story bank ≥ 2", len(stories) >= 2, f"{len(stories)} complete STAR stories", "stories"),
        ("samples", "Writing samples ≥ 1500 words", words >= 1500, f"{words} words", "style"),
        ("style", "Style profile", bool(pd.style), "Built" if pd.style else "Not built", "style"),
        ("model", "Local model available", ollama["running"] and not ollama.get("missing"),
         "Running" + (f", missing {', '.join(ollama['missing'])}" if ollama.get("missing") else "") if ollama["running"] else "Not started", "system"),
        ("first_run", "First run", s.db_path.exists(), "Job database exists" if s.db_path.exists() else "Not run yet", "pipeline"),
    ]
    return [{"id": i, "label": l, "done": bool(d), "detail": det, "page": page} for i, l, d, det, page in items]
