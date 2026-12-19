"""配置与个人数据加载。

- settings: config/settings.yaml（怎么跑）
- profile / story_bank / answer_bank / style_profile: data/*.yaml（你是谁）
  正式文件不存在时回落到 *.example.yaml，方便第一次试跑。
"""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import yaml

ROOT = Path(__file__).resolve().parents[2]


def _load_yaml(path: Path) -> dict[str, Any]:
    if not path.exists():
        return {}
    with path.open(encoding="utf-8") as f:
        data = yaml.safe_load(f) or {}
    if not isinstance(data, dict):
        raise ValueError(f"YAML must contain a mapping: {path}")
    return data


def _load_dotenv(path: Path) -> None:
    """极简 .env 读取（不额外依赖 python-dotenv）。已存在的环境变量优先。"""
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
    using_examples: list[str] = field(default_factory=list)  # 哪些文件回落到了 example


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
        raise ValueError("Invalid matching.weights; offline weights must have positive sum")
    caps = settings.get("matching.experience_cap", {})
    if not isinstance(caps, dict) or any(not str(k).isdigit() or type(v) is not int or not 1 <= v <= 5
                                         for k, v in caps.items()):
        raise ValueError("Invalid matching.experience_cap")
    extra = settings.get("matching.extra_skills", [])
    if not isinstance(extra, list) or any(not isinstance(group, (str, list)) or not group or
            any(not isinstance(a, str) or not a.strip() for a in ([group] if isinstance(group, str) else group))
            for group in extra):
        raise ValueError("Invalid matching.extra_skills")
    if not isinstance(settings.get("voice", {}), dict) or type(settings.get("voice.letter_exemplars", False)) is not bool:
        raise ValueError("Invalid voice.letter_exemplars")
    if not isinstance(settings.get("routing", {}), dict):
        raise ValueError("Invalid routing")
    for key, default in (("routing.quick_letter_words", [90, 120]), ("routing.focus_letter_words", [110, 130])):
        words = settings.get(key, default)
        if not (isinstance(words, list) and len(words) == 2 and all(type(v) is int for v in words)
                and 1 <= words[0] <= words[1] <= 280):
            raise ValueError(f"Invalid {key}")
    retention = settings.get("tailoring.min_retention", 0.70)
    if type(retention) not in (int, float) or not 0 <= retention <= 1:
        raise ValueError("Invalid tailoring.min_retention")
    for key, default, low, high in (
        ("routing.focus_min_score", settings.get("matching.min_score_to_tailor", 4), 1, 5),
        ("routing.quick_min_score", 3, 1, 5),
        ("routing.quick_max_per_night", 10, 0, 1000),
        ("filters.stale_posting_days", 45, 0, 36500),
        ("matching.semantic_top_k", 5, 1, 48),
        ("matching.min_score_to_tailor", 4, 1, 5),
        ("tailoring.max_jobs_per_night", 15, 0, 1000),
        ("tailoring.max_retries", 1, 0, 10),
        ("tailoring.predict_questions", 4, 0, 20),
        ("tailoring.few_shot_k", 3, 1, 100),
    ):
        value = settings.get(key, default)
        if type(value) is not int or not low <= value <= high:
            raise ValueError(f"Invalid {key}: {value}")
    if ("focus_min_score" in settings.get("routing", {}) and
            settings.get("routing.quick_min_score", 3) > settings.get("routing.focus_min_score")):
        raise ValueError("routing.quick_min_score cannot exceed routing.focus_min_score")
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


def load_personal(settings: Settings) -> PersonalData:
    d = settings.data_dir
    fb: list[str] = []
    profile = _load_yaml(_personal_file(d, "profile", fb))
    # example 里的故事 / 回答只是填写模板（有的写了示范事实，如 "about 4 million rows"）：
    # 不能进打分提示、事实白名单或检索，只在界面里当模板显示。example 资料仍作为模板加载，靠 run 前的身份检查拦住
    stories = [s for s in _bank_items(_personal_file(d, "story_bank", fb), "stories")
               if s.get("approved", True) is True]
    answers = _bank_items(_personal_file(d, "answer_bank", fb), "answers")
    style = _load_yaml(d / "style_profile.yaml")
    return PersonalData(profile=profile, stories=stories, answers=answers, style=style, using_examples=fb)


def save_yaml(path: Path, data: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as f:
        yaml.safe_dump(data, f, allow_unicode=True, sort_keys=False, width=100)
