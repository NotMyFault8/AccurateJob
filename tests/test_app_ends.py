"""Ending the app also ends what it started, although its window never gives control back to Python (found on a real Mac, AJ-073)."""
import signal
import subprocess
import sys
import time

import pytest

# The main thread takes no notice of the signal, as when it is inside macOS's event loop
CODE = """
import subprocess, sys, time
from accuratejob.ui.server import _clean_up_when_the_app_ends
child = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(60)"])
def clean_up():
    child.terminate(); child.wait(5); print("cleaned", flush=True)
_clean_up_when_the_app_ends(clean_up)
print("ready", flush=True)
while True:
    time.sleep(1)
"""


@pytest.mark.skipif(sys.platform == "win32", reason="signals work differently on Windows")
def test_a_signal_ends_the_app_and_what_it_started():
    p = subprocess.Popen([sys.executable, "-c", CODE], stdout=subprocess.PIPE, text=True)
    try:
        assert p.stdout.readline() == "ready\n"
        start = time.monotonic()
        p.send_signal(signal.SIGTERM)
        assert p.stdout.readline() == "cleaned\n" and p.wait(10) == 0 and time.monotonic() - start < 10
    finally:
        p.kill()
