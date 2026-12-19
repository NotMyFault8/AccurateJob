#!/bin/zsh
# 双击打开 AccurateJob 界面（macOS）。关闭这个终端窗口即退出界面，界面启动的 Ollama 也会一起停止。
cd "$(dirname "$0")/.." || exit 1
if [[ ! -x .venv/bin/accuratejob ]]; then
  echo "没有找到 .venv：先在项目目录执行 python3.12 -m venv .venv && .venv/bin/pip install -e '.[dev,scrape,ui]'"
  read -k 1
  exit 1
fi
if .venv/bin/python -c "import webview" 2>/dev/null; then
  exec .venv/bin/accuratejob ui --native "$@"
else
  exec .venv/bin/accuratejob ui "$@"
fi
