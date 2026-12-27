"""Delete old run output that nothing needs any more: `accuratejob clean`, or System → Clean up.

Only four kinds, each named and dated by this program: raw collection batches, cached model answers about postings, logs, and
backups. Your profile, answers, letters, jobs, applications, reports and calibration are never touched. Without apply nothing is
deleted. The newest batches and the newest backups of each file always stay, however old they are.
"""

from __future__ import annotations

import logging
import re
import shutil
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterator

from .config import Settings

log = logging.getLogger(__name__)

KEEP_BATCHES = 5
KEEP_BACKUPS = 5
LOG_LIMIT, LOG_TAIL = 5_000_000, 1_000_000        # a log still being written is cut to its end instead of deleted
KINDS = ("batches", "cache", "logs", "backups")

BATCH = re.compile(r"^(\d{8}T\d{6})-[0-9a-f]+$")                                   # bronze.BronzeRun, UTC
BACKUP = re.compile(r"^(?P<stem>.+)\.(?:(?P<at>\d{8}T\d{12})|deleted\.(?P<gone>\d{9,11}))(?P<suffix>\.\w+)?$")   # App._backup_and_write, delete_writing
ARCHIVE = re.compile(r"^\d{8}T\d{12}$")                                            # queue_prune


def _real(path: Path, base: Path) -> bool:
    return not path.is_symlink() and path.resolve().is_relative_to(base.resolve())


def _children(folder: Path) -> list[Path]:
    return [] if folder.is_symlink() or not folder.is_dir() else sorted(folder.iterdir())


def _size(path: Path) -> int:
    if path.is_dir():
        return sum(p.lstat().st_size for p in path.rglob("*") if not p.is_dir())
    return path.stat().st_size


def _batches(out: Path, before: float) -> Iterator[Path]:
    runs = [(m.group(1), p) for p in _children(out / "bronze") if (m := BATCH.match(p.name)) and p.is_dir()]
    for stamp, path in sorted(runs)[:-KEEP_BATCHES]:
        if datetime.strptime(stamp, "%Y%m%dT%H%M%S").replace(tzinfo=timezone.utc).timestamp() < before:
            yield path


def _backups(settings: Settings, before: float) -> Iterator[Path]:
    out = settings.output_dir
    folders = [settings.data_dir / ".backups", *(p / ".backups" for p in _children(settings.data_dir) if p.is_dir()),
               settings.root / "config" / ".backups", out / "state" / ".backups"]
    for folder in folders:
        copies: dict[tuple[str, str], list[tuple[str, Path]]] = {}
        for path in _children(folder):
            m = BACKUP.match(path.name)
            if not m or not path.is_file():
                continue
            if m["gone"]:                                    # a sample you deleted yourself
                if int(m["gone"]) < before:
                    yield path
            else:
                copies.setdefault((m["stem"], m["suffix"] or ""), []).append((m["at"], path))
        for rows in copies.values():
            for at, path in sorted(rows)[:-KEEP_BACKUPS]:
                if datetime.strptime(at, "%Y%m%dT%H%M%S%f").timestamp() < before:
                    yield path
    for path in _children(out / ".backups" / "queue"):       # older versions of drafts, moved here by `queue prune --apply`
        if ARCHIVE.match(path.name) and path.is_dir() and datetime.strptime(path.name, "%Y%m%dT%H%M%S%f").timestamp() < before:
            yield path


def find(settings: Settings, days: int, now: float | None = None) -> Iterator[tuple[str, Path, int, bool]]:
    """(kind, path, bytes to free, cut instead of delete)."""
    out, before = settings.output_dir, (now or time.time()) - days * 86400
    for path in _batches(out, before):
        yield "batches", path, _size(path), False
    for path in _children(out / "cache" / "requirements"):     # one file per posting; the skill table in cache/evidence stays
        if path.suffix == ".json" and path.is_file() and path.stat().st_mtime < before:
            yield "cache", path, _size(path), False
    for path in _children(out / "logs"):
        if path.is_file() and path.suffix in {".log", ".err", ".out"}:
            if path.stat().st_mtime < before:
                yield "logs", path, _size(path), False
            elif path.stat().st_size > LOG_LIMIT:
                yield "logs", path, _size(path) - LOG_TAIL, True
    for path in _backups(settings, before):
        yield "backups", path, _size(path), False


def _cut(path: Path) -> None:
    with path.open("r+b") as f:             # in place: the program writing it (append mode) goes on at the new end
        f.seek(-LOG_TAIL, 2)
        tail = f.read()
        f.seek(0)
        f.write(tail)
        f.truncate()


def clean(settings: Settings, days: int = 30, *, apply: bool = False, now: float | None = None) -> dict[str, Any]:
    if type(days) is not int or not 1 <= days <= 3650:
        raise ValueError("Days must be between 1 and 3650")
    result: dict[str, Any] = {"days": days, "applied": apply, "items": [], "failed": [], "bytes": 0,
                              "kinds": {k: {"count": 0, "bytes": 0} for k in KINDS}}
    for kind, path, size, cut in list(find(settings, days, now)):
        if not any(_real(path, base) for base in (settings.output_dir, settings.data_dir, settings.root / "config")):
            continue
        if apply:
            try:
                _cut(path) if cut else shutil.rmtree(path) if path.is_dir() else path.unlink()
            except OSError as exc:
                log.warning("Couldn't delete %s: %s", path, exc)
                result["failed"].append(str(path))
                continue
        result["items"].append({"kind": kind, "path": str(path), "bytes": size})
        result["kinds"][kind]["count"] += 1
        result["kinds"][kind]["bytes"] += size
        result["bytes"] += size
    return result
