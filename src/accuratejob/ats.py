"""Company career pages: public job APIs of each ATS → rows → Bronze.

Supported ATSs (board = the company's ID on that ATS):
  greenhouse       boards-api.greenhouse.io/v1/boards/{board}/jobs?content=true
  lever            api.lever.co/v0/postings/{board}?mode=json       (region: eu → api.eu.lever.co)
  ashby            api.ashbyhq.com/posting-api/job-board/{board}
  smartrecruiters  api.smartrecruiters.com/v1/companies/{board}/postings (+ one detail request per job)
  workable         apply.workable.com/api/v1/widget/accounts/{board}?details=true
  recruitee        {board}.recruitee.com/api/offers/
  workday          POST {tenant}.wdN.myworkdayjobs.com/wday/cxs/{tenant}/{site}/jobs (+ one detail request per job)
  bamboohr         {board}.bamboohr.com/careers/list (+ one detail request per job)
  personio         {board}.jobs.personio.de/xml
  successfactors, phenom, avature, eightfold
                   career sites on the company's own address: career_sites.py
  jsonld           schema.org JobPosting on any career or job page (iCIMS, Taleo, Jobvite, Teamtailor,
                   company-built sites and others without a public JSON API)

Two sources, both confirmed by a person:
  1. your own companies: ats.boards in settings.yaml
  2. the company directory that comes with the program (directory.py; setting: ats.directory)
Job sites (LinkedIn, Indeed ...) are never asked: Http refuses them, also when a redirect leads there.

Titles / locations are filtered before details are fetched to keep requests low; requests to one host are spaced out, however many
companies are read at the same time (crawl). On sites of the companies themselves robots.txt decides what may be read (robots.py).
"""

from __future__ import annotations

import contextlib
import fcntl
import html
import http.client
import ipaddress
import json
import logging
import math
import os
import re
import socket
import threading
import time
import unicodedata
import urllib.error
import urllib.request
import uuid
import xml.etree.ElementTree as ET
from collections import Counter
from concurrent import futures
from dataclasses import dataclass, field
from email.utils import parsedate_to_datetime
from pathlib import Path
from typing import Any, Callable, Iterable, Iterator
from urllib.parse import urljoin, urlsplit

from . import __version__, cancel
from .employer import settle
from .identity import TRACKING, host_of, is_job_site
from .models import one_line
from .privacy import hide_link
from .robots import Robots, RobotsRefused

log = logging.getLogger(__name__)

USER_AGENT = f"accuratejob/{__version__} (personal job search)"
SUPPORTED = ("greenhouse", "lever", "ashby", "smartrecruiters", "workable", "recruitee", "workday",
             "bamboohr", "personio", "successfactors", "phenom", "avature", "eightfold", "jsonld")
SITES = ("successfactors", "phenom", "avature", "eightfold")          # read by career_sites.py, each at an address of its own
# robots.txt is looked at first. The other kinds publish their job API for programs like this one
OBEYS = {"workday", "bamboohr", "jsonld", *SITES}


# ---------------------------------------------------------------- HTTP (injectable; tests use a fake)
def ssl_context():
    """python.org builds on macOS often lack intermediate certificates (careers.deloitte.ca fails with CERTIFICATE_VERIFY_FAILED):
    use certifi's root bundle when available. Certificates are still fully verified; verification is never turned off."""
    import ssl
    try:
        import certifi
        return ssl.create_default_context(cafile=certifi.where())
    except ImportError:
        return ssl.create_default_context()


HTML = "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8"


class JobSiteRefused(ValueError):
    pass


def refuse_job_site(url: str) -> None:
    if is_job_site(url):
        raise JobSiteRefused(f"Job sites are never read. Open the posting there yourself and use the employer's own link instead of {url}")


def _is_public(address: str) -> bool:
    ip = ipaddress.ip_address(address.split("%")[0])
    if ip.version == 6:                                  # an IPv4 address can be written inside an IPv6 one
        inner = ip.ipv4_mapped or ip.sixtofour or (ipaddress.IPv4Address(int(ip) & 0xFFFFFFFF) if ip in ipaddress.ip_network("64:ff9b::/96") else None)
        if inner:
            return _is_public(str(inner))
    return ip.is_global and not ip.is_multicast


def _connect_public(address: tuple[str, int], timeout=socket._GLOBAL_DEFAULT_TIMEOUT, source_address=None) -> socket.socket:
    """Looks the name up once, refuses it when any answer lies inside, and connects to exactly the addresses it looked at."""
    host, port = address
    found = list(dict.fromkeys(row[4][0] for row in socket.getaddrinfo(host, port, type=socket.SOCK_STREAM)))
    if not found or not all(map(_is_public, found)):
        raise ValueError(f"Only public http(s) pages are read, and {host[:200]} leads to this computer or a local network")
    for i, ip in enumerate(found):
        try:
            return socket.create_connection((ip, port), timeout, source_address)
        except OSError:
            if i == len(found) - 1:
                raise
    raise AssertionError


class _PublicHTTP(http.client.HTTPConnection):
    def __init__(self, *args, **options):
        super().__init__(*args, **options)
        self._create_connection = _connect_public


class _PublicHTTPS(http.client.HTTPSConnection):
    def __init__(self, *args, **options):
        super().__init__(*args, **options)
        self._create_connection = _connect_public


class _Pages(urllib.request.HTTPSHandler, urllib.request.HTTPHandler):
    """Every connection, also after a redirect. Through a proxy from your system settings the proxy looks the name up, so only the written address counts."""
    def http_open(self, req):
        return self.do_open(http.client.HTTPConnection if req.has_proxy() else _PublicHTTP, req)

    def https_open(self, req):
        via_proxy = req.has_proxy() or req._tunnel_host
        return self.do_open(http.client.HTTPSConnection if via_proxy else _PublicHTTPS, req, context=self._context)


def refuse_private(url: str) -> None:
    """Links come from other people's pages: they may open websites, not files, this computer or devices on the local network.
    This looks at the address as written; _connect_public looks at where a name leads."""
    parts = urlsplit(url)
    host = host_of(url)
    try:
        inside = not _is_public(host)
    except ValueError:                                   # a name. No public name lacks a dot or ends in a number, but "127.1" opens this computer
        inside = "." not in host or host.endswith((".localhost", ".local", ".internal", ".lan", ".home.arpa")) or bool(re.search(r"\.(?:\d+|0x[\da-f]*)$", host))
    if parts.scheme.lower() not in {"http", "https"} or inside:
        raise ValueError(f"Only public http(s) pages are read, not {url[:200]}")


class _Redirects(urllib.request.HTTPRedirectHandler):
    def __init__(self, allowed: Callable[[str], None] = lambda url: None):
        self.allowed = allowed

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        refuse_job_site(newurl)
        refuse_private(newurl)
        self.allowed(newurl)
        return super().redirect_request(req, fp, code, msg, headers, newurl)


_rules = threading.local()


@contextlib.contextmanager
def robots_rules(which: str) -> Iterator[None]:
    """What this thread's requests have to ask robots.txt first: "all" hosts, also the one behind a link or a redirect; "none" (the job APIs that
    are published for programs); or the "known" ones, whose rules were read already. That is the usual case."""
    before = getattr(_rules, "which", "known")
    _rules.which = which
    try:
        yield
    finally:
        _rules.which = before


class NotNow(ValueError):
    """The site asks to be left alone for longer than a run should wait."""
    for_user = True


LONGEST_WAIT = 600      # seconds a run waits when a site asks for it; its companies are left for the next run when it asks for more
_ASKED: dict[str, float] = {}                  # family of hosts → time of day until which it asked to be left alone. Holds for every Http of this program
_ASKED_LOCK = threading.RLock()                 # several Http, each with threads of its own, share it
_REMEMBERED = 30 * 86400                       # a longer wait is kept as this one: then the site is asked once more. One far beyond it in the file is a damaged file
_VAGUE = re.compile(r"(?i)\b(?:multiple|various|several|many|different|flexible|all|\d+)\s+(?:\w+\s+)?(?:locations?|sites|cities|offices|places)\b|^\W*(?:multiple|various|several|flexible|any|tbd|n/?a|not specified|see (?:job )?description)\W*$")
_NOTHING_SAID = re.compile(r"(?i)\b(?:multiple|various|several|many|different|flexible|all|any|other|tbd|n/?a|not specified|see (?:job )?description|hybrid|in[- ]office|on[- ]?site|distributed|worldwide|global|anywhere|"
                           r"office|in[- ]?person|(?:full|part)[- ]time|days?|weeks?|week(?:ly|days)|per|based|setup|schedule|model|policy|arrangement|"
                           r"job|work(?:ing|place)?|locations?|sites|cities|offices|places|and|or|in|at|the|a|to)\b|\d+|[^\w]|_")
# How the work is done. What else such a label says in small letters explains that, "(3 days in office required)", and so do these words with a capital
_WORK_MODE = re.compile(r"(?i)\b(?:hybrid|in[- ]?office|on[- ]?site|in[- ]?person|on[- ]?campus|office[- ]based)\b")
_ABOUT_THE_MODE = re.compile(r"(?i)\b(?:only|required|requirement|mandatory|preferred|optional|possible|available|eligible|friendly|first|environment|roles?|positions?|opportunity|teams?|wfh|rto|home|campus|hours?|months?|quarter|hq|headquarters|"
                             r"min(?:imum)?|max(?:imum)?|up|least|once|twice|times|x|\d+x|one|two|three|four|five|mon(?:day)?s?|tue(?:s(?:day)?)?s?|wed(?:nesday)?s?|thu(?:r(?:s(?:day)?)?)?s?|fri(?:day)?s?|from|with|of|on|is|as|no|not|plus|attendance|presence|"
                             r"some|partial(?:ly)?|part|fully|mostly|mainly|primarily|occasional(?:ly)?|periodic(?:ally)?|regular(?:ly)?|frequent(?:ly)?|limited|minimal|light|little|heavy|extensive|domestic|international|travel(?:l?ing)?|trips?|visits?|meetings?|"
                             r"wks?|mos?|hrs?|yrs?|years?|days?|every|other|alternate|alternating|rotating|rotational|flex|core|shifts?|evenings?|nights?|weekends?|mornings?|afternoons?|between|before|after|during|then|initial(?:ly)?|training|onboarding|probation|"
                             r"must|be|may|can|will|need(?:s|ed)?|expected|expectation|necessary|encouraged|negotiable|discretion|choice|manager|leader|approval|if|when|for|by|our|your|this|that|we|you|are|its|considered|open|also|both|either|mixed|basis|percent|"
                             r"monthly|daily|options?|modes?|types?|status|permanent|temporary|contract|local|candidates?|employees?|split|mix|combination|client|customer|"
                             r"ad[- ]?hoc|variable|varies|agreed|agreement|commut(?:e|ing)|quarterly|annual(?:ly)?|requests?|requested|subject|scheduling|casual|discussed|arranged)\b")
