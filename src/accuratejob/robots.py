"""What a site's robots.txt lets a program read (RFC 9309).

ats.Http asks for it once per run and host, before the first page of a company's own career site; ats.OBEYS says for which kinds of job board.
Greenhouse, Lever, Ashby and the like publish their job API for other programs, so there the API's own rules count.
"""
from __future__ import annotations

import re
from urllib.parse import urlsplit

NAME = "accuratejob"
LONGEST_DELAY = 60.0


class RobotsRefused(ValueError):
    for_user = True


class Robots:
    """The group for this program if the file has one, or else the one for everybody ("*"). A page that isn't a robots.txt has no rules."""

    def __init__(self, text: str = "", *, closed: bool = False):
        groups: dict[str, list[tuple[str, str]]] = {}
        names: list[str] = []
        in_rules = False
        for line in text.lstrip("\ufeff").splitlines():
            key, colon, value = line.partition("#")[0].partition(":")
            key, value = key.strip().lower(), value.strip()
            if not colon:
                continue
            if key == "user-agent":
                if in_rules:
                    names, in_rules = [], False
                names.append(value.lower())
                groups.setdefault(value.lower(), [])
            elif key in ("allow", "disallow", "crawl-delay"):
                in_rules = True
                for name in names:
                    groups[name].append((key, value))
        mine = [("disallow", "/")] if closed else groups[NAME] if NAME in groups else groups.get("*", [])
        self.rules = [(len(v), k == "allow", _pattern(v)) for k, v in mine if k != "crawl-delay" and v]
        delays = [float(v) for k, v in mine if k == "crawl-delay" and re.fullmatch(r"\d+(?:\.\d+)?", v)]
        self.delay = min(max(delays, default=0.0), LONGEST_DELAY)

    def allows(self, url: str) -> bool:
        """The longest rule that matches counts; "allow" wins a tie."""
        u = urlsplit(url)
        path = (u.path or "/") + (f"?{u.query}" if u.query else "")
        found = [(length, allow) for length, allow, pattern in self.rules if pattern.match(path)]
        return max(found)[1] if found else True


def _pattern(rule: str) -> re.Pattern:
    end = rule.endswith("$")
    return re.compile(re.escape(rule[:-1] if end else rule).replace(r"\*", ".*") + ("$" if end else ""), re.S)
