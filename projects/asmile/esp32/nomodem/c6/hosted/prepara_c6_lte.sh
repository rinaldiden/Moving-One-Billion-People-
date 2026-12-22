#!/usr/bin/env bash
# Firmware del C6 della JC = esp_hosted 2.13.1 (il Wi-Fi/BLE del logger, come oggi) + esp-sdr dentro (solo ricezione).
# Il P4 lo installa con POST /c6_ota come ogni aggiornamento del C6; il P4 chiede la scansione LTE sul canale peer data.
# IDF 5.5.6 (quella dei logger); esp-sdr al commit di prepara_c6.sh (~/esp/esp-sdr). 22/12/2026.
#   bash prepara_c6_lte.sh
set -euo pipefail
QUI="$(cd "$(dirname "$0")" && pwd)"
IDF_DIR="${IDF_DIR:-$HOME/esp/esp-idf-556}"
BASE="${BASE:-$HOME/esp/l02_rete/slave}"          # il progetto slave 2.13.1 che gira oggi sui C6 (slave.sh)
DEST="${DEST:-$HOME/esp/c6_lte/slave}"
SDR_COMMIT="3ab3b65bb62f2d9427ee33c2c3b627427e729294"

[ "$(git -C "$HOME/esp/esp-sdr" rev-parse HEAD)" = "$SDR_COMMIT" ] || { echo "esp-sdr non al commit fissato: bash prepara_c6.sh" >&2; exit 2; }
[ -d "$BASE/main" ] || { echo "manca $BASE (slave esp_hosted 2.13.1)" >&2; exit 2; }

mkdir -p "$DEST"
rsync -a --delete --exclude build --exclude sdkconfig --exclude sdkconfig.old "$BASE/" "$DEST/"
# app_main: dopo esp_hosted_coprocessor_init() parte anche il servizio di esp-sdr
python3 - "$DEST/main/esp_hosted_coprocessor.c" <<'PY'
import sys, pathlib
p = pathlib.Path(sys.argv[1]); s = p.read_text()
marca = "\tesp_hosted_coprocessor_init();\n"
if s.count(marca) != 1: sys.exit("app_main dello slave cambiato: non so dove agganciare esp-sdr")
s = s.replace(marca, marca + "\t/* esp-sdr dentro (asmile c6/hosted): scansione LTE chiesta dal P4 sul canale peer data */\n"
              "\tESP_ERROR_CHECK(esp_sdr_hosted_start(esp_hosted_register_custom_callback, esp_hosted_send_custom_data));\n")
s = s.replace('#include "esp_hosted_coprocessor.h"\n', '#include "esp_hosted_coprocessor.h"\n#include "esp_sdr_hosted.h"\n#include "esp_hosted_peer_data.h"\n', 1)
p.write_text(s)
PY
grep -q esp_sdr_hosted_start "$DEST/main/esp_hosted_coprocessor.c"
# main dello slave usa register_component() senza REQUIRES: il componente si aggancia a mano
cat >> "$DEST/main/CMakeLists.txt" <<'CM'

# asmile c6/hosted: esp-sdr dentro esp_hosted
idf_component_get_property(esp_sdr_hosted_lib esp_sdr_hosted COMPONENT_LIB)
target_link_libraries(${COMPONENT_LIB} PRIVATE ${esp_sdr_hosted_lib})
CM
# il componente sta nel repo; lo slave lo trova come componente in più
python3 - "$DEST/CMakeLists.txt" "$QUI" <<'PY'
import sys, pathlib
p = pathlib.Path(sys.argv[1]); s = p.read_text()
riga = f'set(EXTRA_COMPONENT_DIRS "{sys.argv[2]}")\n'
if "EXTRA_COMPONENT_DIRS" not in s:
    s = s.replace("include($ENV{IDF_PATH}/tools/cmake/project.cmake)", riga + "include($ENV{IDF_PATH}/tools/cmake/project.cmake)", 1)
if riga not in s: sys.exit("CMakeLists dello slave: EXTRA_COMPONENT_DIRS non messo")
# lo slave costruisce solo i componenti elencati in COMPONENTS
if "set(COMPONENTS esp_sdr_hosted " not in s:
    if s.count("set(COMPONENTS ") != 1: sys.exit("CMakeLists dello slave: COMPONENTS cambiato")
    s = s.replace("set(COMPONENTS ", "set(COMPONENTS esp_sdr_hosted ", 1)
p.write_text(s)
PY
python3 - "$BASE/sdkconfig" "$QUI/sdkconfig.lte" "$DEST/sdkconfig" <<'PY'
import sys, re, pathlib
s = pathlib.Path(sys.argv[1]).read_text()
for riga in pathlib.Path(sys.argv[2]).read_text().splitlines():
    if not riga.startswith("CONFIG_"): continue
    k = riga.split("=")[0]
    s, n = re.subn(rf"^(# {k} is not set|{k}=.*)$", riga, s, flags=re.M)
    if n == 0: s += riga + "\n"
pathlib.Path(sys.argv[3]).write_text(s)
PY

# shellcheck disable=SC1091
. "$IDF_DIR/export.sh" >/dev/null
cd "$DEST"
idf.py build
idf.py size | tail -12
echo
echo "PRONTO: $DEST/build/network_adapter.bin  (si installa dal P4: POST /c6_ota?conferma=si)"