# A city everybody knows is a place in small letters, too: "Hybrid (boston)". For other words the offices are added, so that no job is lost
_KNOWN_CITY = re.compile(r"(?i)\b(?:toronto|montr[ée]al|vancouver|ottawa|calgary|edmonton|winnipeg|waterloo|kitchener|mississauga|halifax|qu[ée]bec|new york|nyc|boston|chicago|san francisco|seattle|austin|denver|atlanta|dallas|houston|"
                         r"los angeles|miami|philadelphia|washington|portland|san diego|san jose|phoenix|minneapolis|detroit|london|paris|berlin|munich|dublin|amsterdam|madrid|barcelona|zurich|stockholm|warsaw|lisbon|tel aviv|"
                         r"bangalore|bengaluru|hyderabad|mumbai|delhi|pune|singapore|tokyo|sydney|melbourne|hong kong|shanghai|beijing|mexico city|s[ãa]o paulo)\b")
_DASHES = re.compile(r"[\u2010-\u2015\u2212\u2043\ufe58\ufe63\uff0d]")


# "2 days remote" says how, not where
_SOME_DAYS_REMOTE = re.compile(r"(?i)(?:\d+|one|two|three|four|some|few)\s*(?:(?:-|to)\s*\d+\s*)?(?:%|days?|x)\s*(?:(?:per|a|/|each)\s*week\s*)?(?:remote(?:ly)?|from\s+home)\b|\bremote(?:ly)?\s+(?:up\s+to\s+)?(?:\d+|one|two|three|four)\s*(?:(?:-|to)\s*\d+\s*)?(?:%|days?|x)")


def _plain_label(text: str) -> str:
    text = _DASHES.sub("-", "".join(c for c in str(text or "") if unicodedata.category(c) != "Cf"))
    return _SOME_DAYS_REMOTE.sub(" days ", text) if _WORK_MODE.search(text) else text


def names_a_place(text: str) -> bool:
    """Whether there is a place, or "remote", beside the vague words: "Canada - Multiple Locations", not "3 Locations" or "Hybrid (3 days in office required)".
    In small letters beside a mode with a capital, only what has a part of the label to itself is one: "Hybrid - toronto", not "Hybrid (as agreed with the team)"."""
    text = _plain_label(text)
    if not _WORK_MODE.search(text):
        return bool(_NOTHING_SAID.sub("", text))
    if _KNOWN_CITY.search(text):
        return True
    left = _ABOUT_THE_MODE.sub(" ", _NOTHING_SAID.sub(" ", text))
    capitals = any(w[0].isupper() for w in re.findall(r"[^\W\d_]+", text))
    if any(w[0].isupper() or not w[0].islower() or not capitals or w == "remote" for w in left.split()):
        return True
    alone = re.split(r"\s-|-\s|(?<=mode)-|-(?=mode)|[/,;|:]", re.sub(r"[(\[][^()\[\]]*[)\]]?", " ", _WORK_MODE.sub("mode", text)))
    return any((said := part.split()) and len(said) <= 3 and "mode" not in said and _ABOUT_THE_MODE.sub(" ", _NOTHING_SAID.sub(" ", part)).split() == re.findall(r"[^\W\d_]+", part) for part in alone)


def _may_name_a_place(text: str) -> bool:
    """Whether words are left that no list here knows: "Hybrid (toronto)", "Hybrid as agreed". Then what the offices say is added, not put in its place."""
    text = _plain_label(text)
    return names_a_place(text) or bool(_ABOUT_THE_MODE.sub(" ", _NOTHING_SAID.sub(" ", text)).split())


def _seconds_asked(headers: Any) -> int:
    """What Retry-After says, as a number or as a date; 0 when it says nothing."""
    said = str(headers.get("Retry-After") or "").strip() if headers else ""
    if said.isdigit():
        return int(said)
    try:
        return max(0, math.ceil(parsedate_to_datetime(said).timestamp() - time.time()))          # never a moment too early
    except (TypeError, ValueError, IndexError, OverflowError):
        return 0


