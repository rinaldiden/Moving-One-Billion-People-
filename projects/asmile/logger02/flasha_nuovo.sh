#!/bin/bash
# Logger HW3 nuovo (2 × ESP32-P4: A e B) pronto in un minuto, collegato al Mac col cavo, PRIMA di montarlo.
# Deciso da Daniele 18/11/2026: il prossimo è automaticamente logger03, poi 04...; si flashano sempre A e B;
# un solo IP fisso crescente (quello della A: da fuori il logger è un apparecchio solo, la B sta dietro la A).
#
#  1. nome = primo loggerNN libero in flotta.csv; IP = il più alto già usato + 1 (stessa sottorete di casa di flotta.csv)
#     flotta.csv è LOCALE (fuori da git, repo pubblico: Daniele 03/12); modello in flotta.csv.example
#  2. compila il firmware (lo stesso per tutti i logger: l'identità sta nella NVS "ident", non nel .bin)
#  3. "attacca la A": aspetta la prima scheda che compare in USB → cancella, flasha, scrive NVS ident (A, nome, IP)
#     e la chiave Tailscale se c'è nel Portachiavi (claude-tailscale-<nome>; mai su git, mai nel .bin)
#  4. "attacca la B": la seconda scheda che compare → stessa cosa con ruolo B (DHCP)
#  5. scrive i MAC in flotta.csv e una riga in DEPLOY_LOG.md
#  6. (11/12) Tailscale: chiave monouso creata se manca (crea_chiave_tailscale.py), IP in flotta.csv, scadenza nodo tolta
# La A è quella cablata con IMU e partitore: attaccala per prima. Dopo: test (stato, voce, camere), poi si monta.
#
# Uso:  bash logger02/flasha_nuovo.sh              (nome e IP automatici)
#       bash logger02/flasha_nuovo.sh logger05     (nome scelto; IP sempre automatico)
#       SOLO=A bash logger02/flasha_nuovo.sh logger03   (rifà solo una scheda, es. dopo un cambio)
#       JC=1 bash logger02/flasha_nuovo.sh             (schede Guition JC-ESP32P4-M3-DEV, chip P4 v1.3: logger03, 04...
#                                                       set rilasci/HW3_JC_20261209, pin in ../logger/hw3/PIN_logger03_JC.md)
#       PORTA_A=/dev/cu.wchusbserial130 PORTA_B=...   (schede già attaccate: niente attesa della porta nuova)
set -eu
QUI="$(cd "$(dirname "$0")" && pwd)"
FW="$QUI/firmware"
FLOTTA="$QUI/flotta.csv"
IDF="${IDF_PATH:-$HOME/esp/esp-idf-556}"
NVS_OFF=0x9000; NVS_DIM=0x6000           # come firmware/partitions.csv

