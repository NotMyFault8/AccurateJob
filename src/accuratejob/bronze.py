"""Immutable ingestion runs: exact JobSpy-returned rows + deterministic cleaned records.

Raw is the connector response (not the original website HTML). No credentials or
personal profile are needed. A reference is a run ID, record ID and JSONL line.
"""
from __future__ import annotations

import csv
import hashlib
import json
import re
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

from .models import Job

SCHEMA_VERSION = 1
TRACKING = {"trk", "trackingid", "refid", "ref", "from", "utm_source", "utm_medium",
            "utm_campaign", "utm_content", "utm_term", "gclid", "fbclid", "advn"}


def now() -> str:
    return datetime.now(timezone.utc).isoformat()


def digest(value: Any) -> str:
    return hashlib.sha256(json.dumps(value, ensure_ascii=False, sort_keys=True,
                                     allow_nan=False).encode()).hexdigest()


def text(value: Any) -> str:
    if value is None:
        return ""
    s = str(value).strip()
    return "" if s.lower() in {"nan", "none", "nat", "<na>"} else s


def normalize_url(value: Any) -> str:
    try:
        p = urlsplit(text(value))
        if p.scheme not in {"http", "https"} or not p.hostname or p.username or p.password:
            return ""
        query = [(k, v) for k, v in parse_qsl(p.query, keep_blank_values=True)
                 if k.lower() not in TRACKING and not k.lower().startswith("utm_")]
        return urlunsplit((p.scheme.lower(), p.netloc.lower(), p.path, urlencode(query, doseq=True), ""))
    except ValueError:
        return ""


def source_key(site: str, row: dict, listing: str, direct: str) -> str:
    """Prefer stable board-specific IDs, never merge separate postings by title."""
    u = urlsplit(listing or direct)
    host = u.hostname or ""
    if site == "linkedin" and (host == "linkedin.com" or host.endswith(".linkedin.com")):
        m = re.search(r"/jobs/view/(?:[^/]*-)?(\d+)/?$", u.path)
        if m:
            return f"linkedin:{m.group(1)}"
    if site == "indeed" and re.fullmatch(r"(?:[^.]+\.)*indeed\.[a-z.]+", host):
        jk = dict(parse_qsl(u.query)).get("jk")
        if jk:
            return f"indeed:{jk}"
    return f"{site}:{listing or direct}"


def clean_description(value: Any) -> str:
    # Preserve lists, paragraphs and markup rather than collapsing JD into one line.
    s = text(value).replace("\r\n", "\n").replace("\r", "\n")
    s = s.replace("\u00a0", " ").replace("\x00", "")
    return re.sub(r"\n{3,}", "\n\n", "\n".join(line.rstrip() for line in s.split("\n"))).strip()


def remote_value(v: Any) -> bool | None:
    s = text(v).casefold()
    if s in {"true", "1", "1.0", "yes"}:
        return True
    if s in {"false", "0", "0.0", "no"}:
        return False
    return None


def raw_ref(run_id: str, record: dict) -> dict:
    return {"run_id": run_id, "raw_record_id": record["raw_record_id"],
            "raw_file": "raw/jobs.jsonl", "raw_line": record["raw_line"],
            "source": record["source"], "search": record["search"],
            "captured_at_utc": record["captured_at_utc"],
            "original_listing_url": record["payload"].get("job_url") or record["payload"].get("url"),
            "original_apply_url": record["payload"].get("job_url_direct"),
            "payload_sha256": record["payload_sha256"]}


def clean_record(run_id: str, record: dict) -> tuple[dict | None, list[str]]:
    p = record["payload"]
    site = record["source"]
    listing = normalize_url(p.get("job_url") or p.get("url"))
    direct = normalize_url(p.get("job_url_direct"))
    locator = source_key(site, p, listing, direct) if listing or direct else ""
    description = clean_description(p.get("description"))
    loc = p.get("location")
    if isinstance(loc, dict):
        loc = ", ".join(text(loc.get(k)) for k in ("city", "state", "country") if text(loc.get(k)))
    title, company = text(p.get("title")), text(p.get("company"))
    errors = [name for name, v in (("missing_title", title), ("missing_company", company),
                                    ("missing_url", listing or direct), ("missing_description", description)) if not v]
    if errors:
        return None, errors
    clean = {"schema_version": SCHEMA_VERSION, "job_id": hashlib.sha256(locator.encode()).hexdigest()[:24],
             "source_key": locator, "source": site, "title": title, "company": company,
             "location": text(loc), "is_remote": remote_value(p.get("is_remote")),
             "date_posted": text(p.get("date_posted")), "listing_url": listing,
             "apply_url": direct, "description": description,
             "description_chars": len(description), "job_type": p.get("job_type"),
             "salary": {k: p.get(k) for k in ("min_amount", "max_amount", "currency", "interval")},
             "source_refs": [raw_ref(run_id, record)], "primary_raw_record_id": record["raw_record_id"],
             "quality_flags": ([] if text(loc) else ["unknown_location"]) +
                              ([] if len(description) >= 100 else ["short_description"]) +
                              ([] if remote_value(p.get("is_remote")) is not None else ["unknown_remote"])}
    return clean, []


