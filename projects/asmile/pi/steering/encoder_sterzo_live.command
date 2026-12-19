#!/bin/bash
# encoder_sterzo_live.command — lettura in tempo reale dell'encoder sterzo di #001 (SOLO lettura, /tmp/encoder_steer sul Pi).
# Mostra il raw, i gradi rispetto al centro salvato sul Pi, e se il raw sta nella fascia buona per il centro
# (7500-8900: la corsa del manubrio, circa +-4750 passi, resta dentro un giro dell'encoder senza passare da 16383 a 0).
# Doppio clic dal Finder o: bash pi/steering/encoder_sterzo_live.command   (Ctrl-C per uscire)
H=${ASMILE_HOST:-asmile}
ssh -t -o ConnectTimeout=5 "$H" 'python3 -u - <<"PY"
import json, time
cal = json.load(open("/data/steering_limits_asmile-001.json"))
c = int(cal["encoder_center_raw"]); dps = float(cal["deg_per_step"]); r = float(cal.get("rapporto_encoder_manubrio", 1.0))
print(f"centro salvato sul Pi: {c}   fascia buona per il nuovo centro: 7500-8900   (Ctrl-C per uscire)\n")
while True:
    try:
        raw = int(open("/tmp/encoder_steer").read().strip())
    except Exception as e:
        print(f"\rlettura non riuscita: {e}            ", end=""); time.sleep(0.2); continue
    g = (raw - c) * dps / r
    ok = 7500 <= raw <= 8900
    stato = "\033[42m CENTRO OK \033[0m" if ok else ("\033[41m troppo ALTO: ruota verso valori piu bassi \033[0m" if raw > 8900 else "\033[43m troppo BASSO: ruota verso valori piu alti \033[0m")
    print(f"\r raw {raw:5d}   {g:+7.1f} gradi dal centro salvato   {stato}          ", end="", flush=True)
    time.sleep(0.1)
PY'
