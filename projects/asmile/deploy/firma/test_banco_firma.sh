#!/bin/bash
# test_banco_firma.sh — prova completa A BANCO (Mac, niente Pi) con chiavi di TEST usa-e-getta:
# chiave -> pacchetto -> firma -> controllo -> installa A/B -> firma falsa / file cambiato / versione che crasha -> ritorno alla buona.
# La voce Portachiavi di prova (asmile-firma-TEST-<pid>) viene cancellata a fine prova. Non tocca la voce vera.
set -uo pipefail
ASM="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
SIC="$ASM/pi/sicurezza"
W=$(mktemp -d "${TMPDIR:-/tmp}/asmile-banco.XXXXXX"); export TMPDIR=$W
S1=asmile-firma-TEST-$$-A; S2=asmile-firma-TEST-$$-B
cleanup() { [ -n "${KEEP:-}" ] && { echo "tenuto $W"; return; }
  security delete-generic-password -a asmile -s $S1 >/dev/null 2>&1; security delete-generic-password -a asmile -s $S2 >/dev/null 2>&1
  chflags -R nouchg "$W" 2>/dev/null; chmod -R u+w "$W" 2>/dev/null; rm -rf "$W"; }
trap cleanup EXIT
OK=0; KO=0
chk() { # chk "descrizione" atteso effettivo
  if [ "$2" = "$3" ]; then OK=$((OK+1)); echo "  ok   $1 (=$3)"; else KO=$((KO+1)); echo "  FALLITO $1: atteso $2, avuto $3"; fi; }
ab() { [ -f $W/enc ] && touch $W/enc; env ASMILE_BASE=$W/data/asmile ASMILE_SIC=$W/data/sicurezza ASMILE_RUN=$W/run ASMILE_PUB=$PUB1 ASMILE_SYSTEMCTL=$W/fake/systemctl \
  ASMILE_RFKILL=$W/fake/rfkill ASMILE_ENC_FILE=$W/enc ASMILE_V0_ATTESA=0.2 ASMILE_BUONA_MIN=${BM:-1} ASMILE_SENZA_HW=1 \
  ASMILE_STATO_LIMITER=$W/limiter.state python3 "$SIC/ab.py" "$@" >>$W/ab.out 2>&1; }
kt() { export ASMILE_FIRMA_TEST=1 ASMILE_FIRMA_TEST_PASS="passphrase-di-prova-$$"; }

echo "== 1. due chiavi di prova (A = di Daniele, B = di un intruso)"
kt
PUB1=$W/A.pub; PUB2=$W/B.pub
ASMILE_FIRMA_SERVIZIO=$S1 ASMILE_FIRMA_PUB=$PUB1 "$ASM/deploy/firma/crea_chiave.sh" >$W/c1.out 2>&1; chk "crea_chiave A" 0 $?
ASMILE_FIRMA_SERVIZIO=$S2 ASMILE_FIRMA_PUB=$PUB2 "$ASM/deploy/firma/crea_chiave.sh" >$W/c2.out 2>&1; chk "crea_chiave B" 0 $?
ASMILE_FIRMA_SERVIZIO=$S1 ASMILE_FIRMA_PUB=$W/x.pub "$ASM/deploy/firma/crea_chiave.sh" >/dev/null 2>&1; chk "non sovrascrive la voce esistente" 3 $?
ASMILE_FIRMA_TEST=0 ASMILE_FIRMA_SERVIZIO=asmile-firma-rilascio ASMILE_FIRMA_TEST=1 "$ASM/deploy/firma/crea_chiave.sh" >/dev/null 2>&1; chk "la prova rifiuta la voce vera" 2 $?
chk "nessun file privato rimasto" 0 "$(find $W -name 'k' -o -name 'k.pub' | grep -c . )"
grep -q "PRIVATE" $PUB1 && chk "pubblica senza PRIVATE" 0 1

