#!/usr/bin/env bash
# esp-sdr (ESPARGOS, GPL-3.0) per l'ESP32-C6 della JC-ESP32P4-M3-DEV (logger03/04) — prova in casa, 22/12/2026.
# Solo ricezione: esp-sdr non ha codice di trasmissione. IDF al commit che esp-sdr fissa per il C6
# (firmware-targets.json), a parte: la 5.5.6 dei logger e la 6.1.1 di NoModem non si toccano.
#   bash prepara_c6.sh
set -euo pipefail

SDR_DIR="${SDR_DIR:-$HOME/esp/esp-sdr}"
SDR_URL="https://github.com/ESPARGOS/esp-sdr.git"
SDR_COMMIT="3ab3b65bb62f2d9427ee33c2c3b627427e729294"   # letto il 22/12/2026
IDF_REF="25fe69f946311abdaf9ad56591f25fedbc20ac98"      # firmware-targets.json, profilo esp32c6
IDF_DIR="${IDF_DIR:-$HOME/esp/esp-idf-sdr}"

if [ ! -d "$SDR_DIR/.git" ]; then git clone "$SDR_URL" "$SDR_DIR"; fi
git -C "$SDR_DIR" fetch --quiet origin || true
git -C "$SDR_DIR" checkout --quiet "$SDR_COMMIT"
git -C "$SDR_DIR" submodule update --init --recursive   # components/esp-dsp

if [ ! -d "$IDF_DIR/.git" ]; then
  git init -q "$IDF_DIR"
  git -C "$IDF_DIR" remote add origin https://github.com/espressif/esp-idf.git
fi
if [ "$(git -C "$IDF_DIR" rev-parse HEAD 2>/dev/null || true)" != "$IDF_REF" ]; then
  git -C "$IDF_DIR" fetch --depth 1 origin "$IDF_REF"
  git -C "$IDF_DIR" checkout --quiet FETCH_HEAD
  git -C "$IDF_DIR" submodule update --init --recursive --depth 1
fi
if [ ! -f "$IDF_DIR/.installato_esp32c6" ]; then
  (cd "$IDF_DIR" && ./install.sh esp32c6) && touch "$IDF_DIR/.installato_esp32c6"
fi

# shellcheck disable=SC1091
. "$IDF_DIR/export.sh" >/dev/null
cd "$SDR_DIR"
# Come tools/build_firmware.py di esp-sdr per il profilo esp32c6 (senza streaming: niente esp-dsp, niente sonde).
IDF_COMPONENT_MANAGER=0 idf.py -B build-c6 -DIDF_TARGET=esp32c6 -DSDKCONFIG=build-c6/sdkconfig \
  -DSDKCONFIG_DEFAULTS=sdkconfig.defaults.esp32c6 -DESP_SDR_STREAMING=OFF \
  -DRING_PROBE=OFF -DSAMPLE_RATE_PROBE=OFF -DFILTER_REGISTER_PROBE=OFF \
  -DS3_RF_PROBE=OFF -DC5_TUNE_PROBE=OFF -DS2_RF_PROBE=OFF build
echo
echo "PRONTO: $SDR_DIR/build-c6  (UART0 del C6 = JP1 pin 22 TX / pin 20 RX, 2 Mbaud)"
echo "Ora: bash flasha_c6.sh  (prima fa la copia intera della flash del C6)"
