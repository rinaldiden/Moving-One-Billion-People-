#!/bin/bash
# Aggiorna logger02 via wifi (prima la A, poi la B passando dalla A) e lascia traccia per il rollback:
#  - il .bin va in logger02/rilasci/<versione>.bin (SOLO in locale: rilasci/ è in .gitignore dal 17/11, un .bin
#    su git aveva dentro la chiave Tailscale). Il rollback vero è sulla scheda: l'altra partizione OTA.
#  - prima di caricare, il .bin viene controllato: se contiene una chiave Tailscale o un valore di
#    firmware/sdkconfig.defaults.local (password, chiavi), mi fermo
#  - una riga per scheda in logger02/DEPLOY_LOG.md (su git)
#  - la scheda tiene il suo storico in NVS: GET /api/storia ; torna indietro con POST /rollback
# Uso:  bash logger02/ota.sh            (logger02; un altro: LOGGER=logger03 bash logger02/ota.sh)
#       bash logger02/ota.sh rollback   (A e B tornano alla versione precedente)
set -u
QUI="$(cd "$(dirname "$0")" && pwd)"
LOGGER="${LOGGER:-logger02}"                  # quale logger HW3 (flotta.csv); tutti insieme: ota_flotta.sh
riga=$(grep "^$LOGGER," "$(cd "$(dirname "$0")" && pwd)/flotta.csv") || { echo "$LOGGER non è in flotta.csv"; exit 1; }
TS=$(echo "$riga" | cut -d, -f8); LAN=$(echo "$riga" | cut -d, -f2)
A="${LOGGER02_HOST:-${TS:-$LAN}}"            # Tailscale se c'è, se no l'IP di casa della A
BIN="${BIN:-$QUI/firmware/build/logger02.bin}"   # 24/11: BIN=... per caricare un .bin compilato a parte (mai quello di un build in corso)
LOG="$QUI/DEPLOY_LOG.md"

versione() { curl -s -m 8 "http://$A$1/api/stato" | python3 -c "import json,sys;print(json.load(sys.stdin)['versione'])" 2>/dev/null; }

versione_paziente() {   # 25/11: dopo il riavvio la scheda puo' sparire 1-2 min (wifi/Tailscale): vuoto = riprovo, non "tornata indietro"
    local v i; for i in 1 2 3 4 5 6 7 8 9 10 11 12; do v=$(versione "$1"); [ -n "$v" ] && { echo "$v"; return; }; sleep 10; done
}

aspetta() {   # aspetta che la scheda risponda con una versione diversa da $2 (max 150 s)
    local pref=$1 prima=$2 t0=$(date +%s) v
    while [ $(( $(date +%s) - t0 )) -lt 150 ]; do
        v=$(versione "$pref"); [ -n "$v" ] && [ "$v" != "$prima" ] && { echo "$v"; return 0; }
        sleep 5
    done
    return 1
}

scrivi_log() { echo "| $(date '+%Y-%m-%d %H:%M') | $LOGGER $1 | $2 | $3 | $4 |" >> "$LOG"; }
[ -f "$LOG" ] || printf "# logger02 — registro aggiornamenti (rollback: \`bash logger02/ota.sh rollback\`)\n\n| quando | scheda | da | a | esito |\n|---|---|---|---|---|\n" > "$LOG"

if [ "${1:-}" = "rollback" ]; then
    for pref in "" "/b"; do
        nome=$([ -z "$pref" ] && echo A || echo B)
        [ -n "${SOLO:-}" ] && [ "$SOLO" != "$nome" ] && continue     # rollback rispetta SOLO: dopo un SOLO=B fallito la A non si tocca
        prima=$(versione "$pref")
        curl -s -m 20 -X POST "http://$A$pref/rollback"; echo
        dopo=$(aspetta "$pref" "$prima") && scrivi_log "$nome" "$prima" "$dopo" "ROLLBACK ok" || scrivi_log "$nome" "$prima" "?" "ROLLBACK non verificato"
    done
    exit 0
