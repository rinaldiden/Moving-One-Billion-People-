#!/usr/bin/env python3
"""video_confronto_v5.py — Asmile tempo_v5 (3 s di video + sensori, allenato sulla lettura del maestro) rigiocato in ordine di
tempo su una sessione di PROVA, nello stile STANDARD di video_confronto.py: fotogramma rettificato, corridoio 1,30 m fino a 15 m,
oggetti del maestro con distanza STEREO, sotto le righe DANIELE / ASMILE / MAESTRO e la striscia degli ultimi 20 s.
Sopra: ARANCIONE = corridoio PREVISTO da Asmile tempo_v5; AZZURRO = dove Daniele e' passato davvero (ruota + giroscopio);
grigio sottile = corridoio di bordo di oggi (sterzo + imbardata, L 2,5 m). Le previsioni di Asmile cambiano a 5 Hz (come a bordo)
e restano ferme fra un passo e l'altro. Solo i tratti IN MOTO (quelli letti dal maestro); il tempo scritto e' quello del video intero.
Scrive anche <uscita>.md con i disaccordi (minuto del video): frenate di Daniele che Asmile non prende, frenate in piu' di Asmile,
causa diversa da quella del maestro.
Uso: ~/.asmile_depth_venv/bin/python training/virtuale/video_confronto_v5.py <sessione> [--uscita asmile-loggers/_confronti_v5/<sess>_v5.mp4]
     (prima: tempo_v5.py prova, che salva ~/.asmile_seg_models/pi/runs/tempo_v5/rigioco_<sess>.npz)
"""
import argparse, json, math, os, subprocess, sys, time
import numpy as np, cv2

HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
sys.path.insert(0, os.path.join(ROOT, "pi", "autonomous")); sys.path.insert(0, os.path.join(ROOT, "logger", "depth"))
sys.path.insert(0, os.path.join(ROOT, "training", "segmentation", "modello_pi")); sys.path.insert(0, os.path.join(ROOT, "training", "traiettoria"))
from stereo_common import Calib                     # noqa: E402
from piccolino.oggetti import CROP, W_IN            # noqa: E402
from tempo_v5 import CAUSE, RUN, RIS                # noqa: E402
import prove_corridoio as PC                        # noqa: E402

LOGS = os.path.join(ROOT, "asmile-loggers")
HW = 0.65
ARANCIO, AZZURRO, GRIGIO = (0, 140, 255), (255, 200, 0), (150, 150, 150)
STRISCIA_S = 20.0