def write_jsonl(path: Path, rows: list[dict]) -> None:
    with path.open("x", encoding="utf-8") as f:
        for row in rows:
            f.write(json.dumps(row, ensure_ascii=False, allow_nan=False, sort_keys=True) + "\n")


def read_jsonl(path: Path) -> list[dict]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line]


def _file_hash(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


class BronzeRun:
    def __init__(self, root: Path, mode: str):
        self.run_id = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S") + "-" + uuid.uuid4().hex[:10]
        self.path = root / self.run_id
        (self.path / "raw").mkdir(parents=True, exist_ok=False)
        (self.path / "clean").mkdir()
        self.mode = mode
        self.raw: list[dict] = []
        self.searches: list[dict] = []
        self.notices: list[str] = []            # what the person should know about this batch, e.g. a source that couldn't run
        self.started = now()
        # Flush each batch as it is returned, not only after successful cleaning.
        (self.path / "raw/jobs.jsonl").touch(exist_ok=False)
        (self.path / "raw/searches.jsonl").touch(exist_ok=False)

    def capture(self, source: str, search: dict, rows: list[dict], *, status: str,
                errors: Any = None, warnings: Any = None) -> None:
        batch = {"source": source, "search": search, "status": status, "returned_rows": len(rows),
                 "errors": errors, "warnings": warnings, "captured_at_utc": now()}
        with (self.path / "raw/jobs.jsonl").open("a", encoding="utf-8") as f:
            for payload in rows:
                line = len(self.raw) + 1
                record = {"raw_record_id": f"{self.run_id}:{line}", "raw_line": line,
                          "source": source, "search": search, "captured_at_utc": batch["captured_at_utc"],
                          "payload_sha256": digest(payload), "payload": payload}
                f.write(json.dumps(record, ensure_ascii=False, allow_nan=False, sort_keys=True) + "\n")
                self.raw.append(record)
        with (self.path / "raw/searches.jsonl").open("a", encoding="utf-8") as f:
            f.write(json.dumps(batch, ensure_ascii=False, allow_nan=False, default=str) + "\n")
        self.searches.append(batch)

    def finish(self) -> list[Job]:
        clean: dict[str, dict] = {}
        rejected = []
        for raw in self.raw:
            row, errors = clean_record(self.run_id, raw)
            if row is None:
                rejected.append({"source_ref": raw_ref(self.run_id, raw), "errors": errors})
                continue
            key = row["source_key"]
            if key in clean:
                old = clean[key]
                refs = old["source_refs"] + row["source_refs"]
                # Richest original JD wins; retain all raw refs, including the loser.
                if row["description_chars"] > old["description_chars"]:
                    clean[key] = row
                clean[key]["source_refs"] = refs
            else:
                clean[key] = row
        rows = list(clean.values())
        write_jsonl(self.path / "clean/jobs.jsonl", rows)
        write_jsonl(self.path / "clean/rejected.jsonl", rejected)
        with (self.path / "clean/jobs.csv").open("x", encoding="utf-8", newline="") as f:
            fields = ["job_id", "source", "source_key", "title", "company", "location", "is_remote",
                      "date_posted", "listing_url", "apply_url", "description_chars", "primary_raw_record_id",
                      "raw_record_count", "quality_flags", "description"]
            w = csv.DictWriter(f, fieldnames=fields)
            w.writeheader()
            for r in rows:
                values = {k: r.get(k) for k in fields}
                values["raw_record_count"] = len(r["source_refs"])
                values["quality_flags"] = ";".join(r["quality_flags"])
                # Neutralize spreadsheet formula prefixes; JSONL retains exact value.
                w.writerow({k: "'" + v if isinstance(v, str) and v.startswith(("=", "+", "-", "@", "\t", "\r")) else v
                            for k, v in values.items()})
        statuses = [b["status"] for b in self.searches]
        coverage = {site: {"raw": sum(b["returned_rows"] for b in self.searches if b["source"] == site),
                           "clean": sum(r["source"] == site for r in rows),
                           "search_statuses": [b["status"] for b in self.searches if b["source"] == site]}
                    for site in sorted({b["source"] for b in self.searches})}
        manifest = {"schema_version": SCHEMA_VERSION, "run_id": self.run_id, "mode": self.mode,
                    "started_at_utc": self.started, "finished_at_utc": now(),
                    "status": ("failed" if not rows and any(s in {"error", "partial", "rate_limited"} for s in statuses)
                               else "partial" if any(s in {"error", "partial", "empty", "skipped", "rate_limited"} for s in statuses)
                               else "complete"),
                    "raw_count": len(self.raw), "clean_count": len(rows), "rejected_count": len(rejected),
                    "duplicate_count": len(self.raw) - len(rows) - len(rejected),
                    "coverage": coverage, "notices": self.notices,
                    "files": {name: _file_hash(self.path / name) for name in
                              ("raw/jobs.jsonl", "raw/searches.jsonl", "clean/jobs.jsonl",
                               "clean/rejected.jsonl", "clean/jobs.csv")}}
        (self.path / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
        (self.path / "README.md").write_text(
            "# Bronze ingestion " + self.run_id + "\n\n"
            + f"Mode: **{self.mode}** | Status: **{manifest['status']}**\n\n"
            + f"Raw: {len(self.raw)} | Clean: {len(rows)} | Rejected: {len(rejected)} | Duplicates: {manifest['duplicate_count']}\n\n"
            + "\n".join(f"- {site}: {c['raw']} raw / {c['clean']} clean; {c['search_statuses']}" for site,c in coverage.items())
            + "\n\nOpen [clean/jobs.csv](clean/jobs.csv); use primary_raw_record_id and source_refs in "
              "[clean/jobs.jsonl](clean/jobs.jsonl) to locate the exact [raw row](raw/jobs.jsonl). "
              "Raw contains connector-returned records, not website HTML. Inspect [manifest](manifest.json) and "
              "[search logs](raw/searches.jsonl).\n", encoding="utf-8")
        return load_bronze(self.path)


def load_bronze(path: Path) -> list[Job]:
    manifest = json.loads((path / "manifest.json").read_text(encoding="utf-8"))
    expected = {"raw/jobs.jsonl", "raw/searches.jsonl", "clean/jobs.jsonl", "clean/rejected.jsonl", "clean/jobs.csv"}
    if manifest.get("schema_version") != SCHEMA_VERSION or set(manifest["files"]) != expected:
        raise ValueError("Incomplete or incompatible manifest")
    for name, digest_value in manifest["files"].items():
        if _file_hash(path / name) != digest_value:
            raise ValueError(f"Bronze checksum mismatch: {name}")
    raw = read_jsonl(path / "raw/jobs.jsonl")
    rows = read_jsonl(path / "clean/jobs.jsonl")
    rejected = read_jsonl(path / "clean/rejected.jsonl")
    records = {r["raw_record_id"]: r for r in raw}
    if len(records) != len(raw) or len(raw) != manifest["raw_count"] or len(rows) != manifest["clean_count"]:
        raise ValueError("Bronze row-count mismatch")
    refs_seen = set()
    def verify(ref):
        r = records[ref["raw_record_id"]]
        if (ref != raw_ref(manifest["run_id"], r) or digest(r["payload"]) != r["payload_sha256"]
                or raw[r["raw_line"] - 1] != r or ref["raw_record_id"] in refs_seen):
            raise ValueError("Invalid bronze lineage")
        refs_seen.add(ref["raw_record_id"])
    jobs = []
    for row in rows:
        for ref in row["source_refs"]:
            verify(ref)
        if row["primary_raw_record_id"] not in {r["raw_record_id"] for r in row["source_refs"]}:
            raise ValueError("Missing primary source")
        application = records[row["primary_raw_record_id"]]["payload"].get("application")
        jobs.append(Job(id=row["job_id"], title=row["title"], company=row["company"],
                        location=row["location"], url=row["apply_url"] or row["listing_url"],
                        description=row["description"], site=row["source"], date_posted=row["date_posted"],
                        is_remote=row["is_remote"] is True,
                        extra={**({"application": application} if isinstance(application, dict) else {}),
                               "bronze_run_id": manifest["run_id"], "bronze_run_path": str(path.resolve()),
                               "source_key": row["source_key"], "listing_url": row["listing_url"],
                               "apply_url": row["apply_url"], "source_refs": row["source_refs"],
                               "primary_raw_record_id": row["primary_raw_record_id"],
                               "is_remote_reported": row["is_remote"], "salary": row["salary"],
                               "job_type": row["job_type"], "quality_flags": row["quality_flags"]}))
    for r in rejected:
        verify(r["source_ref"])
    if len(refs_seen) != len(raw) or len(rejected) != manifest["rejected_count"] or len(raw) != len(rows) + len(rejected) + manifest["duplicate_count"]:
        raise ValueError("Incomplete bronze lineage")
    return jobs
