#!/usr/bin/env bash
# Rimette sul C6 della JC la copia fatta da flasha_c6.sh (esp_hosted di prima, byte per byte). 22/12/2026.
# C6 in boot come per il flash: pin 24 a GND, tocco del pin 26.
#   PORTA=/dev/cu.usbserial-XXXX bash ripristina_c6.sh
set -euo pipefail
IDF_DIR="${IDF_DIR:-$HOME/esp/esp-idf-sdr}"
COPIE="${COPIE:-$HOME/esp/c6_copie}"
[ -n "${PORTA:-}" ] || { echo "Serve PORTA=" >&2; exit 2; }
# shellcheck disable=SC1091
. "$IDF_DIR/export.sh" >/dev/null
ET=(python -m esptool --chip esp32c6 --port "$PORTA" --before no_reset --after no_reset)
INFO="$("${ET[@]}" flash_id 2>&1 || true)"
MAC="$(printf '%s' "$INFO" | grep -m1 -oE "([0-9a-f]{2}:){5}[0-9a-f]{2}" | tr -d :)"
[ -n "$MAC" ] || { echo "STOP: nessun C6 in boot su $PORTA" >&2; exit 3; }
COPIA="$(ls "$COPIE"/c6_"${MAC}"_*MB.bin 2>/dev/null | head -1 || true)"
[ -n "$COPIA" ] || { echo "STOP: nessuna copia per il C6 $MAC in $COPIE" >&2; exit 3; }
shasum -a 256 -c "$COPIA.sha256"
"${ET[@]}" -b 921600 write_flash 0 "$COPIA"
"${ET[@]}" -b 921600 verify_flash 0 "$COPIA"
echo "FATTO: C6 $MAC come prima. Stacca il pin 24, tocca il pin 26 (o riavvia la JC): Wi-Fi e BLE del logger tornano."
