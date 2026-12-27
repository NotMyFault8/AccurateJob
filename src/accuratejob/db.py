"""SQLite application tracking: dedupe + status flow.

Status: new → filtered_out | scored → tailored → applied | skipped
Dedupe rules are in identity.py: strong IDs → conflicting evidence → content similarity → visit apply link → if still unsure, don't merge.
"""

from __future__ import annotations

import json
import re
import sqlite3
import time
from datetime import datetime
from pathlib import Path
from typing import Any

from datetime import timedelta

from .identity import MAYBE, SAME, Decision, Identity, NeedsVisit, WebResolver, decide, identity_of
from .models import Job

LOCK_SECONDS = 0.5
# Order of an application. Going back to an earlier step corrects a mistake, so the later steps no longer count.
STEP = {"applied": 1, "interview": 2, "offer": 3}
ENDED = {"rejected", "skipped"}
AGED = "Not seen again"          # why a job was closed when no page said so
TRACKED = {"tailored", *STEP, *ENDED}

SCHEMA = """
CREATE TABLE IF NOT EXISTS jobs (
    id TEXT PRIMARY KEY,
    title TEXT, company TEXT, location TEXT, url TEXT, site TEXT,
    date_posted TEXT, description TEXT,
    status TEXT DEFAULT 'new',
    score INTEGER, raw_score REAL,
    package_dir TEXT,
    notes TEXT,
    first_seen TEXT, updated_at TEXT
);
CREATE INDEX IF NOT EXISTS idx_status ON jobs(status);
"""
# Left out by rules alone because the model gave no answer. Rows from before model_failed was kept are known by their reason.
RETRY = """(status='scored' AND COALESCE(package_dir,'')='' AND CASE WHEN json_valid(match_detail) THEN
            COALESCE(json_extract(match_detail,'$.model_failed'), json_extract(match_detail,'$.rationale') LIKE 'No verifiable model checklist%') ELSE 0 END)"""


def follow_up_day(status: str, applied_at: str | None, chosen: str | None, days: int) -> str:
    if status not in {"applied", "interview"}:
        return ""
    if chosen is not None:
        return chosen
    if status != "applied" or not applied_at or days <= 0:
        return ""
    return (datetime.fromisoformat(applied_at) + timedelta(days=days)).date().isoformat()


