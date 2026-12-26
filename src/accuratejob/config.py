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
        if isinstance(exc, yaml.constructor.ConstructorError) or not isinstance(exc, yaml.YAMLError):       # well formed, but a value isn't what it says it is
            line = _line_of_wrong_value(text)
            raise BrokenYaml(f"{name} can't be read" + (f": the value in line {line} doesn't fit its type" if line else ": a value doesn't fit its type")
                             + ". Correct it, or remove the type mark in front of it, such as !!int") from None
        mark = getattr(exc, "problem_mark", None)
        raise BrokenYaml(f"{name} can't be read" + (f": look at line {mark.line + 1} and the one before it" if mark else "")
                         + ". Often a colon, a quote or the indentation is wrong") from None


def _line_of_wrong_value(text: str) -> int:
    """The line of the first value that can't be turned into what its tag says, 0 when it can't be told."""
    try:
        loader = yaml.SafeLoader(text)
        nodes, seen = [loader.get_single_node()], set()
        while nodes:
            node = nodes.pop(0)
            if node is None or id(node) in seen:
                continue
            seen.add(id(node))
            try:
                if isinstance(node, yaml.ScalarNode) or node.tag not in ("tag:yaml.org,2002:map", "tag:yaml.org,2002:seq"):
                    loader.construct_object(node, deep=True)
            except Exception:
                return node.start_mark.line + 1
            if not isinstance(node, yaml.ScalarNode):
                nodes += [x for pair in node.value for x in pair] if isinstance(node, yaml.MappingNode) else node.value
    except Exception:
        pass
    return 0


def read_text(path: Path) -> str:
    try:
        return path.read_text(encoding="utf-8")
    except UnicodeDecodeError:
        raise BrokenYaml(f"{path} isn't saved as UTF-8. Save it again in that encoding") from None


def as_mapping(data: Any, name: Any) -> dict[str, Any]:
    """A file's content. An empty file is fine; a list or a single value in place of names with values is not."""
    if data is None:
        return {}
    if not isinstance(data, dict):
        raise Explained(f"{name} must hold names with values, such as \"name: value\", not a list or a single text")
    return data


def _load_yaml(path: Path) -> dict[str, Any]:
    return as_mapping(parse_yaml(read_text(path), path), path) if path.exists() else {}


def _load_dotenv(path: Path) -> None:
    """Minimal .env reader (no python-dotenv dependency). Existing environment variables win."""
    if not path.exists():
        return
    for line in read_text(path).splitlines():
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


SECTIONS = ("ats", "dedupe", "filters", "matching", "resume", "queue", "nightly", "tracking", "tailoring", "llm", "embeddings", "paths", "model_profiles")
LISTS = ("ats.boards", "ats.title_keywords", "ats.locations_any", "filters.title_exclude", "filters.title_include_any", "filters.company_blocklist")


def check_models(node: dict[str, Any], where: str = "") -> None:
    """The model settings, of the file itself or of one profile (where: "model_profiles.name."). Only the field is named in the message, never its value."""
    parts = [("llm", ("writing_tier",)), ("llm.local", ("backend", "model", "host")), ("llm.cloud", ("backend", "model", "escalate_model")), ("embeddings", ("backend", "model", "host"))]
    if not where:
        parts += [("local_model", ("backend", "model", "host")), ("cloud_model", ("backend", "model", "escalate_model"))]
    for path, texts in parts:
        part: Any = node
        for key in path.split("."):
            part = {} if part.get(key) is None else part[key]          # an empty section is fine, [] or false in its place isn't
            if not isinstance(part, dict):
                raise Explained(f"Invalid {where}{path}: it must hold names with values")
        for key in texts:
            value = part.get(key)
            if value is not None and not isinstance(value, str) and not (value is False and key == "escalate_model"):
                raise Explained(f"Invalid {where}{path}.{key}: it must be a text; put quotes around a number")


def _named_values(value: Any) -> bool:
    return value is None or isinstance(value, dict)