class Http:
    def __init__(self, min_interval_s: float = 1.0, timeout: float = 20.0, retries: int = 2, backoff_s: float = 20.0,
                 sleep: Callable[[float], None] = cancel.sleep, clock: Callable[[], float] = time.monotonic, waits: Path | None = None):
        """waits: a file that keeps what sites asked for ("not before 15:00") when the program is started again."""
        self.min_interval_s, self.timeout = min_interval_s, timeout
        self.retries, self.backoff_s = retries, backoff_s
        self.sleep, self.clock = sleep, clock
        self.last: dict[str, float] = {}              # host → when its latest request goes out
        self.apart: dict[str, float] = dict(_SLOW)             # host → seconds between requests, when more than min_interval_s
        self.held: dict[str, float] = {}              # family of hosts → nothing goes there before this time
        self.later: set[str] = set()                  # families that asked for more than a run waits: left alone until the time has come, not only while much of it is left
        self.waits = waits
        self._known: dict[str, float] = {}            # family of hosts → the time of day this one knows it has to wait for
        self._file: tuple[Any, dict[str, float]] = (None, {})          # (how the file looked, what it said) when it was read last
        self._unread = False                          # the file is there, but the last try to read it failed
        self._beside: dict[Path, dict[str, float]] = {}                # notes that stand beside the file: see _note_beside
        self.robots: dict[str, Robots] = {}
        self.requests = 0
        self._lock = threading.Lock()                 # several companies are read at the same time
        self._asking: dict[str, threading.Lock] = {}  # host → held while its robots.txt is read, so that it is asked for once

    def _remembered(self) -> dict[str, float]:
        """Until when sites asked to be left alone (time of day), from this program and from the file, where other runs write too."""
        with _ASKED_LOCK:
            until = dict(_ASKED)
        for noted in (*self._in_notes_beside().values(), self._in_file()):          # in this order: a note is taken into the file before it goes
            for group, t in noted.items():
                until[group] = max(t, until.get(group, 0))
        now = time.time()
        return {g: t for g, t in until.items() if 0 < t - now <= _REMEMBERED + 86400}

    def _in_file(self) -> dict[str, float]:
        """The file, read again only when it changed. {} when there is none yet or it is damaged: the sites will say it again.
        When it is there and can't be read, what was read before still counts, and self._unread keeps anybody from replacing it."""
        self._unread = False
        for left in (2, 1, 0):                                # a disk may fail once
            try:
                stat = self.waits.stat() if self.waits else None
                looks = stat and (stat.st_mtime_ns, stat.st_size, stat.st_ino)
                if looks != self._file[0]:
                    self._file = (looks, {str(g): float(t) for g, t in json.loads(self.waits.read_text(encoding="utf-8")).items()} if looks else {})
            except FileNotFoundError:
                return {}
            except OSError:
                self._unread = not left
                continue
            except (ValueError, TypeError, AttributeError, RecursionError):
                self._file = (looks, {})
            break
        return self._file[1]

    def _in_notes_beside(self) -> dict[Path, dict[str, float]]:
        """The notes beside the file that are there now. None of them ever changes, so each is read once."""
        try:
            there = sorted(self.waits.parent.glob(f".{self.waits.name}.*.note")) if self.waits else []
        except OSError:
            there = []
        found = {}
        for path in there:
            try:
                found[path] = self._beside[path] if path in self._beside else {str(g): float(t) for g, t in json.loads(path.read_text(encoding="utf-8")).items()}
            except OSError:                                   # gone since, or not readable now
                continue
            except (ValueError, TypeError, AttributeError, RecursionError):
                found[path] = {}
        self._beside = found
        return found

    def _note_beside(self, group: str) -> None:
        """Where the file can't be locked (some network folders have no locks, or a stopped run holds it), this wait gets a file of its own: nobody
        else writes to it, so nothing of another run is lost, and every run reads both. The next run that has the lock takes it over."""
        now, old = time.time(), self._in_notes_beside()
        path = self.waits.with_name(f".{self.waits.name}.{uuid.uuid4().hex}.note")
        tmp = path.with_suffix(".tmp")
        try:
            tmp.write_text(json.dumps({group: self._known[group]}), encoding="utf-8")
            os.replace(tmp, path)
        finally:
            tmp.unlink(missing_ok=True)
        for note, said in old.items():                        # over, or no use to anybody
            if all(t <= now for t in said.values()):
                note.unlink(missing_ok=True)

    def _catch_up(self, group: str) -> None:
        """Takes over a wait that a site told another Http of this program, or another run, since this one started. With self._lock held."""
        until = self._remembered().get(group, 0)
        if until <= self._known.get(group, 0):                # its own, or known already. Half a second more is more
            return
        self._known[group], left = until, until - time.time()
        self.held[group] = max(self.held.get(group, 0), self.clock() + left)
        if left > LONGEST_WAIT:
            self.later.add(group)

    @contextlib.contextmanager
    def _writing(self) -> Iterator[None]:
        """One run at a time reads the file, adds to it and replaces it; two at once would each lose what the other one noted.
        The lock is a file of its own, because the notes are replaced. It ends with the program that holds it, however that ends."""
        self.waits.parent.mkdir(parents=True, exist_ok=True)
        with self.waits.with_name(f".{self.waits.name}.lock").open("a") as lock:
            for _ in range(100):                              # writing takes a moment; whoever is stopped while holding it must not stop this run for ever
                try:
                    fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
                    break
                except BlockingIOError:
                    time.sleep(.05)
            else:
                raise OSError("another run is still writing it")
            yield

    def _remember(self, group: str, seconds: float) -> None:
        """Keeps a wait that a site asked for; 0 when it answers again. With self._lock held."""
        try:
            with self._writing() if self.waits else contextlib.nullcontext():
                changed = self._note(group, seconds)
                if self._unread:                              # what it says of other sites would be lost
                    raise OSError("the file can't be read now")
                if changed and self.waits:
                    tmp = self.waits.with_name(f".{self.waits.name}.{os.getpid()}.tmp")
                    try:
                        tmp.write_text(json.dumps(dict(_ASKED)), encoding="utf-8")
                        os.replace(tmp, self.waits)
                    finally:
                        tmp.unlink(missing_ok=True)
                    for note in self._beside:                 # read just now, so they are in the file
                        note.unlink(missing_ok=True)
        except OSError as exc:
            self._note(group, seconds)                        # this program still knows
            if seconds <= 0:                                  # it is over: no note is needed for that
                return
            try:
                self._note_beside(group)
            except OSError:
                log.warning("Couldn't note how long a site asked to wait: %s", exc)

    def _note(self, group: str, seconds: float) -> bool:
        """The longest wait of each family that is known now, with this one. False when nothing changes."""
        with _ASKED_LOCK:
            until, now = self._remembered(), time.time()
            if seconds > 0:
                until[group] = self._known[group] = max(now + min(seconds, _REMEMBERED), until.get(group, 0))
            elif until.get(group, 0) > self._known.get(group, 0) or not until.pop(group, 0):          # another one was told to wait longer, or there is nothing to forget
                return False
            _ASKED.clear()
            _ASKED.update(until)
            return True

    def _pace(self, url: str) -> None:
        """Waits for this host's next turn. The turn is taken before the wait, so two threads never get the same one."""
        host = urlsplit(url).hostname or ""
        group = family(host)
        while True:
            with self._lock:
                self._catch_up(group)
                now = self.clock()
                if (left := self.held.get(group, now) - now) > LONGEST_WAIT or left > 0 and group in self.later:
                    raise NotNow(f"{host} asks programs to wait {math.ceil(left / 60)} minutes. This company is read again on the next run after that")
                apart = max(self.min_interval_s, self.apart.get(host, 0))
                turn = max(now, self.last[host] + apart if host in self.last else now, self.held.get(group, now))
                self.last[host] = turn
            if turn > now:
                self.sleep(turn - now)
            with self._lock:
                self._catch_up(group)
                free = self.held.get(group, turn) <= turn
            if free:                                          # else: "too many requests" came in while this one waited
                return

    def _hold(self, url: str, seconds: float, asked: float = 0) -> None:
        """"Too many requests" from one address counts for all that the same servers answer for, and from then on this one is asked half as often.
        Requests that were under way together all get the answer; it is one warning, and slows down once."""
        host = urlsplit(url).hostname or ""
        with self._lock:
            group = family(host)
            if self.held.get(group, 0) <= self.clock():
                now = max(self.min_interval_s, self.apart.get(host, 0))
                self.apart[host] = max(now, min(2 * now, 30))     # never less than what its robots.txt asks for
            self.held[group] = max(self.held.get(group, 0), self.clock() + seconds)
            if seconds > LONGEST_WAIT:
                self.later.add(group)
            if asked:
                self._remember(group, asked)
                left = self._known.get(group, 0) - time.time()          # another run may have been told to wait longer while this request was under way
                self.held[group] = max(self.held[group], self.clock() + left)
                if left > LONGEST_WAIT:
                    self.later.add(group)

    def _answers(self, url: str) -> None:
        """An answer after the wait: nothing is left to remember. One that was under way when another request was turned down doesn't end the wait."""
        group = family(urlsplit(url).hostname or "")
        with self._lock:
            if group in self.held and self.held[group] <= self.clock():
                del self.held[group]
                self.later.discard(group)
                self._remember(group, 0)

    def obey(self, url: str) -> None:
        """Reads the robots.txt of this host once; from then on open() asks for nothing there that it shuts out. Raises when this page is."""
        host = urlsplit(url).hostname or ""
        with self._lock:
            asking = self._asking.setdefault(host, threading.Lock())
        with asking:
            if host not in self.robots:
                self._read_rules(host)
        with robots_rules("known"):
            self._allowed(url)

    def _read_rules(self, host: str) -> None:
        try:
            with robots_rules("none"):
                rules = Robots(self.open(f"https://{host}/robots.txt", accept="text/plain,*/*;q=0.5", max_bytes=500_000)[1])
        except urllib.error.HTTPError as exc:
            if exc.code == 429 or exc.code >= 500:                # not known now: the next run asks again
                raise
            rules = Robots(closed=exc.code in (401, 403))         # no such file means no rules; a refusal is a refusal
        with self._lock:
            self.apart[host] = max(rules.delay, self.apart.get(host, 0))
        self.robots[host] = rules

    def _allowed(self, url: str) -> None:
        """Raises when robots.txt shuts this page out. Called before each request and before each redirect is followed."""
        host, which = urlsplit(url).hostname or "", getattr(_rules, "which", "known")
        if which == "none":
            return
        if which == "all" and host not in self.robots:
            return self.obey(url)
        if host in self.robots and not self.robots[host].allows(url):
            raise RobotsRefused(f"The robots.txt of {host} asks programs not to read {urlsplit(url).path or '/'}. Look at the jobs on the company's site yourself")

    def request(self, url: str, *, body: dict | None = None, accept: str = "application/json",
                retries: int | None = None) -> str:
        return self.open(url, body=body, accept=accept, retries=retries, whole=True)[1]

    def open(self, url: str, *, body: dict | None = None, accept: str = "application/json",
             retries: int | None = None, max_bytes: int = 30_000_000, whole: bool = False) -> tuple[str, str]:
        """(address after redirects, text)"""
        refuse_job_site(url)
        refuse_private(url)
        self._allowed(url)
        cancel.check()                       # look before each request: send nothing more once the interface asks to stop
        self._pace(url)
        data = json.dumps(body).encode() if body is not None else None
        headers = {"User-Agent": USER_AGENT, "Accept": accept}
        if data is not None:
            headers["Content-Type"] = "application/json"
        req = urllib.request.Request(url, data=data, headers=headers, method="POST" if data is not None else "GET")
        opener = urllib.request.build_opener(_Pages(context=ssl_context()), _Redirects(self._allowed))
        retries = self.retries if retries is None else retries
        for attempt in range(retries + 1):
            with self._lock:
                self.requests += 1
            try:
                with opener.open(req, timeout=self.timeout) as resp:
                    got = resp.read(max_bytes + 1)
                    if whole and len(got) > max_bytes:
                        raise ValueError(f"The answer of {urlsplit(url).hostname} is larger than the {max_bytes // 1_000_000} MB this program reads at once")
                    self._answers(url)
                    return resp.geturl(), got[:max_bytes].decode(resp.headers.get_content_charset() or "utf-8", "replace")
            except urllib.error.HTTPError as exc:
                if exc.code not in (429, 503):
                    raise
                asked = _seconds_asked(exc.headers)
                if attempt == retries:                    # the next company there waits too
                    self._hold(url, max(asked, self.backoff_s if exc.code == 429 and retries else 0), asked)
                    raise
                wait = max(asked, self.backoff_s * (2 ** attempt))      # Workable answers "Retry-After: 0"
                log.warning("%s returned %s; retrying in %.0f s", urlsplit(url).hostname, exc.code, wait)
                self._hold(url, wait, asked)
                self._pace(url)
        raise RuntimeError("unreachable")

    def json(self, url: str, body: dict | None = None, *, retries=None) -> Any:
        return json.loads(self.request(url, body=body, retries=retries))

    def text(self, url: str, *, retries=None) -> str:
        return self.request(url, retries=retries, accept=HTML)

    def page(self, url: str) -> tuple[str, str]:
        """One web page, asked for once: (address after redirects, HTML)."""
        return self.open(url, accept=HTML, retries=0, max_bytes=2_000_000)


# Addresses of many companies that the same servers answer for
_SLOW = {"apply.workable.com": 10}         # seconds between requests: it answers "too many requests" after a few boards at the usual pace
_FAMILY = re.compile(r"(?:^|\.)((?:wd\d+\.myworkdayjobs|bamboohr|recruitee|avature|eightfold)\.(?:com|net|ai)|jobs\.personio\.de)$", re.I)


def family(host: str) -> str:
    m = _FAMILY.search(host)
    return m[1].lower() if m else host.lower()


# ---------------------------------------------------------------- text helpers
def html_to_text(value: Any) -> str:
    """HTML description from an ATS → plain text that keeps paragraphs and lists (Greenhouse content is escaped once more)."""
    s = str(value or "")
    if "&lt;" in s and "<" not in s:
        s = html.unescape(s)
    s = re.sub(r"(?is)<(script|style)\b.*?</\1>", " ", s)
    s = re.sub(r"(?i)<li[^>]*>", "\n- ", s)
    s = re.sub(r"(?i)<br\s*/?>|</(p|div|li|ul|ol|h[1-6]|tr|section)>", "\n", s)
    s = re.sub(r"(?i)<h[1-6][^>]*>", "\n\n", s)
    s = html.unescape(re.sub(r"<[^>]+>", "", s)).replace(" ", " ")
    s = "\n".join(re.sub(r"[ \t]+", " ", line).strip() for line in s.splitlines())
    return re.sub(r"\n{3,}", "\n\n", s).strip()


def _join(*parts: Any) -> str:
    return ", ".join(dict.fromkeys(str(p).strip() for p in parts if p and str(p).strip()))


def _places(*parts: Any) -> str:
    """Several places of one job. Not joined with commas: "Toronto, CAN, Sunnyvale, CA" reads like one address in California."""
    return "; ".join(dict.fromkeys(str(p).strip() for p in parts if p and str(p).strip()))


def _iso_ms(ms: Any) -> str:
    """A time in milliseconds as a day; "" for one that no posting can have, so that an odd date costs no job."""
    try:
        t = time.gmtime(int(ms) / 1000)
        return time.strftime("%Y-%m-%d", t) if 1990 <= t.tm_year <= 2100 else ""
    except (TypeError, ValueError, OverflowError, OSError):
        return ""


def _date(s: Any) -> str:
    return str(s or "")[:10]


REMOTE_RE = re.compile(r"\bremote\b|\bwork from home\b|\btelecommut", re.I)


def row(*, site: str, board: str, company: str, title: str, location: str, url: str, apply_url: str = "",
        description: str, date_posted: str = "", is_remote: bool | None = None, job_type: str = "",
        ats_job_id: str = "", **extra: Any) -> dict[str, Any]:
    """The shape Bronze stores and discovery._row_to_job reads."""
    if is_remote is None:
        is_remote = bool(REMOTE_RE.search(location or ""))
    return {"site": site, "ats": site, "ats_board": board, "ats_job_id": str(ats_job_id),
            "title": (title or "").strip(), "company": (company or "").strip(), "location": location or "",
            "job_url": url, "job_url_direct": apply_url or url, "description": description,
            "date_posted": date_posted, "is_remote": is_remote, "job_type": job_type or None, **extra}


# ---------------------------------------------------------------- board specs
_WORKDAY_HOST = re.compile(r"\.wd\d+\.myworkdayjobs\.com$", re.I)


