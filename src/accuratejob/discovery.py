"""1. Job discovery: read company career pages (see ats.py), then normalize and dedupe.

Only your own companies and the company directory are read. Job sites such as LinkedIn and Indeed are never asked; jobs collected
from them in the past stay in the database and can be replayed. --sample reads samples/jobs.json instead, for offline tests.
"""

from __future__ import annotations

import json
import logging
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit

from .config import Explained, Settings
from .models import Job, job_id_for
from .privacy import hide_link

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
        extra={k: _clean(r.get(k)) for k in ("job_type", "min_amount", "max_amount", "currency", "board_owner", "employer_unsure")
               if _clean(r.get(k))} | ({"application": r["application"]} if isinstance(r.get("application"), dict) else {}),
    )


def collect(settings: Settings, *, sample: Path | None = None, sleep=None):
    """One call per company, capturing raw rows and connector errors independently."""
    from .bronze import BronzeRun

    if sample is not None:
        from .ats import is_import
        run = BronzeRun(settings.output_dir / "bronze", "import" if is_import(settings.output_dir, sample) else "sample")
        rows = json.loads(sample.read_text(encoding="utf-8"))
        if not isinstance(rows, list) or not all(isinstance(r, dict) for r in rows):
            raise Explained("Sample must contain a list of job objects")
        for site in dict.fromkeys(str(r.get("site") or "sample") for r in rows):
            batch = [r for r in rows if str(r.get("site") or "sample") == site]
            run.capture(site, {"sample": str(sample)}, batch, status="ok")
        jobs = run.finish()
        return jobs, run.path

    from .ats import Fetcher, Http, crawl, registry_for, title_matcher
    cfg = settings.get("ats", {}) or {}
    if not cfg.get("enabled", False):
        raise Explained("Reading company career pages is turned off, and job sites are never searched. Turn it on under Search & filters")
    reg = registry_for(settings)
    if not (reg.boards or reg.problems):
        raise Explained("No companies to read: add some under Search & filters, or turn on the company directory (ats.directory)")
    run = BronzeRun(settings.output_dir / "bronze", "live")
    run.notices += _no_longer_read(settings, reg)
    for notice in run.notices:
        log.warning(notice)
    kw = cfg.get("title_keywords") or [s["term"] for s in settings.get("discovery.searches", []) or []]       # older settings have only searches
    exclude = cfg.get("title_exclude", settings.get("filters.title_exclude", [])) or []
    http = Http(min_interval_s=float(cfg.get("min_interval_s", 1.5)), waits=settings.output_dir / "state" / "waits.json", **({"sleep": sleep} if sleep else {}))
    fetcher = Fetcher(http, title_ok=title_matcher(kw, exclude), max_jobs=int(cfg.get("max_jobs_per_board", 40)),
                      search_terms=kw, max_pages=int(cfg.get("max_pages", 3)), locations_any=cfg.get("locations_any", []) or [])
    partly: list[str] = []

    def capture(site, search, rows, **how):
        if how.get("status") == "partial":
            partly.append(search["company"] or search["board"])
        run.capture(site, search, rows, **how)
    counts = crawl(reg, fetcher, fetcher.locations, capture, workers=int(cfg.get("companies_at_once", 12)))
    log.info("ATS direct: %d boards, %d requests, results %s", len(reg.boards), http.requests, {hide_link(k): n for k, n in counts.items()})
    unread = _unread(reg, counts, partly)
    for notice in unread:
        log.warning(notice)
    run.notices += unread
    jobs = run.finish()
    return jobs, run.path


def _unread(reg, counts: dict[str, int], partly: list[str] = ()) -> list[str]:
    """Companies that gave an error or only some of their jobs, so that a quiet day isn't mistaken for a day without jobs."""
    failed = [reg.boards[k] for k, n in counts.items() if n < 0]
    mine = [b.company or b.board or b.url for b in failed if b.source == "config"]
    mine += [p["name"] for p in reg.problems if p["source"] == "config"]
    out = []
    if mine:
        names = ", ".join(map(hide_link, mine[:10]))       # an address may have a password in it
        out.append(f"Couldn't read these companies you added: {names}{' …' if len(mine) > 10 else ''}. Check their links under Search & filters")
    n, total = sum(b.source != "config" for b in failed), sum(b.source != "config" for b in reg.boards.values())
    if n * 10 > total:
        out.append(f"Many companies are missing: {n} of the {total} companies in the directory couldn't be read this time. They are tried again on the next run")
    elif n:
        out.append(f"{n} of the {total} companies in the directory couldn't be read this time. They are tried again on the next run")
    if partly:
        out.append(f"{len(partly)} companies could be read only in part, so some of their jobs may be missing: {', '.join(map(hide_link, partly[:10]))}{' …' if len(partly) > 10 else ''}")
    return out


def _no_longer_read(settings: Settings, reg) -> list[str]:
    """What an older version collected from and this one doesn't, so that fewer jobs don't come as a surprise."""
    from .ats import Board
    out = []
    if sites := settings.get("discovery.sites", []) or []:
        out.append(f"Job sites are no longer searched ({', '.join(map(str, sites))}). Remove discovery.sites from the settings file to hide this")
    path = settings.root / (settings.get("ats.state_file") or "output/state/ats_boards.json")
    found = set()
    try:
        for c in json.loads(path.read_text(encoding="utf-8")).get("boards", []):
            try:
                found.add(Board.from_cfg(c).key)
            except (ValueError, TypeError):
                continue
    except (OSError, ValueError, AttributeError):
        pass
    if n := len(found - set(reg.boards)):
        out.append(f"{n} companies found earlier through job sites are no longer read, because nobody has confirmed them. "
                   f"Add the ones you want under Search & filters, or delete {path}")
    return out


def load_sample(path: Path) -> list[Job]:
    rows = json.loads(path.read_text(encoding="utf-8"))
    return dedupe([_row_to_job(r) for r in rows])


def dedupe(jobs: list[Job]) -> list[Job]:
    """The same job often appears on several sites: dedupe by job ID. Same title at different URLs may be separate openings."""
    seen_id, out = set(), []
    for j in jobs:
        url = urlsplit(j.url)
        if j.id in seen_id or not j.description or not j.title or not j.company or url.scheme not in {"http", "https"} or not url.netloc:
            continue
        seen_id.add(j.id)
        out.append(j)
    return out
