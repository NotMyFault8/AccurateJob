#!/bin/bash
set -euo pipefail
umask 077
cd "$(dirname "$0")/.."
mkdir -p output/logs
exec >>"output/logs/$(date +%F).log" 2>&1
echo "Start $(date)"
PY="$PWD/.venv/bin/python"
for file in profile answer_bank story_bank; do
  if [[ ! -s data/$file.yaml ]]; then echo "Waiting for data/$file.yaml"; exit 0; fi
done
"$PY" - <<'PY'
from accuratejob.config import load_settings, load_personal
from accuratejob.tailoring.retrieval import original
p = load_personal(load_settings())
if p.profile.get("basics",{}).get("first_name","") in ("", "YOUR_FIRST_NAME") or not any(map(original,p.answers)):
    raise SystemExit("Complete profile and write at least one original answer")
PY
if ! curl -fsS --max-time 3 http://localhost:11434/api/tags >/dev/null 2>&1; then
  LLAMA_ARG_DEVICE=none HOME="$PWD/.runtime" OLLAMA_MODELS="$PWD/.runtime/models" OLLAMA_NO_CLOUD=1 \
  .runtime/ollama serve &
  server=$!
  trap 'kill "$server" 2>/dev/null || true' EXIT
  for i in {1..30}; do
    if curl -fsS --max-time 2 http://localhost:11434/api/tags >/dev/null 2>&1; then break; fi
    sleep 1
  done
fi
"$PY" -m accuratejob verify-ollama
"$PY" -m accuratejob style build --require-ollama
"$PY" optimize/dspy_tune.py
caffeinate -i "$PY" -m accuratejob run --require-ollama
echo "Done $(date)"
