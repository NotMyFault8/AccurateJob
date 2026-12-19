"""只归档数据库已有更新版本、并且文件哈希完全一致的旧稿。"""
from contextlib import closing
from datetime import datetime
import json
from pathlib import Path
import sqlite3

from .report import MATERIALS, _version_state


def prune(settings, *, apply=False):
    root = settings.output_dir / "queue"
    if not settings.db_path.is_file() or root.is_symlink():
        return
    archive = settings.output_dir / ".backups" / "queue" / datetime.now().strftime("%Y%m%dT%H%M%S%f")
    if not archive.resolve().is_relative_to(settings.output_dir.resolve()):
        raise ValueError("备份路径越界")
    uri = settings.db_path.resolve().as_uri() + "?mode=ro"
    with closing(sqlite3.connect(uri, uri=True)) as db:
        for meta in sorted(root.glob("*/*/package.json")):
            d = meta.parent
            if any(p.is_symlink() for p in (meta, d, d.parent)):
                continue
            try:
                old = json.loads(meta.read_text(encoding="utf-8"))
                jid = old["job"]["id"]
                row = db.execute("SELECT package_dir FROM jobs WHERE id=?", (jid,)).fetchone()
                if not row or not row[0]:
                    continue
                active = Path(row[0]).resolve()
                latest = active / "package.json"
                if active == d.resolve() or not active.is_relative_to(root.resolve()) or latest.is_symlink():
                    continue
                if json.loads(latest.read_text(encoding="utf-8"))["job"]["id"] != jid:
                    continue
                if latest.stat().st_mtime_ns < meta.stat().st_mtime_ns:
                    continue
                state = _version_state(d, old)
                if state == "legacy":
                    yield "保留（旧版无校验记录）", d
                elif state == "edited" or any(p.name not in MATERIALS | {"package.json"} for p in d.iterdir()):
                    yield "保留（有手改或额外文件）", d
                elif not apply:
                    yield "可归档", d
                else:
                    dest = archive / d.relative_to(root)
                    dest.parent.mkdir(parents=True, exist_ok=True)
                    d.rename(dest)
                    yield "已归档", dest
            except (OSError, ValueError, KeyError, TypeError) as exc:
                yield f"跳过（{exc}）", d