def hh(s):
    return f"{int(s // 60):02d}:{s % 60:04.1f}"


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("sessione"); ap.add_argument("--uscita"); a = ap.parse_args()
    sess = a.sessione
    out = a.uscita or os.path.join(LOGS, "_confronti_v5", f"{sess}_v5.mp4"); os.makedirs(os.path.dirname(out), exist_ok=True)
    L = [json.loads(l) for l in open(os.path.join(LOGS, "_maestro_video", f"{sess}.jsonl"))]
    testa = L[0]; fot = [x for x in L if x["tipo"] == "fotogramma"]; ev = [x for x in L if x["tipo"] == "frenata" and not x.get("prova")]
    rg = np.load(os.path.join(RUN, f"rigioco_{sess}.npz")); so = float(rg["soglia"])
    assert len(rg["t_ms"]) == len(fot)
    tf = rg["t_ms"] / 1000.0; t0v = testa["t0_ms"] / 1000.0
    cal = Calib.load(os.path.join(ROOT, testa["calib"])); R = cal.rectify()
    f, cx, cy = R["focal_px"], R["P1"][0, 2], R["P1"][1, 2]
    from montaggio import montaggio
    h_cam, pitch, _ = montaggio("asmile-001", os.path.join(ROOT, testa["montaggio"]))
    cw, ch, y0 = CROP; x0 = (1280 - cw) // 2; sc = W_IN / cw
    OW, OH, BH = 1024, 576, 176; k2 = OW / W_IN

    def proj(X, Z):
        ang = math.atan2(h_cam, Z) - math.radians(pitch)
        return int((cx + f * X / Z - x0) * sc * k2), int((cy + f * math.tan(ang) - y0) * sc * k2)

    sd = os.path.join(LOGS, "asmile-001", sess)
    import csv
    tms = [int(r["t_ms"]) for r in csv.DictReader(open(os.path.join(sd, "frames_right.csv"))) if (r.get("t_ms") or "").strip().isdigit()]
    vid = sd + "_right.h264"
    p = subprocess.Popen(["nice", "-n", "10", "ffmpeg", "-nostdin", "-loglevel", "quiet", "-f", "h264", "-i", vid, "-fps_mode", "passthrough",
                          "-pix_fmt", "gray", "-f", "rawvideo", "-"], stdout=subprocess.PIPE, stdin=subprocess.DEVNULL)
    vw = cv2.VideoWriter(out, cv2.VideoWriter_fourcc(*"mp4v"), 15.0, (OW, OH + BH))
    zz = np.array(PC.ZG); zdis = zz[zz >= 1.0]
    frena_a = rg["frena"]; pf = rg["p_freno"]
    in_fr = np.array([r["in_frenata"] for r in fot]); vv = np.array([r["v"] for r in fot]); acc = np.array([r["acc"] for r in fot])
    i = -1; n = 0; t_start = time.time()
    while True:
        b = p.stdout.read(1024000)
        if len(b) < 1024000:
            break
        i += 1
        if i >= len(tms):
            break
        ti = tms[i] / 1000.0
        j = int(np.searchsorted(tf, ti + 1e-3)) - 1                      # ultimo passo di Asmile gia' calcolato
        if j < 0 or ti - tf[j] > 0.25:
            continue                                                    # fuori dai tratti in moto
        r = fot[j]
        g = np.frombuffer(b, np.uint8).reshape(800, 1280)
        rect = cv2.remap(g, R["m1x"], R["m1y"], cv2.INTER_LINEAR)
        base = cv2.cvtColor(cv2.resize(rect[y0:y0 + ch, x0:x0 + cw], (OW, OH), interpolation=cv2.INTER_AREA), cv2.COLOR_GRAY2BGR)
        # corridoio di bordo (sottile), vero (azzurro), previsto da Asmile (arancione)
        for xs, col, sp in ((rg["x_bordo"][j], GRIGIO, 1), (np.array([np.nan if q is None else q for q in r["x_vero"]]), AZZURRO, 2), (rg["x"][j], ARANCIO, 2)):
            ok = np.isfinite(xs) & (zz >= 1.0)
            if ok.sum() < 3:
                continue
            sx = [proj(x - HW, z) for x, z in zip(xs[ok], zz[ok])]; dx = [proj(x + HW, z) for x, z in zip(xs[ok], zz[ok])]
            cv2.polylines(base, [np.array(sx, np.int32)], False, col, sp, cv2.LINE_AA); cv2.polylines(base, [np.array(dx, np.int32)], False, col, sp, cv2.LINE_AA)
        for zr in (5, 10, 15):
            iz = int(np.argmin(abs(zz - zr))); xa = rg["x"][j][iz]; p1, p2 = proj(xa - HW, zr), proj(xa + HW, zr)
            cv2.line(base, p1, p2, ARANCIO, 1); cv2.putText(base, f"{zr} m", (p2[0] + 4, p2[1] + 4), 0, 0.4, (255, 255, 255), 1)
        for o in (r.get("oggetti") or [])[:6]:
            if o["fonte"] == "sfondo" or o["d"] < 1.5:
                continue
            z = o["d"] + 0.30; xm = 0.5 * (o["xs0"] + o["xs1"]); u_, v_ = proj(xm, max(z, 1.0)); dentro = o["zona"] == "dentro"
            cv2.circle(base, (u_, v_), 5, (0, 0, 255) if dentro else (200, 200, 200), -1)
            cv2.putText(base, f"{o['classe']} {o['d']:.1f}m" + (f" ttc {o['ttc']:.1f}s" if o.get("ttc") and dentro else ""), (u_ - 40, max(14, v_ - 10)),
                        0, 0.45, (255, 255, 255) if dentro else (180, 180, 180), 1, cv2.LINE_AA)
        for o in (r.get("sam3") or []):
            if o["classe"] in ("persona", "bici", "veicolo", "stop") and o["d"] <= 20:
                u_, v_ = proj(o["x"], max(o["d"] + 0.3, 1.0))
                cv2.putText(base, f"[SAM3] {o['nome']} {o['d']:.1f}m", (u_ - 40, max(14, v_ + 16)), 0, 0.42, (0, 255, 255) if o["zona"] == "dentro" else (140, 200, 200), 1, cv2.LINE_AA)
        cv2.rectangle(base, (OW - 360, 6), (OW - 6, 70), (0, 0, 0), -1)
        cv2.putText(base, "arancione = corridoio previsto da Asmile v5 (video)", (OW - 352, 22), 0, 0.42, ARANCIO, 1, cv2.LINE_AA)
        cv2.putText(base, "azzurro = dove e' passato Daniele davvero", (OW - 352, 42), 0, 0.42, AZZURRO, 1, cv2.LINE_AA)
        cv2.putText(base, "grigio = corridoio di bordo di oggi (sterzo+giro)", (OW - 352, 62), 0, 0.42, GRIGIO, 1, cv2.LINE_AA)
        # barra sotto
        bar = np.zeros((BH, OW, 3), np.uint8)
        fr_d = bool(in_fr[j]) or (-acc[j] > 0.8 and vv[j] > 1.0)
        cv2.putText(bar, f"DANIELE  {vv[j] * 3.6:4.1f} km/h  decel {max(-acc[j], 0):.1f} m/s2  " + ("FRENA" if fr_d else ("fermo" if vv[j] < 1.0 else "guida")),
                    (8, 22), 0, 0.6, (60, 60, 255) if fr_d else (230, 230, 230), 2 if fr_d else 1, cv2.LINE_AA)
        ca = CAUSE[int(rg["causa"][j].argmax())]
        col_a = (0, 0, 255) if frena_a[j] else ((0, 200, 255) if pf[j] > 0.5 * so else (0, 170, 0))
        cv2.putText(bar, f"ASMILE   {'FRENA' if frena_a[j] else 'guida'}  p {pf[j]:.2f} (soglia {so:.2f})  decel attesa {rg['dec'][j][0]:.1f} m/s2"
                    + (f"  causa: {ca}" if pf[j] > 0.5 * so else ""), (8, 48), 0, 0.6, col_a, 2 if frena_a[j] else 1, cv2.LINE_AA)
        prox = [e for e in ev if 0 <= e["t_ms"] / 1000 - ti <= 3.0 or e["t_ms"] / 1000 <= ti <= e["t_ms"] / 1000 + e["durata_s"]]
        txt_m = f"MAESTRO  minaccia nel corridoio vero: {r.get('minaccia') or '-'}" + (f" ttc {r['ttc_min']:.1f} s" if r.get("ttc_min") else "") \
            + (f"   |   frenata di Daniele: causa {prox[0]['causa']} ({prox[0]['causa_da']})" if prox else "")
        cv2.putText(bar, txt_m[:118], (8, 72), 0, 0.5, (220, 220, 140), 1, cv2.LINE_AA)
        cv2.putText(bar, f"{sess}  video {hh(ti - t0v)}  f{i}   PROVA: mai vista da Asmile in allenamento", (8, 94), 0, 0.42, (170, 170, 170), 1, cv2.LINE_AA)
        X0, X1 = 90, OW - 10; W_ = X1 - X0; ta = ti - STRISCIA_S
        cv2.putText(bar, "Daniele", (8, 126), 0, 0.42, (220, 220, 220), 1); cv2.putText(bar, "Asmile", (8, 158), 0, 0.42, (220, 220, 220), 1)
        k0 = int(np.searchsorted(tf, ta))
        for k in range(k0, j + 1):
            x = X0 + int((tf[k] - ta) / STRISCIA_S * W_)
            fd = in_fr[k] or (-acc[k] > 0.8 and vv[k] > 1.0)
            cv2.line(bar, (x, 114), (x, 130), (40, 40, 230) if fd else ((80, 80, 80) if vv[k] < 1.0 else (0, 110, 0)), 3)
            hgt = int(min(pf[k] / max(so, 1e-3), 1.5) / 1.5 * 16)
            cv2.line(bar, (x, 162), (x, 162 - hgt), (0, 0, 255) if frena_a[k] else (0, 170, 170), 3)
        cv2.line(bar, (X1, 110), (X1, 166), (255, 255, 255), 1); cv2.putText(bar, "-20 s", (X0, 110), 0, 0.35, (160, 160, 160), 1)
        vw.write(np.vstack([base, bar])); n += 1
        if n % 900 == 0:
            print(f"{n} fotogrammi, {(time.time() - t_start) / n * 1000:.0f} ms/fot", flush=True)
    p.kill(); vw.release()
    # disaccordi
    ris = json.load(open(RIS)) if os.path.exists(RIS) else {}
    lista = [x for x in ris.get("frenate_prova", []) if x["sessione"] == sess]
    in_piu = [x for x in ris.get("frenate_in_piu", []) if x["sessione"] == sess]
    with open(os.path.splitext(out)[0] + ".md", "w") as fo:
        fo.write(f"# Asmile v5 (video, 3 s di storia) — {sess}\n\nVideo: `{os.path.relpath(out, ROOT)}` (minuti:secondi del video intero; "
                 f"nel mp4 ci sono solo i tratti in moto). Sessione di PROVA: mai vista da Asmile in allenamento ne' per scegliere la soglia "
                 f"({so:.2f}, dalla validazione).\n\n")
        pr = [x for x in lista if x["presa"]]
        fo.write(f"Frenate di Daniele: **{len(lista)}**, Asmile le prende (sopra soglia nei 2 s prima): **{len(pr)}**. Frenate in piu' di Asmile: **{len(in_piu)}**.\n\n")
        fo.write("## Daniele frena e Asmile NO\n\n" + "".join(f"- {hh(x['t_video_s'])} da {x['v0_kmh']:.0f} km/h, causa del maestro: {x['causa_maestro']} ({x['causa_da']})\n"
                                                         for x in lista if not x["presa"]) + "\n")
        fo.write("## Daniele frena e Asmile SI'\n\n" + "".join(f"- {hh(x['t_video_s'])} da {x['v0_kmh']:.0f} km/h, {x['anticipo_s']} s prima; causa maestro "
                                                         f"{x['causa_maestro']}, Asmile {x['causa_asmile']}\n" for x in pr) + "\n")
        fo.write("## Asmile frena e Daniele NO\n\n" + "".join(f"- {hh(x['t_video_s'])} per {x['durata_s']} s\n" for x in in_piu) + "\n")
        fo.write("## Causa diversa da quella del maestro (2 s prima di ogni frenata di Daniele)\n\n" +
                 "".join(f"- {hh(x['t_video_s'])}: maestro {x['causa_maestro']} ({x['causa_da']}), Asmile {x['causa_asmile']}\n"
                         for x in lista if x["causa_asmile"] != x["causa_maestro"]) + "\n")
    print(f"FATTO {n} fotogrammi -> {out}")


if __name__ == "__main__":
    main()