@dataclass(frozen=True)
class WorkdaySite:
    """What a Workday link points to. The board's identity, the requests and the checks of single jobs all read links here."""
    host: str
    name: str                     # as written in the link
    rest: str = ""                # what follows the site: "/job/Toronto-ON/Data-Analyst_R1"

    @property
    def url(self) -> str:
        return f"https://{self.host}/{self.name}"

    @property
    def tenant(self) -> str:
        return self.host.split(".")[0]

    @property
    def api(self) -> str:
        return f"https://{self.host}/wday/cxs/{self.tenant}/{self.name}"


def workday_site(url: str) -> WorkdaySite:
    """/en-US/Careers, /en-us/Careers and /Careers are one site. A link with only a language, or none of them, names no site."""
    u = urlsplit(str(url or "").strip())
    host = (u.hostname or "").lower()
    if u.scheme.lower() not in ("http", "https") or not re.fullmatch(r"[\w-]+\.wd\d+\.myworkdayjobs\.com", host):
        raise ValueError("Workday needs a link like https://<tenant>.wdN.myworkdayjobs.com/<site>")
    parts = [p for p in u.path.split("/") if p]
    if parts and re.fullmatch(r"[a-z]{2}-[a-z]{2}", parts[0], re.I):
        parts = parts[1:]
    if not parts or parts[0].lower() == "wday" or not re.fullmatch(r"[\w-]+", parts[0]):
        raise ValueError(f"This Workday link doesn't name a career site: {url}")
    return WorkdaySite(host, parts[0], "".join(f"/{p}" for p in parts[1:]))


def career_site(ats: str, url: str) -> str:
    """The part of a link to a career site (career_sites.py) that all its pages share: https://jobs.example.com/us/en"""
    u = urlsplit(str(url or "").strip())
    parts = [p for p in u.path.split("/") if p]
    if u.scheme.lower() != "https" or not u.hostname:
        raise ValueError(f"{ats} needs the https:// address of the career site")
    if ats == "phenom":
        if len(parts) < 2 or not re.fullmatch(r"[a-z]{2}", parts[1], re.I):
            raise ValueError("phenom needs a link with region and language, like https://careers.example.com/us/en")
        parts = parts[:2]
    elif ats == "avature":
        parts = parts[: 2 if parts and re.fullmatch(r"[a-z]{2}_[a-z]{2}", parts[0], re.I) else 1]
        if not parts or re.fullmatch(r"[a-z]{2}_[a-z]{2}", parts[-1], re.I):
            raise ValueError("avature needs a link with the name of the site, like https://careers.example.com/en_US/careers")
    else:
        parts = []
    return "/".join([f"https://{u.hostname.lower()}", *parts])


@dataclass
class Board:
    ats: str
    board: str = ""
    company: str = ""
    region: str = ""              # lever: eu
    url: str = ""                 # workday careers page URL / jsonld list page
    urls: list[str] = field(default_factory=list)   # jsonld: job pages given directly
    link_pattern: str = ""        # jsonld: regex for job links on the list page
    source: str = "config"        # config | directory

    @property
    def key(self) -> str:
        name = workday_site(self.url).url if self.ats == "workday" else self.board or self.url
        return f"{self.ats}:{name.lower()}"

    @classmethod
    def from_cfg(cls, c: dict[str, Any]) -> "Board":
        if not isinstance(c, dict):
            raise ValueError(f"Not a company entry: {c!r}")
        if c.get("ats") not in SUPPORTED:
            raise ValueError(f"Unsupported ATS {c.get('ats')!r}; choose one of {SUPPORTED}")
        b = cls(**{k: c[k] for k in ("ats", "board", "company", "region", "url", "urls", "link_pattern", "source") if k in c})
        if b.ats == "workday":
            workday_site(b.url)
        if b.ats in SITES:
            b.url = career_site(b.ats, b.url)
            if b.ats == "eightfold" and not b.board:              # the company's own domain, which the site wants in each request
                name, ending = (urlsplit(b.url).hostname or "").split(".")[-2:]
                b.board = f"{name}.{ending}"
                if b.board == "eightfold.ai" or len(ending) == 2 and len(name) <= 3:         # careers.acme.co.uk: "co.uk" is nobody's domain
                    raise ValueError("eightfold needs board: <the company's domain, like example.com>")
        if b.ats == "jsonld" and not (b.url or b.urls):
            raise ValueError("jsonld board needs url (listing page) or urls (job pages)")
        for url in (b.url, *b.urls):
            refuse_job_site(url)
        if b.ats not in ("workday", "jsonld", *SITES) and not b.board:
            raise ValueError(f"{b.ats} board needs board: <company identifier>")
        return b


BOARD_PATTERNS: list[tuple[str, re.Pattern]] = [
    ("greenhouse", re.compile(r"^https?://(?:boards|job-boards)(?:\.eu)?\.greenhouse\.io/(?:embed/job_board\?for=)?([\w-]+)", re.I)),
    ("greenhouse", re.compile(r"^https?://boards-api\.greenhouse\.io/v1/boards/([\w-]+)", re.I)),
    ("lever", re.compile(r"^https?://jobs\.(eu\.)?lever\.co/([\w.%-]+)", re.I)),
    ("ashby", re.compile(r"^https?://jobs\.ashbyhq\.com/([\w.%-]+)", re.I)),
    ("smartrecruiters", re.compile(r"^https?://(?:jobs|careers)\.smartrecruiters\.com/([\w-]+)", re.I)),
    ("workable", re.compile(r"^https?://apply\.workable\.com/([\w-]+)", re.I)),
    ("recruitee", re.compile(r"^https?://([\w-]+)\.recruitee\.com", re.I)),
    ("bamboohr", re.compile(r"^https?://([\w-]+)\.bamboohr\.com/(?:careers|jobs)", re.I)),
    ("personio", re.compile(r"^https?://([\w-]+)\.jobs\.personio\.(?:de|com)", re.I)),
    ("workday", re.compile(r"^(https?://[\w-]+\.wd\d+\.myworkdayjobs\.com/(?:[a-z]{2}-[A-Z]{2}/)?[\w-]+)", re.I)),
]
IGNORED_BOARDS = {"embed", "api", "v1", "jobs", "careers", "job_app"}


def board_from_url(url: str, company: str = "") -> Board | None:
    """Careers page or job link → the company's board on that ATS."""
    for ats, pat in BOARD_PATTERNS:
        m = pat.search(url or "")
        if not m:
            continue
        if ats == "workday":
            try:
                workday_site(m.group(1))
            except ValueError:
                return None
            return Board("workday", url=m.group(1), company=company)
        if ats == "lever":
            return Board("lever", board=m.group(2), region="eu" if m.group(1) else "", company=company)
        name = m.group(1)
        if name.lower() in IGNORED_BOARDS:
            return None
        return Board(ats, board=name, company=company)
    return None


# ---------------------------------------------------------------- connectors
LIST_PAGES = 20


class Found(list):
    """The jobs of a board. missed: why some of its pages couldn't be read."""
    missed: list[Exception] = []


def _refused(exc: BaseException) -> bool:
    """The site doesn't want to be read, now or at all: the reading of this company ends."""
    return isinstance(exc, (RobotsRefused, NotNow)) or isinstance(exc, urllib.error.HTTPError) and exc.code in (401, 403, 429)


def _map(x: Any) -> dict[str, Any]:
    """An optional part of what a site sends. In another form than expected it says nothing; it is no reason to lose the job."""
    return x if isinstance(x, dict) else {}


def _employer(x: Any) -> str:
    """The name of the employer, which sites send as an object, as plain text or as a list of either. Several names are joined with " / "."""
    names = [_employer(y) for y in x] if isinstance(x, list) else [_employer(x.get("name"))] if isinstance(x, dict) else [" ".join(x.split())] if isinstance(x, str) else []
    return " / ".join(dict.fromkeys(n for n in names if n))


_UNREADABLE = object()


