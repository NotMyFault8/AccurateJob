"""① 职位发现：JobSpy 抓取（带节流，见 throttle.py）+ ATS 直连（见 ats.py）+ 标准化 + 去重。

JobSpy (pip install python-jobspy) 一次调用抓 LinkedIn / Indeed / Glassdoor 等。
--sample 模式从 samples/jobs.json 读取，离线测试用。
"""

from __future__ import annotations

import json
import logging
import os
import time
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit

from . import cancel
from .config import Settings
from .models import Job, job_id_for

log = logging.getLogger(__name__)


def _clean(v: Any) -> str:
    if v is None:
        return ""
    s = str(v).strip()
    return "" if s.lower() in {"nan", "none", "nat", "<na>"} else s


def _row_to_job(r: dict[str, Any]) -> Job:
    url = _clean(r.get("job_url_direct")) or _clean(r.get("job_url")) or _clean(r.get("url"))
    loc = r.get("location")
    if isinstance(loc, dict):
        loc = ", ".join(x for x in (loc.get("city"), loc.get("state"), loc.get("country")) if x)
    company, title = _clean(r.get("company")), _clean(r.get("title"))
    return Job(
        id=job_id_for(url, company, f"{title}|{_clean(loc)}"),
        title=title,
        company=company,
        location=_clean(loc),
        url=url,
        description=_clean(r.get("description")),
        site=_clean(r.get("site")),
        date_posted=_clean(r.get("date_posted")),
        is_remote=_clean(r.get("is_remote")).lower() in {"true", "1", "1.0", "yes"},
        extra={k: _clean(r.get(k)) for k in ("job_type", "min_amount", "max_amount", "currency")
               if _clean(r.get(k))} | ({"application": r["application"]} if isinstance(r.get("application"), dict) else {}),
    )


def collect(settings: Settings, *, sample: Path | None = None, sleep=None):
    """One call per board/search, capturing raw rows and connector errors independently."""
    from .bronze import BronzeRun

    if sample is not None:
        run = BronzeRun(settings.output_dir / "bronze", "sample")
        rows = json.loads(sample.read_text(encoding="utf-8"))
        if not isinstance(rows, list) or not all(isinstance(r, dict) for r in rows):
            raise ValueError("Sample must contain a list of job objects")
        for site in dict.fromkeys(str(r.get("site") or "sample") for r in rows):
            batch = [r for r in rows if str(r.get("site") or "sample") == site]
            run.capture(site, {"sample": str(sample)}, batch, status="ok")
        jobs = run.finish()
        return jobs, run.path

    cfg = settings.get("discovery", {}) or {}
    searches = cfg.get("searches", []) or []
    sites = list(dict.fromkeys(cfg.get("sites", ["linkedin", "indeed"]) or []))
    ats_cfg = settings.get("ats", {}) or {}
    ats_on = bool(ats_cfg.get("enabled", False))
    if not (searches and sites) and not ats_on:
        raise ValueError("No discovery searches/sites or ATS boards configured")
    run = BronzeRun(settings.output_dir / "bronze", "live")
    seen_rows: list[dict] = []
    if searches and sites:
        seen_rows = _collect_jobspy(settings, cfg, searches, sites, run, sleep=sleep)
    if ats_on:
        _collect_ats(settings, ats_cfg, seen_rows, run, sleep=sleep)
    jobs = run.finish()
    return jobs, run.path


def rotate_searches(searches: list[dict], path: Path) -> list[dict]:
    """每次运行从上次停下的搜索词开始。搜索上限小于关键词数时，几次运行轮流覆盖全部关键词。"""
    if not searches:
        return searches
    try:
        offset = int(json.loads(path.read_text(encoding="utf-8")).get("offset", 0)) % len(searches)
    except (OSError, ValueError, AttributeError, TypeError):
        offset = 0
    return searches[offset:] + searches[:offset]


def advance_searches(path: Path, done: int, total: int, searches: list[dict]) -> None:
    """按最受限站点实际完成的搜索数前移；被限流、一次没做成就不前移，下次重试同样的词。"""
    if not total:
        return
    try:
        offset = int(json.loads(path.read_text(encoding="utf-8")).get("offset", 0))
    except (OSError, ValueError, AttributeError, TypeError):
        offset = 0
    path.parent.mkdir(parents=True, exist_ok=True)
    nxt = (offset + done) % total
    path.write_text(json.dumps({"offset": nxt, "next_term": searches[(done) % total]["term"] if searches else ""},
                               ensure_ascii=False), encoding="utf-8")


