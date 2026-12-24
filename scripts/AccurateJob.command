#!/bin/zsh
# Double-click to open the AccurateJob interface (macOS). Closing this terminal window quits it and the Ollama it started.
cd "$(dirname "$0")/.." || exit 1
if [[ ! -x .venv/bin/accuratejob ]]; then
  echo "No .venv found. In the project folder run: python3.12 -m venv .venv && .venv/bin/pip install -e '.[dev,scrape,ui,cloud]'"
  read -k 1
  exit 1
fi
if .venv/bin/python -c "import webview" 2>/dev/null; then
  exec .venv/bin/accuratejob ui --native "$@"
else
  exec .venv/bin/accuratejob ui "$@"
fi
