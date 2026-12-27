"""Is there a newer version? Asked of GitHub at most once a day, when the interface opens, and only told to you: nothing is downloaded or installed.

  - No request goes out before you have read, once, that this asks GitHub, and said OK. "Turn off" writes updates.check: false into the settings.
  - The request names the program and its version, as every other one does, and nothing about you. GitHub sees your IP address, as any website does.
  - One try a day, whatever comes of it. Without internet, or when GitHub answers anything unexpected, nothing is shown and nothing is asked again that day.
  - The link shown is put together here from the version number, never taken from the answer.
  - Only the interface asks. Commands, nightly runs and the demo never do.
"""
from __future__ import annotations

import json
import logging
import os
import re
import tempfile
import threading
import time
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any, Callable

from . import __version__

log = logging.getLogger(__name__)

REPO = "NotMyFault8/AccurateJob"
LATEST = f"https://api.github.com/repos/{REPO}/releases/latest"          # leaves out drafts and pre-releases
PAGE = f"https://github.com/{REPO}/releases/tag/"
DAY = 24 * 3600
TIMEOUT = 5
MAX_BYTES = 1_000_000                                                    # the release's text comes with it
_lock = threading.Lock()                                                 # two open tabs ask once


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *_a, **_k):
        return None                                                      # you were told about GitHub, and about nobody else


def numbers(version: Any) -> tuple[int, ...] | None:
    """"v0.2.0" → (0, 2). None for anything that isn't a plain version, such as "v0.2.0-beta"."""
    m = re.fullmatch(r"v?(\d{1,6}(?:\.\d{1,6}){1,3})", version if isinstance(version, str) else "", re.ASCII)
    if not m:
        return None
    parts = [int(x) for x in m[1].split(".")]
    while parts and not parts[-1]:                                       # 1.2 and 1.2.0 are the same
        parts.pop()
    return tuple(parts)


def is_newer(tag: Any, current: str = __version__) -> bool:
    new, old = numbers(tag), numbers(current)
    return new is not None and old is not None and new > old


def ask_github() -> str:
    """The tag of the latest release. Raises when there is none or no usable answer."""
    from .ats import USER_AGENT, ssl_context
    opener = urllib.request.build_opener(urllib.request.HTTPSHandler(context=ssl_context()), _NoRedirect)
    req = urllib.request.Request(LATEST, headers={"User-Agent": USER_AGENT, "Accept": "application/vnd.github+json"})
    with opener.open(req, timeout=TIMEOUT) as resp:
        raw = resp.read(MAX_BYTES + 1)
    if len(raw) > MAX_BYTES:
        raise ValueError("answer too large")
    tag = json.loads(raw)["tag_name"]
    if numbers(tag) is None:
        raise ValueError("not a version")
    return tag


class Updates:
    """What is kept between starts, in output/state/updates.json: told (you read the note), asked (when), latest (its answer), hidden (a version)."""

    def __init__(self, path: Path, ask: Callable[[], str] = ask_github, clock: Callable[[], float] = time.time, current: str = __version__):
        self.path, self.ask, self.clock, self.current = path, ask, clock, current

    def _read(self) -> dict[str, Any]:
        try:
            data = json.loads(self.path.read_text(encoding="utf-8"))
        except (OSError, ValueError, RecursionError):
            return {}
        return data if isinstance(data, dict) else {}

    def _write(self, **new: Any) -> bool:
        data = {**self._read(), **new}
        tmp = None
        try:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            with tempfile.NamedTemporaryFile("w", dir=self.path.parent, delete=False, encoding="utf-8") as fh:
                tmp = Path(fh.name)
                json.dump(data, fh)
            os.replace(tmp, self.path)
            return True
        except OSError as exc:
            log.debug("updates.json: %s", type(exc).__name__)
            return False
        finally:
            if tmp:
                tmp.unlink(missing_ok=True)

    def told(self) -> bool:
        return self._read().get("told") is True

    def accept(self) -> None:
        with _lock:
            self._write(told=True)

    def hide(self, version: str) -> None:
        with _lock:
            if numbers(version) is not None:
                self._write(hidden=version)

    def check(self) -> None:
        """Asks when the last try is a day old. Never raises."""
        with _lock:
            data, now = self._read(), self.clock()
            asked = data.get("asked")
            if data.get("told") is not True or isinstance(asked, (int, float)) and not isinstance(asked, bool) and 0 <= now - asked < DAY:
                return
            if not self._write(asked=now):                               # noted before asking; what can't be noted would be asked again and again
                return
            try:
                self._write(latest=self.ask())
            except urllib.error.HTTPError as exc:
                if exc.code == 404:                                      # no release, or the one it named was taken back
                    self._write(latest="")
            except Exception as exc:                                     # offline, or an answer that can't be used
                log.debug("No answer about a newer version: %s", type(exc).__name__)

    def newer(self) -> dict[str, str] | None:
        """The version to tell you about, unless you hid it."""
        data = self._read()
        tag = data.get("latest")
        if not is_newer(tag, self.current) or tag == data.get("hidden"):
            return None
        return {"version": tag.removeprefix("v"), "tag": tag, "url": PAGE + tag}
