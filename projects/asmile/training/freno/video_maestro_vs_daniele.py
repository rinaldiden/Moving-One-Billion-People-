#!/usr/bin/env python3
"""video_maestro_vs_daniele.py — maestro (30/11, Daniele: "voglio vedere una sessione come la lavora il maestro, dove
frenerebbe e dove ho frenato io"). Un mp4 della sessione (camera di riferimento rettificata, quella dell'ombra) con sopra:
  - riquadri degli ostacoli che il maestro vede (stereo / cose SAM 3 / sfondo), con distanza e classe
  - banda in alto: MAESTRO (libero / stretto / FRENATA / EMERGENZA + perche') e DANIELE (frena / no, decel, velocita')
  - linea del tempo in basso su tutta la sessione: rosso = Daniele frena, arancio = frenata maestro, viola = emergenza
Stessa decisione di bordo di confronta_daniele.py (avoid_collision/decisione.py sugli estratti dello stadio A).
Uso: video_maestro_vs_daniele.py <sessione> [--uscita file.mp4]"""
import argparse, csv, json, os, subprocess, sys
import numpy as np, cv2
HERE = os.path.dirname(os.path.abspath(__file__)); ASM = os.path.abspath(os.path.join(HERE, "..", ".."))
sys.path.insert(0, os.path.join(ASM, "training", "depth")); sys.path.insert(0, os.path.join(ASM, "pi", "autonomous"))
import depth_seg_001 as D                                   # noqa: E402
import ombra_ostacoli_001 as O                              # noqa: E402
from avoid_collision.decisione import Decisore, profili    # noqa: E402
from avoid_collision.percezione import carica_config       # noqa: E402
from confronta_daniele import frenate_daniele, K           # noqa: E402

OUT_W, OUT_H, BANDA, LINEA = 960, 600, 70, 60
COLW, A_MAX = 120, 2.5           # colonne di frenata ai lati (Daniele a sinistra, maestro a destra), scala 0-2.5 m/s2
COL = {"frenata": (0, 140, 255), "emergenza": (200, 0, 200), "stretto": (0, 220, 220), None: (0, 200, 0)}
FONTE = {"stereo": (255, 255, 0), "cose": (0, 165, 255), "sfondo": (180, 180, 180), "stop": (0, 0, 255)}


def vel_dec(f):
    T, C = [], []
    for r in csv.DictReader(open(f)):
        try:
            T.append(int(r["t_ms"]) / 1000); C.append(float(r["enc_wheel_cum"]))
        except (ValueError, TypeError):
            pass
    T, C = np.array(T), np.array(C); dt = np.median(np.diff(T)); n = max(1, int(0.15 / dt)); m = max(1, int(0.25 / dt))
    v = np.zeros_like(T); v[n:-n] = np.abs(C[2 * n:] - C[:-2 * n]) * K / (T[2 * n:] - T[:-2 * n])
    a = np.zeros_like(T); a[m:-m] = (v[2 * m:] - v[:-2 * m]) / (T[2 * m:] - T[:-2 * m])
    return T, v, -a