class Fetcher:
    def __init__(self, http: Http, *, title_ok: Callable[[str], bool], max_jobs: int = 50,
                 search_terms: list[str] | None = None, max_pages: int = 3, locations_any: list[str] | None = None):
        self.http, self.title_ok, self.max_jobs = http, title_ok, max_jobs
        self.locations = list(locations_any or [])
        self.search_terms, self.max_pages = list(search_terms or []), max_pages
        self._this = threading.local()            # what happened with the board that this thread reads

    def fetch(self, b: Board) -> Found:
        """The board's jobs, each with the company whose job it is: a board may have those of several (employer.py).

        A page that can't be read doesn't take the others with it: found.missed says why. When none could be read, that is an error, not an empty board."""
        self._this.missed, self._this.opened, self._this.gone = [], 0, 0
        with robots_rules("all" if b.ats in OBEYS else "none"):
            found = Found(settle(r, b.company, r.pop("employer_named", "")) for r in self._read(b))
        if not found and not self._this.opened:
            if self._this.missed:
                raise self._this.missed[0]
            if self._this.gone > 2:
                raise ValueError(f"None of the {self._this.gone} job pages that this site lists is there")
        found.missed = self._this.missed
        return found

    def missed(self, exc: Exception) -> None:
        if not hasattr(self._this, "missed"):
            self._this.missed, self._this.opened, self._this.gone = [], 0, 0
        self._this.missed.append(exc)

    def _read(self, b: Board) -> list[dict[str, Any]]:
        if b.ats in OBEYS:
            for page in self._pages(b):
                self.http.obey(page)
        if b.ats in SITES:
            from .career_sites import READERS
            return READERS[b.ats](self, b)
        return getattr(self, b.ats)(b)

    @staticmethod
    def _pages(b: Board) -> list[str]:
        """The address robots.txt has to allow before anything of the board is read: with a slash at the end, because the rules are written that way
        ("Disallow: /Careers/"). A site that shuts out this address and allows the pages below it is left alone too. Every page is checked again."""
        if b.ats == "bamboohr":
            return [f"https://{b.board}.bamboohr.com/careers/"]
        if b.ats == "jsonld":
            return [u for u in (b.url, *b.urls) if u]
        return [(workday_site(b.url).url if b.ats == "workday" else b.url) + "/"]

    def _take(self, items: Iterable[Any], title: Callable[[Any], str], build: Callable[[Any], dict],
              place: Callable[[Any], dict | None] | None = None) -> list[dict]:
        """Rows that match by title and location, at most max_jobs. The cap comes last: a large company's list can start
        with a hundred jobs elsewhere before the first one in your area.
        place: for connectors that need one request per job, the location already known from the list (None = not known; "more": there are others),
        so that only jobs that can match are opened; those known to match go first. "is_remote": None says that only the job page tells whether
        it is remote: when remote jobs are wanted, up to max_jobs of those elsewhere are opened too, after all others."""
        def readable(read: Callable[[], Any]) -> Any:
            """One entry in a form that can't be read is left out and reported; the others stay."""
            try:
                return read()
            except (AttributeError, TypeError, LookupError, ValueError, ArithmeticError) as exc:
                self.missed(exc if isinstance(exc, ValueError) else ValueError(f"A job in this site's list has a form that can't be read ({type(exc).__name__})"))
                return _UNREADABLE
        picked = [x for x in items if readable(lambda: self.title_ok(title(x) or "")) is True]
        if place and self.locations:
            sure, unknown, elsewhere = [], [], []
            remote = "remote" in [l.casefold() for l in self.locations]
            for x in picked:
                loc = readable(lambda: place(x))
                if loc is _UNREADABLE:
                    continue
                if loc is not None and location_ok(loc, self.locations):
                    sure.append(x)
                elif loc is None or loc.get("more"):
                    unknown.append(x)
                elif remote and loc.get("is_remote", False) is None:
                    elsewhere.append(x)
            picked = (sure + unknown + elsewhere[: self.max_jobs])[: self.max_jobs * 3]
        out, failed = [], 0
        for x in picked:
            if len(out) >= self.max_jobs or failed > 2:           # three pages in a row: the site has a problem, not the page
                break
            try:
                try:
                    r = build(x)
                except (AttributeError, TypeError, LookupError, ArithmeticError) as exc:
                    raise ValueError(f"A job of this site has a form that can't be read ({type(exc).__name__})") from exc
            except (OSError, ValueError, http.client.HTTPException) as exc:
                if isinstance(exc, urllib.error.HTTPError) and exc.code in (404, 410):          # taken down since the list was read
                    self._this.gone = getattr(self._this, "gone", 0) + 1
                    continue
                self.missed(exc)
                if _refused(exc):
                    break
                failed += 1
                continue
            self._this.opened, failed = getattr(self._this, "opened", 0) + 1, 0
            if r and location_ok(r, self.locations):
                out.append(r)
        return out

    # Greenhouse ---------------------------------------------------------------------------
    def greenhouse(self, b: Board) -> list[dict]:
        data = self.http.json(f"https://boards-api.greenhouse.io/v1/boards/{b.board}/jobs?content=true")
        def build(j):
            loc = _map(j.get("location")).get("name", "")
            if not names_a_place(loc) or _VAGUE.search(loc):          # "Multiple Locations", "Hybrid / On-site": the offices say where, beside what the label says itself ("Canada - Multiple Locations")
                offices = [o for o in j.get("offices") or [] if isinstance(o, dict)] if isinstance(j.get("offices"), list) else []
                pairs = [(str(o.get("name") or ""), str(o.get("location") or "")) for o in offices]
                loc = _places(loc if _may_name_a_place(loc) else "", *(x for name, where in pairs for x in ([where] if where and name.casefold() in where.casefold() else [name, where]))) or loc
            return row(site="greenhouse", board=b.board, company=j.get("company_name") or b.company or b.board,
                       title=j.get("title", ""), location=loc, url=j.get("absolute_url", ""),
                       description=html_to_text(j.get("content")), date_posted=_date(j.get("first_published") or j.get("updated_at")),
                       ats_job_id=j.get("id", ""), requisition_id=j.get("requisition_id") or "")

        return self._take(data.get("jobs", []), lambda j: j.get("title"), build)

    # Lever --------------------------------------------------------------------------------
    def lever(self, b: Board) -> list[dict]:
        host = "api.eu.lever.co" if b.region == "eu" else "api.lever.co"
        data = self.http.json(f"https://{host}/v0/postings/{b.board}?mode=json")
        def build(j):
            cats = _map(j.get("categories"))
            parts = [j.get("descriptionPlain") or html_to_text(j.get("description"))]
            for lst in j.get("lists") or []:
                parts.append(f"{lst.get('text', '')}\n{html_to_text(lst.get('content'))}")
            parts.append(j.get("additionalPlain") or html_to_text(j.get("additional")))
            loc = _places(cats.get("location"), *(cats.get("allLocations") or []))
            return row(site="lever", board=b.board, company=b.company or b.board, title=j.get("text", ""),
                       location=loc, url=j.get("hostedUrl", ""), apply_url=j.get("applyUrl", ""),
                       description="\n\n".join(p for p in parts if p).strip(), date_posted=_iso_ms(j.get("createdAt")),
                       is_remote=(j.get("workplaceType") == "remote") or None, job_type=cats.get("commitment", ""),
                       ats_job_id=j.get("id", ""))

        return self._take(data if isinstance(data, list) else [], lambda j: j.get("text"), build)

    # Ashby --------------------------------------------------------------------------------
    def ashby(self, b: Board) -> list[dict]:
        data = self.http.json(f"https://api.ashbyhq.com/posting-api/job-board/{b.board}?includeCompensation=true")
        jobs = [j for j in data.get("jobs", []) if j.get("isListed", True)]
        def build(j):
            sec = [a.get("location", "") for a in j.get("secondaryLocations") or [] if isinstance(a, dict)]
            return row(site="ashby", board=b.board, company=b.company or b.board, title=j.get("title", ""),
                       location=_places(j.get("location"), *sec), url=j.get("jobUrl", ""), apply_url=j.get("applyUrl", ""),
                       description=j.get("descriptionPlain") or html_to_text(j.get("descriptionHtml")),
                       date_posted=_date(j.get("publishedAt")),
                       is_remote=bool(j.get("isRemote")) or j.get("workplaceType") == "Remote" or None,
                       job_type=j.get("employmentType", ""), ats_job_id=j.get("id", ""))

        return self._take(jobs, lambda j: j.get("title"), build)

    # SmartRecruiters ----------------------------------------------------------------------
    def smartrecruiters(self, b: Board) -> list[dict]:
        base = f"https://api.smartrecruiters.com/v1/companies/{b.board}/postings"
        jobs: list[dict] = []
        for page in range(LIST_PAGES):          # 100 per page: large companies have many more
            data = self.http.json(f"{base}?limit=100" + (f"&offset={page * 100}" if page else ""))
            found = data.get("content") or []
            jobs += found
            if not found or len(jobs) >= int(data.get("totalFound") or 0):
                break
        def build(j):
            d = self.http.json(f"{base}/{j['id']}")
            secs = _map(_map(d.get("jobAd")).get("sections"))
            desc = "\n\n".join(f"{s.get('title', '')}\n{html_to_text(s.get('text'))}".strip()
                               for k in ("companyDescription", "jobDescription", "qualifications", "additionalInformation")
                               if (s := secs.get(k)) and s.get("text"))
            loc = _map(j.get("location"))
            return row(site="smartrecruiters", board=b.board, company=_employer(j.get("company")) or b.company or b.board,
                       title=j.get("name", ""), location=_join(loc.get("city"), loc.get("region"), loc.get("country", "").upper()),
                       url=d.get("postingUrl") or f"https://jobs.smartrecruiters.com/{b.board}/{j['id']}",
                       apply_url=d.get("applyUrl", ""), description=desc, date_posted=_date(j.get("releasedDate")),
                       is_remote=bool(loc.get("remote")) or None,
                       job_type=_map(j.get("typeOfEmployment")).get("label", ""), ats_job_id=j.get("id", ""),
                       requisition_id=j.get("refNumber") or "")

        def place(j):
            loc = _map(j.get("location"))
            return {"location": _join(loc.get("city"), loc.get("region"), loc.get("country", "").upper()), "is_remote": bool(loc.get("remote"))}

        return self._take(jobs, lambda j: j.get("name"), build, place)

    # Workable -----------------------------------------------------------------------------
    def workable(self, b: Board) -> list[dict]:
        data = self.http.json(f"https://apply.workable.com/api/v1/widget/accounts/{b.board}?details=true")
        def build(j):
            return row(site="workable", board=b.board, company=data.get("name") or b.company or b.board,
                       title=j.get("title", ""), location=_join(j.get("city"), j.get("state"), j.get("country")),
                       url=j.get("url") or f"https://apply.workable.com/{b.board}/j/{j.get('shortcode')}/",
                       apply_url=j.get("application_url", ""), description=html_to_text(j.get("description")),
                       date_posted=_date(j.get("published_on") or j.get("created_at")),
                       is_remote=bool(j.get("telecommuting")) or None, job_type=j.get("employment_type", ""),
                       ats_job_id=j.get("shortcode", ""))

        return self._take(data.get("jobs", []), lambda j: j.get("title"), build)

    # Recruitee ----------------------------------------------------------------------------
    def recruitee(self, b: Board) -> list[dict]:
        data = self.http.json(f"https://{b.board}.recruitee.com/api/offers/")
        def build(j):
            desc = "\n\n".join(html_to_text(j.get(k)) for k in ("description", "requirements") if j.get(k))
            return row(site="recruitee", board=b.board, company=j.get("company_name") or b.company or b.board,
                       title=j.get("title", ""), location=j.get("location") or _join(j.get("city"), j.get("country")),
                       url=j.get("careers_url", ""), apply_url=j.get("careers_apply_url", ""), description=desc,
                       date_posted=_date(j.get("published_at")), is_remote=bool(j.get("remote")) or None,
                       job_type=j.get("employment_type_code", ""), ats_job_id=j.get("id", ""))

        return self._take(data.get("offers", []), lambda j: j.get("title"), build)

    # Workday ------------------------------------------------------------------------------
    def workday(self, b: Board) -> list[dict]:
        site = workday_site(b.url)
        api = site.api
        # Large companies often have thousands of Workday jobs: search by keyword, at most max_pages pages each, to avoid 429s
        postings, seen = [], set()
        for term in self.search_terms or [""]:
            offset = 0
            for _ in range(self.max_pages):
                page = self.http.json(f"{api}/jobs", body={"appliedFacets": {}, "limit": 20, "offset": offset, "searchText": term})
                items = page.get("jobPostings") or []
                for it in items:
                    if it.get("externalPath") and it["externalPath"] not in seen:
                        seen.add(it["externalPath"])
                        postings.append(it)
                offset += 20
                if not items or offset >= int(page.get("total") or 0):
                    break
        def build(j):
            d = self.http.json(f"{api}{j['externalPath']}")
            info, named = _map(d.get("jobPostingInfo")), _employer(d.get("hiringOrganization"))
            return row(site="workday", board=f"{site.tenant}/{site.name}",
                       company=b.company or re.sub(r"^\d+\s+", "", named) or site.tenant,
                       title=info.get("title") or j.get("title", ""),
                       location=_places(info.get("location"), *(info.get("additionalLocations") or [])) or j.get("locationsText", ""),
                       url=info.get("externalUrl") or f"{site.url}{j['externalPath']}",
                       description=html_to_text(info.get("jobDescription")), date_posted=_date(info.get("startDate")),
                       is_remote=(str(info.get("remoteType", "")).lower() == "fully remote") or None,
                       job_type=info.get("timeType", ""), ats_job_id=info.get("jobReqId") or j["externalPath"],
                       requisition_id=info.get("jobReqId") or "", employer_named=named)

        def place(j):
            text = j.get("locationsText") or ""      # "3 Locations" and a missing text say nothing; the job page lists them
            return None if not text or re.fullmatch(r"\d+\s+\D+", text.strip()) or "remote" in str(j.get("remoteType", "")).lower() \
                else {"location": text}

        return self._take(postings, lambda j: j.get("title"), build, place)

    # BambooHR -----------------------------------------------------------------------------
    def bamboohr(self, b: Board) -> list[dict]:
        base = f"https://{b.board}.bamboohr.com/careers"
        data = self.http.json(f"{base}/list")
        def build(j):
            d = _map(_map(self.http.json(f"{base}/{j['id']}/detail").get("result")).get("jobOpening"))
            loc = _map(j.get("location"))
            return row(site="bamboohr", board=b.board, company=b.company or b.board, title=j.get("jobOpeningName", ""),
                       location=_join(loc.get("city"), loc.get("state"), loc.get("addressCountry")),
                       url=d.get("jobOpeningShareUrl") or f"{base}/{j['id']}", description=html_to_text(d.get("description")),
                       date_posted=_date(d.get("datePosted")), is_remote=bool(j.get("isRemote")) or None,
                       job_type=j.get("employmentStatusLabel", ""), ats_job_id=j.get("id", ""))

        def place(j):
            loc = _map(j.get("location"))
            return {"location": _join(loc.get("city"), loc.get("state"), loc.get("addressCountry")), "is_remote": bool(j.get("isRemote"))}

        return self._take(data.get("result", []), lambda j: j.get("jobOpeningName"), build, place)

    # Personio -----------------------------------------------------------------------------
    def personio(self, b: Board) -> list[dict]:
        root = ET.fromstring(self.http.text(f"https://{b.board}.jobs.personio.de/xml"))
        positions = root.findall(".//position")
        def build(p):
            desc = "\n\n".join(f"{d.findtext('name', '')}\n{html_to_text(d.findtext('value'))}"
                               for d in p.findall(".//jobDescription"))
            pid = p.findtext("id", "")
            if not desc.strip():          # some companies' XML has no description: fall back to the JSON-LD on the job page
                try:
                    page = self.http.text(f"https://{b.board}.jobs.personio.de/job/{pid}")
                    ld = jobposting_ld(page)
                    desc = html_to_text(ld[0].get("description")) if ld else html_section(page, "jobDescriptionItem")
                except Exception as exc:
                    log.warning("personio detail failed %s: %s", pid, exc)
            return row(site="personio", board=b.board, company=p.findtext("subcompany") or b.company or b.board,
                       title=p.findtext("name", ""), location=_places(p.findtext("office"), *[o.text for o in p.findall(".//additionalOffices/office")]),
                       url=f"https://{b.board}.jobs.personio.de/job/{pid}", description=desc,
                       date_posted=_date(p.findtext("createdAt")), job_type=p.findtext("employmentType", ""), ats_job_id=pid)

        def place(p):
            return {"location": _places(p.findtext("office"), *[o.text for o in p.findall(".//additionalOffices/office")])}

        return self._take(positions, lambda p: p.findtext("name"), build, place)

    # Generic JSON-LD (iCIMS / Taleo / SuccessFactors / Jobvite / company sites ...) ----------
    def jsonld(self, b: Board) -> list[dict]:
        urls = list(b.urls)
        if b.url:
            page = self.http.text(b.url)
            found = jobposting_ld(page)
            if found and not b.link_pattern:            # the list page is itself a job page
                urls.insert(0, b.url)
            pat = re.compile(b.link_pattern or r"/(?:job|jobs|careers?|position|opening)s?/[^\"'#?<>\s]+", re.I)
            for href in re.findall(r"href=[\"']([^\"'#]+)[\"']", page):
                full = urljoin(b.url, html.unescape(href))
                if pat.search(full) and full not in urls and full != b.url and not is_job_site(full):
                    urls.append(full)
        out, dead = [], set()
        for url in urls[: self.max_jobs * 3]:
            host = urlsplit(url).hostname
            if len(out) >= self.max_jobs:
                break
            if host in dead:
                continue
            try:
                posts = jobposting_ld(self.http.text(url))
            except Exception as exc:
                log.warning("jsonld fetch failed %s: %s", hide_link(url), hide_link(str(exc)))
                if not (isinstance(exc, urllib.error.HTTPError) and exc.code in (404, 410)):
                    self.missed(exc)
                    if _no_connection(exc) or isinstance(exc, urllib.error.HTTPError) and _refused(exc):
                        dead.add(host)                    # nothing more there; pages elsewhere may still be fine
                continue
            self._this.opened = getattr(self._this, "opened", 0) + 1
            for jp in posts[:1]:
                if not self.title_ok(jp.get("title", "")):
                    continue
                r = _row_from_ld(jp, b, url)
                if location_ok(r, self.locations):
                    out.append(r)
        return out


