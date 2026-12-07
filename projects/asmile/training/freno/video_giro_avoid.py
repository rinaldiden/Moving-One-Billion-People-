#!/usr/bin/env python3
"""video_giro_avoid.py — maestro (30/11, Daniele: "dimmi perche' ha frenato e cos'ha visto, montalo nel video, fermalo a ogni
frenata avoid e indicami cosa l'ha fatto frenare"). Dal giro VERO con avoid_collision collegato sul Pi:
  - camera di riferimento (video_right.h264, cam1) rettificata, con i blob che avoid ha usato (dal suo registro) proiettati sulla
    strada: barra alla distanza dell'ostacolo, larga quanto lui rispetto al percorso; rosso spesso = quello che ha fatto frenare;
  - banda: livello di avoid, distanza, velocita' (ruota), angolo del servo e decel dal registro del limiter, eta' dell'immagine;
  - a ogni frenata ESEGUITA dal limiter (av_applicato, frenata/emergenza/stretto in moto) il video si FERMA 3 s con il motivo.
Il corridoio e' quello VERO: corridoio.py del Pi rigiocato sul sensor_hub del giro (ruota, sterzo, giroscopio), largo 1,30 m.
Uso: video_giro_avoid.py <cartella giro> [--da HH:MM:SS] [--a HH:MM:SS]"""
import argparse, csv, datetime, glob, json, math, os, subprocess, sys
import numpy as np, cv2
HERE = os.path.dirname(os.path.abspath(__file__)); ASM = os.path.abspath(os.path.join(HERE, "..", ".."))
sys.path.insert(0, os.path.join(ASM, "logger", "depth")); sys.path.insert(0, os.path.join(ASM, "pi", "autonomous"))
from stereo_common import Calib    # noqa: E402
from corridoio import Corridoio, VelRuota   # noqa: E402
import sterzo_calib as SC   # noqa: E402  calib sterzo per EPOCA del file (07/12: dal 04/12 l'encoder sale verso SX)

W, H, OW, OH, BANDA = 1280, 800, 960, 600, 96
H_CAM, PITCH, MUSO, HW = 0.828, math.radians(7.4), 0.3, 0.65     # corridoio 1,30 m (Daniele 30/11)
COL = {"frenata": (0, 140, 255), "emergenza": (200, 0, 200), "stretto": (0, 220, 220), "pronto": (120, 120, 0)}
T = lambda t: datetime.datetime.fromtimestamp(t).strftime("%H:%M:%S")