def _collect_jobspy(settings: Settings, cfg: dict, searches: list[dict], sites: list[str], run, *, sleep=None) -> list[dict]:
    try:
        from jobspy import scrape_jobs
    except ImportError as e:
        raise RuntimeError("JobSpy missing: install python-jobspy>=1.2,<2") from e
    from .throttle import Pacer, linkedin_pacing

    rl = dict(cfg.get("rate_limit", {}) or {})
    state = settings.root / rl.pop("state_file", "output/state/rate_limit.json")
    if cfg.get("results_per_search"):      # 旧配置项：作为未单独配置站点的默认值
        rl["default"] = {"results_per_search": int(cfg["results_per_search"]), **(rl.get("default") or {})}
    pacer = Pacer(rl, state, **({"sleep": sleep} if sleep else {}))
    rotation = state.parent / "search_rotation.json"
    total = len(searches)
    searches = rotate_searches(searches, rotation)
    proxies = [p.strip() for p in os.environ.get(cfg.get("proxies_env", "JOBSPY_PROXIES"), "").split(",") if p.strip()]
    all_rows: list[dict] = []
    # search 外层、site 内层：两个站点交替请求，同一站点的间隔自然拉长
    for search in searches:
        for site in sites:
            cancel.check()
            pol = pacer.policy(site)
            params = dict(site_name=site, search_term=search["term"],
                          location=search.get("location", "Canada"),
                          is_remote=search.get("remote", False),
                          results_wanted=int(search.get("results") or pol.results_per_search),
                          hours_old=cfg.get("hours_old", 24),
                          country_indeed=cfg.get("country_indeed", "Canada"),
                          fetch_description=True, description_format="markdown",
                          verbose=1)
            if proxies:
                params["proxies"] = proxies
            reason = pacer.skip_reason(site)
            shown = {k: v for k, v in params.items() if k != "proxies"}
            if reason:
                log.warning("跳过 %s/%s：%s", site, search["term"], reason)
                run.capture(site, shown, [], status="skipped", warnings={"throttle": reason})
                continue

            def call(params=params):
                df = scrape_jobs(**params)
                # DataFrame-native serialization preserves fields, dates and nulls;
                # no cleaning or deduplication takes place before capture.
                rows = json.loads(df.to_json(orient="records", date_format="iso", force_ascii=False))
                return rows, df.attrs.get("errors", {}), df.attrs.get("warnings", {})

            if site == "linkedin":
                with linkedin_pacing(pol, sleep=sleep or cancel.sleep):
                    rows, errors, warnings, status, attempts = pacer.call(site, call)
            else:
                rows, errors, warnings, status, attempts = pacer.call(site, call)
            if status in ("error", "rate_limited"):
                log.warning("Discovery failed (%s/%s): %s", site, search["term"], errors)
            warnings = {**(warnings or {}), **({"attempts": attempts} if attempts > 1 else {})}
            run.capture(site, shown, rows, status=status, errors=errors, warnings=warnings)
            all_rows += rows
    done = min((pacer.searches.get(site, 0) for site in sites), default=0)
    advance_searches(rotation, done, total, searches)
    log.info("JobSpy 节流：共等待 %.0f 秒；熔断 %s；本次搜索 %s", pacer.slept, pacer.tripped or "无", pacer.searches)
    return all_rows


def _collect_ats(settings: Settings, ats_cfg: dict, jobspy_rows: list[dict], run, *, sleep=None) -> None:
    from .ats import BoardRegistry, Fetcher, Http, crawl, title_matcher

    reg = BoardRegistry(ats_cfg.get("boards", []) or [], settings.root / ats_cfg.get("state_file", "output/state/ats_boards.json"),
                        auto_discover=bool(ats_cfg.get("auto_discover", True)),
                        max_auto=int(ats_cfg.get("max_auto_boards", 60)))
    reg.learn_from_rows(jobspy_rows)
    kw = ats_cfg.get("title_keywords") or [s["term"] for s in settings.get("discovery.searches", []) or []]
    exclude = ats_cfg.get("title_exclude", settings.get("filters.title_exclude", [])) or []
    http = Http(min_interval_s=float(ats_cfg.get("min_interval_s", 1.5)), **({"sleep": sleep} if sleep else {}))
    fetcher = Fetcher(http, title_ok=title_matcher(kw, exclude), max_jobs=int(ats_cfg.get("max_jobs_per_board", 40)),
                      search_terms=kw, max_pages=int(ats_cfg.get("max_pages", 3)))
    counts = crawl(reg, fetcher, ats_cfg.get("locations_any", []) or [], run.capture)
    reg.save()
    log.info("ATS 直连：%d 个 board（新发现 %d），%d 次请求，结果 %s", len(reg.boards), len(reg.added), http.requests, counts)


def scrape(settings: Settings) -> list[Job]:
    jobs, path = collect(settings)
    if not jobs:
        raise RuntimeError(f"No usable live jobs; inspect manifest: {path}")
    return jobs


def load_sample(path: Path) -> list[Job]:
    rows = json.loads(path.read_text(encoding="utf-8"))
    return dedupe([_row_to_job(r) for r in rows])


def dedupe(jobs: list[Job]) -> list[Job]:
    """同一职位常在多个网站重复出现：按职位 ID 去重；不同 URL 的同名岗位可能是不同招聘需求。"""
    seen_id, out = set(), []
    for j in jobs:
        url = urlsplit(j.url)
        if j.id in seen_id or not j.description or not j.title or not j.company or url.scheme not in {"http", "https"} or not url.netloc:
            continue
        seen_id.add(j.id)
        out.append(j)
    return out
