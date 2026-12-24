"""Is a posting still open? Jobs wait in the queue for days, and materials for a closed job are wasted work.

Only clear signs count as closed: the ATS says the job is gone (404 / 410), the page says it no longer takes applications,
or its own validThrough date has passed. A site that refuses the request, times out or says nothing leaves it unknown.
Job sites such as Indeed and LinkedIn are never asked; only the employer's page and the public ATS APIs.

  waiting jobs (new, to tailor)   closed → status "closed", out of the queue. Also after queue.expire_days without being seen again
  materials ready                 only marked; whether to drop it is your decision
A closed job that turns up again in a career page listing is opened again (JobDB.insert_new).
"""

from __future__ import annotations

import json
import logging
import re
from datetime import date, datetime
from typing import Any
from urllib.parse import urlsplit

from . import cancel
from .db import AGED, JobDB
from .identity import is_aggregator, is_job_site

log = logging.getLogger(__name__)

OPEN, CLOSED, UNKNOWN = "open", "closed", "unknown"
GONE_TEXT = re.compile(
    r"no longer (?:accepting|taking) applications|(?:job|position|posting|role|opportunity|vacancy) (?:is|was|has been) (?:no longer (?:available|open|active)|closed|filled)"
    r"|(?:job|posting|position) (?:has expired|you (?:are|were) looking for (?:is no longer|has been|was))", re.I)

_API = [
    (re.compile(r"^https?://(?:boards|job-boards)\.greenhouse\.io/([\w-]+)/jobs/(\d+)", re.I),
     lambda m: f"https://boards-api.greenhouse.io/v1/boards/{m[1]}/jobs/{m[2]}"),
    (re.compile(r"^https?://jobs\.(eu\.)?lever\.co/([\w.%-]+)/([0-9a-f]{8}-[0-9a-f-]{27})", re.I),
     lambda m: f"https://api.{m[1] or ''}lever.co/v0/postings/{m[2]}/{m[3]}"),
    (re.compile(r"^https?://(?:jobs|careers)\.smartrecruiters\.com/([\w-]+)/(\d{6,})", re.I),
     lambda m: f"https://api.smartrecruiters.com/v1/companies/{m[1]}/postings/{m[2]}"),
]


def _api(url: str) -> str:
    """The public API address of one posting; "" when its job system has none."""
    from .ats import workday_site
    try:
        site = workday_site(url)
        return site.api + re.sub(r"/apply(?:/.*)?$", "", site.rest) if re.match(r"/job/.", site.rest) else ""
    except ValueError:
        return next((make(m) for pat, make in _API if (m := pat.match(url))), "")


def page_state(html: str, final: str = "", today: date | None = None) -> tuple[str, str]:
    from .ats import html_to_text, jobposting_ld
    if re.search(r"greenhouse\.io/[^?#]*\?(?:[^#]*&)?error=true", final, re.I):
        return CLOSED, "The job link now leads back to the company's job list"
    posts = jobposting_ld(html)
    if posts:
        ends = [str(p.get("validThrough") or "")[:10] for p in posts[:1]]
        if re.fullmatch(r"\d{4}-\d{2}-\d{2}", ends[0]) and ends[0] < (today or date.today()).isoformat():
            return CLOSED, f"The posting was open until {ends[0]}"
        return OPEN, ""
    gone = GONE_TEXT.search(html_to_text(html))       # scripts are left out: single-page apps carry every message in them
    return (CLOSED, f"The page says: {gone.group()}") if gone else (UNKNOWN, "")


def check_posting(urls: list[str], http) -> tuple[str, str]:
    """The first employer link that gives a clear answer decides."""
    for url in dict.fromkeys(u for u in urls if u):
        host = urlsplit(url).hostname or ""
        if urlsplit(url).scheme not in {"http", "https"} or is_aggregator(host) or is_job_site(url):
            continue
        cancel.check()
        api = _api(url)
        try:
            if api:
                data = json.loads(http.open(api, retries=0)[1])
                if isinstance(data, dict) and data.get("active") is False:        # SmartRecruiters
                    return CLOSED, "The company's job system lists it as inactive"
                return OPEN, ""
            final, html = http.page(url)
        except Exception as exc:              # a stop request is not an Exception and passes through
            if getattr(exc, "code", None) in {404, 410}:
                return CLOSED, "The job page no longer exists"
            log.info("Can't tell whether %s is still open: %s", url, exc)
            continue
        state, why = page_state(html, final)
        if state != UNKNOWN:
            return state, why
    return UNKNOWN, ""


def _days_since(stamp: str | None, now: datetime) -> float:
    return (now - datetime.fromisoformat(stamp)).total_seconds() / 86400 if stamp else 1e9


def review(db: JobDB, *, threshold: int, http=None, limit: int = 40, recheck_days: float = 3, expire_days: int = 30,
           now: datetime | None = None) -> dict[str, Any]:
    """Look at jobs not seen lately: those with materials first, then the backlog. Without http only the age counts."""
    now = now or datetime.now()
    out: dict[str, Any] = {"checked": 0, "closed": [], "expired": [], "flagged": []}
    for r in db.waiting(threshold):
        cancel.check()
        seen = _days_since(r["last_seen"] or r["first_seen"], now)
        ready = r["status"] == "tailored"
        name = {"id": r["id"], "company": r["company"], "title": r["title"]}
        if ready and r["closed_at"]:
            continue
        state = why = ""
        if http and limit > 0 and seen >= recheck_days and _days_since(r["checked_at"], now) >= recheck_days:
            extra = json.loads(r["extra"] or "{}")
            urls = [str(u or "") for u in (extra.get("listing_url"), r["url"], extra.get("apply_url"))]
            if any(u and not is_aggregator(urlsplit(u).hostname or "") for u in urls):
                limit -= 1
                out["checked"] += 1
                state, why = check_posting(urls, http)
                db.checked(r["id"], still_open=state == OPEN)
        if state == CLOSED:
            db.close_posting(r["id"], why)
            out["flagged" if ready else "closed"].append({**name, "why": why})
        elif state != OPEN and not ready and expire_days > 0 and seen > expire_days:
            why = f"{AGED} for {int(seen)} days"
            db.close_posting(r["id"], why)
            out["expired"].append({**name, "why": why})
    return out


def review_with(settings, db: JobDB, *, web: bool, http=None, limit: int | None = None, recheck_days: float | None = None) -> dict[str, Any]:
    cfg = settings.get("queue", {}) or {}
    if web and http is None:
        from .ats import Http
        http = Http(min_interval_s=1.5, timeout=10.0, retries=0)
    threshold = min(settings.get("routing.focus_min_score", settings.get("matching.min_score_to_tailor", 4)),
                    settings.get("routing.quick_min_score", 3))
    return review(db, threshold=threshold, http=http if web else None,
                  limit=int(cfg.get("max_checks", 40)) if limit is None else limit,
                  recheck_days=float(cfg.get("recheck_days", 3)) if recheck_days is None else recheck_days,
                  expire_days=int(cfg.get("expire_days", 30)))
