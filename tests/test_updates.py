"""The note about a newer version: GitHub is asked at most once a day, only after you were told, never in the demo, and silence is the answer to every trouble."""
from __future__ import annotations

import io
import json
import re
import shutil
import threading
import urllib.error
import urllib.request
from pathlib import Path

import pytest
import yaml

from accuratejob import __version__, updates
from accuratejob.config import ROOT
from accuratejob.ui.api import ApiError, App
from accuratejob.ui.server import make_server
from accuratejob.updates import DAY, Updates, is_newer, numbers

NEW = "v99.1.0"


@pytest.fixture
def root(tmp_path: Path) -> Path:
    for name in ("config/settings.yaml", "samples/demo_settings.yaml"):
        (tmp_path / name).parent.mkdir(exist_ok=True)
        shutil.copy(ROOT / name, tmp_path / name)
    shutil.copytree(ROOT / "samples/demo_data", tmp_path / "samples/demo_data")
    return tmp_path


@pytest.fixture
def asked(monkeypatch) -> list[int]:
    return []


@pytest.fixture
def app(root, asked):
    a = App(root, probe_ollama=False)
    a.updates.ask = lambda: asked.append(1) or NEW
    yield a
    a.tasks.close()


def off(root: Path) -> bool:
    return yaml.safe_load((root / "config/settings.yaml").read_text(encoding="utf-8"))["updates"]["check"] is False


# ---------------------------------------------------------------- versions
@pytest.mark.parametrize("tag,newer", [
    ("v0.1.1", True), ("0.2", True), ("v0.10.0", True), ("v1.0.0", True), ("v0.1.0", False), ("0.1", False), ("v0.0.9", False),
    ("v0.2.0-beta", False), ("latest", False), ("", False), (None, False), (2, False), ("v٢.0", False), ("v1", False), ("v9999999.1", False),
    ("v1.0.0/../../evil", False), ("v2.0\n", False), (["v2.0"], False)])
def test_only_a_plain_higher_number_is_newer(tag, newer):
    assert is_newer(tag, "0.1.0") is newer


def test_this_version_can_be_compared():
    assert numbers(__version__) and not is_newer(__version__) and is_newer(NEW)


# ---------------------------------------------------------------- when GitHub is asked
def test_nothing_is_asked_before_you_were_told(app, asked):
    s = app.update_state()
    assert s["on"] and not s["told"] and s["newer"] is None and s["current"] == __version__
    assert app.check_updates()["newer"] is None and not asked
    app.set_updates({"on": True})
    assert app.check_updates()["newer"] == {"version": "99.1.0", "tag": NEW, "url": "https://github.com/NotMyFault8/AccurateJob/releases/tag/v99.1.0"}
    assert asked == [1]


def test_at_most_once_a_day_also_after_a_restart(tmp_path):
    now, asked = [1_000_000.0], []
    def start():
        return Updates(tmp_path / "u.json", lambda: asked.append(now[0]) or NEW, lambda: now[0], "0.1.0")
    start().accept()
    for later in (0, 1, 3600, DAY - 1):
        now[0] = 1_000_000 + later
        start().check()
        assert start().newer()                                          # known from the first answer
    assert len(asked) == 1
    now[0] = 1_000_000 + DAY
    start().check()
    assert len(asked) == 2
    now[0] = 500_000                                                     # a clock that was wrong and is put back doesn't silence it for ever
    start().check()
    start().check()
    assert len(asked) == 3


def test_two_open_pages_ask_once(tmp_path):
    asked = []
    u = Updates(tmp_path / "u.json", lambda: asked.append(1) or NEW)
    u.accept()
    pages = [threading.Thread(target=u.check) for _ in range(8)]
    for t in pages:
        t.start()
    for t in pages:
        t.join()
    assert asked == [1]


def http_error(code: int) -> urllib.error.HTTPError:
    return urllib.error.HTTPError(updates.LATEST, code, "no", {}, io.BytesIO(b""))


@pytest.mark.parametrize("trouble", [urllib.error.URLError("no internet"), TimeoutError(), http_error(403), http_error(404), http_error(500), http_error(302), ValueError("odd"), KeyError("tag_name")])
def test_trouble_is_silent_and_counts_as_the_try_of_the_day(tmp_path, trouble, caplog):
    tries = []
    def ask():
        tries.append(1)
        raise trouble
    u = Updates(tmp_path / "u.json", ask)
    u.accept()
    u.check()
    u.check()
    assert tries == [1] and u.newer() is None and not caplog.records


def test_a_release_that_was_taken_back_is_no_longer_named_but_being_offline_changes_nothing(tmp_path):
    now, answer = [1e6], [NEW]
    def ask():
        if isinstance(answer[0], Exception):
            raise answer[0]
        return answer[0]
    u = Updates(tmp_path / "u.json", ask, lambda: now[0], "0.1.0")
    u.accept()
    u.check()
    for trouble, named in ((urllib.error.URLError("offline"), True), (http_error(404), False)):
        now[0], answer[0] = now[0] + DAY, trouble
        u.check()
        assert bool(u.newer()) is named


def test_when_the_try_cant_be_noted_nothing_is_asked(tmp_path):
    asked = []
    (tmp_path / "state").write_text("a file where the folder should be")
    u = Updates(tmp_path / "state" / "u.json", lambda: asked.append(1) or NEW)
    u._read = lambda: {"told": True}
    u.check()
    assert not asked


