"""Install a launch agent in the current GUI session, or persist it on login."""
import argparse
import os
from pathlib import Path
import plistlib
import subprocess
import sys

root = Path(__file__).resolve().parents[1]
parser = argparse.ArgumentParser()
parser.add_argument("action", choices=["prepare","session","install","remove"])
args = parser.parse_args()
if sys.platform != "darwin":
    script = root / "scripts/run_nightly.sh"
    raise SystemExit(f"This installs a macOS launch agent. On Linux, add this line with crontab -e (and delete it to stop):\n"
                     f"17 2 * * * /bin/bash '{script}'")
label = "com.accuratejob.nightly"
domain = f"gui/{os.getuid()}"
target = f"{domain}/{label}"
persistent = Path.home() / "Library/LaunchAgents" / (label + ".plist")
path = persistent if args.action == "install" else root / "scripts" / (label + ".plist")
script = str(root / "scripts/run_nightly.sh")
if args.action == "remove":
    info = subprocess.run(["launchctl","print",target], capture_output=True, text=True)
    if not info.returncode:
        if script not in info.stdout:
            raise SystemExit("Different job owns label")
        subprocess.run(["launchctl","bootout",target],check=True)
    if persistent.exists() and script in plistlib.loads(persistent.read_bytes())["ProgramArguments"]:
        persistent.unlink()
else:
    (root / "output/logs").mkdir(parents=True,exist_ok=True)
    path.parent.mkdir(parents=True,exist_ok=True)
    if path == persistent and path.exists() and script not in plistlib.loads(path.read_bytes())["ProgramArguments"]:
        raise SystemExit("Existing launch agent belongs to another project")
    path.write_bytes(plistlib.dumps(dict(Label=label,ProgramArguments=["/bin/bash",script],
        WorkingDirectory=str(root),StartCalendarInterval=dict(Hour=2,Minute=17),
        StandardErrorPath=str(root/"output/logs/launchd.err"))))
    if args.action != "prepare":
        subprocess.run(["launchctl","bootstrap",domain,str(path)],check=True)