_COUNTRIES = {"CA": "Canada", "CAN": "Canada", "US": "United States", "USA": "United States"}


def _ld_location(jp: dict) -> tuple[str, bool]:
    locs = jp.get("jobLocation") or []
    locs = locs if isinstance(locs, list) else [locs]
    names = []
    for l in locs:
        if isinstance(l, str):
            names.append(l)
            continue
        a = _map(l).get("address") or {}
        a = next((x for x in a if isinstance(x, (dict, str))), {}) if isinstance(a, list) else a
        if isinstance(a, str):
            names.append(a)
        else:
            country = a.get("addressCountry") if isinstance(a.get("addressCountry"), str) else _map(a.get("addressCountry")).get("name")
            names.append(_join(a.get("addressLocality"), a.get("addressRegion"), _COUNTRIES.get(str(country or "").strip(), country)))
    remote = str(jp.get("jobLocationType", "")).upper() == "TELECOMMUTE"
    return "; ".join(n for n in names if n), remote


def _row_from_ld(jp: dict, b: Board, url: str) -> dict:
    loc, remote = _ld_location(jp)
    ident = jp.get("identifier") or {}
    et = jp.get("employmentType")
    return row(site="jsonld", board=urlsplit(url).hostname or "", company=_employer(jp.get("hiringOrganization")) or b.company,
               title=jp.get("title", ""), location=loc, url=jp.get("url") or url, description=html_to_text(jp.get("description")),
               date_posted=_date(jp.get("datePosted")), is_remote=remote or None,
               job_type=", ".join(et) if isinstance(et, list) else (et or ""),
               ats_job_id=(ident.get("value") if isinstance(ident, dict) else ident) or "")


def html_section(page: str, class_substr: str) -> str:
    """Without JSON-LD: take the text of the block whose class contains class_substr ."""
    from bs4 import BeautifulSoup
    soup = BeautifulSoup(page or "", "html.parser")
    blocks = soup.select(f'[class*="{class_substr}"]')
    top = [b for b in blocks if not any(p in blocks for p in b.parents)]
    return "\n\n".join(html_to_text(str(b)) for b in top).strip()


def jobposting_ld(page: str) -> list[dict]:
    out = []
    for block in re.findall(r"(?is)<script[^>]+application/ld\+json[^>]*>(.*?)</script>", page or ""):
        try:
            data = json.loads(html.unescape(block.strip()) if block.strip().startswith("&") else block.strip())
        except ValueError:
            continue
        stack = [data]
        while stack:
            x = stack.pop()
            if isinstance(x, list):
                stack.extend(x)
            elif isinstance(x, dict):
                t = x.get("@type")
                if t == "JobPosting" or (isinstance(t, list) and "JobPosting" in t):
                    out.append(x)
                stack.extend(v for k, v in x.items() if k == "@graph")
    return out


# ---------------------------------------------------------------- which companies
def title_matcher(keywords: list[str], exclude: list[str]) -> Callable[[str], bool]:
    from .filters import title_has
    inc = [k.casefold() for k in keywords if k]
    exc = [k.casefold() for k in exclude if k]

    def ok(title: str) -> bool:
        t = f" {title.casefold()} "
        if any(title_has(t, e) for e in exc):
            return False
        return not inc or any(title_has(t, k) if len(k.strip()) <= 3 else k in t for k in inc)
    return ok


# The Ontario that isn't the province. "Ontario, CA" alone can be either and stays
_CALIFORNIA = re.compile(r"\bontario,\s*(?:[\w .]+ county,\s*ca(?:lifornia)?\b|california\b|ca\b(?=,?\s*(?:\d{5}\b|usa?\b|u\.s|united states)))")


def location_ok(r: dict, locations_any: list[str]) -> bool:
    if not locations_any:
        return True
    said = (r.get("location") or "").casefold()
    loc = _CALIFORNIA.sub("", said)
    if r.get("is_remote") and "remote" in [l.casefold() for l in locations_any]:
        return True
    # Only the bare word means the province. Who asks for "Ontario, CA" or "San Bernardino County" gets the city in California
    return any(l.casefold() in ("" if not l.strip() else loc if "ontario".startswith(re.sub(r"\W", "", l.casefold())) else f"{loc}\n{said}") for l in locations_any)


class BoardRegistry:
    """The companies a run reads: your own (ats.boards), then the company directory."""

    def __init__(self, configured: list[dict[str, Any]], directory: list[dict[str, Any]] | None = None):
        self.boards: dict[str, Board] = {}
        self.problems: list[dict[str, str]] = []     # entries that can't be read; they don't stop the others
        for source, entries in (("config", configured), ("directory", directory)):
            for c in entries or []:
                try:
                    b = Board.from_cfg({**c, "source": source} if isinstance(c, dict) else c)
                    known = self.boards.setdefault(b.key, b)              # your own entry for the same board wins
                    if known.source == source and known.company.casefold() != b.company.casefold():
                        raise ValueError(f"This is the job board of {known.company or 'an entry without a name'}, which is in the list too")
                except (ValueError, TypeError, AttributeError) as exc:
                    self.problems.append({"ats": str(c.get("ats") if isinstance(c, dict) else "?"), "entry": hide_link(str(c)), "source": source, "error": hide_link(str(exc)),
                                          "name": hide_link(str((c.get("company") or c.get("board") or c.get("url") or "?") if isinstance(c, dict) else c))})


