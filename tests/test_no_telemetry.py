"""Nothing here counts, measures or reports what you do. How often a release was downloaded is counted by GitHub itself, without this program's help."""
from __future__ import annotations

import re
import tomllib

from accuratejob.config import ROOT

SRC = ROOT / "src/accuratejob"
# Every file that can open a connection, and what for. A new one has to be put here, and in docs/network.md
REACHES_OUT = {
    "builtin_models.py": "Hugging Face or ModelScope, for the model you choose", "builtin_server.py": "the built-in model on this computer",
    "ats.py": "job boards, links you paste, GitHub READMEs", "llm.py": "your model program on this computer, Claude or OpenAI with your key",
    "local_models.py": "installing Ollama, model programs on this computer", "ollama_api.py": "Ollama on this computer", "updates.py": "GitHub, for a newer version"}
SERVES = {"ui/server.py"}                                                # listens on 127.0.0.1 and opens your browser
REPORTERS = re.compile(r"sentry|posthog|mixpanel|amplitude|segment|datadog|ddtrace|bugsnag|rollbar|newrelic|scarf|plausible|matomo|statsd|wandb|mlflow|"
                       r"google-analytics|opentelemetry-(?:sdk|exporter|instrumentation)", re.I)


def test_only_these_files_can_open_a_connection():
    opens = re.compile(r"^\s*(?:from|import) (?:urllib\.request|http\.client|socket|requests|httpx|aiohttp|urllib3|websockets?|smtplib|ftplib|anthropic|openai)\b", re.M)
    found = {str(p.relative_to(SRC)) for p in SRC.rglob("*.py") if opens.search(p.read_text(encoding="utf-8"))}
    # imported only in the self-test of the app, which asks nobody, or to look at the kind of an error
    assert found - {"desktop.py"} - SERVES <= set(REACHES_OUT), found


def test_no_package_that_reports_is_installed():
    names = {p["name"] for p in tomllib.loads((ROOT / "uv.lock").read_text(encoding="utf-8"))["package"]}
    assert len(names) > 30 and not {n for n in names if REPORTERS.search(n)}


def test_the_interface_talks_to_its_own_server_only():
    server = (SRC / "ui/server.py").read_text(encoding="utf-8")
    assert "default-src 'self'; script-src 'self'" in server and "connect-src 'self'" in server
    for path in (SRC / "ui/static").iterdir():
        text = path.read_text(encoding="utf-8")
        assert not re.search(r"sendBeacon|XMLHttpRequest|WebSocket|EventSource|gtag\(|<iframe", text), path.name
        assert not re.search(r"""(?:src|@import)\s*=?\s*["'(]*(?:https?:)?//""", text), path.name
    app = (SRC / "ui/static/app.js").read_text(encoding="utf-8")
    assert len(re.findall(r"\bfetch\(", app)) == 1                       # api(), which every page uses with paths of this server
    assert "const url = `/api/jobs/" in app and all(p.startswith(("/api/", "${url}/")) for p in re.findall(r"""\bapi\(\s*[`"']([^`"']*)""", app))
