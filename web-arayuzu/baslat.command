#!/bin/zsh
ROOT="$(cd -- "$(dirname -- "$0")/.." && pwd)"
cd -- "$ROOT"
if [ -x "$ROOT/.venv/bin/python" ]; then
  echo "HandPilot-Car Canli Surus: http://localhost:4173/#live"
  echo "Durdurmak icin Control + C tuslarina basin."
  exec "$ROOT/.venv/bin/python" "$ROOT/web_server.py"
else
  cd -- "$ROOT/web-arayuzu"
  echo "HandPilot Car (statik): http://localhost:4173"
  echo "Durdurmak icin Control + C tuslarina basin."
  exec python3 -m http.server 4173
fi
