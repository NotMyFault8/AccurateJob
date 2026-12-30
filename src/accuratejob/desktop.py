"""Entry point of the standalone macOS app (built by scripts/build_app.py with PyInstaller).

The app holds Python, the dependencies and read-only starting files. Everything personal lives outside it, in
~/Library/Application Support/AccurateJob, so replacing the app with a newer version keeps your data.
"""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
from pathlib import Path


def prepare_home(home: Path, bundled: Path) -> None:
    """Create missing starting files. Your own files are never overwritten; templates and the read-only demo are refreshed."""
    home.mkdir(parents=True, exist_ok=True, mode=0o700)
    if not (home / "config/settings.yaml").exists():
        (home / "config").mkdir(exist_ok=True)
        shutil.copy(bundled / "config/settings.yaml", home / "config/settings.yaml")
    shutil.copytree(bundled / "data", home / "data", dirs_exist_ok=True)          # templates only: *.example.yaml and a README
    shutil.copytree(bundled / "samples", home / "samples", dirs_exist_ok=True)
    if not (home / ".env").exists():
        shutil.copy(bundled / ".env.example", home / ".env")
        (home / ".env").chmod(0o600)


def self_test() -> None:
    """Import everything the app loads only when needed (run by the build script)."""
    import anthropic, bs4, certifi, ollama, pypdf, reportlab.platypus, sklearn.feature_extraction.text, webview  # noqa: E401, F401
    from . import ats, builtin_server, cli, directory, discovery, pipeline, qa_import, resume_parse  # noqa: F401
    from .local_models import _child_env
    from .ui import server
    import ssl
    ssl.create_default_context(cafile=certifi.where())
    assert (server.STATIC / "index.html").is_file() and Path(certifi.where()).is_file()
    assert directory.load(), "the company directory is missing"
    llama = builtin_server.program(Path("."))
    assert llama, "the built-in model program is missing"
    subprocess.run([str(llama), "--version"], check=True, timeout=60, env=_child_env())
    print("self-test passed")


def main() -> None:
    if sys.argv[1:] == ["--self-test"]:
        return self_test()
    from .config import ROOT
    bundled = Path(sys._MEIPASS) / "starter"                      # type: ignore[attr-defined]  # set by PyInstaller
    prepare_home(ROOT, bundled)
    logs = ROOT / "output/logs"
    logs.mkdir(parents=True, exist_ok=True)
    sys.stdout = sys.stderr = open(logs / "app.log", "a", encoding="utf-8", buffering=1)
    import certifi                                                # the bundled Python has no system certificate path
    os.environ.setdefault("SSL_CERT_FILE", certifi.where())
    from .cli import main as cli
    sys.argv = [sys.argv[0], "ui", "--native", "--no-browser"]
    cli()
