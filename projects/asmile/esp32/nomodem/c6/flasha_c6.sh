#!/usr/bin/env bash
# esp-sdr sul C6 della JC (logger03/04): PRIMA copia intera della flash del C6 (il suo esp_hosted), poi il flash.
# Senza copia buona non si scrive. Tornare indietro: bash ripristina_c6.sh. README.md accanto, 22/12/2026.
# Il C6 si entra in boot a mano dal pettine JP1: pin 24 (C6_IO9) a GND, tocca pin 26 (C6_CHIP_PU) a GND e stacca.
#   PORTA=/dev/cu.usbserial-XXXX bash flasha_c6.sh
set -euo pipefail

IDF_DIR="${IDF_DIR:-$HOME/esp/esp-idf-sdr}"
SDR_DIR="${SDR_DIR:-$HOME/esp/esp-sdr}"
BUILD="$SDR_DIR/build-c6"
COPIE="${COPIE:-$HOME/esp/c6_copie}"

# Decide dal testo di esptool (v4 "Chip is ESP32-C6", v5 "Chip type: ESP32-C6"); prova_c6.sh la prova senza scheda.
chip_e_c6() { printf '%s' "$1" | grep -qE "Chip (is|type):? +ESP32-C6"; }
if [ "${SOLO_CHIP_TEST:-}" != "" ]; then chip_e_c6 "$SOLO_CHIP_TEST" && echo c6 || echo non-c6; exit 0; fi

[ -f "$BUILD/flash_args" ] || { echo "Manca il build: prima bash prepara_c6.sh" >&2; exit 2; }
[ -n "${PORTA:-}" ] || { echo "Serve PORTA= (l'adattatore USB-UART sui pin 20/22, NON il CH340 della JC che parla col P4)" >&2; exit 2; }
# shellcheck disable=SC1091
. "$IDF_DIR/export.sh" >/dev/null
ET=(python -m esptool --chip esp32c6 --port "$PORTA" --before no_reset --after no_reset)

INFO="$("${ET[@]}" flash_id 2>&1 || true)"
if ! chip_e_c6 "$INFO"; then
  echo "$INFO" | grep -iE "chip (is|type)|error|failed" >&2 || true
  echo "STOP: su $PORTA non risponde un ESP32-C6 in boot. Pin 24 a GND + tocco del pin 26? (Se dice ESP32-P4 e' la porta sbagliata.)" >&2
  exit 3
fi
MAC="$(printf '%s' "$INFO" | grep -m1 -oE "([0-9a-f]{2}:){5}[0-9a-f]{2}" | tr -d :)"
MB="$(printf '%s' "$INFO" | grep -m1 -oE "flash size: *[0-9]+MB" | grep -oE "[0-9]+")"
[ -n "$MAC" ] && [ -n "$MB" ] || { echo "STOP: non leggo MAC o dimensione flash" >&2; echo "$INFO" >&2; exit 3; }
BYTES=$((MB * 1024 * 1024))
COPIA="$COPIE/c6_${MAC}_${MB}MB.bin"
echo "== C6 $MAC, flash ${MB} MB"

mkdir -p "$COPIE"
if [ ! -f "$COPIA" ]; then
  echo "== copia della flash del C6 in $COPIA (qualche minuto)"
  "${ET[@]}" -b 921600 read_flash 0 "$BYTES" "$COPIA.tmp"
  "${ET[@]}" -b 921600 verify_flash 0 "$COPIA.tmp"
  mv "$COPIA.tmp" "$COPIA"
fi
[ "$(stat -f %z "$COPIA")" = "$BYTES" ] || { echo "STOP: la copia $COPIA non e' intera. Cancellala e rilancia." >&2; exit 3; }
shasum -a 256 "$COPIA" | tee "$COPIA.sha256"

echo "== flash esp-sdr"
(cd "$BUILD" && "${ET[@]}" -b 921600 write_flash @flash_args)
echo
echo "FATTO. Stacca il pin 24 da GND, tocca il pin 26 a GND (riavvio), poi:"
echo "  ~/esp/lte-venv/bin/python lte_c6.py --porta $PORTA --banda 1"
echo "Il logger senza esp_hosted non ha Wi-Fi/BLE: finita la prova, bash ripristina_c6.sh"
