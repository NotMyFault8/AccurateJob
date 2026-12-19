"""抓取节流：让 LinkedIn / Indeed 少触发 429。

策略（全部可在 settings.yaml 的 discovery.rate_limit 下按站点覆盖）：
  1. 每站点最小间隔 + 随机抖动：同一站点两次搜索之间至少等 min_interval_s + U(0, jitter_s) 秒
  2. 每站点每次运行的搜索数上限 max_searches，结果数 results_per_search 单独设（LinkedIn 少要一些）
  3. LinkedIn 翻页与逐条抓 JD 之间额外停顿（page_delay_s / detail_delay_s），这是 429 的主要来源
  4. 命中限流（429 / 403 / "blocked"）→ 指数退避重试 retries 次；仍失败 → 本次运行熔断该站点，
     并写入冷却状态 output/state/rate_limit.json，cooldown_hours 内后续运行直接跳过，不再继续撞墙
  5. 可选代理：环境变量 JOBSPY_PROXIES（逗号分隔），只在你自己配置时使用

被跳过的搜索也会写进 Bronze（status=skipped + 原因），早上的 manifest 能看到为什么少了数据。
"""

from __future__ import annotations

import json
import logging
import random
import time

from . import cancel
from dataclasses import dataclass, fields, replace
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable

log = logging.getLogger(__name__)

RATE_LIMIT_MARKERS = ("429", "too many requests", "rate limit", "throttl", "blocked", "status code 403", "captcha")


@dataclass(frozen=True)
class SitePolicy:
    results_per_search: int = 20
    min_interval_s: float = 15.0
    jitter_s: float = 10.0
    max_searches: int = 6
    retries: int = 1
    backoff_s: float = 60.0
    cooldown_hours: float = 6.0
    page_delay_s: tuple[float, float] | None = None     # LinkedIn 翻页间隔（JobSpy 默认 3–7 秒）
    detail_delay_s: tuple[float, float] | None = None   # LinkedIn 逐条抓 JD 前的停顿


DEFAULT_POLICIES: dict[str, SitePolicy] = {
    # LinkedIn 的 guest API 对频率最敏感：少要结果、慢翻页、逐条 JD 之间也停顿、撞到 429 冷却半天
    # 每次运行只做 2 次搜索、每次 8 条；搜索词按运行轮换（discovery.rotate_searches），几天内覆盖全部关键词
    "linkedin": SitePolicy(results_per_search=8, min_interval_s=45, jitter_s=30, max_searches=2, retries=1,
                           backoff_s=180, cooldown_hours=12, page_delay_s=(8, 15), detail_delay_s=(2.5, 5.0)),
    # Indeed 走 GraphQL，较宽松；主要问题是空结果，不是限流
    "indeed": SitePolicy(results_per_search=15, min_interval_s=8, jitter_s=6, max_searches=4, retries=2,
                         backoff_s=30, cooldown_hours=2),
}


def is_rate_limited(*messages: Any) -> bool:
    text = " ".join(json.dumps(m, default=str) if not isinstance(m, str) else m for m in messages if m).casefold()
    return any(k in text for k in RATE_LIMIT_MARKERS)


def _policy_from(base: SitePolicy, cfg: dict[str, Any]) -> SitePolicy:
    known = {f.name for f in fields(SitePolicy)}
    upd = {}
    for k, v in (cfg or {}).items():
        if k not in known:
            raise ValueError(f"Unknown rate_limit option: {k}")
        upd[k] = tuple(v) if k in ("page_delay_s", "detail_delay_s") and v is not None else v
    return replace(base, **upd)


