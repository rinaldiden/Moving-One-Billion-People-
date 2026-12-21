#!/usr/bin/env python3
"""video_asmile_vede.py — COSA VEDE ASMILE, nel formato deciso con Daniele (video del 09/11
~/Desktop/asmile_depth_segmentazione_20s): oggetti segmentati colorati per distanza (rosso vicino -> blu 20 m) col contorno
della famiglia, etichetta "classe distanza", corridoio 1,30 m con tacche 3/5/10/15 m (stima di Asmile dall'encoder) e in
azzurro il percorso VERO di Daniele, riquadro del primo ostacolo nel corridoio + decisione presa A BORDO (registro), riquadro
con la depth stereo intera, barra con velocita'/sterzo/frenata di Daniele.
Gira con i PACCHETTI VERI di Asmile (pi/autonomous/asmile: ingresso, depth stereo, segmentazione) e i modelli del manifesto.
Cartelli stop, semafori e linee di stop sono marcati a parte (Daniele 03/12: "non ha visto uno stop").
Uso: ~/.asmile_depth_venv/bin/python training/virtuale/video_asmile_vede.py <sessione> <sensori.csv> <registro_asmile.jsonl>
         <uscita.mp4> [--da F] [--a F] [--ogni 1]
"""
import argparse, csv, json, math, os, subprocess, sys, time
import numpy as np, cv2

HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
AUT = os.path.join(ROOT, "pi", "autonomous")
sys.path.insert(0, AUT); sys.path.insert(0, os.path.join(ROOT, "logger", "depth")); sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(ROOT, "training", "segmentation", "dataset_corridoio"))
from asmile import ingresso, depth, segmentazione          # noqa: E402
from piccolino.oggetti import Oggetti, Z_MAX, MEZZA_LARGHEZZA_M   # noqa: E402
from corridoio import Corridoio, VelRuota                  # noqa: E402
import sterzo_calib as SC   # noqa: E402  calib sterzo per EPOCA del file (07/12: dal 04/12 l'encoder sale verso SX)
from stereo_common import Calib                            # noqa: E402
from costruisci import _leggi_uno                          # noqa: E402
import percorso_vero as PV                                 # noqa: E402  UNICA funzione del percorso vero
from video_piccolino import colore                         # noqa: E402
from video_confronto import leggi_registro, COL, IN_MOTO, FRENA_DANIELE   # noqa: E402

FAM = {"veicolo": (255, 140, 30), "persona": (60, 60, 255), "bici": (220, 60, 200), "animale": (0, 200, 120),
       "ostacolo": (0, 140, 255), "vetro": (230, 230, 0)}