fi

[ -f "$BIN" ] || { echo "manca $BIN: compila prima"; exit 1; }
bash "$QUI/controlla_segreti.sh" "$BIN" || exit 1
mkdir -p "$QUI/rilasci"
GIT=$(git -C "$QUI" describe --always --dirty 2>/dev/null)
cp "$BIN" "$QUI/rilasci/logger02_$GIT.bin"

for pref in "" "/b"; do                         # A prima: se qualcosa va storto la B resta com'era
    nome=$([ -z "$pref" ] && echo A || echo B)
    [ -n "${SOLO:-}" ] && [ "$SOLO" != "$nome" ] && continue     # 24/11: SOLO=A o SOLO=B = una scheda alla volta
    prima=""; for i in 1 2 3 4 5 6; do prima=$(versione "$pref"); [ -n "$prima" ] && break; sleep 5; done
    [ -n "$prima" ] || { echo "$nome non risponde: mi fermo"; exit 1; }
    # versione attesa = quella scritta nel .bin (esp_app_desc_t): "ok" solo se la scheda gira PROPRIO quella
    # (18/11: la A era tornata indietro da sola dopo un crash e lo script aveva scritto "ok" lo stesso)
    atteso=$(python3 -c "
import sys;d=open('$BIN','rb').read()[0x20:0x120];g=lambda a,b:d[a:b].split(b'\\0')[0].decode()
print(g(0x10,0x30),g(0x60,0x70),g(0x50,0x60))")
    # 07/12: dopo il riavvio dell'OTA il "resta sveglio" (/calib) si perde; da fermo dorme a 2 min, prima della conferma a
    # ~3 min -> al risveglio il bootloader torna indietro (batt32e 15:19). Lo tengo sveglio per tutta la guardia.
    ( while :; do curl -s -m 5 -X POST "http://$A/calib?min=5" >/dev/null; sleep 20; done ) &
    SVEGLIA=$!; trap 'kill $SVEGLIA 2>/dev/null' EXIT
    ok=""
    for tentativo in 1 2 3; do
        r=$(curl -s -m 150 -X POST --data-binary @"$BIN" "http://$A$pref/ota")
        echo "$nome tentativo $tentativo: $r"
        if dopo=$(aspetta "$pref" "$prima"); then
            sleep 20; dopo=$(versione_paziente "$pref")   # il ritorno automatico avviene nei primi secondi
            if [ "$dopo" = "$atteso" ]; then
                # la guardia OTA conferma a ~3 min: un reset in mezzo = rollback silenzioso. Ricontrollo dopo ~4 min.
                echo "$nome: ricontrollo fra 4 minuti (guardia OTA)..."; sleep 240; dopo=$(versione_paziente "$pref")
                [ "$dopo" = "$atteso" ] && { ok=1; break; }
                echo "$nome dopo 4 min gira «${dopo}» invece di «${atteso}»: rollback silenzioso della guardia"
                scrivi_log "$nome" "$prima" "$dopo" "TORNATO INDIETRO dopo 4 min ($GIT)"; exit 1
            fi
            echo "$nome gira «${dopo}» invece di «${atteso}»: il firmware nuovo è tornato indietro (crash all'avvio?)"
            scrivi_log "$nome" "$prima" "$dopo" "TORNATO INDIETRO ($GIT)"; exit 1
        fi
    done
    kill $SVEGLIA 2>/dev/null; curl -s -m 5 -X POST "http://$A/calib?min=0" >/dev/null
    if [ -n "$ok" ]; then scrivi_log "$nome" "$prima" "$dopo" "ok ($GIT)"; echo "$nome: $prima -> $dopo"
    else scrivi_log "$nome" "$prima" "-" "FALLITO ($GIT)"; echo "$nome: aggiornamento NON riuscito, mi fermo"; exit 1; fi
done