def gray_frames(path):
    p = subprocess.Popen(["ffmpeg", "-v", "error", "-i", path, "-fps_mode", "passthrough", "-f", "rawvideo", "-pix_fmt", "gray", "-"],
                         stdout=subprocess.PIPE)
    while True:
        b = p.stdout.read(W * H)
        if len(b) < W * H:
            p.kill(); return
        yield np.frombuffer(b, np.uint8).reshape(H, W)


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("cartella"); ap.add_argument("--da", default="00:00:00"); ap.add_argument("--a", default="23:59:59")
    a = ap.parse_args(); d = a.cartella
    cal = Calib.load(os.path.join(ASM, "logger", "depth", "calib_asmile-001.json")); R = cal.rectify()
    f, cx, cy = R["focal_px"], R["P1"][0, 2], R["P1"][1, 2]
    sc = OW / W
    def u_px(X, Z): return int((cx + f * X / Z) * sc)
    def v_px(Z): return int((cy + f * math.tan(math.atan2(H_CAM, Z) - PITCH)) * sc)
    av = [json.loads(l) for l in open(glob.glob(os.path.join(d, "avoid_collision_*.jsonl"))[0])]
    av = [r for r in av if "f" in r and "t_wall" in r]
    av_f = {r["f"]: r for r in av}
    fs = sorted(av_f)
    lim = list(csv.DictReader(open(sorted(glob.glob(os.path.join(d, "attivo_*.csv")))[-1])))
    lt = np.array([float(r["t_wall"]) for r in lim])
    # frenate eseguite dal limiter (inizio episodio, in moto)
    # episodi di frenata VERA: avoid in frenata/emergenza/stretto (non 'pronto') + limiter che esegue, in moto; un episodio nuovo
    # comincia solo dopo >= 1,5 s senza frenare (il limiter alterna esegue/non esegue riga per riga)
    avt = np.array([r["t_wall"] for r in av])
    def liv_avoid(t):
        return av[int(np.clip(np.searchsorted(avt, t) - 1, 0, len(av) - 1))].get("cosa")
    fren, t_ult = [], -1e9
    for r in lim:
        t = float(r["t_wall"])
        on = (r["av_applicato"] == "True" and float(r["v"] or 0) > 0.3 and float(r["angolo"] or 0) > 0.5
              and liv_avoid(t) in ("frenata", "emergenza", "stretto"))
        if on:
            if t - t_ult >= 1.5:
                fren.append(t)
            t_ult = t
    fren = [t for t in fren if a.da <= T(t) <= a.a]
    f_sens = sorted(glob.glob(os.path.join(d, "sensors_*.csv")))[-1]
    cal_s = SC.calib_file(f_sens)                             # epoca sterzo del file sensori (non gli zeri di oggi)
    cor = Corridoio("asmile-001", calib=cal_s); vr = VelRuota(cor.par["m_per_count_ruota"])
    sens = []
    for x in csv.DictReader(open(f_sens)):
        try:
            sens.append((int(x["t_ms"]) / 1000, int(float(x["enc_steer_raw"])), int(float(x["enc_wheel_cum"])), float(x["imu_gz_dps"])))
        except (ValueError, TypeError):
            pass
    si = 0
    out = os.path.join(d, "video_giro_avoid_frenate.mp4")
    ff = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "bgr24", "-s", f"{OW}x{OH + BANDA}", "-framerate", "30",
                           "-i", "-", "-c:v", "libx264", "-preset", "veryfast", "-crf", "24", "-pix_fmt", "yuv420p", out], stdin=subprocess.PIPE)
    fr = list(csv.DictReader(open(os.path.join(d, "frames_right.csv"))))
    j, n_fren, fatte = 0, 0, set()
    elenco = []
    for i, g in enumerate(gray_frames(os.path.join(d, "video_right.h264"))):
        if i < fs[0]:
            continue
        while j + 1 < len(fs) and fs[j + 1] <= i:
            j += 1
        r = av_f[fs[j]]
        if not (a.da <= T(r["t_wall"]) <= a.a):
            if T(r["t_wall"]) > a.a:
                break
            continue
        k = int(np.clip(np.searchsorted(lt, r["t_wall"]), 0, len(lim) - 1)); L = lim[k]
        img = cv2.cvtColor(cv2.resize(cv2.remap(g, R["m1x"], R["m1y"], cv2.INTER_LINEAR), (OW, OH)), cv2.COLOR_GRAY2BGR)
        # corridoio VERO: sensor_hub rigiocato fino all'istante del fotogramma
        t_img = int(fr[i]["t_ms"]) / 1000 if i < len(fr) else None
        while t_img is not None and si < len(sens) and sens[si][0] <= t_img:
            tt, st, cum, gz = sens[si]; cor.update(tt, st, vr.update(tt, cum), gz); si += 1
        zs = np.linspace(1.5, 20, 40); xp = cor.x_percorso(zs)
        sx = np.array([(u_px(x - HW, z), v_px(z)) for x, z in zip(xp, zs)], np.int32)
        dx = np.array([(u_px(x + HW, z), v_px(z)) for x, z in zip(xp, zs)], np.int32)
        cv2.polylines(img, [sx], False, (255, 255, 255), 2); cv2.polylines(img, [dx], False, (255, 255, 255), 2)
        for Z in (3, 5, 10, 20):
            x = float(cor.x_percorso(np.array([Z]))[0])
            cv2.line(img, (u_px(x - HW, Z), v_px(Z)), (u_px(x + HW, Z), v_px(Z)), (255, 255, 255), 1)
            cv2.putText(img, f"{Z:g} m", (u_px(x + HW, Z) + 4, v_px(Z)), cv2.FONT_HERSHEY_PLAIN, 0.9, (255, 255, 255), 1)
        lv = r.get("cosa") if r.get("cosa") in COL else None
        for b in (r.get("blob") or []):
            dd, x0, x1, hh = b[:4]; Z = dd + MUSO
            if Z <= 0.5:
                continue
            causa = lv in ("frenata", "emergenza") and r.get("d") is not None and abs(dd - r["d"]) < 0.05
            dentro = x0 <= HW and x1 >= -HW
            c = (0, 0, 255) if causa else ((0, 200, 255) if dentro else (180, 180, 180))
            xpz = float(cor.x_percorso(np.array([Z]))[0])
            y = v_px(Z); ua, ub = sorted((u_px(x0 + xpz, Z), u_px(x1 + xpz, Z)))
            top = int(y - f * sc * hh / Z)
            cv2.rectangle(img, (ua, top), (ub, y), c, 4 if causa else 2)
            cv2.putText(img, f"{dd:.1f}m h{hh:.2f}", (ua, max(12, top - 4)), cv2.FONT_HERSHEY_SIMPLEX, 0.5, c, 1)
        ban = np.full((BANDA, OW, 3), 25, np.uint8)
        cv2.rectangle(ban, (0, 0), (OW, 34), COL.get(lv, (45, 45, 45)), -1)
        txt = f"AVOID: {(lv or 'libero').upper()}" + (f"  ostacolo a {r['d']:.2f} m" if r.get("d") is not None else "") + f"   {r.get('motivo', '')[:40]}"
        cv2.putText(ban, txt, (8, 24), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 255, 255), 2)
        txt2 = (f"{T(r['t_wall'])}  v {float(L['v'] or 0) * 3.6:4.1f} km/h  servo {float(L['angolo'] or 0):4.1f} gradi  decel {float(L['dec'] or 0):+.2f}"
                f"  limiter: {'ESEGUE' if L['av_applicato'] == 'True' else '-'}  immagine {r.get('eta_img_s', 0) * 1000:.0f} ms")
        cv2.putText(ban, txt2, (8, 62), cv2.FONT_HERSHEY_SIMPLEX, 0.55, (255, 255, 255), 1)
        cv2.putText(ban, "rosso = ostacolo che fa frenare  arancio = nel corridoio  grigio = fuori  bianco = corridoio VERO 1,30 m (sterzo+giroscopio)",
                    (8, 86), cv2.FONT_HERSHEY_PLAIN, 0.9, (200, 200, 200), 1)
        frame = np.vstack([ban, img])
        ff.stdin.write(frame.tobytes())
        # STOP a ogni frenata eseguita
        tf = next((t for t in fren if t not in fatte and t <= r["t_wall"] + 0.05), None)
        if tf is not None:
            fatte.add(tf); n_fren += 1
            Lf = lim[int(np.clip(np.searchsorted(lt, tf), 0, len(lim) - 1))]
            rc = next((x for x in av if tf - 0.6 <= x["t_wall"] <= tf + 0.3 and x.get("d") is not None
                       and x.get("cosa") in ("frenata", "emergenza")), None)
            if rc is not None:
                r = rc
            Lf = dict(Lf, av_livello=liv_avoid(tf))
            ferma = frame.copy()
            cv2.rectangle(ferma, (0, BANDA + OH - 70), (OW, BANDA + OH), (0, 0, 0), -1)
            perche = (f"FRENATA {n_fren}: {Lf['av_livello']} a {float(Lf['v'] or 0) * 3.6:.1f} km/h"
                      + (f" - ostacolo STEREO a {r['d']:.2f} m" if r.get("d") is not None else ""))
            b0 = next((b for b in (r.get("blob") or []) if r.get("d") is not None and abs(b[0] - r["d"]) < 0.05), None)
            det = (f"largo da {b0[1]:+.2f} a {b0[2]:+.2f} m dal percorso, alto {b0[3]:.2f} m" if b0 else
                   ("passaggio stretto: ostacolo di lato vicino alla sagoma" if Lf["av_livello"] == "stretto" else "ostacolo tenuto (rilascio 1 s)"))
            cv2.putText(ferma, perche, (10, BANDA + OH - 42), cv2.FONT_HERSHEY_SIMPLEX, 0.75, (0, 0, 255), 2)
            cv2.putText(ferma, det, (10, BANDA + OH - 12), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 255, 255), 1)
            for _ in range(90):
                ff.stdin.write(ferma.tobytes())
            elenco.append(f"{n_fren}. {T(tf)} {perche} | {det}")
    ff.stdin.close(); ff.wait()
    open(os.path.join(d, "frenate_giro.txt"), "w").write("\n".join(elenco) + "\n")
    print(out); print("\n".join(elenco))


if __name__ == "__main__":
    main()
