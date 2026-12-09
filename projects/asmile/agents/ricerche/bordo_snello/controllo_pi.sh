#!/bin/bash
# controllo_pi.sh — gira SUL Pi (da banco_pi.sh): il Pi e' libero per il banco? exit 0 = si'. Sola lettura.
# In un file a parte: se il testo stesse sulla riga di comando di bash, pgrep -f troverebbe bash stesso.
# v3 (asmile-bordo-misura 09/12): throttled conta solo sui bit CORRENTI (& 0xF: sottotensione, frequenza limitata, throttling,
# limite termico ADESSO); i bit storici (16-19: "e' successo dall'avvio") sono solo un avviso. I nomi dei servizi NON sono
# presi per buoni dal repo: si elencano quelli attivi sul Pi e si rifiuta se uno somiglia alla visione/guida.
r=0
pgrep -f "[d]ual_cam_recorder" >/dev/null && { echo "REGISTRA: registratore delle camere attivo"; r=1; }
ATT=$(systemctl list-units --type=service --state=active --no-legend --plain 2>/dev/null | awk '{print $1}')
echo "servizi attivi che somigliano a camere/visione/guida:"; echo "$ATT" | grep -Ei "asmile|avoid|ombra|seg|camer|record|depth|piccolino|guida" | sed 's/^/  /'
if echo "$ATT" | grep -Eiq "ombra|avoid|asmile-main|asmile\.service|seg_|depth|piccolino|guida|record"; then echo "SERVIZIO DI VISIONE/GUIDA ATTIVO"; r=1; fi
pgrep -f "[-]m asmile( |$)|[s]eg_ombra|[a]void_collision" >/dev/null && { echo "VISIONE IN ESECUZIONE (asmile/seg_ombra/avoid)"; r=1; }
t=$(vcgencmd measure_temp | tr -dc "0-9."); th=$(vcgencmd get_throttled | cut -d= -f2); l=$(cut -d" " -f1 /proc/loadavg)
echo "temp $t  throttled $th  load $l"
awk -v t="$t" "BEGIN{exit !(t > 70)}" && { echo "TROPPO CALDO"; r=1; }
(( (th & 0xF) != 0 )) && { echo "THROTTLED ADESSO ($th)"; r=1; }
(( (th & 0xF0000) != 0 )) && echo "avviso: throttling/sottotensione avvenuti dall'avvio ($th), non adesso"
awk -v l="$l" "BEGIN{exit !(l > 2.5)}" && { echo "CARICO ALTO"; r=1; }
exit $r
