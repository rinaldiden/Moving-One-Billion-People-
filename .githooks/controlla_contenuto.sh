#!/bin/bash
# Controlla le RIGHE AGGIUNTE (non i file interi) prima che vadano sul repo pubblico (Daniele 18/12: «tieni tutto pulito»).
#  A) indirizzi privati/Tailscale e credenziali (regex qui sotto)
#  B) termini e percorsi privati: elenchi FUORI dal repo in ~/asmile_sicurezza_privata/ (o $ASMILE_PRIVATA).
#     Se gli elenchi mancano, FERMA (fail-closed): meglio un commit fermo che un dettaglio pubblicato.
# Uso: controlla_contenuto.sh            -> indice (pre-commit)
#      controlla_contenuto.sh a..b       -> commit in uscita (pre-push), anche i messaggi
#      controlla_contenuto.sh --msg FILE -> messaggio di commit (commit-msg)
# Non stampa mai il contenuto trovato: solo file e riga. Le regex passano da ENVIRON (con -v awk mangia le \\).
set -u
PRIV="${ASMILE_PRIVATA:-$HOME/asmile_sicurezza_privata}"
TERMINI="$PRIV/termini_vietati.txt"
PERCORSI="$PRIV/percorsi_vietati.txt"
for f in "$TERMINI" "$PERCORSI"; do
    [ -f "$f" ] || { echo "STOP: manca $f (elenco privato). Fail-closed: copialo dal Mac di Daniele."; exit 2; }
done
RE_RETE='(^|[^0-9.])((192\.168|10\.[0-9]{1,3}|172\.(1[6-9]|2[0-9]|3[01]))\.[0-9]{1,3}\.[0-9]{1,3}|100\.(6[4-9]|[7-9][0-9]|1[01][0-9]|12[0-7])\.[0-9]{1,3}\.[0-9]{1,3})([^0-9.]|$)|echo +[^ ]+ *\| *sudo|sshpass|OTA_PASS *= *"[^"]|[Pp]assword *[:=] *["'"'"']?[A-Za-z0-9!@#$%^&*._-]{6,}'
RE_TERMINI=$(grep -v -e '^#' -e '^$' "$TERMINI" | paste -sd'|' -)
RE_PERCORSI=$(grep -v -e '^#' -e '^$' "$PERCORSI" | paste -sd'|' -)
OUT=$(mktemp); trap 'rm -f "$OUT"' EXIT

controlla_testo() {   # $1 = etichetta; testo su stdin
    RE_RETE="$RE_RETE" RE_TERMINI="$RE_TERMINI" awk -v et="$1" '
      BEGIN { re_rete=ENVIRON["RE_RETE"]; re_term=ENVIRON["RE_TERMINI"] }
      { if ($0 ~ re_rete) printf "RETE/SEGRETO  %s:%d\n", et, NR;
        else if (tolower($0) ~ re_term) printf "MECCANISMO    %s:%d\n", et, NR }'
}

if [ "${1:-}" = "--msg" ]; then
    grep -v '^#' "$2" | controlla_testo "messaggio di commit" > "$OUT"
else
    RANGE="${1:-}"
    if [ -z "$RANGE" ]; then DIFF=(git diff --cached -U0 --diff-filter=ACMR); NOMI=(git diff --cached --name-only --diff-filter=ACMR)
    else DIFF=(git diff -U0 --diff-filter=ACMR "$RANGE"); NOMI=(git diff --name-only --diff-filter=ACMR "$RANGE")
        git log --format='%B' "$RANGE" | controlla_testo "messaggi $RANGE" >> "$OUT"
    fi
    "${NOMI[@]}" | grep -E -- "$RE_PERCORSI" | sed 's/^/PERCORSO PRIVATO  /' >> "$OUT"
    "${DIFF[@]}" | RE_RETE="$RE_RETE" RE_TERMINI="$RE_TERMINI" LC_ALL=C awk '
      BEGIN { re_rete=ENVIRON["RE_RETE"]; re_term=ENVIRON["RE_TERMINI"] }
      /^\+\+\+ b\//{f=substr($0,7); next}
      /^\+\+\+ /{next}
      /^@@/{ split($3,a,","); n=substr(a[1],2)+0; next}
      /^\+/{ l=substr($0,2);
             if (f ~ /^\.githooks\//) {n++; next}
             if (l ~ re_rete) printf "RETE/SEGRETO  %s:%d\n", f, n;
             else if (tolower(l) ~ re_term) printf "MECCANISMO    %s:%d\n", f, n;
             n++ }' >> "$OUT"
fi
if [ -s "$OUT" ]; then
    sort -u "$OUT" | head -"${ASMILE_MAX:-60}"
    echo "STOP: queste righe non vanno sul repo pubblico (contenuto non stampato). Riscrivile in modo generico o tienile nei file locali."
    exit 1
fi
exit 0
