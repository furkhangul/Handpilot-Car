#!/usr/bin/env bash
# Canlı sürüş sunucusunu başlatır ve çökerse 2 sn sonra yeniden başlatır.
# Kablo takılıp çıkarılabilir, sunucu aracı kendisi yeniden bulur. Durdurmak için Ctrl+C.
#   bash tools/web_baslat.sh            -> http://localhost:4173/#live
cd "$(dirname "$0")/.."
PY=".venv/bin/python"; [ -x "$PY" ] || PY="python3"
trap 'exit 0' INT TERM
while true; do
  "$PY" web_server.py --port "${PORT:-4173}"
  echo ">> Sunucu durdu, 2 sn sonra yeniden başlıyor (Ctrl+C ile çık)"; sleep 2
done