@pytest.mark.parametrize("text", ["", "[]", "{", "null", '{"told": "yes"}', '{"told": 1}', "[" * 5000])
def test_a_damaged_note_means_you_are_told_again(tmp_path, text):
    asked = []
    (tmp_path / "u.json").write_text(text)
    u = Updates(tmp_path / "u.json", lambda: asked.append(1) or NEW)
    u.check()
    assert not u.told() and not asked and u.newer() is None


# ---------------------------------------------------------------- the setting
def test_turning_it_off_in_the_first_note_asks_nothing(app, root, asked):
    r = app.set_updates({"on": False})
    assert off(root) and not r["on"] and r["backup"]
    assert app.check_updates()["newer"] is None and not asked
    before, after = (ROOT / "config/settings.yaml").read_text(encoding="utf-8").splitlines(), (root / "config/settings.yaml").read_text(encoding="utf-8").splitlines()
    assert sum(a != b for a, b in zip(before, after)) == 1 and len(before) == len(after)          # one value; every comment stays


def test_off_hides_what_was_found_and_on_shows_it_again(app, asked):
    app.set_updates({"on": True})
    assert app.check_updates()["newer"]
    assert app.set_updates({"on": False})["newer"] is None and app.check_updates()["newer"] is None
    assert app.set_updates({"on": True})["newer"] and asked == [1]


def test_settings_from_before_this_version_get_the_note_and_can_turn_it_off(app, root):
    path = root / "config/settings.yaml"
    path.write_text(re.sub(r"(?m)^updates:\n.*\n", "", path.read_text(encoding="utf-8")), encoding="utf-8")
    assert app.update_state()["on"] and not app.update_state()["told"]
    app.set_updates({"on": False})
    assert off(root) and not app.update_state()["on"]


@pytest.mark.parametrize("value", ["false", "off", "no", '"false"', "0", "maybe"])
def test_anything_but_true_means_off(app, root, asked, value):
    path = root / "config/settings.yaml"
    path.write_text(re.sub(r"(?m)^  check: true", f"  check: {value}", path.read_text(encoding="utf-8")), encoding="utf-8")
    app.updates.accept()
    assert not app.check_updates()["on"] and not asked


def test_a_hidden_version_stays_hidden_until_the_next(app):
    app.set_updates({"on": True})
    app.check_updates()
    assert app.set_updates({"hide": NEW})["newer"] is None and app.check_updates()["newer"] is None
    app.updates._write(latest="v99.2.0")
    assert app.update_state()["newer"]["version"] == "99.2.0"


@pytest.mark.parametrize("body", [{}, {"on": "false"}, {"on": 1}, {"on": None}])
def test_a_wrong_request_changes_nothing(app, root, body):
    with pytest.raises(ApiError):
        app.set_updates(body)
    assert not off(root) and not app.updates.told()


def test_the_demo_never_asks(root, asked):
    a = App(root, "demo", probe_ollama=False)
    a.updates.ask = lambda: asked.append(1) or NEW
    a.updates.accept()
    assert a.check_updates() == {"on": False, "told": True, "current": __version__, "readonly": True, "newer": None} and not asked
    with pytest.raises(ApiError):
        a.set_updates({"on": True})
    a.tasks.close()


# ---------------------------------------------------------------- the request itself
class Answer(io.BytesIO):
    status = 200


def test_what_is_sent_and_what_is_believed(monkeypatch):
    seen = []
    def answer(raw):
        def open_(self, req, data=None, timeout=None):
            seen.append((req, timeout))
            return Answer(raw)
        monkeypatch.setattr(urllib.request.OpenerDirector, "open", open_)
        return updates.ask_github()
    # the page to open is never taken from the answer
    assert answer(json.dumps({"tag_name": NEW, "html_url": "https://evil.example/x", "body": "x" * 200_000}).encode()) == NEW
    req, timeout = seen[0]
    assert req.full_url == "https://api.github.com/repos/NotMyFault8/AccurateJob/releases/latest" and req.get_method() == "GET" and req.data is None
    assert req.headers == {"User-agent": f"accuratejob/{__version__} (personal job search)", "Accept": "application/vnd.github+json"} and timeout <= 10
    for raw in (b"", b"[]", b"{}", b"<html>", b'{"tag_name": "nightly"}', b'{"tag_name": null}', b'{"tag_name": "v2.0", "x": "' + b"y" * updates.MAX_BYTES + b'"}'):
        with pytest.raises(Exception):
            answer(raw)


def test_a_redirect_is_not_followed():
    assert updates._NoRedirect().redirect_request(None, None, 301, "", {}, "https://elsewhere.example") is None


def test_only_the_page_you_open_asks(root, monkeypatch):
    """Starting the server, a run or the command line doesn't: the interface calls the check itself, with the token."""
    monkeypatch.setattr(updates, "ask_github", lambda: pytest.fail("asked"))
    users = [p.name for p in (ROOT / "src").rglob("*.py") if re.search(r"check_updates|updates\.check\(|ask_github", p.read_text(encoding="utf-8"))]
    assert sorted(users) == ["api.py", "server.py", "updates.py"]
    a = App(root, probe_ollama=False)
    a.updates.ask = lambda: pytest.fail("asked")
    server, token = make_server(a, 0)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    url = f"http://127.0.0.1:{server.server_address[1]}/api/updates"
    try:
        with pytest.raises(urllib.error.HTTPError) as e:
            urllib.request.urlopen(urllib.request.Request(url + "/check", data=b"{}"))
        assert e.value.code == 403
        req = urllib.request.Request(url + "/check", data=b"{}", headers={"X-AccurateJob-Token": token})
        assert json.load(urllib.request.urlopen(req))["told"] is False
    finally:
        server.shutdown()
        server.server_close()
        a.tasks.close()
