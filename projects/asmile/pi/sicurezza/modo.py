#!/usr/bin/env python3
"""modo.py — GUIDA / FERMO. In GUIDA la rete e' spenta del tutto; in FERMO rete e aggiornamenti sono permessi.

  modo.py guida            sempre permesso (e' il modo piu' restrittivo): rfkill block wifi, tailscaled e asmile-ota
                           fermati e mascherati (--runtime: spariscono al riavvio, che parte in GUIDA), asmile-guida.target.
  modo.py fermo [--attendi] solo se l'interruttore master e' OFF *e* la bici e' ferma (ruota: nessun conto dell'encoder in 1,5 s).
                           Se un dato manca o e' vecchio: NON si apre la rete (fail-closed). --attendi riprova ogni 2 s
                           finche' le condizioni ci sono, oppure si ferma se l'interruttore torna ON.
  modo.py stato | puo-fermo
Dati letti (scritti dalla patch del master_switch / sensor_hub): $ASMILE_RUN/interruttore ("ON"/"OFF"), /tmp/encoder_wheel_cum.
Tutto registrato in /data/sicurezza/modo.log. Mai riavvia nulla, mai tocca freno/GPIO.
"""
import os, subprocess, sys, time

RUN = os.environ.get("ASMILE_RUN", "/run/asmile")
SIC = os.environ.get("ASMILE_SIC", "/data/sicurezza")
ENC = os.environ.get("ASMILE_ENC_FILE", "/tmp/encoder_wheel_cum")      # "<cum> <t_mono_s> <sterzo> <ruota>"
SYSTEMCTL = os.environ.get("ASMILE_SYSTEMCTL", "systemctl")
RFKILL = os.environ.get("ASMILE_RFKILL", "rfkill")
ATTESA_V0 = float(os.environ.get("ASMILE_V0_ATTESA", "1.5"))
RETE = ["tailscaled.service"]
AGGIORNAMENTI = ["asmile-ota.service", "asmile-ota.timer"]


def log(msg):
    try:
        os.makedirs(SIC, exist_ok=True)
        with open(os.path.join(SIC, "modo.log"), "a") as f:
            f.write(time.strftime("%F %T ") + msg + "\n")
    except OSError:
        pass
    print("[modo]", msg)


def run(*cmd):
    try:
        return subprocess.run(list(cmd), capture_output=True, text=True, timeout=30)
    except Exception as e:
        class R:
            returncode, stdout, stderr = 127, "", repr(e)
        return R()


def interruttore():
    try:
        return open(os.path.join(RUN, "interruttore")).read().strip().upper()
    except OSError:
        return None


def _cum():
    try:
        return float(open(ENC).read().split()[0]), time.time() - os.path.getmtime(ENC)
    except (OSError, ValueError, IndexError):
        return None, None


def fermo_ok():
    """(True, '') solo se interruttore OFF e ruota ferma. Dato mancante/vecchio = False."""
    sw = interruttore()
    if sw != "OFF":
        return False, f"interruttore non OFF ({sw})"
    a, eta = _cum()
    if a is None or eta > 3:
        return False, "encoder ruota assente o vecchio: velocita' non nota"
    time.sleep(ATTESA_V0)
    b, eta = _cum()
    if b is None or eta > 3:
        return False, "encoder ruota assente o vecchio"
    if b != a:
        return False, "la ruota gira (velocita' non zero)"
    if interruttore() != "OFF":
        return False, "interruttore tornato ON"
    return True, ""


def scrivi_modo(m):
    try:
        os.makedirs(RUN, exist_ok=True)
        with open(os.path.join(RUN, "modo.tmp"), "w") as f:
            f.write(m)
        os.replace(os.path.join(RUN, "modo.tmp"), os.path.join(RUN, "modo"))
    except OSError:
        pass


def leggi_modo():
    try:
        return open(os.path.join(RUN, "modo")).read().strip()
    except OSError:
        return None


def guida():
    run(SYSTEMCTL, "mask", "--runtime", *AGGIORNAMENTI, *RETE)
    run(SYSTEMCTL, "stop", *AGGIORNAMENTI, *RETE)
    run(RFKILL, "block", "wifi")
    run(SYSTEMCTL, "start", "asmile-guida.target")
    ok = True
    for u in RETE + AGGIORNAMENTI:
        if run(SYSTEMCTL, "is-active", u).returncode == 0:
            log(f"ERRORE: {u} e' ancora attivo in GUIDA"); ok = False
    if "Soft blocked: yes" not in run(RFKILL, "list", "wifi").stdout:
        log("ERRORE: wifi non risulta bloccato"); ok = False
    scrivi_modo("GUIDA")
    log("modo GUIDA " + ("(rete spenta)" if ok else "(CON ERRORI)"))
    return 0 if ok else 3


def fermo(attendi=False):
    while True:
        ok, perche = fermo_ok()
        if ok:
            break
        if not attendi:
            log(f"FERMO rifiutato: {perche}")
            return 4
        if interruttore() == "ON":
            log("attesa FERMO annullata: interruttore ON")
            return 5
        time.sleep(2)
    run(SYSTEMCTL, "unmask", "--runtime", *AGGIORNAMENTI, *RETE)
    run(RFKILL, "unblock", "wifi")
    run(SYSTEMCTL, "start", "asmile-fermo.target")
    run(SYSTEMCTL, "start", *RETE)
    scrivi_modo("FERMO")
    log("modo FERMO (rete e aggiornamenti permessi)")
    return 0


def main():
    c = sys.argv[1] if len(sys.argv) > 1 else "stato"
    if c == "guida":
        sys.exit(guida())
    if c == "fermo":
        sys.exit(fermo("--attendi" in sys.argv))
    if c == "puo-fermo":
        ok, p = fermo_ok(); print("si" if ok else "no: " + p); sys.exit(0 if ok else 1)
    print(leggi_modo() or "sconosciuto")


if __name__ == "__main__":
    main()
