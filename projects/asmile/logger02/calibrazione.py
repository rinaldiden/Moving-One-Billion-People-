#!/usr/bin/env python3
"""calibrazione.py — mezz'ora davanti al tabellone su logger02 (Daniele 05/12).

  calibrazione.py inizio [--min 60]   modalita' calibrazione del firmware (POST /calib?min=N sulla A: registra anche da
                                      ferma, niente pausa ne' sonno; la B segue la A) e SEGNA la sessione di A e di B come
                                      CALIBRAZIONE in logger/depth/registro_calib.json: non e' un giro, quindi niente
                                      manovre, situazioni, dataset di guida, monitor dy dei giri.
  calibrazione.py stato               quanto manca (imu.calib_resta_s) e quale sessione sta registrando
  calibrazione.py fine                chiude la modalita' (min=0): dopo 2 minuti ferma la A torna a dormire come sempre

Il firmware che gira ha /calib dal 27/11 (hw3-def-20261127-calib, poi in tutte le versioni, sorgente ramo
logger02-carica-sveglio). La sessione si legge da /api/stato di ogni scheda; la B DIRETTA sul suo IP (mai il proxy /b).
"""
import argparse, json, os, sys, urllib.request

QUI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, QUI)
sys.path.insert(0, os.path.join(QUI, "..", "logger", "depth"))
import flotta                                              # noqa: E402
from registro_calib import segna_calibrazione            # noqa: E402

UNITA = "logger02"


def stato(host):
    return json.loads(urllib.request.urlopen(f"http://{host}/api/stato", timeout=6).read())


def host_a():
    for h in (UNITA, flotta.tailscale(UNITA), flotta.ip_a(UNITA)):
        if not h:
            continue
        try:
            stato(h)
            return h
        except Exception:
            pass
    sys.exit("logger02 non risponde (dorme? muovi un attimo la bici per svegliarlo)")


def sessioni(ha):
    sa = stato(ha)["rec"].get("sessione", "")
    sb, perche = "", ""
    ib = flotta.ip_b(UNITA)
    try:
        sb = stato(ib)["rec"].get("sessione", "") if ib else ""
        perche = "" if ib else "IP della B non in flotta.csv"
    except Exception as e:
        perche = f"B non risponde diretta ({e})"
    return sa, sb, perche


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("azione", choices=["inizio", "stato", "fine"])
    ap.add_argument("--min", type=int, default=60)
    a = ap.parse_args()
    ha = host_a()
    if a.azione == "inizio":
        r = urllib.request.urlopen(urllib.request.Request(f"http://{ha}/calib?min={a.min}", method="POST"), timeout=8).read()
        print(r.decode())
        sa, sb, perche = sessioni(ha)
        if not sa:
            sys.exit("la A non dice quale sessione registra: segnala a mano con registro_calib.py segna-calibrazione")
        segna_calibrazione(UNITA, sa, "A", f"tabellone, modalita' calibrazione {a.min} min (calibrazione.py)")
        print(f"sessione A {sa} segnata come CALIBRAZIONE")
        if sb:
            segna_calibrazione(UNITA, sb, "B", f"tabellone, camera B della sessione A {sa}")
            print(f"sessione B {sb} segnata come CALIBRAZIONE")
        else:
            print(f"ATTENZIONE: sessione B non segnata: {perche}. Va segnata a mano (registro_calib.py segna-calibrazione logger02 <sessione B> --scheda B)")
    elif a.azione == "fine":
        print(urllib.request.urlopen(urllib.request.Request(f"http://{ha}/calib?min=0", method="POST"), timeout=8).read().decode())
    st = stato(ha)
    print(f"A: sessione {st['rec'].get('sessione')} registra={st['rec'].get('registra')} "
          f"calibrazione ancora {st.get('imu', {}).get('calib_resta_s', '?')} s")


if __name__ == "__main__":
    main()