echo "== 2. pacchetti (repo vero, modelli veri)"
P() { nice -n 10 python3 -I "$ASM/deploy/firma/prepara_versione.py" --versione "$1" --out "$W/pkg/$1" >$W/prep.out 2>&1; }
for v in banco-1 banco-2 banco-3 banco-4 banco-5; do P $v; chk "prepara $v" 0 $?; done
tail -6 $W/prep.out
sg() { ASMILE_FIRMA_SERVIZIO=${2:-$S1} ASMILE_FIRMA_PUB=${3:-$PUB1} "$ASM/deploy/firma/firma_versione.sh" "$W/pkg/$1" >$W/sign.out 2>&1; }
sg banco-1; chk "firma banco-1" 0 $?; sg banco-2; chk "firma banco-2" 0 $?; sg banco-4; chk "firma banco-4" 0 $?; sg banco-5; chk "firma banco-5" 0 $?
sg banco-3 $S2 $PUB2; chk "banco-3 firmato da intruso (B)" 0 $?       # la firma e' valida per B, non per A
V() { python3 "$SIC/verifica_versione.py" "$1" --pub $PUB1 --no-stato >$W/v.out 2>&1; echo $?; }
chk "verifica banco-1 con la pubblica di Daniele" 0 "$(V $W/pkg/banco-1)"
chk "FIRMA FALSA (banco-3) rifiutata" 10 "$(V $W/pkg/banco-3)"
cp -R $W/pkg/banco-4 $W/pkg/m4; mv $W/pkg/m4 $W/pkg/banco-4x
sed -i '' 's/"versione": "banco-4"/"versione": "banco-4x"/' $W/pkg/banco-4x/manifest.json
chk "manifest ritoccato dopo la firma" 10 "$(V $W/pkg/banco-4x)"
chmod -R u+w $W/pkg; echo "x" >> $W/pkg/banco-4x/files/config/asmile_001.json
mkdir -p $W/pkg/ex && cp -R $W/pkg/banco-5 $W/pkg/ex/ && chmod -R u+w $W/pkg/ex && echo 1 > $W/pkg/ex/banco-5/files/pi/autonomous/intruso.py
chk "file in piu' non firmato" 12 "$(V $W/pkg/ex/banco-5)"
mkdir -p $W/pkg/ex2 && cp -R $W/pkg/banco-5 $W/pkg/ex2/ && chmod -R u+w $W/pkg/ex2 && echo "#" >> $W/pkg/ex2/banco-5/files/pi/power/master_switch.py
chk "file cambiato di una riga" 11 "$(V $W/pkg/ex2/banco-5)"
mkdir -p $W/pkg/ex3 && cp -R $W/pkg/banco-5 $W/pkg/ex3/ && chmod -R u+w $W/pkg/ex3 && rm $W/pkg/ex3/banco-5/files/pi/power/master_switch.py
chk "file mancante" 12 "$(V $W/pkg/ex3/banco-5)"

echo "== 3. segreti: un file con un indirizzo blocca il pacchetto"
F=$W/finto; mkdir -p $F/pi/autonomous $F/config $F/training/hf $F/deploy/giro_001; cp "$ASM/training/hf/pubblica_hf.py" $F/training/hf/
printf 'IP = "%s.%s"\n' 192.168 7.7 | tr ' ' '.' > $F/pi/autonomous/x.py; echo '{}' > $F/config/asmile_001.json
python3 -I "$ASM/deploy/firma/prepara_versione.py" --repo $F --versione finto-1 --out $W/pkg/finto >$W/f.out 2>&1; chk "segreto -> nessun pacchetto" 1 $?
chk "  e la cartella non esiste" 0 "$([ -e $W/pkg/finto ] && echo 1 || echo 0)"; grep -o "STOP.*" $W/f.out | head -1

echo "== 4. Pi simulato (cartelle, systemctl finto)"
mkdir -p $W/fake $W/run $W/data
cat > $W/fake/systemctl <<'FK'
#!/bin/bash
D=$(dirname "$0"); c=$1; shift
case $c in
  is-failed) u=${@: -1}; grep -q failed "$D/st_$u" 2>/dev/null && { echo failed; exit 0; } || { echo active; exit 1; } ;;
  is-active) u=${@: -1}; grep -q inactive "$D/st_$u" 2>/dev/null && { echo inactive; exit 3; } || { echo active; exit 0; } ;;
  show) u=${@: -1}; cat "$D/rs_$u" 2>/dev/null || echo 0 ;;
  stop) for u in "$@"; do echo inactive > "$D/st_$u"; done ;;
  unmask|start) for u in "$@"; do rm -f "$D/st_$u"; done; echo "$c $*" >> "$D/calls" ;;
  *) echo "$c $*" >> "$D/calls" ;;
