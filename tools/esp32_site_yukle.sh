#!/usr/bin/env bash
# Web arayüzünü (web-arayuzu/) ESP32'nin dosya sistemine (LittleFS) yükler.
# Araç açılınca http://<araç adresi>/ bu siteyi gösterir. Canlı sürüş (kamera + model) için
# laptopta yine `python web_server.py` gerekir; aracın üstündeki site simülasyon ve tanıtım içindir.
#
# Kullanım:  bash tools/esp32_site_yukle.sh                (port otomatik bulunur)
#            bash tools/esp32_site_yukle.sh /dev/cu.usbserial-0001
#            FIRMWARE=1 bash tools/esp32_site_yukle.sh     (önce araç yazılımını da yükler)
set -euo pipefail
shopt -s nullglob

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
PKG="$HOME/Library/Arduino15/packages/esp32/tools"
MKFS="$(ls -d "$PKG"/mklittlefs/*/mklittlefs | tail -1)"
ESPTOOL="$(ls -d "$PKG"/esptool_py/*/esptool | tail -1)"
CLI="${ARDUINO_CLI:-/Applications/Arduino IDE.app/Contents/Resources/app/lib/backend/resources/arduino-cli}"
# Varsayılan bölüm tablosu (Default 4MB with spiffs): dosya sistemi 0x290000, 0x160000 bayt
FS_OFFSET=0x290000
FS_SIZE=0x160000

[ -x "$MKFS" ] && [ -x "$ESPTOOL" ] || { echo "mklittlefs / esptool bulunamadı (Arduino IDE'de ESP32 çekirdeği kurulu olmalı)."; exit 1; }

PORT="${1:-}"
if [ -z "$PORT" ]; then
  ports=(/dev/cu.usbserial* /dev/cu.SLAB* /dev/cu.wchusbserial* /dev/cu.usbmodem*)
  PORT="${ports[0]:-}"
fi
[ -n "$PORT" ] || { echo "ESP32 portu yok. Kartı VERİ taşıyan bir USB kabloyla laptopa takın."; exit 1; }
echo ">> Port: $PORT"

if [ "${FIRMWARE:-0}" = "1" ]; then
  echo ">> Araç yazılımı derleniyor ve yükleniyor..."
  "$CLI" compile --fqbn esp32:esp32:esp32 "$ROOT/firmware/handpilot_esp32"
  "$CLI" upload --fqbn esp32:esp32:esp32 -p "$PORT" "$ROOT/firmware/handpilot_esp32"
  sleep 2
fi

# Yalnızca sitenin dosyaları (README, başlatma betikleri, editör ayarları hariç)
STAGE="$(mktemp -d)"
trap 'rm -rf "$STAGE"' EXIT
rsync -a --exclude '.vscode' --exclude 'README.md' --exclude 'baslat.*' --exclude '.DS_Store' \
  "$ROOT/web-arayuzu/" "$STAGE/site/"
echo ">> Site boyutu: $(du -sh "$STAGE/site" | cut -f1)"

"$MKFS" -c "$STAGE/site" -b 4096 -p 256 -s $FS_SIZE "$STAGE/fs.bin" >/dev/null
echo ">> Dosya sistemi yükleniyor ($FS_OFFSET)..."
"$ESPTOOL" --chip esp32 --port "$PORT" --baud 921600 write-flash $FS_OFFSET "$STAGE/fs.bin"
echo ">> Bitti. Araç yeniden başlıyor; tarayıcıda aracın adresini açın (ör. http://handpilot.local)."