SEGNALI = {11: ("STOP", (0, 0, 255)), 13: ("semaforo", (0, 255, 255)), 33: ("linea stop", (0, 0, 255))}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("sessione"); ap.add_argument("sensori"); ap.add_argument("registro"); ap.add_argument("uscita")
    ap.add_argument("--da", type=int, default=0); ap.add_argument("--a", type=int, default=10 ** 9); ap.add_argument("--ogni", type=int, default=1)
    a = ap.parse_args()
    M = json.load(open(os.path.join(ROOT, "config", "asmile_001.json"))); P = M["pacchetti"]
    mod = os.path.expanduser("~/.asmile_seg_models/pi")
    cal = Calib.load(os.path.join(ROOT, M["calib"])); R = cal.rectify()
    n_ = float(np.linalg.norm(cal.T)); fB = R["focal_px"] * n_ / (1000.0 if n_ > 10 else 1.0)
    f, cx, cy = R["focal_px"], R["P1"][0, 2], R["P1"][1, 2]
    ing = ingresso.Ingresso(R)
    dep = depth.Depth(os.path.join(mod, P["depth"]["modello"]), fB, 4)
    seg = segmentazione.Segmentazione(os.path.join(mod, P["segmentazione"]["modello"]), 4)
    ogg = Oggetti(f, cx, cy, montaggio_path=os.path.join(ROOT, M["montaggio"]))
    lim = SC.calib_file(a.sensori)                            # epoca sterzo del file sensori (07/12), non gli zeri di oggi
    cor = Corridoio("asmile-001", calib=lim); vr = VelRuota(cor.par["m_per_count_ruota"])
    sens = _leggi_uno(a.sensori); dec, _ = leggi_registro(a.registro)
    # SEGMENTAZIONE DI BORDO (Daniele 03/12): il Pi segmenta ~3 volte al secondo e la tiene ferma fino alla successiva; nel
    # registro ogni decisione dice quanti secondi aveva la segmentazione (eta_classi_s) -> istanti veri delle segmentazioni
    # di bordo. Qui si segmenta SOLO su quei fotogrammi, con lo stesso modello, e la si tiene ferma come a bordo.
    t_seg = np.array(sorted({round(d[0] - d[2]["eta_classi_s"], 2) for d in dec if d[2].get("eta_classi_s") is not None}))
    print(f"segmentazioni di bordo nel registro: {len(t_seg)}", flush=True)
    tv = np.array([s[0] for s in sens]); vr2 = VelRuota(cor.par["m_per_count_ruota"]); vv = np.array([vr2.update(s[0], s[2]) for s in sens])
    gza = np.array([s[3] for s in sens]); vs = np.convolve(vv, np.ones(25) / 25, mode="same"); acc = np.gradient(vs, tv)
    def leggi_ts(cam):
        return [(int(r["t_ms"]), int(r["sensor_ts_ns"])) for r in csv.DictReader(open(os.path.join(a.sessione, f"frames_{cam}.csv"), errors="ignore"))
                if (r.get("t_ms") or "").strip().isdigit() and (r.get("sensor_ts_ns") or "").strip().isdigit()]
    FL, FR = leggi_ts("left"), leggi_ts("right")
    tms = [x[0] for x in FL]
    # 03/12: nei FILE la destra puo' essere partita 1-2 fotogrammi prima -> coppie per ORARIO DI SCATTO, mai per indice
    tsR = np.array([x[1] for x in FR]); jR = [int(np.argmin(np.abs(tsR[max(0, k - 3):k + 4] - FL[k][1]))) + max(0, k - 3) for k in range(len(FL))]
    dts = [abs(tsR[jR[k]] - FL[k][1]) / 1e6 for k in range(len(FL))]
    print(f"coppie per orario: sfasamento per indice corretto in {sum(j != k for k, j in enumerate(jR))} fotogrammi; "
          f"scarto massimo dopo la correzione {max(dts):.2f} ms", flush=True)
    vidR = a.sessione + "_right.h264"; vidL = a.sessione + "_left.h264"
    pr = [subprocess.Popen(["ffmpeg", "-nostdin", "-loglevel", "quiet", "-f", "h264", "-i", v, "-fps_mode", "passthrough",
                            "-pix_fmt", "gray", "-f", "rawvideo", "-"], stdout=subprocess.PIPE, stdin=subprocess.DEVNULL) for v in (vidR, vidL)]
    OW, OH, BH = 1024, 576, 80; k2 = OW / ingresso.W_IN
    cw, ch, y0 = ingresso.CROP; x0 = (ingresso.W - cw) // 2; sc = ingresso.W_IN / cw
    vw = cv2.VideoWriter(a.uscita, cv2.VideoWriter_fourcc(*"mp4v"), 15.0 / a.ogni, (OW, OH + BH))
    stop_visti = []

    def proj(X, Z):
        ang = math.atan2(ogg.h_cam, Z) - math.radians(ogg.pitch_deg)
        return int((cx + f * X / Z - x0) * sc * k2), int((cy + f * math.tan(ang) - y0) * sc * k2)

    def percorso_vero(t, bias):
        """percorso vero: UNICA funzione training/virtuale/percorso_vero.py (finisce alla fermata, Daniele 21/12 22:13)."""
        i0 = int(np.searchsorted(tv, t)); i1 = int(np.searchsorted(tv, t + 30.5))
        P = PV.percorso_vero(tv[i0:i1], vv[i0:i1], cor.par["gz_segno"] * (gza[i0:i1] - bias), t, smax=Z_MAX, tmax=30.0)
        Z, X = P.avanti()
        return Z, X - cor.x_cam

    rR = {"j": -1, "b": None}

    def destra(j):                                         # legge la destra fino al fotogramma j (avanza soltanto)
        while rR["j"] < j:
            b = pr[0].stdout.read(1024000)
            if len(b) < 1024000:
                return None
            rR["j"] += 1; rR["b"] = b
        return rR["b"]

    stato_seg = {"k": None, "cls": None, "t": 0.0}
    si = di = 0; v = 0.0; i = -1; n = 0; t0 = time.time(); leg = colore(np.linspace(0, 20, 200)[None, :])[0]
    while True:
        bL = pr[1].stdout.read(1024000)
        if len(bL) < 1024000:
            break
        i += 1
        if i >= len(tms) or i > a.a:
            break
        bR = destra(jR[i])
        if bR is None:
            break
        ti = tms[i] / 1000.0
        while si < len(sens) and sens[si][0] <= ti:
            tt, st, cum, gz = sens[si]; v = vr.update(tt, cum); cor.update(tt, st, v, gz); si += 1
        while di + 1 < len(dec) and dec[di + 1][0] <= ti:
            di += 1
        if i < a.da or i % a.ogni:
            continue
        gR = np.frombuffer(bR, np.uint8).reshape(800, 1280); gL = np.frombuffer(bL, np.uint8).reshape(800, 1280)
        rif = ing(gR, "rif"); disp = dep.disparita(rif, ing(gL, "altra"))
        ks = int(np.searchsorted(t_seg, ti + 0.034)) - 1          # ultima segmentazione di bordo fatta entro questo scatto
        if ks != stato_seg["k"] or stato_seg["cls"] is None:
            stato_seg["k"] = ks; stato_seg["cls"] = seg.classi(rif); stato_seg["t"] = ti
        cls = stato_seg["cls"]
        z = (fB * ingresso.W_IN / 1152 / np.maximum(cv2.resize(disp, (ingresso.W_IN, ingresso.H_IN)), 0.05)).astype(np.float32)
        base = cv2.cvtColor(cv2.resize(rif, (OW, OH)), cv2.COLOR_GRAY2BGR)
        mac = ogg.lut[cls]; obj = np.isin(mac, ogg.contano)
        objb = cv2.resize(obj.astype(np.uint8), (OW, OH), interpolation=cv2.INTER_NEAREST) > 0
        zb = cv2.resize(z, (OW, OH)); col = colore(zb)
        base[objb] = (0.4 * base[objb] + 0.6 * col[objb]).astype(np.uint8)
        # contorni ed etichette per famiglia (componenti connesse sulla 512x288)
        for k in ogg.contano:
            nome = ogg.nomi[k]; m = (mac == k).astype(np.uint8)
            if m.sum() < 60:
                continue
            nc, lab, stt, _ = cv2.connectedComponentsWithStats(m, 8)
            for c in range(1, nc):
                if stt[c, 4] < 60:
                    continue
                mm = (lab == c).astype(np.uint8); dmed = float(np.median(z[mm > 0]))
                cs, _ = cv2.findContours(cv2.resize(mm, (OW, OH), interpolation=cv2.INTER_NEAREST), cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
                cv2.drawContours(base, cs, -1, FAM.get(nome, (255, 255, 255)), 2)
                if dmed < 10:
                    xx, yy = int(stt[c, 0] * k2), max(16, int(stt[c, 1] * k2) - 6)
                    t_ = f"{nome} {dmed:.1f} m"; (tw, th), _ = cv2.getTextSize(t_, 0, 0.5, 1)
                    cv2.rectangle(base, (xx, yy - th - 4), (xx + tw + 6, yy + 3), FAM.get(nome, (80, 80, 80)), -1)
                    cv2.putText(base, t_, (xx + 3, yy), 0, 0.5, (255, 255, 255), 1, cv2.LINE_AA)
        for c_id, (nome, cc) in SEGNALI.items():                 # cartelli stop / semafori / linee di stop
            m = (cls == c_id).astype(np.uint8)
            if m.sum() < 25:
                continue
            cs, _ = cv2.findContours(cv2.resize(m, (OW, OH), interpolation=cv2.INTER_NEAREST), cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
            cv2.drawContours(base, cs, -1, cc, 3)
            ys, xs = np.nonzero(m); dm = float(np.median(z[ys, xs]))
            cv2.putText(base, f"{nome} {dm:.1f} m", (int(xs.min() * k2), max(16, int(ys.min() * k2) - 6)), 0, 0.6, cc, 2, cv2.LINE_AA)
            if c_id == 11:
                stop_visti.append((round(ti - tms[0] / 1000, 1), round(dm, 1), int(m.sum())))
        # corridoio stimato (bianco) + percorso vero (azzurro)
        zs = np.linspace(max(cor.muso, 3.0), Z_MAX, 30); xs_ = cor.x_percorso(zs)
        sx = [proj(xx - MEZZA_LARGHEZZA_M, zz) for xx, zz in zip(xs_, zs)]; dx = [proj(xx + MEZZA_LARGHEZZA_M, zz) for xx, zz in zip(xs_, zs)]
        cv2.polylines(base, [np.array(sx + dx[::-1], np.int32)], True, (255, 255, 255), 2, cv2.LINE_AA)
        for zz in (3, 5, 10, 15):
            xx = float(cor.x_percorso(np.array([zz]))[0]); p1 = proj(xx - MEZZA_LARGHEZZA_M, zz); p2 = proj(xx + MEZZA_LARGHEZZA_M, zz)
            cv2.line(base, p1, p2, (255, 255, 255), 1); cv2.putText(base, f"{zz} m", (p2[0] + 4, p2[1] + 4), 0, 0.45, (255, 255, 255), 1, cv2.LINE_AA)
        zv, xv = percorso_vero(ti, cor.bias)
        if len(zv) > 3 and zv[-1] > 3.0:
            zz_ = np.linspace(max(cor.muso, 3.0), min(zv[-1], Z_MAX), 25); xx_ = np.interp(zz_, zv, xv)
            for sgn in (-1, 1):
                cv2.polylines(base, [np.array([proj(xx + sgn * MEZZA_LARGHEZZA_M, zz) for xx, zz in zip(xx_, zz_)], np.int32)], False, (255, 200, 0), 2, cv2.LINE_AA)
        # riquadri in alto: primo ostacolo + decisione presa a bordo
        rd = dec[di][2] if dec and abs(dec[di][0] - ti) < 1.0 else {}; liv = dec[di][1] if rd else None
        dentro = sorted([o for o in rd.get("oggetti") or [] if o.get("zona") == "dentro" and o.get("d")], key=lambda o: o["d"])
        cv2.rectangle(base, (300, 6), (720, 60), (0, 0, 0), -1); cv2.rectangle(base, (300, 6), (720, 60), (0, 165, 255), 2)
        cv2.putText(base, "PRIMO OSTACOLO NEL CORRIDOIO", (310, 24), 0, 0.45, (255, 255, 255), 1, cv2.LINE_AA)
        cv2.putText(base, f"{dentro[0]['d']:.1f} m  {dentro[0]['classe']} ({dentro[0].get('fonte')})" if dentro else "corridoio libero",
                    (310, 52), 0, 0.8, (0, 165, 255), 2, cv2.LINE_AA)
        cl = COL.get(liv, (128, 128, 128))
        cv2.rectangle(base, (300, 64), (720, 96), (0, 0, 0), -1); cv2.rectangle(base, (300, 64), (720, 96), cl, 2)
        cv2.putText(base, f"ASMILE (ombra): {(liv or '-').upper()} {rd.get('motivo') or ''}"[:52], (310, 87), 0, 0.55, cl, 2, cv2.LINE_AA)
        base[8:20, 10:210] = leg; cv2.putText(base, "0", (10, 34), 0, 0.4, (255, 255, 255), 1); cv2.putText(base, "20 m", (180, 34), 0, 0.4, (255, 255, 255), 1)
        cv2.putText(base, "rosso vicino, blu lontano", (10, 50), 0, 0.4, (255, 255, 255), 1, cv2.LINE_AA)
        cv2.putText(base, "bianco = corridoio stimato da Asmile   azzurro = dove sei passato", (10, OH - 10), 0, 0.45, (255, 255, 255), 1, cv2.LINE_AA)
        dm_ = colore(np.clip(cv2.resize(z, (240, 135)), 0, 20)); base[OH - 150:OH - 15, OW - 250:OW - 10] = dm_
        cv2.putText(base, "depth stereo (stessa scala)", (OW - 250, OH - 156), 0, 0.4, (255, 255, 255), 1, cv2.LINE_AA)
        bar = np.zeros((BH, OW, 3), np.uint8)
        k = min(int(np.searchsorted(tv, ti)), len(tv) - 1); fr = -acc[k] > FRENA_DANIELE and vv[k] > IN_MOTO
        st_deg = getattr(cor, "steer_deg", 0.0) or 0.0
        cv2.putText(bar, f"f{i}  t {ti - tms[0] / 1000:5.1f} s   v {v * 3.6:4.1f} km/h   sterzo {st_deg:+.0f} gradi   curvatura {cor.k:+.3f} 1/m   "
                    f"DANIELE: {'FRENA' if fr else ('fermo' if v < IN_MOTO else 'guida')}", (8, 26), 0, 0.55, (60, 60, 255) if fr else (0, 255, 0), 1, cv2.LINE_AA)
        cv2.putText(bar, f"Asmile a bordo: depth {P['depth']['modello']} (stereo) + segmentazione {P['segmentazione']['modello'][:40]}  |  "
                    f"segmentazione di bordo di {ti - stato_seg['t']:.2f} s fa  |  ombra: non frena", (8, 56), 0, 0.42, (200, 200, 200), 1, cv2.LINE_AA)
        vw.write(np.vstack([base, bar])); n += 1
        if n % 300 == 0:
            print(f"{n} fotogrammi, {(time.time() - t0) / n * 1000:.0f} ms/fot", flush=True)
    for p in pr:
        p.kill()
    vw.release()
    json.dump({"cartello_stop_visto": stop_visti}, open(os.path.splitext(a.uscita)[0] + "_stop.json", "w"))
    print(f"FATTO {n} fotogrammi -> {a.uscita}; cartello stop visto in {len(stop_visti)} fotogrammi")


if __name__ == "__main__":
    main()