def load_settings(path: Path | None = None) -> Settings:
    _load_dotenv(ROOT / ".env")
    path = path or ROOT / "config" / "settings.yaml"
    if not path.is_file():
        raise FileNotFoundError(path)
    settings = Settings(raw=_load_yaml(path))
    for section in SECTIONS:
        if not _named_values(settings.raw.get(section)):
            raise Explained(f"Invalid {section}: it must hold names with values, one per line below it")
    check_models(settings.raw)
    for name, custom in (settings.raw.get("model_profiles") or {}).items():
        if not isinstance(name, str):
            raise Explained("Invalid model_profiles: the name of a profile must be a text; put quotes around a number")
        if not _named_values(custom):
            raise Explained("Invalid model_profiles: each profile must hold names with values")
        if not isinstance((custom or {}).get("description"), (str, type(None))):
            raise Explained(f"Invalid model_profiles.{name}.description: it must be a text")
        check_models(custom or {}, f"model_profiles.{name}.")
    for key, default in (("paths.data_dir", "x"), ("paths.output_dir", "x"), ("paths.db_path", "x"), ("active_model_profile", None)):
        value = settings.get(key, default)
        if not isinstance(value, str) and (value is not None or key.startswith("paths.")):
            raise Explained(f"Invalid {key}: it must be a text")
    for key in LISTS:
        value = settings.get(key)
        if value is not None and (not isinstance(value, list) or any(not isinstance(x, dict if key == "ats.boards" else str) for x in value)):
            raise Explained(f"Invalid {key}: it must be a list" + (" of company pages" if key == "ats.boards" else " of texts; put quotes around a number"))
    weights = settings.get("matching.weights", {"skills": 0.35, "semantic": 0.25, "llm": 0.40})
    if not isinstance(weights, dict) or set(weights) - {"skills", "semantic", "llm"} or any(
        type(v) not in (int, float) or not 0 <= v <= 1 for v in weights.values()
    ) or weights.get("skills", 0) + weights.get("semantic", 0) <= 0:
        raise Explained("Invalid matching.weights; offline weights must have positive sum")
    if line := repeated_name(read_text(path), "matching", "skill_priority_weights"):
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
        ("ats.companies_at_once", 12, 1, 32),
    ):
        value = settings.get(key, default)
        if type(value) is not int or not low <= value <= high:
            raise Explained(f"Invalid {key}: it must be a whole number from {low} to {high}")
    if settings.get("tracking.follow_up_days") is not None and (type(settings.get("tracking.follow_up_days")) is not int or not 0 <= settings.get("tracking.follow_up_days") <= 3650):
        raise Explained("Invalid tracking.follow_up_days: it must be a whole number from 0 to 3650")
    for key, high in (("filters.max_years_required", 60), ("ats.min_interval_s", 3600), ("ats.max_jobs_per_board", 100000), ("ats.max_pages", 1000), ("dedupe.max_web_fetches", 100000),
                      ("dedupe.fuzzy_window_days", 36500), ("tailoring.fact_check_seconds", 86400), *((f"resume.max_{k}", 100) for k in ("bullets_per_role", "projects", "bullets_per_project"))):
        value = settings.get(key, 0)
        if value is None and key.startswith("resume."):          # left empty: its default
            continue
        if type(value) not in (int, float) or not 0 <= value <= high:
            raise Explained(f"Invalid {key}: it must be a number from 0 to {high}")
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
    return bank_items(path, key)


def bank_items(path: Path, key: str) -> list[dict[str, Any]]:
    """The stories or answers in this file. One that isn't written as names with values is reported by its number."""
    items = _load_yaml(path).get(key)
    if items is None:
        return []
    if not isinstance(items, list):
        raise Explained(f"{path}: {key} must be a list, each item with names and values")
    for n, item in enumerate(items, 1):
        if not isinstance(item, dict):
            raise Explained(f"{path}: item {n} of {key} must hold names with values, such as \"id: ...\"")
        for name in ("question", "answer", "situation", "task", "action", "result"):
            if not isinstance(item.get(name) or "", str):
                raise Explained(f"{path}: {name} in item {n} of {key} must be a text; put quotes around a number")
    return items


def load_profile(path: Path) -> dict[str, Any]:
    """Your profile as written. A part that isn't what the program expects is reported by its name and number."""
    profile = _load_yaml(path)
    check_profile(profile, path)
    return profile


def check_profile(profile: dict[str, Any], path: Any) -> None:
    for name in ("basics", "target", "work_authorization", "relocation"):
        if not isinstance(profile.get(name) or {}, dict):
            raise Explained(f"{path}: {name} must hold names with values")
    for name in ("education", "experience", "projects"):
        if not isinstance(profile.get(name) or [], list):
            raise Explained(f"{path}: {name} must be a list, each item with names and values")
        for n, item in enumerate(profile.get(name) or [], 1):
            if not isinstance(item, dict):
                raise Explained(f"{path}: item {n} of {name} must hold names with values")
            bullets = item.get("bullets") or []
            if not isinstance(bullets, list) or any(not isinstance(b or "", str) for b in bullets):
                raise Explained(f"{path}: bullets in item {n} of {name} must be a list of texts; put quotes around a number")
    if type(profile.get("stale_after_days") or 0) is not int:
        raise Explained(f"{path}: stale_after_days must be a whole number")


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
    profile = strip_template(load_profile(_personal_file(d, "profile", fb)))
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
