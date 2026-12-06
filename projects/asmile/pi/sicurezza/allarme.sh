#!/bin/sh
# allarme.sh <motivo> — hook chiamato quando il controllo di versione rifiuta. Mai bloccante, mai fallisce.
#  - lascia un messaggio in /data/sicurezza/da_avvisare/ : parte su Telegram solo quando la rete e' accesa (modo FERMO)
#    con deploy/notify.sh (in guida la rete e' spenta apposta);
#  - buzzer: 3 beep bassi (GPIO 4, come il master) se non siamo in prova a banco.
SIC=${ASMILE_SIC:-/data/sicurezza}
M=${1:-${ASMILE_MOTIVO:-motivo sconosciuto}}
mkdir -p "$SIC/da_avvisare" 2>/dev/null
echo "ASMILE: guida NON armata. $M ($(date '+%F %T'))" > "$SIC/da_avvisare/$(date +%s)_$$.txt" 2>/dev/null
if [ -z "${ASMILE_SENZA_HW:-}" ] && command -v python3 >/dev/null 2>&1; then
  python3 - <<'PY' 2>/dev/null || true
import time
try:
    import lgpio
    h = lgpio.gpiochip_open(4)
    for _ in range(3):
        lgpio.tx_pwm(h, 4, 600, 50); time.sleep(0.25); lgpio.tx_pwm(h, 4, 0, 0); time.sleep(0.15)
    lgpio.gpiochip_close(h)
except Exception:
    pass
PY
fi
exit 0
