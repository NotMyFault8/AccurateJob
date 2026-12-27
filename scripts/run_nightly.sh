#!/bin/bash
# Called by the schedule (scripts/schedule.py). The steps and their error handling are in src/accuratejob/nightly.py.
set -euo pipefail
umask 077
cd "$(dirname "$0")/.."
mkdir -p output/logs
exec >>"output/logs/$(date +%F).log" 2>&1
echo "Start $(date)"
RUN=("$PWD/.venv/bin/python" -m accuratejob nightly)
if command -v caffeinate >/dev/null; then RUN=(caffeinate -i "${RUN[@]}"); fi     # macOS: stay awake until it is done
"${RUN[@]}" || { echo "Failed $(date)"; exit 1; }
echo "Done $(date)"
