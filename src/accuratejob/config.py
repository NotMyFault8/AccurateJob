"""Loads settings and personal data.

- settings: config/settings.yaml (how to run)
- profile / story_bank / answer_bank / style_profile: data/*.yaml (who you are)
  Falls back to *.example.yaml when the real file is missing, so a first trial run works.
"""

from __future__ import annotations

import logging
import os
import sys
from copy import deepcopy
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable

import yaml

from .privacy import repeated_name


class Explained(ValueError):
    """Something in your files or your request; its message is written for you and shown without a traceback."""
    for_user = True


class BrokenYaml(Explained, yaml.YAMLError):
    """A settings or data file with a typing mistake. The message gives the line and quotes nothing: the file may hold private text."""


def _root() -> Path:
    """The project folder, or the user's own data folder when running as the standalone app (see desktop.py)."""
    if getattr(sys, "frozen", False):
        return Path(os.environ.get("ACCURATEJOB_HOME") or Path.home() / "Library/Application Support/AccurateJob").resolve()
    return Path(__file__).resolve().parents[2]


ROOT = _root()


def parse_yaml(text: str, name: Any, load: Callable[[str], Any] = yaml.safe_load) -> Any:
    """What this text says. A mistake in it is reported by its line alone: the library's own message quotes the text around it, and for
    a value such as "!!int secret" it isn't even a YAMLError."""
    try:
        return load(text)
    except Exception as exc:
        mark = getattr(exc, "problem_mark", None)
        raise BrokenYaml(f"{name} can't be read" + (f": look at line {mark.line + 1} and the one before it" if mark else "")
                         + ". Often a colon, a quote or the indentation is wrong") from None


def _load_yaml(path: Path) -> dict[str, Any]:
    if not path.exists():
        return {}
    try:
        text = path.read_text(encoding="utf-8")
    except UnicodeDecodeError:
        raise BrokenYaml(f"{path} isn't saved as UTF-8. Save it again in that encoding") from None
    data = parse_yaml(text, path) or {}
    if not isinstance(data, dict):
        raise Explained(f"YAML must contain a mapping: {path}")
    return data


def _load_dotenv(path: Path) -> None:
    """Minimal .env reader (no python-dotenv dependency). Existing environment variables win."""
    if not path.exists():
        return
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        k, v = line.split("=", 1)
        os.environ.setdefault(k.strip(), v.strip().strip('"').strip("'"))


@dataclass
class Settings:
    raw: dict[str, Any]
    root: Path = ROOT

    def get(self, dotted: str, default: Any = None) -> Any:
        node: Any = self.raw
        for key in dotted.split("."):
            if not isinstance(node, dict) or key not in node:
                return default
            node = node[key]
        return node

    @property
    def data_dir(self) -> Path:
        return self.root / self.get("paths.data_dir", "data")

    @property
    def output_dir(self) -> Path:
        return self.root / self.get("paths.output_dir", "output")

    @property
    def db_path(self) -> Path:
        return self.root / self.get("paths.db_path", "output/jobs.sqlite")


@dataclass
class PersonalData:
    profile: dict[str, Any] = field(default_factory=dict)
    stories: list[dict[str, Any]] = field(default_factory=list)
    answers: list[dict[str, Any]] = field(default_factory=list)
    style: dict[str, Any] = field(default_factory=dict)
    using_examples: list[str] = field(default_factory=list)  # which files fell back to the example


def skill_priority_weights(settings: Settings) -> dict[str, float]:
    """What required and nice-to-have skills count for. A weight that isn't set keeps its own default; anything else that isn't a number
    from 0 to 1 is an error, wherever the settings come from, so that a slip never quietly becomes the default."""
    own = settings.get("matching.skill_priority_weights")
    own = {} if own is None else own
    if isinstance(own, dict) and not set(own) - {"must", "nice"} and all(type(v) in (int, float) and 0 <= v <= 1 for v in own.values()):
        weights = {"must": 0.8, "nice": 0.2, **own}
        if sum(weights.values()) > 0:
            return weights
    raise Explained("Invalid matching.skill_priority_weights; must and nice are numbers from 0 to 1, not both 0")


