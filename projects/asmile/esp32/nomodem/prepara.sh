#!/usr/bin/env bash
# NoModem cell_scan (SOLO ricezione) per ESP32-S3 — prova in casa (BOZZA 21/12/2026, README.md accanto).
# Installa ESP-IDF v6.1.1 a parte (la 5.5.6 dei logger non si tocca), scarica NoModem al commit letto il 21/12
# e costruisce apps/cell_scan per esp32s3. Altre app (lte_sockets = trasmette) non si costruiscono.
#   bash prepara.sh           # scheda con USB nativo dell'S3
#   bash prepara.sh --uart    # scheda con solo USB-UART (CH343/CP2102): console su UART0
set -euo pipefail

IDF_VER="v6.1.1"
IDF_DIR="${IDF_DIR:-$HOME/esp/esp-idf-611}"
NOMODEM_DIR="${NOMODEM_DIR:-$HOME/esp/nomodem}"
NOMODEM_URL="https://github.com/jonathanmuller/NoModem.git"
NOMODEM_COMMIT="bb4ea1a8d78eba3a3cdfe6961d2f8ae5a4105c3e"
APP="cell_scan"
UART=0
SOLO_GUARDIE=0

for a in "$@"; do
  case "$a" in
    --uart) UART=1 ;;
    --solo-guardie) SOLO_GUARDIE=1 ;;   # per prova_guardie.sh: controlla e esce, niente rete
    --app=*) APP="${a#--app=}" ;;
    *) echo "argomento sconosciuto: $a" >&2; exit 2 ;;
  esac
done

# --- guardie: prima di tutto, prima di rete e build ---
if [ "$APP" != "cell_scan" ]; then
  echo "STOP: si costruisce solo apps/cell_scan (ricezione). '$APP' no: in casa niente trasmissione." >&2
  exit 3
fi
if [ -n "${LTE_SOCKETS_LAB:-}" ]; then
  echo "STOP: LTE_SOCKETS_LAB e' impostata (abilita la trasmissione). Toglila: in casa non si trasmette." >&2
  exit 3
fi
if [ "$SOLO_GUARDIE" = 1 ]; then echo "guardie ok"; exit 0; fi

# --- ESP-IDF v6.1.1, separata ---
if [ ! -f "$IDF_DIR/export.sh" ]; then
  echo "== ESP-IDF $IDF_VER in $IDF_DIR"
  git clone -b "$IDF_VER" --recursive --depth 1 --shallow-submodules https://github.com/espressif/esp-idf.git "$IDF_DIR"
fi
if [ ! -f "$IDF_DIR/.installato_esp32s3" ]; then
  (cd "$IDF_DIR" && ./install.sh esp32s3) && touch "$IDF_DIR/.installato_esp32s3"
fi

# --- NoModem al commit fissato ---
if [ ! -d "$NOMODEM_DIR/.git" ]; then
  git clone "$NOMODEM_URL" "$NOMODEM_DIR"
fi
git -C "$NOMODEM_DIR" fetch --quiet origin "$NOMODEM_COMMIT" 2>/dev/null || git -C "$NOMODEM_DIR" fetch --quiet origin
git -C "$NOMODEM_DIR" checkout --quiet "$NOMODEM_COMMIT"
echo "== NoModem $(git -C "$NOMODEM_DIR" log -1 --format='%h %cd')"

# --- build (il controllo no_tx.cmake di NoModem gira da se' dopo il link) ---
# shellcheck disable=SC1091
. "$IDF_DIR/export.sh" >/dev/null
cd "$NOMODEM_DIR/apps/cell_scan"
rm -rf build sdkconfig   # set-target rifa lo sdkconfig: cosi' --uart prende davvero
if [ "$UART" = 1 ]; then
  idf.py -B build -D CONSOLE_UART=1 set-target esp32s3
else
  idf.py -B build set-target esp32s3
fi
idf.py -B build build
echo "$UART" > build/.console_uart
echo
echo "PRONTO: $NOMODEM_DIR/apps/cell_scan/build/cell_scan.bin  (console: $([ "$UART" = 1 ] && echo UART0 115200 || echo USB nativo))"
echo "Ora: bash flasha.sh"