class Pacer:
    def __init__(self, cfg: dict[str, Any] | None, state_path: Path, *,
                 sleep: Callable[[float], None] = cancel.sleep, clock: Callable[[], float] = time.time,
                 rng: random.Random | None = None):
        cfg = dict(cfg or {})
        self.defaults = _policy_from(SitePolicy(), cfg.pop("default", {}) or {})
        self.overrides = {site: c or {} for site, c in cfg.items() if isinstance(c, dict)}
        self.state_path = state_path
        self.sleep, self.clock = sleep, clock
        self.rng = rng or random.Random()
        self.last_call: dict[str, float] = {}
        self.searches: dict[str, int] = {}
        self.tripped: dict[str, str] = {}
        self.slept = 0.0
        self.state = self._load()

    # ------------------------------------------------------------------ 状态
    def _load(self) -> dict[str, Any]:
        try:
            return json.loads(self.state_path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return {}

    def _save(self) -> None:
        self.state_path.parent.mkdir(parents=True, exist_ok=True)
        tmp = self.state_path.with_suffix(".tmp")
        tmp.write_text(json.dumps(self.state, ensure_ascii=False, indent=2), encoding="utf-8")
        tmp.replace(self.state_path)

    def policy(self, site: str) -> SitePolicy:
        return _policy_from(DEFAULT_POLICIES.get(site, self.defaults), self.overrides.get(site, {}))

    # ------------------------------------------------------------------ 判定
    def skip_reason(self, site: str) -> str | None:
        if site in self.tripped:
            return f"本次运行已熔断：{self.tripped[site]}"
        until = (self.state.get(site) or {}).get("cooldown_until", 0)
        if until > self.clock():
            when = datetime.fromtimestamp(until, timezone.utc).isoformat(timespec="minutes")
            return f"冷却中（上次限流），{when} UTC 之后再试"
        if self.searches.get(site, 0) >= self.policy(site).max_searches:
            return f"已达到每次运行搜索上限 {self.policy(site).max_searches}"
        return None

    def _pause(self, seconds: float) -> None:
        if seconds > 0:
            self.slept += seconds
            self.sleep(seconds)

    def wait_turn(self, site: str) -> None:
        p = self.policy(site)
        last = self.last_call.get(site)
        if last is not None:
            gap = p.min_interval_s + self.rng.uniform(0, p.jitter_s)
            self._pause(gap - (self.clock() - last))

    # ------------------------------------------------------------------ 调用
    def call(self, site: str, fn: Callable[[], tuple[list, Any, Any]]) -> tuple[list, Any, Any, str, int]:
        """fn() -> (rows, errors, warnings)。返回 (rows, errors, warnings, status, attempts)。"""
        p = self.policy(site)
        attempts = 0
        while True:
            self.wait_turn(site)
            attempts += 1
            try:
                rows, errors, warnings = fn()
            except Exception as exc:          # 连接器异常也按限流/错误分类
                rows, errors, warnings = [], {"exception": str(exc)}, {}
            self.last_call[site] = self.clock()
            limited = is_rate_limited(errors, warnings) and not rows
            if not limited:
                break
            if attempts > p.retries:
                self.trip(site, f"连续 {attempts} 次限流")
                return rows, errors, warnings, "rate_limited", attempts
            wait = p.backoff_s * (2 ** (attempts - 1)) * self.rng.uniform(1.0, 1.3)
            log.warning("%s 限流，%.0f 秒后重试（第 %d 次）", site, wait, attempts)
            self._pause(wait)
        self.searches[site] = self.searches.get(site, 0) + 1
        if errors:
            status = "partial" if rows else "error"
        else:
            status = "ok" if rows else "empty"
        if rows and site in self.state:       # 成功后清掉旧冷却记录
            self.state.pop(site, None)
            self._save()
        return rows, errors, warnings, status, attempts

    def trip(self, site: str, reason: str) -> None:
        p = self.policy(site)
        self.tripped[site] = reason
        self.state[site] = {"cooldown_until": self.clock() + p.cooldown_hours * 3600, "reason": reason,
                            "at": datetime.now(timezone.utc).isoformat(timespec="seconds")}
        self._save()
        log.warning("%s 熔断：%s；冷却 %.1f 小时", site, reason, p.cooldown_hours)


class linkedin_pacing:
    """临时放慢 JobSpy LinkedIn 抓取器的翻页与逐条 JD 抓取（退出时恢复原值）。"""

    def __init__(self, policy: SitePolicy, rng: random.Random | None = None,
                 sleep: Callable[[float], None] = cancel.sleep):
        self.policy, self.rng, self.sleep = policy, rng or random.Random(), sleep
        self._saved: dict[str, Any] = {}

    def __enter__(self):
        try:
            from jobspy.linkedin import LinkedIn
        except ImportError:
            return self
        self.cls = LinkedIn
        if self.policy.page_delay_s:
            self._saved["delay"] = LinkedIn.delay
            LinkedIn.delay = tuple(self.policy.page_delay_s)
        if self.policy.detail_delay_s and hasattr(LinkedIn, "_fetch_details"):
            original = LinkedIn._fetch_details
            self._saved["_fetch_details"] = original
            lo, hi = self.policy.detail_delay_s
            pacer = self

            def slow(inner_self, *a, **kw):
                pacer.sleep(pacer.rng.uniform(lo, hi))
                return original(inner_self, *a, **kw)
            LinkedIn._fetch_details = slow
        return self

    def __exit__(self, *exc):
        for name, value in self._saved.items():
            setattr(self.cls, name, value)
        return False