def load_settings(path: Path | None = None) -> Settings:
    _load_dotenv(ROOT / ".env")
    path = path or ROOT / "config" / "settings.yaml"
    if not path.is_file():
        raise FileNotFoundError(path)
    settings = Settings(raw=_load_yaml(path))
    weights = settings.get("matching.weights", {"skills": 0.35, "semantic": 0.25, "llm": 0.40})
    if not isinstance(weights, dict) or set(weights) - {"skills", "semantic", "llm"} or any(
        type(v) not in (int, float) or not 0 <= v <= 1 for v in weights.values()
    ) or weights.get("skills", 0) + weights.get("semantic", 0) <= 0:
        raise Explained("Invalid matching.weights; offline weights must have positive sum")
    if line := repeated_name(path.read_text(encoding="utf-8"), "matching", "skill_priority_weights"):
        raise Explained(f"Invalid matching.skill_priority_weights; line {line} repeats a name")
    skill_priority_weights(settings)
    caps = settings.get("matching.experience_cap", {})
    if not isinstance(caps, dict) or any(not str(k).isdigit() or type(v) is not int or not 1 <= v <= 5
                                         for k, v in caps.items()):
        raise Explained("Invalid matching.experience_cap")
    extra = settings.get("matching.extra_skills", [])
    if not isinstance(extra, list) or any(not isinstance(group, (str, list)) or not group or
            any(not isinstance(a, str) or not a.strip() for a in ([group] if isinstance(group, str) else group))
            for group in extra):
        raise Explained("Invalid matching.extra_skills")
    if not isinstance(settings.get("voice", {}), dict) or type(settings.get("voice.letter_exemplars", False)) is not bool:
        raise Explained("Invalid voice.letter_exemplars")
    if not isinstance(settings.get("routing", {}), dict):
        raise Explained("Invalid routing")
    for key, default in (("routing.quick_letter_words", [90, 120]), ("routing.focus_letter_words", [110, 130])):
        words = settings.get(key, default)
        if not (isinstance(words, list) and len(words) == 2 and all(type(v) is int for v in words)
                and 1 <= words[0] <= words[1] <= 280):
            raise Explained(f"Invalid {key}")
    retention = settings.get("tailoring.min_retention", 0.70)
    if type(retention) not in (int, float) or not 0 <= retention <= 1:
        raise Explained("Invalid tailoring.min_retention")
    for key, default, low, high in (
        ("routing.focus_min_score", settings.get("matching.min_score_to_tailor", 4), 1, 5),
        ("routing.quick_min_score", 3, 1, 5),
        ("routing.quick_max_per_night", 10, 0, 1000),
        ("filters.stale_posting_days", 45, 0, 36500),
        ("queue.expire_days", 30, 0, 36500),
        ("queue.recheck_days", 3, 0, 365),
        ("queue.max_checks", 40, 0, 1000),
        ("matching.semantic_top_k", 5, 1, 48),
        ("matching.min_score_to_tailor", 4, 1, 5),
        ("tailoring.max_jobs_per_night", 15, 0, 1000),
        ("tailoring.max_retries", 1, 0, 10),
        ("tailoring.predict_questions", 4, 0, 20),
        ("tailoring.few_shot_k", 3, 1, 100),
    ):
        value = settings.get(key, default)
        if type(value) is not int or not low <= value <= high:
            raise Explained(f"Invalid {key}: {value}")
    if ("focus_min_score" in settings.get("routing", {}) and
            settings.get("routing.quick_min_score", 3) > settings.get("routing.focus_min_score")):
        raise Explained("routing.quick_min_score cannot exceed routing.focus_min_score")
    return settings


def _personal_file(data_dir: Path, name: str, fallbacks: list[str]) -> Path:
    real = data_dir / f"{name}.yaml"
    if real.exists():
        return real
    example = data_dir / f"{name}.example.yaml"
    fallbacks.append(name)
    return example


