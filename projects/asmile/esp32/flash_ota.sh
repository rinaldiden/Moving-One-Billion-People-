#!/usr/bin/env bash
# Flash dell'ESP32 via WiFi (OTA) — nessun cavo USB.
# Requisiti sul PC: arduino-cli + core esp32 + python3, stessa rete WiFi dell'ESP32, esp32_wifi/secrets.h (locale, fuori da git).
# Uso:  ./flash_ota.sh [IP]      (default: esp32.local)
set -e

IP="${1:-esp32.local}"
FQBN="esp32:esp32:esp32"
SKETCH="$(cd "$(dirname "$0")" && pwd)/esp32_wifi"
# sicurezza (Daniele 03/12, repo pubblico): password OTA dal Portachiavi del Mac, segreti dello sketch in secrets.h (locale)
OTA_PASS="${OTA_PASS:-$(security find-generic-password -s asmile-esp32-ota -w)}" || { echo "STOP: manca la voce asmile-esp32-ota nel Portachiavi"; exit 1; }
[ -f "$SKETCH/secrets.h" ] || { echo "STOP: manca $SKETCH/secrets.h (modello: secrets.h.example)"; exit 1; }

echo ">> compilo $SKETCH"
arduino-cli compile --fqbn "$FQBN" "$SKETCH"

echo ">> flash OTA su $IP"
arduino-cli upload -p "$IP" --fqbn "$FQBN" \
  --upload-field password="$OTA_PASS" "$SKETCH"

echo ">> fatto. Verifico:"
sleep 6
curl -s -m 5 "http://$IP/" | grep -oE "ESP32 online|Uptime[^<]*" || echo "(web non ancora su, riprova tra qualche secondo)"
