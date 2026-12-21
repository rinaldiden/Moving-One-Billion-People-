#!/usr/bin/env bash
# Flash di NoModem cell_scan su un ESP32-S3 (BOZZA 21/12/2026, README.md accanto).
# Legge il chip PRIMA di scrivere: se non e' un ESP32-S3 (es. una JC ESP32-P4 dei logger) si ferma.
#   bash flasha.sh                 # cerca la porta da solo
#   PORTA=/dev/cu.usbmodem1101 bash flasha.sh
#   bash flasha.sh --no-monitor
set -euo pipefail

IDF_DIR="${IDF_DIR:-$HOME/esp/esp-idf-611}"
NOMODEM_DIR="${NOMODEM_DIR:-$HOME/esp/nomodem}"
BUILD="$NOMODEM_DIR/apps/cell_scan/build"
MONITOR=1
[ "${1:-}" = "--no-monitor" ] && MONITOR=0

# Decide dal testo di esptool chip_id/chip-id (v4: "Chip is ESP32-S3", v5: "Chip type: ESP32-S3").
# Separata perche' prova_guardie.sh la prova senza scheda.
chip_e_s3() {
  local out="$1"
  if printf '%s' "$out" | grep -q "ESP32-S3"; then return 0; fi
  return 1
}

if [ "${SOLO_CHIP_TEST:-}" != "" ]; then
  if chip_e_s3 "$SOLO_CHIP_TEST"; then echo "s3"; else echo "non-s3"; fi
  exit 0
fi

[ -f "$BUILD/cell_scan.bin" ] || { echo "Manca il build: prima bash prepara.sh" >&2; exit 2; }
# shellcheck disable=SC1091
. "$IDF_DIR/export.sh" >/dev/null

if [ -z "${PORTA:-}" ]; then
  # shellcheck disable=SC2012
  PORTA="$(ls /dev/cu.usbmodem* /dev/cu.wchusbserial* /dev/cu.usbserial* /dev/cu.SLAB_USBtoUART* 2>/dev/null | head -1 || true)"
fi
[ -n "$PORTA" ] || { echo "Nessuna porta USB trovata: attacca l'S3 (porta 'USB' per il nativo)." >&2; exit 2; }
echo "== porta $PORTA"

INFO="$(esptool.py --port "$PORTA" chip_id 2>&1 || esptool --port "$PORTA" chip-id 2>&1 || true)"
if ! chip_e_s3 "$INFO"; then
  echo "$INFO" | grep -iE "chip (is|type)|error" >&2 || true
  echo "STOP: su $PORTA non c'e' un ESP32-S3. NoModem gira solo sull'S3 (le JC dei logger sono ESP32-P4: non si toccano)." >&2
  exit 3
fi
echo "$INFO" | grep -iE "chip (is|type)" || true

# Senza erase: il valore del quarzo (xtal) misurato resta in NVS fra un flash e l'altro.
idf.py -C "$NOMODEM_DIR/apps/cell_scan" -B "$BUILD" -p "$PORTA" flash
if [ "$MONITOR" = 1 ]; then
  echo "== monitor (esci con Ctrl+]). Al prompt lte>: selftest, scan 1, scan, lock <MHz>, xtal"
  idf.py -C "$NOMODEM_DIR/apps/cell_scan" -B "$BUILD" -p "$PORTA" monitor
fi