def colonna(a, colore, nome, attiva):
    """colonna che sale con l'intensita' di frenata (decelerazione m/s2), stessa scala per tutti e due."""
    c = np.full((OUT_H, COLW, 3), 25, np.uint8)
    top, bot = 50, OUT_H - 40; hh = bot - top
    for g in np.arange(0, A_MAX + 1e-6, 0.5):
        y = int(bot - g / A_MAX * hh); cv2.line(c, (20, y), (COLW - 20, y), (70, 70, 70), 1)
        cv2.putText(c, f"{g:.1f}", (0, y + 4), cv2.FONT_HERSHEY_PLAIN, 0.8, (120, 120, 120), 1)
    a = float(np.clip(a, 0, A_MAX)); y = int(bot - a / A_MAX * hh)
    cv2.rectangle(c, (30, y), (COLW - 22, bot), colore if attiva else (90, 90, 90), -1)
    cv2.putText(c, f"{a:.1f}", (34, 36), cv2.FONT_HERSHEY_SIMPLEX, 0.8, (255, 255, 255), 2)
    cv2.putText(c, nome, (8, OUT_H - 14), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 255, 255), 2)
    return c


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("sessione"); ap.add_argument("--uscita", default=None); a = ap.parse_args()
    sess = a.sessione
    righe = [json.loads(l) for l in open(os.path.join(D.LOGS, "_ombra_freno", sess + ".jsonl"))]
    meta, R = righe[0], righe[1:]
    f_s = os.path.join(D.LOGS, "_sensors", "sensors", meta["file_sensori"])
    Dz = Decisore(carica_config(), profili(), 0.55)
    dec = {r["f"]: (r, Dz.passo(r["ts"], r["v"], r["blob"], r["cieco"] or r["stale"])) for r in R}
    fs = sorted(dec)
    ST, SV, SD = vel_dec(f_s)
    ev = frenate_daniele(f_s)
    t0, t1 = R[0]["ts"], R[-1]["ts"]
    fr = list(csv.DictReader(open(os.path.join(D.LOGS, sess, "frames_left.csv"))))

    # linea del tempo (una volta sola): Daniele sopra, maestro sotto
    tl = np.full((LINEA, OUT_W, 3), 30, np.uint8)
    X = lambda t: int((t - t0) / (t1 - t0) * (OUT_W - 1))
    fren_d = np.zeros(len(ST), bool)                  # solo le frenate vere di Daniele (>= 0.6 s, come confronta_daniele)
    for e in ev:
        k = int(np.searchsorted(ST, e["t0"]))
        while k < len(ST) and SD[k] > 0.15:
            fren_d[k] = True; k += 1
    for t, fd in zip(ST, fren_d):
        if fd and t0 <= t <= t1:
            cv2.line(tl, (X(t), 4), (X(t), 26), (0, 0, 230), 1)
    for f in fs:
        r, x = dec[f]
        if x["livello"] in ("frenata", "emergenza", "stretto"):
            cv2.line(tl, (X(r["ts"]), 32), (X(r["ts"]), 56), COL[x["livello"]], 1)
    for e in ev:
        if t0 <= e["t0"] <= t1:
            cv2.putText(tl, str(e["n"]), (X(e["t0"]) + 1, 14), cv2.FONT_HERSHEY_PLAIN, 0.8, (255, 255, 255), 1)
    cv2.putText(tl, "DANIELE", (2, 24), cv2.FONT_HERSHEY_PLAIN, 0.9, (200, 200, 255), 1)
    cv2.putText(tl, "MAESTRO", (2, 54), cv2.FONT_HERSHEY_PLAIN, 0.9, (200, 255, 200), 1)

    out = a.uscita or os.path.join(D.LOGS, "_ombra_freno", f"video_{sess}.mp4")
    H_TOT = BANDA + OUT_H + LINEA
    ff = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "bgr24", "-s", f"{OUT_W + 2 * COLW}x{H_TOT}",
                           "-framerate", "15", "-i", "-", "-c:v", "libx264", "-preset", "veryfast", "-crf", "23",
                           "-pix_fmt", "yuv420p", out], stdin=subprocess.PIPE)
    rc = O.setup(); sc = OUT_W / D.W
    vL = os.path.join(D.LOGS, f"{sess}_right.h264")             # riferimento dell'ombra (cam0 = DESTRA)
    j, causa = 0, None
    for i, g in enumerate(D.gray_frames(vL)):
        if i >= len(fr):
            break
        ts = int(fr[i]["t_ms"]) / 1000
        if ts < t0 - 1 or ts > t1 + 1:
            continue
        while j + 1 < len(fs) and fs[j + 1] <= i:
            j += 1
        r, x = dec[fs[j]]
        if x["livello"] in ("frenata", "emergenza", "stretto") and x.get("d") is not None:
            causa = x                                       # l'ostacolo che ha fatto scattare la frenata resta scritto
        elif x["livello"] not in ("frenata", "emergenza", "stretto"):
            causa = None
        Lr = cv2.remap(g, rc.r["m1x"], rc.r["m1y"], cv2.INTER_LINEAR)
        img = cv2.cvtColor(cv2.resize(Lr, (OUT_W, OUT_H)), cv2.COLOR_GRAY2BGR)
        for b in r["blob"]:
            if "box" not in b or b["d"] > 12:
                continue
            x0, y0, x1, y1 = [int(v * sc) for v in b["box"]]
            c = FONTE.get(b.get("fonte"), (255, 255, 0)); dentro = b["xr0"] <= 0.55 and b["xr1"] >= -0.55
            if causa and b["d"] == causa["d"] and b.get("classe") == causa.get("classe"):
                c = (0, 0, 255); cv2.rectangle(img, (x0 - 3, y0 - 3), (x1 + 3, y1 + 3), c, 4)
            cv2.rectangle(img, (x0, y0), (x1, y1), c, 2 if dentro else 1)
            cv2.putText(img, f"{b['d']:.1f}m {b.get('classe') or ''}", (x0, max(12, y0 - 4)), cv2.FONT_HERSHEY_SIMPLEX, 0.45, c, 1)
        # banda
        ban = np.full((BANDA, OUT_W, 3), 20, np.uint8)
        liv = x["livello"] if x["livello"] in COL else None
        txt = "MAESTRO: " + ((liv or "libero").upper())
        if liv and causa:
            txt += f"  per: {causa.get('classe') or 'ostacolo stereo'} a {causa['d']:.1f} m ({causa.get('fonte') or ''})"
        if r["cieco"] or r["stale"]:
            txt += "  [CIECO]"
        cv2.rectangle(ban, (0, 0), (OUT_W, 32), COL[liv] if liv else (40, 40, 40), -1)
        cv2.putText(ban, txt, (8, 23), cv2.FONT_HERSHEY_SIMPLEX, 0.65, (255, 255, 255), 2)
        k = int(np.clip(np.searchsorted(ST, ts), 0, len(ST) - 1))
        fren = bool(fren_d[k])
        txt2 = f"DANIELE: {'FRENA' if fren else '-'}  decel {SD[k]:+.1f} m/s2   {SV[k] * 3.6:4.1f} km/h   t {ts - t0:5.1f} s  f {i}"
        cv2.rectangle(ban, (0, 36), (OUT_W, BANDA), (0, 0, 200) if fren else (40, 40, 40), -1)
        cv2.putText(ban, txt2, (8, 61), cv2.FONT_HERSHEY_SIMPLEX, 0.65, (255, 255, 255), 2)
        lin = tl.copy(); cv2.line(lin, (X(ts), 0), (X(ts), LINEA), (255, 255, 255), 2)
        a_d = SD[max(0, k - 3):k + 4].mean()                     # Daniele: decel misurata dalla ruota (media 0.1 s)
        a_m = (x.get("a_voluta") or 0.0) if liv in ("frenata", "emergenza") else 0.0   # maestro: decel che chiederebbe
        cL = colonna(a_d if fren else max(a_d, 0), (0, 0, 220), "DANIELE", fren)
        cR = colonna(a_m, COL[liv] if liv else (90, 90, 90), "MAESTRO", a_m > 0)
        pad = lambda m: np.hstack([np.full((m.shape[0], COLW, 3), 20, np.uint8), m, np.full((m.shape[0], COLW, 3), 20, np.uint8)])
        ff.stdin.write(np.vstack([pad(ban), np.hstack([cL, img, cR]), pad(lin)]).tobytes())
    ff.stdin.close(); ff.wait()
    print(out)


if __name__ == "__main__":
    main()
