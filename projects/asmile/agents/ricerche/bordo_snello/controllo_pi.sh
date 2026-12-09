#!/bin/bash
# controllo_pi.sh — gira SUL Pi (da banco_pi.sh): il Pi e' libero per il banco? exit 0 = si'. Sola lettura.
# In un file a parte: se il testo stesse sulla riga di comando di bash, pgrep -f troverebbe bash stesso.
r=0
pgrep -f "[d]ual_cam_recorder" >/dev/null && { echo "REGISTRA: registratore delle camere attivo"; r=1; }
for u in ombra_giro avoid_collision asmile-main; do systemctl is-active --quiet $u 2>/dev/null && { echo "SERVIZIO ATTIVO: $u"; r=1; }; done
pgrep -f "[-]m asmile( |$)|[s]eg_ombra|[a]void_collision" >/dev/null && { echo "VISIONE IN ESECUZIONE (asmile/seg_ombra/avoid)"; r=1; }
t=$(vcgencmd measure_temp | tr -dc "0-9."); th=$(vcgencmd get_throttled | cut -d= -f2); l=$(cut -d" " -f1 /proc/loadavg)
echo "temp $t  throttled $th  load $l"
awk -v t="$t" "BEGIN{exit !(t > 70)}" && { echo "TROPPO CALDO"; r=1; }
[ "$th" = "0x0" ] || { echo "THROTTLED $th"; r=1; }
awk -v l="$l" "BEGIN{exit !(l > 2.5)}" && { echo "CARICO ALTO"; r=1; }
exit $r
