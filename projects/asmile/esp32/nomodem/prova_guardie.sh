#!/usr/bin/env bash
# Prova delle guardie di prepara.sh e flasha.sh: niente rete, niente scheda. Esce 1 se una guardia non tiene.
set -uo pipefail
cd "$(dirname "$0")"
ko=0
atteso() { # descrizione, codice atteso, comando...
  local d="$1" want="$2"; shift 2
  "$@" >/dev/null 2>&1; local got=$?
  if [ "$got" = "$want" ]; then echo "ok   $d"; else echo "KO   $d (uscita $got, attesa $want)"; ko=1; fi
}
uguale() { # descrizione, atteso, ottenuto
  if [ "$2" = "$3" ]; then echo "ok   $1"; else echo "KO   $1 ($3 invece di $2)"; ko=1; fi
}

atteso "cell_scan passa"                     0 bash prepara.sh --solo-guardie
atteso "lte_sockets (trasmette) fermato"     3 bash prepara.sh --solo-guardie --app=lte_sockets
atteso "mhz20 fermato"                       3 bash prepara.sh --solo-guardie --app=mhz20
atteso "LTE_SOCKETS_LAB fermata"             3 env LTE_SOCKETS_LAB=1 bash prepara.sh --solo-guardie

# Testi veri di esptool (v4 e v5) per S3 e per la JC dei logger (ESP32-P4 v1.3)
uguale "esptool v4 S3 riconosciuto"   s3     "$(SOLO_CHIP_TEST='Chip is ESP32-S3 (QFN56) (revision v0.2)' bash flasha.sh)"
uguale "esptool v5 S3 riconosciuto"   s3     "$(SOLO_CHIP_TEST='Chip type:          ESP32-S3 (QFN56) (revision v0.2)' bash flasha.sh)"
uguale "JC ESP32-P4 rifiutata"        non-s3 "$(SOLO_CHIP_TEST='Chip is ESP32-P4 (revision v1.3)' bash flasha.sh)"
uguale "ESP32-C6 rifiutato"           non-s3 "$(SOLO_CHIP_TEST='Chip is ESP32-C6 (QFN40) (revision v0.1)' bash flasha.sh)"
uguale "porta muta rifiutata"         non-s3 "$(SOLO_CHIP_TEST='A fatal error occurred: Failed to connect' bash flasha.sh)"

exit $ko
