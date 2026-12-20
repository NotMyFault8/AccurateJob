"""Fetch throttling: trigger fewer 429s on Indeed and, if you enable it, LinkedIn.

Strategy (all configurable per site under discovery.rate_limit in settings.yaml):
  1. Minimum interval + jitter per site: at least min_interval_s + U(0, jitter_s) seconds between two searches on one site
  2. A search cap per site and run (max_searches), with results_per_search set separately (fewer for LinkedIn)
  3. Extra pauses between LinkedIn pages and JD requests (page_delay_s / detail_delay_s), the main source of 429s
  4. Rate limited (429 / 403 / "blocked") → retry with exponential backoff, retries times; if it still fails → trip the site for this run
     and write a cooldown to output/state/rate_limit.json; runs within cooldown_hours skip the site instead of trying again
  5. Optional proxies: environment variable JOBSPY_PROXIES (comma-separated), used only if you set it

Skipped searches are also written to Bronze (status=skipped + reason), so the morning manifest shows why data is missing.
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
    page_delay_s: tuple[float, float] | None = None     # delay between LinkedIn pages (JobSpy default: 3–7 s)
    detail_delay_s: tuple[float, float] | None = None   # pause before each LinkedIn JD request


DEFAULT_POLICIES: dict[str, SitePolicy] = {
    # LinkedIn's guest API is the most sensitive: few results, slow paging, pauses between JDs, half a day of cooldown after a 429
    # only 2 searches of 8 results per run; terms rotate between runs (discovery.rotate_searches) and cover all keywords within days
    "linkedin": SitePolicy(results_per_search=8, min_interval_s=45, jitter_s=30, max_searches=2, retries=1,
                           backoff_s=180, cooldown_hours=12, page_delay_s=(8, 15), detail_delay_s=(2.5, 5.0)),
    # Indeed uses GraphQL and is more lenient; its main problem is empty results, not rate limits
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

    # ------------------------------------------------------------------ state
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

    # ------------------------------------------------------------------ classification
    def skip_reason(self, site: str) -> str | None:
        if site in self.tripped:
            return f"Tripped for this run: {self.tripped[site]}"
        until = (self.state.get(site) or {}).get("cooldown_until", 0)
        if until > self.clock():
            when = datetime.fromtimestamp(until, timezone.utc).isoformat(timespec="minutes")
            return f"Cooling down (rate-limited earlier); try again after {when} UTC"
        if self.searches.get(site, 0) >= self.policy(site).max_searches:
            return f"Reached the per-run search cap of {self.policy(site).max_searches}"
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

    # ------------------------------------------------------------------ calling
    def call(self, site: str, fn: Callable[[], tuple[list, Any, Any]]) -> tuple[list, Any, Any, str, int]:
        """fn() -> (rows, errors, warnings). Returns (rows, errors, warnings, status, attempts)."""
        p = self.policy(site)
        attempts = 0
        while True:
            self.wait_turn(site)
            attempts += 1
            try:
                rows, errors, warnings = fn()
            except Exception as exc:          # connector exceptions are classified as rate limit / error too
                rows, errors, warnings = [], {"exception": str(exc)}, {}
            self.last_call[site] = self.clock()
            limited = is_rate_limited(errors, warnings) and not rows
            if not limited:
                break
            if attempts > p.retries:
                self.trip(site, f"rate-limited {attempts} times in a row")
                return rows, errors, warnings, "rate_limited", attempts
            wait = p.backoff_s * (2 ** (attempts - 1)) * self.rng.uniform(1.0, 1.3)
            log.warning("%s rate-limited; retrying in %.0f s (attempt %d)", site, wait, attempts)
            self._pause(wait)
        self.searches[site] = self.searches.get(site, 0) + 1
        if errors:
            status = "partial" if rows else "error"
        else:
            status = "ok" if rows else "empty"
        if rows and site in self.state:       # clear the old cooldown after a success
            self.state.pop(site, None)
            self._save()
        return rows, errors, warnings, status, attempts

    def trip(self, site: str, reason: str) -> None:
        p = self.policy(site)
        self.tripped[site] = reason
        self.state[site] = {"cooldown_until": self.clock() + p.cooldown_hours * 3600, "reason": reason,
                            "at": datetime.now(timezone.utc).isoformat(timespec="seconds")}
        self._save()
        log.warning("%s tripped: %s; cooling down %.1f h", site, reason, p.cooldown_hours)


class linkedin_pacing:
    """Temporarily slow down paging and JD requests in JobSpy's LinkedIn scraper (restored on exit)."""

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