def _bank_items(path: Path, key: str) -> list[dict[str, Any]]:
    if path.name.endswith(".example.yaml"):
        return []
    return _load_yaml(path).get(key, []) or []


# Values the templates ship with: things to replace, never facts about you
PLACEHOLDERS = {"", "YOUR_FIRST_NAME", "YOUR_LAST_NAME", "you@example.com", "+1-000-000-0000", "FILL_IN",
                "https://linkedin.com/in/...", "https://github.com/...", "COMPANY", "PROJECT NAME", "SCHOOL", "YYYY-MM", "...", "…"}


def strip_template(profile: dict[str, Any] | None) -> dict[str, Any]:
    """The profile without entries nobody has filled in since `init`. Otherwise "COMPANY" and the template's skills would be
    merged with your resume, raise match scores and count as facts about you."""
    out = deepcopy(profile or {})
    basics = out.get("basics") if isinstance(out.get("basics"), dict) else {}
    if basics.get("first_name") == "YOUR_FIRST_NAME":      # nothing confirmed yet: earlier templates came with example skills, school, roles and city
        out["skills"] = []
        out["education"] = [e for e in out.get("education") or [] if isinstance(e, dict) and e.get("school") != "Example University"]
        if isinstance(out.get("target"), dict):
            out["target"]["roles"] = []
        basics.update({k: "" for k in ("city", "province") if k in basics})
    basics.update({k: "" for k, v in basics.items() if isinstance(v, str) and v.strip() in PLACEHOLDERS})
    for section, name in (("education", "school"), ("experience", "company"), ("projects", "name")):
        if isinstance(out.get(section), list):
            out[section] = [x for x in out[section] if not (
                isinstance(x, dict) and str(x.get(name) or "").strip() in PLACEHOLDERS - {""}
                and all(str(b).strip() in PLACEHOLDERS for b in x.get("bullets") or []))]
    return out


def _filled_in(story: dict[str, Any]) -> bool:
    """False while the action and result are still the template's "...": its facts are examples, not yours."""
    return not all(str(story.get(k) or "").strip() in {"...", "…"} for k in ("action", "result"))


# What learn_habits writes and the writing steps read
HABITS = {"markers": dict, "marker_rate": float, "short_share": float, "sent_len": float, "contractions": dict, "lexicon": dict, "topic_terms": list, "cannot_learn": list,
          "mask": str, "fw": list}


def usable_style(style: Any) -> dict[str, Any]:
    """The style profile, without habits that are cut off or edited by hand into something unreadable: those stopped the whole run.
    What is left of the profile stays as private as before."""
    if not isinstance(style, dict):
        return {}
    habits = style.get("habits")
    if not habits or isinstance(habits, dict) and all(isinstance(habits.get(k), (int, float) if t is float else t) for k, t in HABITS.items()):
        return style
    logging.getLogger("accuratejob").warning("The habits in style_profile.yaml are incomplete, so they are not used; build the style profile again")
    return {**{k: v for k, v in style.items() if k != "habits"}, "incomplete": True}


def load_personal(settings: Settings) -> PersonalData:
    d = settings.data_dir
    fb: list[str] = []
    profile = strip_template(_load_yaml(_personal_file(d, "profile", fb)))
    # Stories / answers in the examples are only templates to fill in (some show sample facts such as "about 4 million rows"):
    # they must not reach scoring prompts, the fact allow-list or retrieval, and are only shown as templates in the interface. The example profile still loads as a template; the identity check before a run stops it
    stories = [s for s in _bank_items(_personal_file(d, "story_bank", fb), "stories")
               if s.get("approved", True) is True and _filled_in(s)]
    answers = _bank_items(_personal_file(d, "answer_bank", fb), "answers")
    style = usable_style(_load_yaml(d / "style_profile.yaml"))
    return PersonalData(profile=profile, stories=stories, answers=answers, style=style, using_examples=fb)


def save_yaml(path: Path, data: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as f:
        yaml.safe_dump(data, f, allow_unicode=True, sort_keys=False, width=100)