def registry_for(settings) -> BoardRegistry:
    from .directory import load
    cfg = settings.get("ats", {}) or {}
    return BoardRegistry(cfg.get("boards", []) or [], load() if cfg.get("directory", True) else [])


class NoInternet(RuntimeError):
    for_user = True


FIRST_TRIES = 8         # when not one of so many companies can be reached, the rest isn't tried: 400 would take minutes
# Each of these serves all its companies from one address. The others have one for each company: eight dead links of yours don't mean there is no internet
_SHARED_HOST = {"greenhouse", "lever", "ashby", "smartrecruiters", "workable"}


def _no_connection(exc: BaseException) -> bool:
    return isinstance(exc, (urllib.error.URLError, TimeoutError, ConnectionError)) and not isinstance(exc, urllib.error.HTTPError)


EVERY = 20              # companies between two lines of progress: silence for minutes looks like a program that hangs
# Seconds for one company, measured with the default settings; the others take about 2
_SECONDS = {"workday": 18, "workable": 11, "smartrecruiters": 13, "successfactors": 4, "phenom": 30, "avature": 45, "eightfold": 60}
# Companies of one kind that are read at the same time, when the servers behind them are the same. Shared addresses get one: requests there are
# spaced out anyway. So a single server gets no more requests in a minute than it got when all companies were read one after another
_AT_ONCE = 3


def _lane(b: Board) -> tuple[str, int]:
    """The servers a board is on, and how many of their boards may be read at the same time."""
    if b.ats in _SHARED_HOST:
        return b.ats, 1
    if b.ats == "jsonld":
        return f"jsonld {urlsplit(b.url or b.urls[0]).hostname}", 1
    return family(urlsplit(b.url).hostname or "") if b.ats == "workday" else b.ats, _AT_ONCE


def _minutes(boards: list[Board], workers: int) -> int:
    """About how long the reading takes: all of it shared out, or the slowest lane when that one takes longer."""
    lanes: Counter = Counter()
    for b in boards:
        name, room = _lane(b)
        lanes[name] += _SECONDS.get(b.ats, 2) / min(room, workers)
    return max(1, round(max(sum(_SECONDS.get(b.ats, 2) for b in boards) / workers, max(lanes.values(), default=0)) / 60))


def _read_all(boards: list[Board], fetch: Callable[[Board], list[dict]], workers: int,
              hold: Callable[[], bool] = lambda: False) -> Iterator[tuple[Board, list[dict] | Exception]]:
    """Each board with its rows or its error, as they come in. With one worker: one after another, in this thread.

    While hold() is true no further board is begun. The ones under way are still waited for, and if hold() stays true it ends there."""
    def read(b: Board) -> list[dict] | Exception:
        try:
            return fetch(b)
        except Exception as exc:
            return exc

    if workers <= 1:
        for b in boards:
            if hold():
                return
            yield b, read(b)
        return
    stop, asked = threading.Event(), cancel.bound()

    def work(b: Board) -> list[dict] | Exception | None:
        cancel.bind(stop, *asked)                             # a request to stop reaches each thread, not only this one
        try:
            return read(b)
        except cancel.Cancelled:
            return None
        finally:
            cancel.unbind()

    waiting, running, busy = list(boards), {}, Counter()
    pool = futures.ThreadPoolExecutor(workers, thread_name_prefix="boards")
    try:
        while True:
            if cancel.requested():
                stop.set()
                pool.shutdown(cancel_futures=True)            # what is under way finishes its request; a board that is complete is kept
                yield from ((b, f.result()) for f, b in running.items() if not f.cancelled() and f.result() is not None)
                cancel.check()
            for b in list(waiting):
                if len(running) >= workers or hold():
                    break
                name, room = _lane(b)
                if busy[name] < room:
                    waiting.remove(b)
                    busy[name] += 1
                    running[pool.submit(work, b)] = b
            if not running:
                break
            done, _ = futures.wait(running, timeout=0.5, return_when=futures.FIRST_COMPLETED)
            for f in done:
                b = running.pop(f)
                busy[_lane(b)[0]] -= 1
                if (got := f.result()) is not None:
                    yield b, got
    finally:                                                  # also when the caller has seen enough: requests under way finish, no new ones start
        stop.set()
        pool.shutdown(cancel_futures=True)


def crawl(registry: BoardRegistry, fetcher: Fetcher, locations_any: list[str],
          capture: Callable[..., None], workers: int = 1) -> dict[str, int]:
    """Read the boards, several at a time, filter by location and pass the rows to capture (BronzeRun.capture).

    capture is only called from this thread and in the order of the registry, so a run saves the same whatever comes in first."""
    boards = list(registry.boards.values())
    counts: dict[str, int] = {}
    for p in registry.problems:
        log.warning("This company can't be read: %s (%s)", p["entry"], p["error"])
        capture(p["ats"], {"board": p["entry"], "source": p["source"]}, [], status="error", errors={"exception": p["error"]})
    unreached: set[str] | None = set()          # the kinds of job board that couldn't be reached so far; None once anything answered
    offline = 0                                 # after how many companies it looks as if there is no internet; 0 = it doesn't
    total = len(boards)
    if total > EVERY:
        log.info("Reading the career pages of %d companies, about %d minutes", total, _minutes(boards, workers))
    read: dict[str, list[dict] | Exception] = {}
    saved = 0

    def save(b: Board) -> None:
        got = read.pop(b.key)
        params = hide_link({"ats": b.ats, "board": b.board or b.url, "company": b.company, "source": b.source})
        if isinstance(got, Exception):
            capture(b.ats, params, [], status="error", errors={"exception": hide_link(str(got))})
        elif missed := getattr(got, "missed", None):
            why = list(dict.fromkeys(hide_link(str(exc) or type(exc).__name__) for exc in missed))
            log.warning("Not all jobs of %s could be read: %s", hide_link(b.company or b.key), "; ".join(why[:3]))
            capture(b.ats, params, got, status="partial", errors={"incomplete": why[:10]})
        else:
            capture(b.ats, params, got, status="ok" if got else "empty")

    results = _read_all(boards, fetcher.fetch, workers, lambda: bool(offline))
    try:
        for b, got in results:
            if isinstance(got, Exception):
                if unreached is not None:
                    unreached = unreached | {b.ats} if _no_connection(got) else None
                log.warning("ATS %s failed: %s", hide_link(b.key), hide_link(str(got)))
            else:
                rows = Found(r for r in got if location_ok(r, locations_any))
                rows.missed = getattr(got, "missed", [])
                got, unreached, offline = rows, None, 0
            read[b.key], counts[b.key] = got, -1 if isinstance(got, Exception) else len(got)
            while saved < total and boards[saved].key in read:
                save(boards[saved])
                saved += 1
            if len(counts) < total:
                if len(counts) % EVERY == 0:
                    log.info("Read %d of %d companies", len(counts), total)
                if not offline and unreached is not None and len(counts) >= FIRST_TRIES and len(unreached) >= 3 and len(unreached & _SHARED_HOST) >= 2:
                    offline = len(counts)              # no new ones, but one that is slow to answer may still come in
            if unreached is None:
                offline = 0
        if offline:
            raise NoInternet(f"No internet connection: none of the first {len(counts)} companies could be reached. Check the connection or the proxy, then run again")
    finally:
        results.close()                         # stops the other threads first
        for b in boards[saved:]:                # stopped halfway: what came in is kept
            if b.key in read:
                save(b)
    return {b.key: counts[b.key] for b in boards if b.key in counts}


# ---------------------------------------------------------------- importing a single job link


def clean_job_url(url: str) -> str:
    """Drop tracking parameters (source=LinkedIn, gh_src, src=JB-...) and turn a Workday /apply page into the job page."""
    from urllib.parse import parse_qsl, urlencode, urlunsplit
    u = urlsplit(url.strip())
    if u.scheme not in ("http", "https") or not u.hostname:
        raise ValueError(f"Not a valid URL: {url}")
    path = u.path
    if _WORKDAY_HOST.search(u.hostname):
        path = re.sub(r"/apply(?:/[^/]*)?/?$", "", path)
    query = [(k, v) for k, v in parse_qsl(u.query, keep_blank_values=True) if not TRACKING.match(k) and k != "dept"]
    return urlunsplit((u.scheme, u.netloc, path, urlencode(query), ""))


def detect_ats(url: str, page: str = "") -> str:
    host = (urlsplit(url).hostname or "").lower()
    if _WORKDAY_HOST.search(host):
        return "workday"
    if "greenhouse.io" in host or "gh_jid=" in url or "gh_jid" in page or "greenhouse.io/" in page:
        return "greenhouse"
    if "lever.co" in host:
        return "lever"
    if "ashbyhq.com" in host:
        return "ashby"
    if "successfactors" in page or "jobs2web" in page:
        return "successfactors"
    return "jsonld"


def microdata_posting(page: str) -> dict[str, Any] | None:
    """Job pages without JSON-LD that use schema.org microdata (SAP SuccessFactors sites such as Deloitte's)."""
    from bs4 import BeautifulSoup
    soup = BeautifulSoup(page or "", "html.parser")
    title = soup.find(attrs={"itemprop": "title"})
    descs = [d for d in soup.find_all(attrs={"itemprop": "description"})
             if not any(p.get("itemprop") == "description" for p in d.parents if hasattr(p, "get"))]
    if not title or not descs:
        return None
    desc = "\n\n".join(t for t in (html_to_text(str(d)) for d in descs) if t.strip(" -\n"))
    def prop(name: str) -> str:
        el = soup.find(attrs={"itemprop": name})
        return (el.get("content") or el.get_text(" ", strip=True)) if el else ""
    loc = prop("jobLocation") or prop("addressLocality")
    if not loc:
        m = re.search(r"(?:Primary\s+)?Location\s*:\s*([^\n]+)", desc, re.I)
        loc = m.group(1).strip() if m else ""
    company = prop("hiringOrganization")
    if not company:
        t = soup.find("title")
        parts = re.split(r"\s+[|–—-]\s+", t.get_text(strip=True)) if t else []
        company = parts[-1] if len(parts) > 1 else ""
    date = prop("datePosted")
    if not date:
        m = re.search(r"Posting Start Date:\s*(\d{1,2})/(\d{1,2})/(\d{2,4})", soup.get_text(" "))
        if m:
            y = int(m.group(3)) + (2000 if len(m.group(3)) == 2 else 0)
            date = f"{y:04d}-{int(m.group(1)):02d}-{int(m.group(2)):02d}"
    ref = re.search(r"(?:Reference code|Req(?:uisition)?\s*(?:ID|#)?)\s*:\s*([\w-]+)", desc, re.I)
    return {"title": title.get_text(" ", strip=True), "description": desc, "location": loc, "company": company,
            "date_posted": date, "ats_job_id": ref.group(1) if ref else ""}


