#!/usr/bin/env python3
"""amt22_set_zero_sterzo.py — #001: mette lo ZERO dell'AMT22 dello sterzo (comando 0x00 0x70 del datasheet Same Sky), con conferma.

Serve UNA volta dopo il montaggio dell'encoder sull'uscita della 1:5 (08/12): lo zero deve finire nei ~135 gradi di encoder FUORI
dalla corsa, cosi' la corsa (~225 gradi di encoder) non attraversa mai il salto 16383->0. Come (PROTOCOLLO.md, passo 2):
  1. cinghia tesa, manubrio spinto a mano a FINE CORSA SINISTRA e tenuto fermo -> questo script -> zero al finecorsa SX;
  2. cinghia allentata, manubrio fermo a fine corsa SX, la puleggia da 20 denti si gira di 4 DENTI (72 gradi) nel verso in cui
     gira quando il manubrio va verso DESTRA, poi cinghia ritesa -> lo zero sta 72 gradi FUORI dalla corsa.
  Controllo: calib_bordo rifiuta se la corsa attraversa il salto o un finecorsa e' a meno di 20 gradi di encoder dal salto.

Rifiuta se: il daemon SPI sta leggendo il bus (fermalo: sudo systemctl stop encoder_spi_sterzo), la bici si muove (encoder ruota
del ponte Arduino vecchio o che cambia), l'encoder sterzo si muove (datasheet: "encoder must be stationary"), letture con checkbit
sbagliati, stdin non e' un terminale. Chiede di scrivere ZERO a mano. Dopo: rilegge e controlla che la posizione sia ~0.
Non comanda nessun motore. Registro in /data/logging/encoder_spi_sterzo/set_zero_<ora>.json.
Uso (sul Pi):  python3 amt22_set_zero_sterzo.py
"""
import argparse
import json
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import amt22_spi_sterzo as A

WHEEL = "/tmp/encoder_wheel"
TOLL_RUOTA = 20          # count encoder ruota in 1 s (bici ferma)
TOLL_STERZO = 8          # count sterzo in 1 s (12 bit = passi da 4)


def ruota():
    try:
        return int(open(WHEEL).read().strip()), time.time() - os.path.getmtime(WHEEL) < 0.5
    except (OSError, ValueError):
        return None, False


def bici_ferma(attesa=1.0, ruota_fn=ruota, dormi=time.sleep):
    a, fa = ruota_fn()
    if a is None or not fa:
        return False, "encoder ruota assente o vecchio (/tmp/encoder_wheel): non posso sapere se la bici e' ferma"
    dormi(attesa)
    b, fb = ruota_fn()
    if b is None or not fb:
        return False, "encoder ruota sparito durante il controllo"
    d = min((b - a) % 16384, (a - b) % 16384)
    return (d <= TOLL_RUOTA), f"ruota {d} count in {attesa:g} s"


def sterzo_fermo(enc, secondi=1.0, dormi=time.sleep):
    """(ok, mediana, perche): letture valide per `secondi`, tutte entro TOLL_STERZO."""
    v, err = [], 0
    t0 = time.monotonic()
    while time.monotonic() - t0 < secondi:
        p, ok = enc.leggi()
        if ok:
            v.append(p)
        else:
            err += 1
        dormi(0.002)
    if len(v) < 20:
        return False, None, f"poche letture valide ({len(v)}, checkbit sbagliati {err}): cablaggio?"
    if err > 0.05 * (len(v) + err):
        return False, None, f"troppi checkbit sbagliati ({err} su {len(v) + err}): cablaggio/disturbi"
    d = sorted(((x - v[0] + A.CPR // 2) % A.CPR) - A.CPR // 2 for x in v)     # srotolato attorno alla prima (zero vicino)
    if d[-1] - d[0] > TOLL_STERZO:
        return False, None, f"sterzo in movimento ({d[-1] - d[0]} count in {secondi:g} s): tienilo fermo"
    med = (v[0] + d[len(d) // 2]) % A.CPR
    return True, med, f"fermo a {med} ({len(v)} letture, {err} scartate)"


def set_zero(enc, chiedi=input, tty=None, ruota_fn=ruota, dormi=time.sleep, daemon_attivo=None, reg_dir=A.REG_DIR):
    tty = sys.stdin.isatty() if tty is None else tty
    if not tty:
        return False, "stdin non e' un terminale: lo ZERO lo scrive Daniele a mano"
    if (daemon_attivo if daemon_attivo is not None else _daemon_attivo()):
        return False, "il daemon SPI sta leggendo il bus: sudo systemctl stop encoder_spi_sterzo, poi ripeti"
    ok, perche = bici_ferma(ruota_fn=ruota_fn, dormi=dormi)
    if not ok:
        return False, f"bici non ferma o non verificabile: {perche}"
    ok, p0, perche = sterzo_fermo(enc, dormi=dormi)
    if not ok:
        return False, perche
    print(f"encoder sterzo ora: {p0} ({p0 * 360.0 / A.CPR:.1f} gradi di encoder). {perche}")
    print("Il manubrio e' SPINTO A FINE CORSA SINISTRA e fermo? Questo punto diventa lo ZERO dell'encoder (resta in memoria).")
    if chiedi("scrivi ZERO per mettere lo zero qui (altro = niente): ").strip() != "ZERO":
        return False, "non confermato: niente fatto"
    ok, _ = bici_ferma(attesa=0.2, ruota_fn=ruota_fn, dormi=dormi)
    ok2, p1, _ = sterzo_fermo(enc, secondi=0.3, dormi=dormi)
    if not (ok and ok2) or abs(p1 - p0) > TOLL_STERZO:
        return False, "qualcosa si e' mosso dopo la conferma: niente fatto, ripeti"
    prima, valida = enc.set_zero()
    dormi(0.4)                                                    # reset + start-up 200 ms
    ok, p2, perche = sterzo_fermo(enc, secondi=0.5, dormi=dormi)
    dist0 = None if p2 is None else min(p2, A.CPR - p2)
    esito = dict(quando=time.strftime("%Y-%m-%dT%H:%M:%S"), pos_prima=p0, risposta_comando=prima, risposta_valida=valida,
                 pos_dopo=p2, distanza_da_zero=dist0, ok=bool(ok and dist0 is not None and dist0 <= TOLL_STERZO))
    try:
        os.makedirs(reg_dir, exist_ok=True)
        json.dump(esito, open(os.path.join(reg_dir, time.strftime("set_zero_%Y%m%d_%H%M%S.json")), "w"), indent=1)
    except OSError:
        pass
    if not esito["ok"]:
        return False, f"dopo il comando l'encoder legge {p2} ({perche}): zero NON confermato. Encoder multi-turn (niente set-zero)? Ripeti"
    return True, (f"ZERO fatto: prima {p0}, ora {p2}. Ora: cinghia allentata, manubrio fermo a fine corsa SX, puleggia da 20 denti "
                  f"girata di 4 denti nel verso in cui gira quando il manubrio va a DESTRA, cinghia ritesa (PROTOCOLLO passo 2)")


def _daemon_attivo():
    try:
        x = open(A.F_STEER_T).readline().split()
        return time.monotonic() - float(x[1]) < 1.0
    except (OSError, ValueError, IndexError):
        return False


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--dev", default=A.DEV)
    ap.add_argument("--spi-hz", type=int, default=A.HZ_SPI)
    a = ap.parse_args(argv)
    enc = A.Amt22(A.BusLinux(a.dev, a.spi_hz))
    ok, msg = set_zero(enc)
    print(("OK: " if ok else "RIFIUTO: ") + msg)
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()
