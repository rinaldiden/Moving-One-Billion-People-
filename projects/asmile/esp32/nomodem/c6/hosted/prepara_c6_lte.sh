#!/usr/bin/env bash
# I due programmi del C6 della JC (logger03/04), dallo slave esp_hosted 2.13.1 che gira oggi (22/12/2026):
#   normale  = esp_hosted 2.13.1 come oggi + comando LTE_MODO (modo_lte.c)      -> ~/esp/c6_lte/normale
#   lte      = esp_hosted + esp-sdr dentro, versione "2.13.1-lte", solo scansione -> ~/esp/c6_lte/lte
# Si installano col P4 (POST /c6_ota), PRIMA il normale e POI il lte: ognuno va nella partizione libera.
# IDF 5.5.6 (quella dei logger); esp-sdr al commit di prepara_c6.sh (~/esp/esp-sdr).
#   bash prepara_c6_lte.sh
set -euo pipefail
QUI="$(cd "$(dirname "$0")" && pwd)"
IDF_DIR="${IDF_DIR:-$HOME/esp/esp-idf-556}"
BASE="${BASE:-$HOME/esp/l02_rete/slave}"          # il progetto slave 2.13.1 che gira oggi sui C6 (slave.sh)
SDR_COMMIT="3ab3b65bb62f2d9427ee33c2c3b627427e729294"
OUT="$HOME/esp/c6_lte/rilasci"; mkdir -p "$OUT"

[ "$(git -C "$HOME/esp/esp-sdr" rev-parse HEAD)" = "$SDR_COMMIT" ] || { echo "esp-sdr non al commit fissato: bash prepara_c6.sh" >&2; exit 2; }
[ -d "$BASE/main" ] || { echo "manca $BASE (slave esp_hosted 2.13.1)" >&2; exit 2; }
# shellcheck disable=SC1091
. "$IDF_DIR/export.sh" >/dev/null

costruisci() {   # $1 = normale | lte
  local V="$1" DEST="$HOME/esp/c6_lte/$1"
  mkdir -p "$DEST"
  rsync -a --delete --exclude build --exclude sdkconfig --exclude sdkconfig.old "$BASE/" "$DEST/"
  python3 - "$DEST" "$QUI" "$V" <<'PY'
import sys, pathlib
dest, qui, v = pathlib.Path(sys.argv[1]), sys.argv[2], sys.argv[3]
def una(s, vecchio, nuovo, dove):
    if s.count(vecchio) != 1: sys.exit(f"{dove}: non trovo una volta sola: {vecchio[:60]}")
    return s.replace(vecchio, nuovo)
# app_main: early() prima di esp_hosted, start() dopo
p = dest / "main/esp_hosted_coprocessor.c"; s = p.read_text()
s = una(s, "\tesp_hosted_coprocessor_init();\n",
        "\tesp_sdr_hosted_early();   /* asmile c6/hosted: nel programma -lte rimette d'avvio il normale */\n"
        "\tesp_hosted_coprocessor_init();\n"
        "\tESP_ERROR_CHECK(esp_sdr_hosted_start(esp_hosted_register_custom_callback, esp_hosted_send_custom_data));\n", p.name)
s = una(s, '#include "esp_hosted_coprocessor.h"\n',
        '#include "esp_hosted_coprocessor.h"\n#include "esp_sdr_hosted.h"\n#include "esp_hosted_peer_data.h"\n', p.name)
p.write_text(s)
# main dello slave: register_component() senza REQUIRES -> il componente si aggancia a mano
p = dest / "main/CMakeLists.txt"
p.write_text(p.read_text() + "\n# asmile c6/hosted\nidf_component_get_property(esp_sdr_hosted_lib esp_sdr_hosted COMPONENT_LIB)\n"
             "target_link_libraries(${COMPONENT_LIB} PRIVATE ${esp_sdr_hosted_lib})\n")
# progetto: componente in più, nella lista COMPONENTS; il programma lte ha la versione "-lte"
p = dest / "CMakeLists.txt"; s = p.read_text()
s = una(s, "include($ENV{IDF_PATH}/tools/cmake/project.cmake)",
        f'set(EXTRA_COMPONENT_DIRS "{qui}")\ninclude($ENV{{IDF_PATH}}/tools/cmake/project.cmake)', p.name)
s = una(s, "set(COMPONENTS ", "set(COMPONENTS esp_sdr_hosted ", p.name)
if v == "lte":
    s = una(s, '    message(STATUS "Setting PROJECT_VER to: ${PROJECT_VER}")\n',
            '    set(PROJECT_VER "${PROJECT_VER}-lte")\n    message(STATUS "Setting PROJECT_VER to: ${PROJECT_VER}")\n', p.name)
p.write_text(s)
PY
  python3 - "$BASE/sdkconfig" "$QUI/sdkconfig.lte" "$DEST/sdkconfig" "$V" <<'PY'
import sys, re, pathlib
s = pathlib.Path(sys.argv[1]).read_text()
if sys.argv[4] == "lte":
    for riga in pathlib.Path(sys.argv[2]).read_text().splitlines():
        m = re.match(r"^(?:# )?(CONFIG_[A-Z0-9_]+)(?:=| is not set)", riga)
        if not m: continue
        k = m.group(1)
        s, n = re.subn(rf"^(# {k} is not set|{k}=.*)$", riga, s, flags=re.M)
        if n == 0: s += riga + "\n"
pathlib.Path(sys.argv[3]).write_text(s)
PY
  (cd "$DEST" && C6_VARIANTE="$V" idf.py build >/dev/null && idf.py size | grep -E "DIRAM|Total image")
  local VER; VER=$(python3 -c "import sys;d=open('$DEST/build/network_adapter.bin','rb').read();print(d[0x30:0x50].split(b'\0')[0].decode())")
  cp "$DEST/build/network_adapter.bin" "$OUT/c6_${V}_${VER}.bin"
  echo "PRONTO $V: $OUT/c6_${V}_${VER}.bin  (versione $VER, sha256 $(shasum -a 256 "$OUT/c6_${V}_${VER}.bin" | cut -c1-12))"
}
costruisci normale
costruisci lte
echo "Installazione: POST /c6_ota col normale, poi POST /c6_ota col lte (dopo ogni /c6_ota la A si riavvia)."
