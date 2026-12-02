#!/usr/bin/env python3
"""stima_montaggio.py — altezza e beccheggio (pitch) delle camere di un'unita' STIMATI DAI VIDEO DI GUIDA (Daniele 02/12:
"ogni asmile della flotta eredita le piccole correzioni sul montaggio della cam dai primi km di video").

Perche': il pitch 7,4 gradi scritto nel codice (selfcalib 07/11) non e' quello di oggi. Misura del 02/12 col piano strada
della stereo: giro 01/12 15:13 129 piani su 135, altezza 0,827 m (metro 0,828) e orizzonte alla riga 434 della rettifica =
pitch circa -1 grado. Col 7,4 il piano fisso di avoid e le distanze del corridoio del piccolino in ombra erano sbagliati
(fondo immagine dato a 1,9 m invece di ~3,1 m) e B4 sembrava sbagliare di 2 volte, mentre era giusto.

Metodo: per ogni sessione, un fotogramma ogni --ogni, coppia rettificata con la calib dell'unita', SGBM di avoid
(percezione.py, fattore 0,5) e piano strada RANSAC Percezione.piano(): d(v) = a (v - vh). Dal piano: altezza = B / a
(a alla scala di lavoro: B*fatt/(a) con la focale alla stessa scala si semplifica), orizzonte vh -> pitch = atan((cy - vh)/f)
(+ = camere verso il basso). Si tengono solo i piani con buona parte di punti sul piano; risultato = mediana con p10/p90,
e si scrive config/montaggio_camera_<unita>.json SOLO se ci sono abbastanza piani e l'altezza torna col metro (+-5 cm).
Chi legge il file: pi/autonomous/montaggio.py (seg_ombra, avoid piano fisso, piccolino, corridoio).
Uso: ~/.asmile_depth_venv/bin/python training/depth/stima_montaggio.py <cartella_sessione>... [--unita asmile-001] [--ogni 30] [--scrivi]
"""
import argparse, json, math, os, subprocess, sys, time
import numpy as np, cv2

HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
sys.path.insert(0, os.path.join(ROOT, "pi", "autonomous")); sys.path.insert(0, os.path.join(ROOT, "logger", "depth"))
from avoid_collision.percezione import Percezione, carica_config   # noqa: E402
from stereo_common import Calib                                    # noqa: E402

FATT = 0.5
MIN_PIANI = 40           # sotto non si scrive niente
FRAZ_MIN = 0.35          # quota di punti sul piano per tenere una stima


def fotogrammi(sd, cam):
    v = os.path.join(sd, f"video_{cam}.h264")
    if not os.path.exists(v):
        v = f"{sd}_{cam}.h264"
    return subprocess.Popen(["ffmpeg", "-nostdin", "-loglevel", "error", "-f", "h264", "-i", v, "-fps_mode", "passthrough",
                             "-pix_fmt", "gray", "-f", "rawvideo", "-"], stdout=subprocess.PIPE, stdin=subprocess.DEVNULL)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("sessioni", nargs="+"); ap.add_argument("--unita", default="asmile-001")
    ap.add_argument("--ogni", type=int, default=30); ap.add_argument("--scrivi", action="store_true")
    ap.add_argument("--calib", default=None, help="calib da provare (default: quella della config)")
    a = ap.parse_args()
    cfg = carica_config(a.unita); cal = Calib.load(a.calib or os.path.join(ROOT, cfg["camera"]["calib"])); R = cal.rectify()
    B = float(np.linalg.norm(cal.T)) / (1000.0 if np.linalg.norm(cal.T) > 10 else 1.0)
    f, cy = R["focal_px"], R["P1"][1, 2]
    per = Percezione(cfg, f, R["P1"][0, 2], B, fattore=FATT, cy_full=cy)
    stime, per_sess = [], {}
    for sd in a.sessioni:
        pR, pL = fotogrammi(sd, "right"), fotogrammi(sd, "left")
        i, n_ok, n_tot = -1, 0, 0
        while True:
            bR, bL = pR.stdout.read(1024000), pL.stdout.read(1024000)
            if len(bR) < 1024000 or len(bL) < 1024000:
                break
            i += 1
            if i % a.ogni:
                continue
            n_tot += 1
            gR = np.frombuffer(bR, np.uint8).reshape(800, 1280); gL = np.frombuffer(bL, np.uint8).reshape(800, 1280)
            Lr = cv2.remap(gR, R["m1x"], R["m1y"], cv2.INTER_LINEAR); Rr = cv2.remap(gL, R["m2x"], R["m2y"], cv2.INTER_LINEAR)
            g = per.piano(per.disparita(Lr, Rr))
            if g is None or g[2] < FRAZ_MIN:
                continue
            s, vh_h, fr = g                              # s px/riga e vh alla scala di lavoro
            h = B / s                                    # B*fh/(fh*s): la scala si semplifica
            vh = vh_h / FATT
            stime.append((h, math.degrees(math.atan((cy - vh) / f)), os.path.basename(sd))); n_ok += 1
        pR.kill(); pL.kill()
        per_sess[os.path.basename(sd)] = [n_ok, n_tot]
        print(f"{os.path.basename(sd)}: {n_ok} piani buoni su {n_tot}", flush=True)
    if not stime:
        print("nessun piano: niente da scrivere"); return 1
    h = np.array([s[0] for s in stime]); p = np.array([s[1] for s in stime])
    ris = dict(unita=a.unita, altezza_m=round(float(np.median(h)), 3), pitch_deg=round(float(np.median(p)), 2),
               altezza_p10_p90=[round(float(np.percentile(h, 10)), 3), round(float(np.percentile(h, 90)), 3)],
               pitch_p10_p90=[round(float(np.percentile(p, 10)), 2), round(float(np.percentile(p, 90)), 2)],
               n_piani=len(stime), sessioni=per_sess, metodo="piano strada RANSAC della stereo (percezione.py) sui video di guida",
               nota="pitch nell'immagine RETTIFICATA, + = camere verso il basso; altezza dal piano, controllo col metro",
               fatto=time.strftime("%Y-%m-%d %H:%M"))
    print(json.dumps(ris, indent=1, ensure_ascii=False))
    metro = cfg["camera"].get("altezza_m")
    if len(stime) < MIN_PIANI:
        print(f"solo {len(stime)} piani (< {MIN_PIANI}): non scrivo"); return 1
    if metro and abs(ris["altezza_m"] - metro) > 0.05:
        print(f"altezza {ris['altezza_m']} lontana dal metro {metro}: non scrivo, da guardare"); return 1
    if a.scrivi:
        out = os.path.join(ROOT, "config", f"montaggio_camera_{a.unita.replace('asmile-', '')}.json")
        json.dump(ris, open(out, "w"), indent=1, ensure_ascii=False); print("scritto", out)
    return 0


if __name__ == "__main__":
    sys.exit(main())
