#!/bin/bash
# firma_versione.sh — Daniele firma un pacchetto di versione preparato da prepara_versione.py.
# Prende la privata cifrata dal Portachiavi, la mette in una cartella temporanea (che sparisce a ogni uscita),
# ssh-keygen ti CHIEDE LA PASSPHRASE sul terminale, scrive manifest.json.sig e subito lo ricontrolla con la pubblica del repo.
# Uso:  deploy/firma/firma_versione.sh <cartella_pacchetto>
# (prove a banco: ASMILE_FIRMA_TEST=1 ASMILE_FIRMA_TEST_PASS=... ASMILE_FIRMA_SERVIZIO=... ASMILE_FIRMA_PUB=...)
set -euo pipefail
ASM="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
PKG=${1:?uso: firma_versione.sh <cartella_pacchetto>}
SERVIZIO=${ASMILE_FIRMA_SERVIZIO:-asmile-firma-rilascio}
ACCOUNT=${ASMILE_FIRMA_ACCOUNT:-asmile}
PUB=${ASMILE_FIRMA_PUB:-$ASM/config/chiave_pubblica_rilascio.pub}
TEST=${ASMILE_FIRMA_TEST:-0}
M="$PKG/manifest.json"

[ -f "$M" ] || { echo "Manca $M: prima prepara_versione.py" >&2; exit 2; }
[ -f "$PUB" ] || { echo "Manca la chiave pubblica $PUB: prima crea_chiave.sh" >&2; exit 2; }
[ ! -e "$M.sig" ] || { echo "Gia' firmata ($M.sig esiste). Prepara una versione nuova." >&2; exit 2; }
if [ "$TEST" = 1 ] && [ "$SERVIZIO" = asmile-firma-rilascio ]; then echo "RIFIUTO: prova su voce vera" >&2; exit 2; fi

# controllo prima di firmare: il manifest deve descrivere davvero la cartella (nessun file in piu' o cambiato dopo la preparazione)
python3 -I "$ASM/deploy/firma/prepara_versione.py" --controlla "$PKG"
VER=$(python3 -I -c "import json,sys;m=json.load(open(sys.argv[1]));print(m['versione'],'|',len(m['file']),'file |',m['commit'][:10])" "$M")
echo "Stai per FIRMARE: $VER"
if [ "$TEST" != 1 ]; then
  read -r -p "Scrivi FIRMO per continuare: " R </dev/tty
  [ "$R" = FIRMO ] || { echo "Annullato."; exit 1; }
fi

umask 077
T=$(mktemp -d "${TMPDIR:-/tmp}/asmile-firma.XXXXXX")
trap 'rm -rf "$T"' EXIT INT TERM
security find-generic-password -a "$ACCOUNT" -s "$SERVIZIO" -w | base64 -d > "$T/k" \
  || { echo "Non trovo la voce '$SERVIZIO' nel Portachiavi: hai lanciato crea_chiave.sh?" >&2; exit 3; }
chmod 600 "$T/k"
if [ "$TEST" = 1 ]; then       # solo prova: la passphrase arriva da un askpass finto, mai in produzione
  printf '#!/bin/sh\necho "%s"\n' "${ASMILE_FIRMA_TEST_PASS:?}" > "$T/askpass"; chmod 700 "$T/askpass"
  export SSH_ASKPASS="$T/askpass" SSH_ASKPASS_REQUIRE=force DISPLAY=:0
else
  echo "Passphrase della firma di rilascio (te la chiede ssh-keygen):"
fi
cp "$M" "$T/m.json"
ssh-keygen -Y sign -f "$T/k" -n asmile-release "$T/m.json" >/dev/null 2>"$T/err" </dev/null || true
[ -s "$T/m.json.sig" ] || { echo "Firma NON riuscita (passphrase sbagliata?)." >&2; cat "$T/err" >&2; exit 4; }
cp "$T/m.json.sig" "$M.sig"
# ricontrollo con la pubblica del repo: se la firma non torna, non lascio niente
if ! ssh-keygen -Y verify -f "$PUB" -I asmile-rilascio -n asmile-release -s "$M.sig" < "$M" >/dev/null 2>&1; then
  rm -f "$M.sig"; echo "ERRORE: la firma non torna con $PUB (chiave sbagliata?). Non lascio la firma." >&2; exit 5
fi
echo "FIRMATO: $M.sig  (sha256 manifest: $(shasum -a 256 "$M" | cut -d' ' -f1))"
echo "Ora copia la cartella sul Pi (da fermo) e lancia installa_versione.sh: vedi deploy/firma/LEGGIMI.md"
