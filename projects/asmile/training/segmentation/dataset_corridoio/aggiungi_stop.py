#!/usr/bin/env python3
"""aggiungi_stop.py — fotogrammi IN PIU' con la LINEA DI STOP a terra (priorita' del round 2, Daniele: la vuole vedere per frenare).

Dove: (a) le frenate in cui Daniele ha detto "linea di stop a terra / stop" (decisioni_daniele.jsonl: 25/11 frenate 11, 21, 22;
30/11 fotogrammi 795, 3585, 4087), finestra da 3 s prima a 1 s dopo l'inizio della frenata; (b) i punti dove SAM 3 ha gia'
trovato una linea di stop sicura (>=0.60) nel dataset (sam3_index.jsonl), +-1 s. Solo #001 (sessioni gia' nel manifest,
corridoio vero rigiocato come in costruisci.py). Campionamento 7,5 Hz (1 fotogramma su 2), SENZA filtro di moto (vicino allo
stop la bici rallenta), filtro luce invariato. Le righe vanno in fondo a manifest.csv con sorgente 'extra_stop' e restano
nella loro sessione (lo split per sessione non cambia). Poi: etichetta_sam3.py --solo-extra (frase in piu' per la linea di stop).
"""
import csv, json, math, os, re, sys
import numpy as np, cv2

HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import costruisci as C  # noqa: E402

REG = os.path.join(C.ASM, "training", "perception_pipeline", "casi_dubbi", "decisioni_daniele.jsonl")


def eventi():
    ev = {}
    for l in open(REG):
        r = json.loads(l); t = (str(r.get("motivo")) + " " + str(r.get("nota"))).lower()
        if "stop" not in t or "contromano" in t or "frecc" in t:
            continue
        m = re.search(r"fotogramma (\d+)", str(r.get("domanda")))
        if m and r.get("sessione"):
            ev.setdefault(r["sessione"], set()).update(range(int(m.group(1)) - 45, int(m.group(1)) + 16, 2))
    idx = os.path.join(C.OUT, "sam3_index.jsonl")
    sid = None
    for l in open(idx):
        r = json.loads(l)
        if r["unita"] != "asmile-001":
            continue
        if any(d["id"] == 33 and d["sicuro"] and d["conf"] >= 0.60 and "tolta" not in d for d in r["det"]):
            ev.setdefault(r["sessione"], set()).update(range(r["frame"] - 15, r["frame"] + 16, 2))
    return {s: sorted(f for f in v if f >= 0) for s, v in ev.items()}


def aggiungi(ev, sorgente="extra_stop", cosa="stop"):
    """ev: {sessione: [frame...]} -> fotogrammi in fondo al manifest con sorgente '<sorgente>: ...' (riusato da aggiungi_difficili)."""
    W, H = 512, 288
    C.SIDX.extend(C.sensori_001())
    inv = {r["sessione"]: r for r in csv.DictReader(open(C.INVENTARIO))}
    man = list(csv.DictReader(open(C.MANIFEST)))
    gia = {(r["sessione"], int(r["frame"])) for r in man}
    cal = C.Calib.load(C.CALIB_001); R = cal.rectify()
    f, cx, cy = R["focal_px"], R["P1"][0, 2], R["P1"][1, 2]
    cw, ch, y0 = C.CROP_001; sc = W / cw
    u = lambda X, Z: cx + f * X / Z
    vv = lambda Z: cy + f * math.tan(math.atan2(C.H_CAM, Z) - C.PITCH)
    n_tot = 0
    with open(C.MANIFEST, "a", newline="") as fm, open(os.path.join(C.OUT, "corridoi.jsonl"), "a") as fc:
        wm = csv.DictWriter(fm, fieldnames=C.CAMPI)
        for s, frames in sorted(ev.items()):
            r = inv.get(s)
            if not r or r["esito"] != "ok":
                print("salto", s, "(non nel dataset)"); continue
            want = set(fr for fr in frames if (s, fr) not in gia)
            if not want:
                continue
            d = os.path.join(C.ASM, r["dir"])
            cal_s = json.load(open(os.path.join(C.ASM, "fleet", "001", "data", "steering_limits_asmile-001.json")))
            cor = C.Corridoio("asmile-001", calib=cal_s); vr = C.VelRuota(cor.par["m_per_count_ruota"])
            sens = C.leggi_sensori(os.path.join(C.ASM, r["sensori"])); si = 0; v = 0.0
            t = C.leggi_tms(os.path.join(d, "frames_right.csv"))
            od = os.path.join(C.OUT, "img", "asmile-001", s); os.makedirs(od, exist_ok=True)
            n = 0
            for i, g in enumerate(C.gray_frames(os.path.join(C.ASM, r["video"]), 1280, 800)):
                if i >= len(t) or i > max(want):
                    break
                ti = t[i] / 1000
                while si < len(sens) and sens[si][0] <= ti:
                    tt, st, cum, gz = sens[si]; v = vr.update(tt, cum); cor.update(tt, st, v, gz); si += 1
                if i not in want or si == 0:
                    continue
                rect = cv2.remap(g, R["m1x"], R["m1y"], cv2.INTER_LINEAR)
                xc = float(cor.x_percorso(np.array([C.Z_CENTRO]))[0])
                x0 = int(np.clip(round(u(xc, C.Z_CENTRO) - cw / 2), 0, 1280 - cw))
                crop = rect[y0:y0 + ch, x0:x0 + cw]; lum = float(crop.mean())
                if not (C.LUM_MIN <= lum <= C.LUM_MAX):
                    continue
                fn = os.path.join(od, f"f{i:06d}.png"); cv2.imwrite(fn, cv2.resize(crop, (W, H), interpolation=cv2.INTER_AREA)); C.salva_hr(fn, crop)
                zs = np.linspace(1.0, 20.0, 30); xp = cor.x_percorso(zs)
                def pts(hw):
                    a = [((u(x - hw, z) - x0) * sc, (vv(z) - y0) * sc) for x, z in zip(xp, zs)]
                    b = [((u(x + hw, z) - x0) * sc, (vv(z) - y0) * sc) for x, z in zip(xp, zs)]
                    return [[round(p, 1), round(q, 1)] for p, q in a + b[::-1]]
                rel = os.path.relpath(fn, C.OUT)
                fc.write(json.dumps(dict(file=rel, corridoio=pts(C.HW_CORR), corridoio_margine=pts(C.HW_CORR + C.MARGINE))) + "\n")
                wm.writerow(dict(unita="asmile-001", sessione=s, frame=i, t_ms=t[i], file=rel,
                                 sorgente_corridoio=f"{sorgente}: vero, corridoio.py rigiocato su " + os.path.basename(r["sensori"]),
                                 v_ms=round(v, 2), k_1m=round(float(cor.k), 5), crop=f"{x0},{y0},{cw},{ch}", luminosita=round(lum, 1),
                                 calib=os.path.basename(C.CALIB_001)))
                n += 1
            n_tot += n; print(s, n, f"fotogrammi {cosa} in piu'", flush=True)
    print("FATTO", n_tot)
    return n_tot


def main():
    aggiungi(eventi())


if __name__ == "__main__":
    main()
