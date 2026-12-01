#!/bin/bash
# flash_cavo.sh — carica col CAVO un rilascio su una scheda di un logger GIA' in flotta (01/12, logger02 -> hw3-def-20261127-sonno,
# che aggiunge la partizione coredump e non si puo' dare via OTA). DIVERSO da flasha_nuovo.sh: NIENTE erase_flash, la NVS
# (0x9000, stessa posizione in tutte le tabelle) resta: identita' A/B, nome, IP, chiave Tailscale, sensore ruota BLE salvato.
#  1. aspetta la scheda in USB, legge il MAC e lo confronta con flotta.csv (A) -> se e' un'altra scheda si ferma
#  2. COPIA DI SICUREZZA dei primi 128 KB (bootloader, tabella, NVS, otadata) letti DUE volte e confrontati, in
#     asmile-loggers/_backup_fw/ (locale, mai su git). 01/12: la copia intera da 16 MB col CH340 della scheda cade ("Corrupt data")
#     anche a 460800; il programma vecchio sta gia' in rilasci/, l'unica cosa insostituibile e' la NVS. Rollback:
#        esptool.py --chip esp32p4 -p <porta> write_flash 0 <copia128k.bin> 0x20000 rilasci/<vecchio>/logger02.bin
#  3. scrive bootloader + tabella partizioni + otadata + programma (ota_0), senza toccare la NVS
#  4. riga in DEPLOY_LOG.md; poi la verifica la si fa dalla rete (/api/stato: versione, ruolo, crash, ruota)
# Uso: SOLO=A bash logger02/flash_cavo.sh [rilascio=hw3-def-20261127-sonno] [logger=logger02]
set -euo pipefail
QUI="$(cd "$(dirname "$0")" && pwd)"
R="${SOLO:?SOLO=A o SOLO=B}"
REL="${1:-hw3-def-20261127-sonno}"; NOME="${2:-logger02}"
D="$QUI/rilasci/$REL"
ESPTOOL="${ESPTOOL:-$HOME/.espressif/python_env/idf5.5_py3.14_env/bin/esptool.py}"
BK="$QUI/../asmile-loggers/_backup_fw"; mkdir -p "$BK"
for f in bootloader.bin partition-table.bin ota_data_initial.bin logger02.bin; do [ -f "$D/$f" ] || { echo "manca $D/$f"; exit 1; }; done
echo "== $NOME $R <- $REL ($(shasum -a 256 "$D/logger02.bin" | cut -c1-16))"
echo "attacca la $R col cavo USB..."
P=""; for i in $(seq 1 900); do P=$(ls /dev/cu.usbmodem* /dev/cu.usbserial* /dev/cu.wchusbserial* 2>/dev/null | head -1 || true); [ -n "$P" ] && break; sleep 1; done
[ -n "$P" ] || { echo "nessuna scheda in USB dopo 15 minuti"; exit 1; }
MAC=$("$ESPTOOL" --chip esp32p4 -p "$P" read_mac 2>/dev/null | grep -m1 -oE "([0-9a-f]{2}:){5}[0-9a-f]{2}" || true)
COL=$([ "$R" = A ] && echo 4 || echo 5); ATTESO=$(grep "^$NOME," "$QUI/flotta.csv" | cut -d, -f$COL)
echo "porta $P, MAC $MAC (flotta.csv: ${ATTESO:-non registrato})"
if [ -n "$ATTESO" ] && [ "$MAC" != "$ATTESO" ]; then echo "STOP: non e' la $R di $NOME"; exit 1; fi
[ -n "$MAC" ] || { echo "STOP: MAC non letto"; exit 1; }
if [ "$R" = B ] && [ "$MAC" = "$(grep "^$NOME," "$QUI/flotta.csv" | cut -d, -f4)" ]; then echo "STOP: questa e' la A, non la B"; exit 1; fi
COPIA="$BK/${NOME}_${R}_${MAC//:/}_testa128k_$(date +%Y%m%d_%H%M).bin"
leggi() { for t in 1 2 3 4 5; do "$ESPTOOL" --chip esp32p4 -p "$P" -b 115200 read_flash 0 0x20000 "$1" >/dev/null 2>&1 && return 0; done; return 1; }
leggi "$COPIA" && leggi "$COPIA.2" || { echo "STOP: non riesco a leggere la testa della flash"; exit 1; }
cmp -s "$COPIA" "$COPIA.2" || { echo "STOP: due letture diverse (collegamento USB instabile)"; exit 1; }; rm -f "$COPIA.2"
echo "copia di sicurezza ok -> $COPIA"
"$ESPTOOL" --chip esp32p4 -p "$P" -b 115200 write_flash --flash_mode dio --flash_freq 80m --flash_size 16MB \
    0x2000 "$D/bootloader.bin" 0x8000 "$D/partition-table.bin" 0xf000 "$D/ota_data_initial.bin" 0x20000 "$D/logger02.bin"
echo "| $(date '+%Y-%m-%d %H:%M') | $NOME $R | (cavo) | $REL | scritto senza erase, NVS tenuta, MAC $MAC, copia ${COPIA##*/} — verifica da rete da fare |" >> "$QUI/DEPLOY_LOG.md"
echo "== fatto: stacca il cavo, rimonta la $R e accendila; poi verifico /api/stato dalla rete"