def _workday_place(url: str) -> str:
    """Workday's JSON-LD location is often a building name ('CDA ON Head Office - 15 York'); the city is in the path: /job/Toronto-ON/..."""
    m = re.search(r"/job/([^/]+)/[^/]+$", urlsplit(url).path)
    if not m or not re.fullmatch(r"[A-Za-z.]+(?:-[A-Za-z.]+)*-[A-Z]{2}", m.group(1)):
        return ""
    *city, prov = m.group(1).split("-")
    return f"{' '.join(city)}, {prov}"


_QUESTION_ARRAY = re.compile(r"""(?<![\w$])(?:["']questions["']|questions)\s*:\s*(?:\$R\[\d+\]\s*=\s*)?(?=\[)""")
_JS_LITERAL = re.compile(r""""(?:\\.|[^"\\])*"|'(?:\\.|[^'\\])*'|\$R\[\d+\]\s*=\s*|!0|!1|[a-zA-Z_$][\w$]*(?=\s*:)|,\s*(?=[}\]])""")


def _inline_questions(page):
    """Convert only keys and constants of the serialized form. The JSON decoder finds where the array ends; no JS is executed."""
    def normalize(m):
        token = m[0]
        if token.startswith('"'):
            return token
        if token.startswith("'"):
            return '"' + token[1:-1].replace(r"\'", "'").replace('"', r'\"') + '"'
        if token.startswith(("$R[", ",")):
            return ""
        return {"!0": "true", "!1": "false"}.get(token, json.dumps(token))

    for start in _QUESTION_ARRAY.finditer(page):
        chunk = page[start.end():start.end() + 500_000].partition("</script>")[0]
        try:
            questions, _ = json.JSONDecoder().raw_decode(_JS_LITERAL.sub(normalize, chunk))
        except (ValueError, RecursionError):
            continue
        if questions and _valid_questions(questions):
            return questions
    return None


def _valid_questions(questions):
    return isinstance(questions, list) and all(
        isinstance(q, dict) and isinstance(q.get("label"), str) and isinstance(q.get("fields"), list)
        and all(isinstance(f, dict) and isinstance(f.get("name"), str) for f in q["fields"])
        for q in questions)


def _question_info(questions):
    slot, required = "none", []
    standard = {"first_name", "last_name", "name", "preferred_name", "phone", "email", "resume",
                "resume_text", "location", "country", "linkedin", "linkedin_profile"}
    for q in questions:
        fields = {f["name"] for f in q["fields"]}
        label = q["label"].strip()
        if fields & {"cover_letter", "cover_letter_text"}:
            if slot != "required":
                slot = "required" if q.get("required") else "optional"
        elif (q.get("required") and label and not fields.intersection(standard)
              and not re.fullmatch(r"(?:first name|last name|full name|email|phone|resume(?:/cv)?|linkedin.*)[: *]*", label, re.I)):
            required.append(label)
    return dict(cover_letter=slot, required_questions=required)


def _greenhouse_ids(url: str, page: str, job_id: str = "") -> tuple[str, str]:
    """(board, job ID) behind a Greenhouse link or a company page that embeds its form; ("", "") when either isn't there."""
    from urllib.parse import parse_qs
    page = html.unescape(page).replace(r"\/", "/")
    parts = urlsplit(url)
    query = parse_qs(parts.query)
    token = query.get("for", [""])[0]
    jid = query.get("gh_jid", query.get("token", [""]))[0]
    host = parts.hostname or ""
    direct = (re.search(r"^/([\w-]+)/jobs/(\d+)", parts.path) if host.endswith(".greenhouse.io")
              else re.search(r"^/job-board/([\w-]+)/job/(\d+)", parts.path) if host.endswith(".careerpuck.com") else None)
    if direct:
        token, jid = direct.groups()
    for match in re.finditer(r"""greenhouse\.io/embed/job_(?:app|board)\?([^"' <>\s]+)""", page):
        params = parse_qs(match[1])
        form_id = params.get("token", [""])[0]
        if jid and form_id and jid != form_id:
            continue
        token = token or params.get("for", [""])[0]
        jid = jid or form_id
    api = re.search(r"boards-api\.greenhouse\.io/v1/boards/([\w-]+)", page)
    token = token or (api[1] if api else "")
    embedded_id = re.search(r"[?&]gh_jid=(\d+)", page)
    jid = jid or (embedded_id[1] if embedded_id else str(job_id or ""))
    if not re.fullmatch(r"[a-zA-Z0-9_-]+", token) or not re.fullmatch(r"[0-9]+", jid):
        return "", ""
    return token, jid


def greenhouse_job(url: str, page: str, http: Http) -> dict[str, Any] | None:
    """The job from Greenhouse's public API: its own job pages no longer carry JSON-LD."""
    token, jid = _greenhouse_ids(url, page)
    if not token:
        return None
    j = http.json(f"https://boards-api.greenhouse.io/v1/boards/{token}/jobs/{jid}")
    if not isinstance(j, dict) or not j.get("title") or not j.get("content"):
        return None
    return row(site="greenhouse", board=token, company=j.get("company_name") or token, title=j["title"],
               location=(j.get("location") or {}).get("name", ""), url=url, description=html_to_text(j["content"]),
               date_posted=_date(j.get("first_published") or j.get("updated_at")), ats_job_id=jid,
               requisition_id=j.get("requisition_id") or "")


def greenhouse_application(url: str, page: str, job_id: str, http: Http) -> dict:
    """Read-only probe of the public form. Questions and verification are independent; a failure leaves that part unknown."""
    app = dict(source="greenhouse", cover_letter="unknown", human_check="unknown", required_questions=[])
    page = html.unescape(page).replace(r"\/", "/")
    inline = _inline_questions(page)
    parts = urlsplit(url)
    if inline:
        app.update(_question_info(inline))
        if not (parts.hostname or "").endswith(".greenhouse.io"):
            app["hosted"] = "company"
    token, jid = _greenhouse_ids(url, page, job_id)
    if not token:
        if not inline:
            log.info("Greenhouse: no valid board or job ID")
        return app
    # Each extra probe makes one request, keeps the general throttling and never retries because of rate limits.
    options = {"retries": 0} if isinstance(http, Http) else {}
    try:
        data = http.json(f"https://boards-api.greenhouse.io/v1/boards/{token}/jobs/{jid}?questions=true", **options)
        if data.get("include_ai_disclaimer") is True:
            app["ai_disclaimer"] = True
        questions = data.get("questions")
        if _valid_questions(questions):
            app.update(_question_info(questions))
    except Exception as exc:
        log.warning("Couldn't read Greenhouse questions: %s", exc)
    if app.get("hosted") == "company":
        return app
    try:
        form = http.text(f"https://job-boards.greenhouse.io/embed/job_app?for={token}&token={jid}", **options).lower()
        checks = [name for name in ("reCAPTCHA", "hCaptcha", "Turnstile") if name.lower() in form]
        if checks:
            app.update(human_check="captcha", human_check_detail="Form contains " + " / ".join(checks))
    except Exception as exc:
        log.warning("Couldn't read the Greenhouse form: %s", exc)
    return app


def fetch_job_url(url: str, http: Http) -> dict[str, Any]:
    """One job link → one row shaped like the connectors'. Tries JSON-LD JobPosting on the page, then schema.org microdata,
    then (Greenhouse only) its public API; raises if none has the job (no guessing). Workday's cxs API often answers scripts with 429, so the job page itself is read."""
    clean = clean_job_url(url)
    refuse_job_site(clean)
    page = http.text(clean)
    ats = detect_ats(clean, page)
    posts = jobposting_ld(page)
    if posts:
        r = _row_from_ld(posts[0], Board("jsonld", url=clean, source="url"), clean)
        r["job_url"] = r["job_url_direct"] = clean if ats == "workday" else (r["job_url"] or clean)
    elif (md := microdata_posting(page)) and md["description"]:
        r = row(site=ats, board=urlsplit(clean).hostname or "", url=clean, **md)
    else:
        r = greenhouse_job(clean, page, http) if ats == "greenhouse" else None
        if r is None:
            raise ValueError(f"No job data (JSON-LD / microdata) found on the page: {clean}")
    r.update(site=ats, ats=ats, imported_from=url)
    if ats == "greenhouse":
        r["application"] = greenhouse_application(clean, page, r.get("ats_job_id", ""), http)
    if ats == "workday":
        place = _workday_place(clean)
        if place and place.split(",")[0].casefold() not in r["location"].casefold():
            r["location"] = f"{place} ({r['location']})" if r["location"] else place
    if not r["title"] or not r["company"]:
        raise ValueError(f"Job has no title or company: {clean}")
    return r


def fetch_job_urls(urls: list[str], http: Http | None = None) -> tuple[list[dict[str, Any]], list[dict[str, str]]]:
    http = http or Http(min_interval_s=1.5, retries=1)
    rows, errors = [], []
    for u in dict.fromkeys(x.strip() for x in urls if x and x.strip()):
        try:
            rows.append(fetch_job_url(u, http))
            log.info("Imported %s · %s (%s, JD %d characters)", one_line(rows[-1]["company"]), one_line(rows[-1]["title"]), rows[-1]["site"], len(rows[-1]["description"]))
        except Exception as exc:
            errors.append({"url": hide_link(u), "error": hide_link(f"{type(exc).__name__}: {exc}")})
            log.warning("Import failed %s: %s", u, exc)
    return rows, errors


def is_import(output_dir: Path, path: Path | str | None) -> bool:
    """Jobs saved by save_import are real postings, although the pipeline reads them like a sample file."""
    return path is not None and Path(path).resolve().parent == (Path(output_dir) / "imports").resolve()


def save_import(output_dir: Path, rows: list[dict[str, Any]]) -> Path:
    """Save imported jobs in the sample format (output/imports/jobs_<time>.json); the pipeline reads them as a sample."""
    from datetime import datetime
    out = Path(output_dir) / "imports" / f"jobs_{datetime.now().strftime('%Y%m%dT%H%M%S')}.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(rows, ensure_ascii=False, indent=1), encoding="utf-8")
    return out
