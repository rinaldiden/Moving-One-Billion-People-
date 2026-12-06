#!/bin/bash
# crea_chiave.sh — LA FIRMA DI DANIELE (si lancia UNA volta, sul Mac, da Daniele).
# Genera la coppia ed25519 di rilascio:
#   - PRIVATA: cifrata con la passphrase che scrive Daniele e salvata SOLO nel Portachiavi macOS
#     (voce "asmile-firma-rilascio"). Non resta mai su disco: la cartella temporanea si cancella a ogni uscita.
#   - PUBBLICA: config/chiave_pubblica_rilascio.pub (nel repo; va sul Pi, in sola lettura).
# La passphrase NON e' nel Portachiavi: sta solo nella testa di Daniele (se fosse nel Portachiavi, chiunque apra
# il Mac potrebbe firmare). Se la dimentichi non si recupera: si crea una chiave nuova e si reinstalla la pubblica sul Pi.
# Uso:  deploy/firma/crea_chiave.sh
# (solo per le prove a banco: ASMILE_FIRMA_TEST=1 + ASMILE_FIRMA_TEST_PASS + ASMILE_FIRMA_SERVIZIO + ASMILE_FIRMA_PUB)
set -euo pipefail
ASM="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
SERVIZIO=${ASMILE_FIRMA_SERVIZIO:-asmile-firma-rilascio}
ACCOUNT=${ASMILE_FIRMA_ACCOUNT:-asmile}
PUB_OUT=${ASMILE_FIRMA_PUB:-$ASM/config/chiave_pubblica_rilascio.pub}
PRINCIPAL=asmile-rilascio
NAMESPACE=asmile-release

TEST=${ASMILE_FIRMA_TEST:-0}
if [ "$TEST" = 1 ] && [ "$SERVIZIO" = asmile-firma-rilascio ]; then
  echo "RIFIUTO: la modalita' di prova non puo' toccare la voce vera del Portachiavi." >&2; exit 2
fi
if security find-generic-password -a "$ACCOUNT" -s "$SERVIZIO" >/dev/null 2>&1; then
  echo "Esiste gia' la voce '$SERVIZIO' nel Portachiavi: non la sovrascrivo." >&2
  echo "(Per cambiare chiave: prima cancellala a mano da Accesso Portachiavi, poi rilancia, poi reinstalla la pubblica sul Pi.)" >&2; exit 3
fi
if [ -e "$PUB_OUT" ]; then echo "Esiste gia' $PUB_OUT: non lo sovrascrivo." >&2; exit 3; fi

umask 077
T=$(mktemp -d "${TMPDIR:-/tmp}/asmile-chiave.XXXXXX")
trap 'rm -rf "$T"' EXIT INT TERM

echo "== Creo la tua firma di rilascio (ed25519) =="
if [ "$TEST" = 1 ]; then
  ssh-keygen -q -t ed25519 -a 100 -C "$PRINCIPAL-TEST" -N "${ASMILE_FIRMA_TEST_PASS:?}" -f "$T/k"
else
  echo "Ora ti chiedo la PASSPHRASE (due volte). Scegline una lunga che ricordi: non si recupera."
  ssh-keygen -t ed25519 -a 100 -C "$PRINCIPAL" -f "$T/k"
fi

# la privata (gia' cifrata dalla passphrase) va nel Portachiavi come testo base64
BLOB=$(base64 < "$T/k" | tr -d '\n')
security add-generic-password -a "$ACCOUNT" -s "$SERVIZIO" -j "Asmile: chiave privata di rilascio ed25519, CIFRATA con passphrase (base64)" -w "$BLOB"
LETTO=$(security find-generic-password -a "$ACCOUNT" -s "$SERVIZIO" -w)
[ "$LETTO" = "$BLOB" ] || { echo "ERRORE: la lettura dal Portachiavi non coincide. Cancello la voce." >&2
  security delete-generic-password -a "$ACCOUNT" -s "$SERVIZIO" >/dev/null 2>&1 || true; exit 4; }

# la pubblica nel formato "allowed_signers" (la capisce ssh-keygen -Y verify, gia' presente sul Pi, niente da installare)
mkdir -p "$(dirname "$PUB_OUT")"
KEY=$(cut -d' ' -f1,2 "$T/k.pub")
echo "$PRINCIPAL namespaces=\"$NAMESPACE\" $KEY" > "$PUB_OUT"
chmod 644 "$PUB_OUT"
FP=$(ssh-keygen -lf "$T/k.pub" | cut -d' ' -f2)

echo
echo "FATTO."
echo "  Privata cifrata : Portachiavi, voce '$SERVIZIO' (account '$ACCOUNT'); su disco non resta niente."
echo "  Pubblica        : $PUB_OUT"
echo "  Impronta        : $FP   <- annotala (serve per controllare che sul Pi ci sia la tua chiave)"
echo "Prossimo passo: commit della sola pubblica, poi deploy/firma/firma_versione.sh per firmare una versione."