esac
FK
cat > $W/fake/rfkill <<'FK'
#!/bin/bash
D=$(dirname "$0")
case $1 in block) echo yes > $D/rf;; unblock) echo no > $D/rf;; list) echo "0: phy0: Wireless LAN"; echo "	Soft blocked: $(cat $D/rf 2>/dev/null || echo no)";; esac
FK
chmod +x $W/fake/*; echo OFF > $W/run/interruttore; echo "100 1 0 0" > $W/enc

echo "-- 4a. installa solo da FERMO"
echo ON > $W/run/interruttore; ab installa $W/pkg/banco-1; chk "interruttore ON -> rifiuta" 30 $?
echo OFF > $W/run/interruttore
rm $W/enc; ab installa $W/pkg/banco-1; chk "velocita' ignota -> rifiuta" 30 $?
echo "100 1 0 0" > $W/enc
( while true; do echo "$RANDOM 1 0 0" > $W/enc.t; mv $W/enc.t $W/enc; sleep 0.05; done ) & GIRA=$!
ab installa $W/pkg/banco-1; chk "ruota che gira -> rifiuta" 30 $?
kill $GIRA 2>/dev/null; wait $GIRA 2>/dev/null; echo "100 1 0 0" > $W/enc
ab installa $W/pkg/banco-3; chk "FIRMA FALSA: installazione rifiutata" 40 $?
chk "  e non e' stato scritto niente" 0 "$(ls $W/data/asmile/versioni 2>/dev/null | grep -c .)"
ab installa $W/pkg/banco-1; chk "installa banco-1 (firma vera, fermo)" 0 $?
chk "  attiva -> banco-1" banco-1 "$(basename $(readlink $W/data/asmile/attiva))"
chk "  file di versione non scrivibile" 1 "$(echo x >> $W/data/asmile/versioni/banco-1/files/pi/power/master_switch.py 2>/dev/null && echo 0 || echo 1)"
ab installa $W/pkg/banco-1; chk "stessa versione di nuovo -> rifiuta (o ancora in prova)" 31 $?
python3 "$SIC/verifica_versione.py" $W/data/asmile/attiva --pub $PUB1 --stato-dir $W/data/sicurezza >/dev/null 2>&1
chk "  stato.json armabile" true "$(python3 -c "import json;print(str(json.load(open('$W/data/sicurezza/stato.json'))['armabile']).lower())")"

echo "-- 4b. la versione sana diventa 'buona' dopo i minuti di funzionamento"
BM=1 ab sorveglia; chk "sorveglia (10 s)" 0 $?
ab stato >/dev/null; chk "  dopo 10 s non ancora buona" "None" "$(python3 -c "import json;print(json.load(open('$W/data/asmile/prova.json')).get('stato')=='confermata' and 'buona' or 'None')")"
for i in 1 2 3 4 5 6; do ab sorveglia >/dev/null; done
ASMILE_BUONA_MIN=0.1 true
chk "  prova.json confermata" confermata "$(python3 -c "import json;print(json.load(open('$W/data/asmile/prova.json'))['stato'])")"
chk "  buona -> banco-1" banco-1 "$(basename $(readlink $W/data/asmile/buona))"

echo "-- 4c. versione nuova CHE CRASHA -> ritorno alla buona da sola"
ab installa $W/pkg/banco-2; chk "installa banco-2" 0 $?
chk "  attiva -> banco-2, buona resta banco-1" "banco-2 banco-1" "$(basename $(readlink $W/data/asmile/attiva)) $(basename $(readlink $W/data/asmile/buona))"
ab sorveglia
echo failed > $W/fake/st_speed_limiter_v3.service
ab sorveglia
chk "  attiva tornata a banco-1" banco-1 "$(basename $(readlink $W/data/asmile/attiva))"
chk "  banco-2 marcata respinta" respinta "$(python3 -c "import json;print(json.load(open('$W/data/asmile/prova.json'))['stato'])")"
chk "  messaggio d'allarme lasciato" 1 "$(ls $W/data/sicurezza/da_avvisare 2>/dev/null | grep -c . | awk '{print ($1>0)}')"
rm $W/fake/st_speed_limiter_v3.service
ab installa $W/pkg/banco-2; chk "banco-2 non si reinstalla (immutabile, nome usato)" 41 $?

echo "-- 4d. servizio che si riavvia da solo in prova"
ab installa $W/pkg/banco-4; chk "installa banco-4" 0 $?
ab sorveglia; echo 3 > $W/fake/rs_master_switch.service; ab sorveglia
chk "  riavvio da solo -> banco-1" banco-1 "$(basename $(readlink $W/data/asmile/attiva))"; rm -f $W/fake/rs_master_switch.service

echo "-- 4e. FILE CAMBIATO nella versione in prova -> al boot torna alla buona"
ab installa $W/pkg/banco-5; chk "installa banco-5" 0 $?
chmod -R u+w $W/data/asmile/versioni/banco-5 2>/dev/null; chflags -R nouchg $W/data/asmile/versioni/banco-5 2>/dev/null
echo "# riga infilata" >> $W/data/asmile/versioni/banco-5/files/pi/autonomous/soglie.py
ab avvio; chk "  avvio: torna a banco-1" banco-1 "$(basename $(readlink $W/data/asmile/attiva))"
chk "  stato.json armabile con la buona" true "$(python3 -c "import json;print(str(json.load(open('$W/data/sicurezza/stato.json'))['armabile']).lower())")"

echo "-- 4f. file cambiato anche nella BUONA -> la guida NON si arma"
chmod -R u+w $W/data/asmile/versioni/banco-1; echo "# manomessa" >> $W/data/asmile/versioni/banco-1/files/pi/power/safe_shutdown.py
ab avvio; chk "  avvio: codice 20, nessuna versione valida" 20 $?
chk "  stato.json armabile=false" false "$(python3 -c "import json;print(str(json.load(open('$W/data/sicurezza/stato.json'))['armabile']).lower())")"
chk "  codice 11 nello stato" 11 "$(python3 -c "import json;print(json.load(open('$W/data/sicurezza/stato.json'))['codice'])")"

echo "-- 4g. troppi avvii in prova senza conferma (blocchi/riavvii)"
chmod -R u+w $W/data; rm -rf $W/data; mkdir -p $W/data; ab installa $W/pkg/banco-1 >/dev/null; python3 - <<PY
import json,os; p="$W/data/asmile/prova.json"; d=json.load(open(p)); d["stato"]="confermata"; json.dump(d,open(p,"w"))
os.symlink("versioni/banco-1","$W/data/asmile/buona")
PY
ab installa $W/pkg/banco-2 >/dev/null; for i in 1 2 3 4; do ab avvio; done
chk "  4 avvii in prova -> banco-1" banco-1 "$(basename $(readlink $W/data/asmile/attiva))"

echo "== 5. modo GUIDA / FERMO (comandi finti)"
M() { [ -f $W/enc ] && touch $W/enc; env ASMILE_SIC=$W/data/sicurezza ASMILE_RUN=$W/run ASMILE_SYSTEMCTL=$W/fake/systemctl ASMILE_RFKILL=$W/fake/rfkill ASMILE_ENC_FILE=$W/enc ASMILE_V0_ATTESA=0.2 python3 "$SIC/modo.py" "$@" >>$W/modo.out 2>&1; }
echo ON > $W/run/interruttore; M guida; chk "guida" 0 $?
chk "  wifi bloccato" yes "$(cat $W/fake/rf)"; chk "  tailscaled fermo" inactive "$(cat $W/fake/st_tailscaled.service)"; chk "  asmile-ota fermo" inactive "$(cat $W/fake/st_asmile-ota.service)"
M fermo; chk "fermo con interruttore ON -> rifiuta" 4 $?; chk "  wifi ancora bloccato" yes "$(cat $W/fake/rf)"
echo OFF > $W/run/interruttore; echo "5 1 0 0" > $W/enc
( while true; do echo "$RANDOM 1 0 0" > $W/enc.t; mv $W/enc.t $W/enc; sleep 0.05; done ) & GIRA=$!
M fermo; chk "fermo con ruota che gira -> rifiuta" 4 $?; kill $GIRA 2>/dev/null; wait $GIRA 2>/dev/null
echo "5 1 0 0" > $W/enc; M fermo; chk "fermo con OFF e ruota ferma" 0 $?
chk "  wifi acceso" no "$(cat $W/fake/rf)"; chk "  modo FERMO" FERMO "$(cat $W/run/modo)"
M guida; chk "ritorno in guida" 0 $?; chk "  modo GUIDA" GUIDA "$(cat $W/run/modo)"

echo; echo "RISULTATO: $OK ok, $KO falliti"
[ $KO = 0 ]