# --- 1. nome e IP --------------------------------------------------------------------------------------
if [ -n "${1:-}" ]; then NOME="$1"
else
    n=$(cut -d, -f1 "$FLOTTA" | sed -n 's/^logger\([0-9][0-9]*\)$/\1/p' | sort -n | tail -1)
    NOME=$(printf 'logger%02d' $((10#$n + 1)))
fi
[[ "$NOME" =~ ^logger[0-9]{2,3}$ ]] || { echo "nome non valido: $NOME (es. logger03)"; exit 1; }
riga=$(grep "^$NOME," "$FLOTTA" || true)
if [ -n "$riga" ]; then
    IP=$(echo "$riga" | cut -d, -f2)
    [ -n "${SOLO:-}" ] || { echo "$NOME c'è già in flotta.csv ($IP). Per rifare una scheda: SOLO=A o SOLO=B"; exit 1; }
else
    RETE=$(tail -n +2 "$FLOTTA" | cut -d, -f2 | grep -E '^[0-9]+\.[0-9]+\.[0-9]+\.[0-9]+$' | head -1 | cut -d. -f1-3)   # sottorete di casa
    [ -n "$RETE" ] || { echo "STOP: nessun IP di casa in $FLOTTA (file locale): scrivi a mano l'IP della A"; exit 1; }
    ultimo=$(cut -d, -f2,3 "$FLOTTA" | tr ',' '\n' | sed -n "s/^${RETE//./\\.}\.\([0-9]*\)\$/\1/p" | sort -n | tail -1)
    IP="$RETE.$((ultimo + 1))"
    ping -c 2 -t 2 "$IP" >/dev/null 2>&1 && { echo "STOP: $IP risponde già in rete, scegline un altro in flotta.csv"; exit 1; }
fi
echo "== $NOME · IP fisso della A: $IP · la B prende il DHCP"

# --- 2. firmware ---------------------------------------------------------------------------------------
# Daniele 18/11: "quello che abbiamo finito stamattina consideralo definitivo per hw3" → si flasha il set CONGELATO
# rilasci/HW3_DEF_20261118 (= 87dd0423-dirty 08:06:46, codice di fa457fc0, tag hw3-def-20261118, sha256 in
# HW3_DEF_20261118.sha256). Ricompilare solo con REBUILD=1 (firmware nuovo provato prima sul logger di prova).
# 09/12: python3 di sistema passato a 3.15, il venv di ESP-IDF è per 3.14: uso il venv che esiste
[ -n "${IDF_PYTHON_ENV_PATH:-}" ] || export IDF_PYTHON_ENV_PATH=$(ls -d "$HOME"/.espressif/python_env/idf5.5_py*_env 2>/dev/null | tail -1)
. "$IDF/export.sh" >/dev/null
DEF="${DEF:-$QUI/rilasci/HW3_DEF_20261118}"; SHA="$QUI/HW3_DEF_20261118.sha256"
if [ -n "${JC:-}" ]; then   # 09/12: JC = P4 v1.3, build separata (sdkconfig.defaults.jc); la Waveshare (v3.x) non la avvia
    DEF="$QUI/rilasci/HW3_JC_20261209"; SHA="$QUI/HW3_JC_20261209.sha256"
    [ -z "${REBUILD:-}" ] || { echo "JC: ricompila nel ramo del firmware con sdkconfig.defaults.jc, poi congela un set nuovo"; exit 1; }
fi
if [ -n "${REBUILD:-}" ]; then
    cd "$FW"
    if [ ! -f sdkconfig.defaults.local ]; then
        SSID=$(security find-generic-password -s asmile-wifi-ssid -w)     # nome della rete di casa: Portachiavi, non nel repo
        PW=$(security find-generic-password -D 'AirPort network password' -a "$SSID" -w)
        printf 'CONFIG_EXAMPLE_WIFI_SSID="%s"\nCONFIG_EXAMPLE_WIFI_PASSWORD="%s"\n' "$SSID" "$PW" > sdkconfig.defaults.local
        chmod 600 sdkconfig.defaults.local
    fi
    [ -f sdkconfig ] || idf.py -D SDKCONFIG_DEFAULTS="sdkconfig.defaults;sdkconfig.defaults.esp32p4;sdkconfig.defaults.local" set-target esp32p4 >/dev/null
    idf.py build >/dev/null || { echo "compilazione fallita: idf.py build per vedere l'errore"; exit 1; }
    DEF="$FW/build"
else
    [ -f "$DEF/flash_args" ] || { echo "manca $DEF (set definitivo HW3, solo sul Mac di Daniele): REBUILD=1 per ricompilare"; exit 1; }
    (cd "$DEF" && shasum -a 256 -c "$SHA" >/dev/null) || { echo "STOP: $DEF non coincide con $(basename "$SHA")"; exit 1; }
fi
bash "$QUI/controlla_segreti.sh" "$DEF/logger02.bin"
TMP=$(mktemp -d); trap 'rm -rf "$TMP"' EXIT

porte() { ls /dev/cu.usbmodem* /dev/cu.wchusbserial* 2>/dev/null | sort; }

aspetta_scheda() {   # stampa la porta della prima scheda ESP nuova che compare (max 5 minuti)
    local prima ora p t0=$(date +%s)
    prima=$(porte)
    while [ $(( $(date +%s) - t0 )) -lt 300 ]; do
        sleep 2; ora=$(porte)
        for p in $(comm -13 <(echo "$prima") <(echo "$ora")); do
            sleep 2
            esptool.py --chip esp32p4 -p "$p" read_mac >/dev/null 2>&1 && { echo "$p"; return 0; }
        done
        prima=$ora
    done
    return 1
}

flasha() {   # $1 = A|B
    local R=$1 P MAC ascii csv
    echo; echo ">> attacca al Mac la scheda $R (cavo USB). $( [ "$R" = A ] && echo 'La A è quella con IMU e partitore.' || echo 'Lascia attaccata la A, va bene.')"
    eval "P=\${PORTA_$R:-}"
    [ -n "$P" ] || P=$(aspetta_scheda) || { echo "nessuna scheda nuova in 5 minuti"; exit 1; }
    MAC=$(esptool.py --chip esp32p4 -p "$P" read_mac 2>/dev/null | sed -n 's/^MAC: *//p' | head -1)
    echo "   $R su $P, MAC $MAC"
    csv="$TMP/nvs_$R.csv"
    { echo "key,type,encoding,value"
      echo "ident,namespace,,"
      echo "nome,data,string,$NOME"
      echo "ruolo,data,u8,$([ "$R" = A ] && echo 65 || echo 66)"
      [ "$R" = A ] && echo "ip,data,string,$IP"
      if [ "$R" = A ] && K=$(security find-generic-password -s "claude-tailscale-$NOME" -a "$NOME" -w 2>/dev/null); then
          echo "logger02,namespace,,"; echo "ts_key,data,string,$K"
      fi; } > "$csv"
    chmod 600 "$csv"
    python "$IDF/components/nvs_flash/nvs_partition_generator/nvs_partition_gen.py" generate "$csv" "$TMP/nvs_$R.bin" $NVS_DIM >/dev/null
    esptool.py --chip esp32p4 -p "$P" erase_flash >/dev/null
    (cd "$DEF" && esptool.py --chip esp32p4 -p "$P" -b 460800 write_flash $(tr '\n' ' ' < flash_args)) >/dev/null
    esptool.py --chip esp32p4 -p "$P" write_flash $NVS_OFF "$TMP/nvs_$R.bin" >/dev/null
    esptool.py --chip esp32p4 -p "$P" run >/dev/null 2>&1 || true
    rm -f "$csv"
    echo "   $R flashata: deve dire \"Narmadé Har\""
    eval "MAC_$R=\$MAC"
}

MAC_A=""; MAC_B=""
# 11/12 Daniele: «crea tailscale - per ogni logger nuovo che flashiamo lo farai»: chiave monouso creata qui se manca
PYPW="$HOME/.asmile_depth_venv/bin/python"
if [ -z "${SOLO:-}" ] || [ "$SOLO" = A ]; then
    security find-generic-password -s "claude-tailscale-$NOME" -a "$NOME" >/dev/null 2>&1 \
        || "$PYPW" "$QUI/crea_chiave_tailscale.py" "$NOME" || echo "NB: chiave Tailscale non creata (vedi sopra): si rifa' dopo con crea_chiave_tailscale.py"
fi
for R in A B; do [ -z "${SOLO:-}" ] || [ "$SOLO" = "$R" ] && flasha "$R"; done

# --- 5. registro ---------------------------------------------------------------------------------------
GIT=$([ -n "${REBUILD:-}" ] && git -C "$QUI" describe --always --dirty 2>/dev/null || basename "$DEF" | tr 'A-Z_' 'a-z-')
if [ -z "$riga" ]; then echo "$NOME,$IP,,$MAC_A,$MAC_B,$(date +%F),$GIT," >> "$FLOTTA"
else
    python3 - "$FLOTTA" "$NOME" "$MAC_A" "$MAC_B" <<'EOF'
import sys,csv
f,nome,ma,mb=sys.argv[1:]; r=list(csv.reader(open(f)))
for x in r:
    if x[0]==nome:
        if ma: x[3]=ma
        if mb: x[4]=mb
csv.writer(open(f,'w'),lineterminator='\n').writerows(r)
EOF
fi
echo "| $(date '+%Y-%m-%d %H:%M') | $NOME ${SOLO:-A+B} | primo flash (cavo) | $GIT | MAC in flotta.csv (locale) |" >> "$QUI/DEPLOY_LOG.md"
if security find-generic-password -s "claude-tailscale-$NOME" -a "$NOME" >/dev/null 2>&1 && { [ -z "${SOLO:-}" ] || [ "$SOLO" = A ]; }; then
    # la A entra in Tailscale da sola al primo avvio: aspetto il suo IP, lo scrivo in flotta.csv, tolgo la scadenza del nodo
    TSIP=""
    for i in $(seq 1 40); do
        TSIP=$(curl -s -m 3 "http://$IP/api/stato" | python3 -c "import json,sys;print((json.load(sys.stdin).get('tailscale') or {}).get('ip') or '')" 2>/dev/null)
        [ -n "$TSIP" ] && break
        curl -s -m 3 -X POST "http://$IP/calib?min=10" >/dev/null 2>&1; sleep 5
    done
    if [ -n "$TSIP" ]; then
        python3 "$QUI/flotta_tailscale.py" "$FLOTTA" "$NOME" "$TSIP"
        echo "   Tailscale: $NOME = $TSIP (in flotta.csv)"
        "$PYPW" "$QUI/tailscale_scadenza.py" "$NOME" || echo "NB: scadenza del nodo da togliere a mano nel pannello"
    else
        echo "NB: $NOME non e' entrato in Tailscale in 3 minuti: controlla /api/stato (tailscale) e il pannello"
    fi
else
    echo "NB: nessuna chiave Tailscale per $NOME: la A va in rete solo in casa ($IP). Rifai: crea_chiave_tailscale.py $NOME + chiave_tailscale.sh $NOME"
fi
echo; echo "== $NOME pronto. Prova: curl http://$IP/api/stato ; curl http://$IP/b/api/stato ; pagina http://$IP/"
