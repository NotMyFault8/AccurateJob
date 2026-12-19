"""模型框架：命名的模型配置档（profile），一处定义，流水线 / 实验 / 校准共用。

每个 profile 只覆盖 settings 里的 llm 和 embeddings 两段，其余配置不变：

  offline   无模型：规则 + TF-IDF。打分只看技能覆盖和语义，写作直接给你的原话并标记需人工
  local     本地 Ollama：qwen3:8b 打分 / 写作 / 事实核查，nomic-embed-text 做向量。零云端请求
  hybrid    打分、抽取、核查在本地；写作（开放题、求职信）走云端 Claude Haiku，失败升级 Sonnet
  cloud     同 hybrid，但写作固定用 Sonnet（质量上限对照组）

settings.yaml 的 model_profiles 可以覆盖或新增 profile；active_model_profile 选默认值；
命令行 `accuratejob --profile local run ...` 临时切换。`accuratejob models` 列出全部及可用性。

任务 → 模型层的路由不在这里：见 llm.py（WRITING_TASKS 走 writing_tier，其余走 local）。
"""

from __future__ import annotations

import copy
from typing import Any

from .config import Settings

_LOCAL = {"backend": "ollama", "model": "qwen3:8b", "host": "http://localhost:11434"}
_EMB_LOCAL = {"backend": "ollama", "model": "nomic-embed-text"}

BUILTIN: dict[str, dict[str, Any]] = {
    "offline": {"description": "无模型：规则 + TF-IDF（零成本、完全离线、可复现）",
                "llm": {"local": {"backend": "none"}, "cloud": {"backend": "none"}, "writing_tier": "local"},
                "embeddings": {"backend": "tfidf"}},
    "local": {"description": "本地 Ollama：qwen3:8b + nomic-embed-text（零云端请求）",
              "llm": {"local": _LOCAL, "cloud": {"backend": "none"}, "writing_tier": "local"},
              "embeddings": _EMB_LOCAL},
    "hybrid": {"description": "本地打分/核查 + 云端 Haiku 写作，失败升级 Sonnet",
               "llm": {"local": _LOCAL, "cloud": {"backend": "anthropic", "model": "claude-haiku-5-5",
                                                  "escalate_model": "claude-sonnet-5-5"}, "writing_tier": "cloud"},
               "embeddings": _EMB_LOCAL},
    "cloud": {"description": "本地打分/核查 + 云端 Sonnet 写作（质量上限对照组）",
              "llm": {"local": _LOCAL, "cloud": {"backend": "anthropic", "model": "claude-sonnet-5-5"},
                      "writing_tier": "cloud"},
              "embeddings": _EMB_LOCAL},
}


def _merge(base: dict, over: dict) -> dict:
    out = copy.deepcopy(base)
    for k, v in (over or {}).items():
        out[k] = _merge(out[k], v) if isinstance(v, dict) and isinstance(out.get(k), dict) else copy.deepcopy(v)
    return out


def profiles(settings: Settings) -> dict[str, dict[str, Any]]:
    custom = settings.get("model_profiles", {}) or {}
    names = list(BUILTIN) + [n for n in custom if n not in BUILTIN]
    return {n: _merge(BUILTIN.get(n, {}), custom.get(n, {})) for n in names}


def apply_profile(settings: Settings, name: str | None) -> Settings:
    """返回一份新的 Settings：llm / embeddings 两段替换为 profile 的值。name 为空时用 active_model_profile。"""
    name = name or settings.get("active_model_profile")
    if not name:
        return settings
    table = profiles(settings)
    if name not in table:
        raise ValueError(f"Unknown model profile {name!r}; choose from {', '.join(table)}")
    raw = copy.deepcopy(settings.raw)
    p = table[name]
    raw["llm"] = copy.deepcopy(p.get("llm", raw.get("llm", {})))
    raw["embeddings"] = copy.deepcopy(p.get("embeddings", raw.get("embeddings", {})))
    raw["active_model_profile"] = name
    return Settings(raw=raw, root=settings.root)


def with_overrides(settings: Settings, overrides: dict[str, Any]) -> Settings:
    """点号路径覆盖，例如 {"tailoring.min_retention": 0.8}（实验网格用）。"""
    raw = copy.deepcopy(settings.raw)
    for dotted, value in overrides.items():
        node = raw
        *parents, last = dotted.split(".")
        for k in parents:
            node = node.setdefault(k, {})
        node[last] = value
    return Settings(raw=raw, root=settings.root)


def availability(settings: Settings, name: str) -> dict[str, Any]:
    """profile 实际能不能用（不回落）：本地 / 云端 / 向量各自状态。"""
    from .embeddings import Embedder
    from .llm import LLMRouter

    s = apply_profile(settings, name)
    llm = LLMRouter(s)
    emb = Embedder(s)
    want_emb = s.get("embeddings.backend", "tfidf")
    want_cloud = s.get("llm.writing_tier") == "cloud" and s.get("llm.cloud.backend") != "none"
    want_local = s.get("llm.local.backend") != "none"
    status = {"local": llm.local.available() if want_local else None,
              "cloud": llm.cloud.available() if want_cloud else None,
              "embeddings": emb.backend == want_emb}
    status["ready"] = all(v is not False for v in status.values())
    return status