class JobDB:
    def __init__(self, path: Path):
        path.parent.mkdir(parents=True, exist_ok=True)
        self.conn = sqlite3.connect(path)
        self.conn.row_factory = sqlite3.Row
        self.conn.executescript(SCHEMA)
        columns = {r[1] for r in self.conn.execute("PRAGMA table_info(jobs)")}
        for name, definition in (("is_remote", "INTEGER DEFAULT 0"), ("extra", "TEXT DEFAULT '{}'"),
                                 ("components", "TEXT"), ("outcome_at", "TEXT"), ("match_detail", "TEXT"),
                                 ("follow_up_at", "TEXT"), ("last_seen", "TEXT"), ("checked_at", "TEXT"),
                                 ("closed_at", "TEXT"), ("closed_why", "TEXT")):
            if name not in columns:
                self.conn.execute(f"ALTER TABLE jobs ADD COLUMN {name} {definition}")
        self.conn.executescript("""
            CREATE TABLE IF NOT EXISTS job_keys (key TEXT PRIMARY KEY, job_id TEXT NOT NULL REFERENCES jobs(id));
            CREATE TABLE IF NOT EXISTS observations (
              job_id TEXT, observed_id TEXT, run_id TEXT, site TEXT, url TEXT, refs TEXT,
              PRIMARY KEY(observed_id, run_id));
        """)
        columns = {r[1] for r in self.conn.execute("PRAGMA table_info(jobs)")}
        if "company_norm" not in columns:
            self.conn.execute("ALTER TABLE jobs ADD COLUMN company_norm TEXT")
        obs_cols = {r[1] for r in self.conn.execute("PRAGMA table_info(observations)")}
        if "match_reason" not in obs_cols:
            self.conn.execute("ALTER TABLE observations ADD COLUMN match_reason TEXT")
        self.conn.executescript("""
            CREATE INDEX IF NOT EXISTS idx_company_norm ON jobs(company_norm);
            CREATE INDEX IF NOT EXISTS idx_keys_job ON job_keys(job_id);
            CREATE TABLE IF NOT EXISTS possible_dups (
              job_id TEXT, other_id TEXT, reason TEXT, score REAL, created TEXT,
              PRIMARY KEY(job_id, other_id));
        """)
        self._create_history()
        # Old databases: add normalized company names and strong IDs to jobs without identity data (old SHA-256 fingerprint keys stay but are unused)
        for row in self.conn.execute("SELECT * FROM jobs WHERE company_norm IS NULL").fetchall():
            ident = identity_of(self._row_job(row))
            self.conn.execute("UPDATE jobs SET company_norm=? WHERE id=?", (ident.company, row["id"]))
            self._add_keys(row["id"], ident)
        self.conn.commit()
        self.canonical: dict[str, str] = {}
        self.merges: list[dict] = []
        self.possible_dups: list[dict] = []

    def _create_history(self) -> None:
        """What happened to each application, step by step. The status column only holds the latest step, so a rejection
        after an interview would otherwise hide the interview."""
        if self.conn.execute("SELECT 1 FROM sqlite_master WHERE name='status_history'").fetchone():
            return
        # one transaction, so that a database is never left with the table but without its old applications
        self.conn.commit()
        self.conn.execute("BEGIN IMMEDIATE")
        if not self.conn.execute("SELECT 1 FROM sqlite_master WHERE name='status_history'").fetchone():
            self.conn.execute("""CREATE TABLE status_history (
              id INTEGER PRIMARY KEY, job_id TEXT NOT NULL REFERENCES jobs(id), status TEXT, at TEXT NOT NULL,
              note TEXT DEFAULT '', undone INTEGER DEFAULT 0, created TEXT)""")
            self.conn.execute("CREATE INDEX idx_history_job ON status_history(job_id)")
            # Applications from before this table: the only step still known is the current one
            self.conn.execute("""INSERT INTO status_history (job_id, status, at, created)
              SELECT id, status, COALESCE(CASE WHEN status IN ('interview','rejected','offer') THEN outcome_at END, updated_at, first_seen, ?), ?
              FROM jobs WHERE status IN ('applied','interview','rejected','offer','skipped')""", (self._now(), self._now()))
        self.conn.commit()

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.conn.close()

    def recent_company_count(self, job_id):
        return self.conn.execute("""
            SELECT count(*) FROM jobs
            WHERE company_norm=(SELECT company_norm FROM jobs WHERE id=?) AND company_norm!=''
              AND id!=? AND status IN ('tailored','applied','interview')
              AND datetime(updated_at)>=datetime(?, '-30 days')
        """, (job_id, job_id, self._now())).fetchone()[0]

    def refresh_pending(self, jid, job):
        """Refresh unprocessed records only, keeping form details already gathered by cross-site merging."""
        old = self._row_job(self.get(jid))
        extra = dict(job.extra)
        if "application" not in extra and "application" in old.extra:
            extra["application"] = old.extra["application"]
        self.conn.execute("""UPDATE jobs SET description=?, extra=?, date_posted=?, site=?, url=?, is_remote=?, company_norm=?,
                          title=?, company=?, location=? WHERE id=? AND status IN ('new','scored','filtered_out','deferred')""",
                          (job.description, json.dumps(extra), job.date_posted, job.site, job.url, int(job.is_remote),
                           identity_of(job).company, job.title, job.company, job.location, jid))
        self.conn.commit()
        return self._row_job(self.get(jid))

    def reopen_filtered(self, passes) -> int:
        """Jobs the filters left out that pass now, because your profile, your settings or the rules changed, go back to new."""
        rows = self.conn.execute("SELECT * FROM jobs WHERE status='filtered_out' AND COALESCE(package_dir,'')=''").fetchall()
        back = [r["id"] for r in rows if passes(self._row_job(r))]
        for jid in back:
            self.update(jid, pending_only=True, status="new", notes=None)
        return len(back)

    def pending(self, threshold=4, *, retry=False) -> list[Job]:
        """retry: with the jobs that were left out only because the model gave no answer."""
        rows = self.conn.execute(f"""SELECT * FROM jobs WHERE status IN ('new','deferred')
            OR (status='scored' AND score>=? AND COALESCE(package_dir,'')='') {"OR " + RETRY if retry else ""}
            ORDER BY first_seen,id""", (threshold,))
        return [Job(**{k: r[k] or "" for k in ("id", "title", "company", "location", "url", "description", "site", "date_posted")},
                    is_remote=bool(r["is_remote"]), extra=json.loads(r["extra"] or "{}")) for r in rows]


    @staticmethod
    def _now() -> str:
        return datetime.now().isoformat(timespec="seconds")

    def exists(self, job_id: str) -> bool:
        return self.conn.execute("SELECT 1 FROM jobs WHERE id=?", (job_id,)).fetchone() is not None

    # ------------------------------------------------------------ dedupe on insert
    @staticmethod
    def _row_job(r: sqlite3.Row) -> Job:
        return Job(**{k: r[k] or "" for k in ("id", "title", "company", "location", "url", "description",
                                               "site", "date_posted")},
                   is_remote=bool(r["is_remote"]), extra=json.loads(r["extra"] or "{}"))

    def _add_keys(self, job_id: str, ident: Identity) -> None:
        # job_keys.key is the primary key: an ID belongs to one job only, first come first served
        for k in ident.strong_keys():
            self.conn.execute("INSERT OR IGNORE INTO job_keys VALUES (?,?)", (k, job_id))

    def _stored_identity(self, row: sqlite3.Row) -> Identity:
        ident = identity_of(self._row_job(row))
        keys = [k for (k,) in self.conn.execute("SELECT key FROM job_keys WHERE job_id=?", (row["id"],))]
        ident.absorb_keys(keys)
        return ident

    def _by_strong_keys(self, ident: Identity) -> tuple[str, str] | None:
        keys = sorted(ident.strong_keys())
        if not keys:
            return None
        marks = ",".join("?" * len(keys))
        hit = self.conn.execute(
            f"SELECT k.job_id, k.key FROM job_keys k JOIN jobs j ON j.id=k.job_id "
            f"WHERE k.key IN ({marks}) ORDER BY j.first_seen, j.id LIMIT 1", keys).fetchone()
        return (hit["job_id"], hit["key"]) if hit else None

    def _match(self, job: Job, ident: Identity, resolver: WebResolver | None,
               window_days: int) -> tuple[str | None, Decision, list[tuple[str, Decision]]]:
        if self.exists(job.id):
            return job.id, Decision(SAME, "Same record seen again", 1.0), []
        alias = self.conn.execute("SELECT job_id FROM job_keys WHERE key=?", ("id:" + job.id,)).fetchone()
        if alias:
            return alias[0], Decision(SAME, "Previously merged source seen again", 1.0), []
        hit = self._by_strong_keys(ident)
        if hit:
            return hit[0], Decision(SAME, f"Same identifier {hit[1]}", 1.0), []
        if not ident.company:
            return None, Decision("different", "No company name; not fuzzy-merged"), []
        since = (datetime.now() - timedelta(days=window_days)).isoformat(timespec="seconds")
        rows = self.conn.execute("SELECT * FROM jobs WHERE company_norm=? AND first_seen>=? "
                                 "ORDER BY first_seen, id", (ident.company, since)).fetchall()
        best: tuple[str, Decision] | None = None
        maybes: list[tuple[str, Decision]] = []
        for row in rows:
            d = decide(ident, self._stored_identity(row), resolver)
            if d.verdict == SAME and (best is None or d.score > best[1].score):
                best = (row["id"], d)
            elif d.verdict == MAYBE:
                maybes.append((row["id"], d))
        if best:
            return best[0], best[1], []
        if ident.resolved:            # the page visit gave a new ID: it may match an older record with a differently spelled company name
            hit = self._by_strong_keys(ident)
            if hit:
                return hit[0], Decision(SAME, f"Same identifier found via the apply link: {hit[1]}", 1.0), []
        return None, Decision("different", "No matching existing job"), maybes

    def insert_new(self, jobs: list[Job], resolver: WebResolver | None = None,
                   window_days: int = 120) -> list[Job]:
        """Insert unseen jobs and return the new ones (dedupes across sites / nights; rules in identity.py).

        The write lock is held only briefly: it is released before every page visit and at least every LOCK_SECONDS,
        so the interface can change a job's status meanwhile. Jobs inserted before a stop stay and are processed next time."""
        fresh: list[Job] = []
        self.canonical, self.merges, self.possible_dups = {}, [], []
        if resolver:
            resolver.deferred = True
        locked = 0.0
        for j in jobs:
            if self.conn.in_transaction and time.monotonic() - locked > LOCK_SECONDS:
                self.conn.commit()
            while True:
                if not self.conn.in_transaction:
                    self.conn.execute("BEGIN IMMEDIATE")
                    locked = time.monotonic()
                ident = identity_of(j)
                try:
                    jid, decision, maybes = self._match(j, ident, resolver, window_days)
                    break
                except NeedsVisit as page:
                    self.conn.commit()
                    resolver.visit(page.url)          # then decide again from the start: the database may have changed
            target = jid or j.id
            self.canonical[j.id] = target
            self.conn.execute("INSERT OR IGNORE INTO observations VALUES (?,?,?,?,?,?,?)",
                              (target, j.id, j.extra.get("bronze_run_id", ""), j.site, j.url,
                               json.dumps(j.extra.get("source_refs", [])), decision.reason))
            if jid:
                self._seen_again(jid, j)
                self._add_keys(jid, ident)          # merge: the new source's IDs now belong to this job too
                if jid != j.id:
                    self.conn.execute("INSERT OR IGNORE INTO job_keys VALUES (?,?)", ("id:" + j.id, jid))
                    kept = self.get(jid)
                    self.merges.append({"observed": j.id, "into": jid, "site": j.site, "url": j.url,
                                        "company": j.company, "title": j.title,
                                        "into_status": kept["status"] if kept else "", "reason": decision.reason})
                continue
            cursor = self.conn.execute(
                "INSERT OR IGNORE INTO jobs (id,title,company,location,url,site,date_posted,description,"
                "is_remote,extra,company_norm,status,first_seen,updated_at) "
                "VALUES (?,?,?,?,?,?,?,?,?,?,?, 'new', ?, ?)",
                (j.id, j.title, j.company, j.location, j.url, j.site, j.date_posted, j.description,
                 int(j.is_remote), json.dumps(j.extra), ident.company, self._now(), self._now()),
            )
            self._add_keys(j.id, ident)
            for other, d in maybes:
                self.conn.execute("INSERT OR IGNORE INTO possible_dups VALUES (?,?,?,?,?)",
                                  (j.id, other, d.reason, d.score, self._now()))
                o = self.get(other)
                self.possible_dups.append({"job_id": j.id, "company": j.company, "title": j.title,
                                           "location": j.location, "url": j.url, "other_id": other,
                                           "other_title": o["title"] if o else "", "other_location": o["location"] if o else "",
                                           "other_status": o["status"] if o else "", "reason": d.reason})
            if cursor.rowcount:
                fresh.append(j)
        self.conn.commit()
        return fresh

    def _seen_again(self, job_id: str, job: Job) -> None:
        self.conn.execute("UPDATE jobs SET last_seen=? WHERE id=?", (self._now(), job_id))
        row = self.get(job_id)
        # Job sites go on listing jobs the employer has closed; only the employer's own listing overrules what its page said
        if row["closed_at"] and (str(row["closed_why"] or "").startswith(AGED) or job.site not in {
                "indeed", "linkedin", "glassdoor", "google", "zip_recruiter"}):
            self.conn.execute("""UPDATE jobs SET closed_at=NULL, closed_why=NULL, checked_at=NULL,
                status=CASE WHEN status='closed' THEN 'new' ELSE status END WHERE id=?""", (job_id,))

    def waiting(self, threshold: int = 4) -> list[sqlite3.Row]:
        """Jobs nobody has applied to yet: with materials first, then the backlog, longest unchecked first."""
        return self.conn.execute(f"""SELECT * FROM jobs WHERE status IN ('tailored','new','deferred')
            OR (status='scored' AND score>=? AND COALESCE(package_dir,'')='') OR {RETRY}
            ORDER BY status!='tailored', COALESCE(checked_at, last_seen, first_seen), id""", (threshold,)).fetchall()

    def checked(self, job_id: str, *, still_open: bool) -> None:
        now = self._now()
        self.conn.execute("UPDATE jobs SET checked_at=?, last_seen=CASE WHEN ? THEN ? ELSE last_seen END WHERE id=?",
                          (now, still_open, now, job_id))
        self.conn.commit()

    def close_posting(self, job_id: str, why: str) -> None:
        """The posting is gone. A job without materials leaves the queue; one with materials is only marked."""
        self.conn.execute("""UPDATE jobs SET closed_at=?, closed_why=?,
            status=CASE WHEN status IN ('new','scored','deferred') THEN 'closed' ELSE status END WHERE id=?""",
                          (self._now(), why, job_id))
        self.conn.commit()

    def update(self, job_id: str, *, pending_only: bool = False, at: str = "", note: str = "", **fields: Any) -> bool:
        """at, note: when this step happened and a remark, kept in the history (default: now)."""
        if not fields:
            return False
        if fields.get("notes") is not None and not isinstance(fields["notes"], str):
            fields["notes"] = json.dumps(fields["notes"], ensure_ascii=False)
        if fields.get("components") is not None and not isinstance(fields["components"], str):
            fields["components"] = json.dumps(fields["components"])
        if fields.get("status") in {"interview", "rejected", "offer"}:
            fields.setdefault("outcome_at", at or self._now())
        if set(fields) - {"status", "score", "raw_score", "package_dir", "notes", "components", "outcome_at", "match_detail"}:
            raise ValueError("Unsupported job update field")
        fields["updated_at"] = self._now()
        cols = ", ".join(f"{k}=?" for k in fields)
        # A user may mark a job while inference is running on another connection.
        guard = " AND status IN ('new','scored','filtered_out','deferred')" if pending_only else ""
        old = self.get(job_id)
        cursor = self.conn.execute(f"UPDATE jobs SET {cols} WHERE id=?{guard}", (*fields.values(), job_id))
        changed = cursor.rowcount == 1
        if changed and old["status"] == "closed" and fields.get("status", "closed") != "closed":
            self.conn.execute("UPDATE jobs SET closed_at=NULL, closed_why=NULL, last_seen=? WHERE id=?", (self._now(), job_id))
        if changed and "status" in fields and (fields["status"] != old["status"] or note):
            self._record(job_id, fields["status"], at, note)
        self.conn.commit()
        return changed

    def _record(self, job_id: str, status: str, at: str = "", note: str = "") -> None:
        step = STEP.get(status, 0)
        if status not in ENDED | {"closed"}:
            later = [s for s, n in STEP.items() if n > step] + sorted(ENDED)
            self.conn.execute(f"UPDATE status_history SET undone=1 WHERE job_id=? AND status IN ({','.join('?' * len(later))})",
                              (job_id, *later))
        if status in TRACKED:
            self.conn.execute("INSERT INTO status_history (job_id, status, at, note, created) VALUES (?,?,?,?,?)",
                              (job_id, status, at or self._now(), note, self._now()))

    def history(self, job_id: str) -> list[dict[str, Any]]:
        return [dict(r) for r in self.conn.execute(
            "SELECT id, status, at, note FROM status_history WHERE job_id=? AND undone=0 ORDER BY substr(at, 1, 10), id", (job_id,))]

    def add_event(self, job_id: str, status: str | None, at: str = "", note: str = "") -> None:
        """A note, or a step that happened earlier (an interview before the rejection). The current status stays."""
        self.conn.execute("INSERT INTO status_history (job_id, status, at, note, created) VALUES (?,?,?,?,?)",
                          (job_id, status, at or self._now(), note, self._now()))
        self.conn.commit()

    def edit_event(self, job_id: str, event_id: int, *, at: str | None = None, note: str | None = None, remove: bool = False) -> bool:
        fields = {"undone": 1} if remove else {k: v for k, v in (("at", at), ("note", note)) if v is not None}
        if not fields:
            return False
        cursor = self.conn.execute(f"UPDATE status_history SET {', '.join(f'{k}=?' for k in fields)} WHERE id=? AND job_id=? AND undone=0",
                                   (*fields.values(), event_id, job_id))
        self.conn.commit()
        return cursor.rowcount == 1

    def set_follow_up(self, job_id: str, day: str | None) -> None:
        """A date, "" for no reminder, None for the default (some days after applying)."""
        self.conn.execute("UPDATE jobs SET follow_up_at=? WHERE id=?", (day, job_id))
        self.conn.commit()

    def by_status(self, status: str) -> list[sqlite3.Row]:
        return self.conn.execute(
            "SELECT * FROM jobs WHERE status=? ORDER BY score DESC, updated_at DESC", (status,)
        ).fetchall()

    def get(self, job_id: str) -> sqlite3.Row | None:
        return self.conn.execute("SELECT * FROM jobs WHERE id=?", (job_id,)).fetchone()

    def find(self, prefix: str) -> list[sqlite3.Row]:
        """Jobs whose id starts with prefix (the short id shown in the queue and reports). At most 5."""
        prefix = prefix.strip()
        if not prefix or not re.fullmatch(r"[\w-]+", prefix):
            return []
        exact = self.get(prefix)
        if exact:
            return [exact]
        return self.conn.execute("SELECT * FROM jobs WHERE id LIKE ? ESCAPE '\\' ORDER BY updated_at DESC LIMIT 5",
                                 (prefix.replace("_", "\\_") + "%",)).fetchall()

    def follow_ups(self, days: int) -> list[dict[str, Any]]:
        """Applications waiting for an answer, with the day to follow up: the date you set, otherwise `days` after applying (0 = only yours)."""
        out = []
        for r in self.conn.execute("""SELECT j.id, j.company, j.title, j.url, j.status, j.follow_up_at,
                (SELECT max(h.at) FROM status_history h WHERE h.job_id=j.id AND h.status='applied' AND h.undone=0) AS applied_at
                FROM jobs j WHERE j.status IN ('applied','interview')"""):
            d = dict(r)
            due = follow_up_day(d["status"], d["applied_at"], d["follow_up_at"], days)
            if due:
                out.append({**d, "due": due})
        return sorted(out, key=lambda d: (d["due"], d["company"]))

    def ever(self, *statuses: str) -> int:
        """Jobs that reached one of these steps at any time."""
        marks = ",".join("?" * len(statuses))
        return self.conn.execute(f"SELECT count(DISTINCT job_id) FROM status_history WHERE undone=0 AND status IN ({marks})", statuses).fetchone()[0]

    def stats(self) -> dict[str, int]:
        rows = self.conn.execute("SELECT status, COUNT(*) c FROM jobs GROUP BY status").fetchall()
        return {r["status"]: r["c"] for r in rows}
