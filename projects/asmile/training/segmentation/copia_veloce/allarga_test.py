#!/usr/bin/env python3
"""allarga_test.py — ALLARGA il test vero della segnaletica (05/12, "al top" anche linee di stop e segnaletica): nel test di
prima le linee di stop entro 15 m erano 9 di giorno e 11 di sera, i cartelli stop 18 e 15: troppo pochi per dire "al top"
(CRITERIO_AL_TOP.md: servono >= 20 di giorno). Qui si prendono PIU' fotogrammi attorno ai cartelli/linee di stop trovati dal
maestro (_seg_auto/<sess>/objects_left.csv, SAM 3 a 1 Hz) da giri che NESSUN modello ha visto e il cui video grezzo e' sul Mac:
  session_20261203_114254  giorno (gia' nel test con 400 fotogrammi a 2 Hz: qui solo quelli NUOVI vicini agli stop)
  session_20261126_174328  sera   (solo video sinistro in _terabox/streaming: camera destra fisica -> mappe m2 della calib)
Ritaglio come costruisci.py (1152x648 dal rettificato, y0 152) ma centrato (niente corridoio: non serve per il test), 512x288
in img/ + nativo in hr/. Poi SAM 3 (etichetta_sam3.py, stesse frasi, lucchetto coda_maestro/.lock) in una cartella A PARTE:
~/.asmile_seg_models/pi/copia_veloce/test_allargato/{img,hr,lab,manifest.csv,sam3_index.jsonl}. Il dataset condiviso non si tocca.
Uso: allarga_test.py campiona      poi      nice -n 10 ... allarga_test.py etichetta
"""
import csv, json, os, sys
import numpy as np, cv2

HERE = os.path.dirname(os.path.abspath(__file__)); ASM = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
MP = os.path.join(HERE, "..", "modello_pi"); sys.path.insert(0, MP)
LOGS = os.path.join(ASM, "asmile-loggers"); SEG = os.path.join(LOGS, "_seg_auto")
OUT = os.path.expanduser("~/.asmile_seg_models/pi/copia_veloce/test_allargato")
MAN = os.path.join(OUT, "manifest.csv")
CROP = (1152, 648, 152)
FINESTRA_MS, PASSO_MS = 2500, 400        # +-2,5 s attorno a ogni stop del maestro, un fotogramma ogni 0,4 s
SESSIONI = [  # (sessione, quando, video, frames csv, mappe calib: 1 = file _right (camera sinistra fisica), 2 = file _left)
    ("session_20261203_114254", "giorno", "asmile-001/session_20261203_114254_right.h264", "asmile-001/session_20261203_114254/frames_right.csv", 1),
    ("session_20261126_174328", "sera", "_terabox/streaming/asmile-001/session_20261126_174328_left.h264",
     "_terabox/streaming/asmile-001/session_20261126_174328/frames_left.csv", 2),
]
CAMPI = ["unita", "sessione", "frame", "t_ms", "file", "sorgente_corridoio", "v_ms", "k_1m", "crop", "luminosita", "calib"]


def tempi_stop(sess):
    out = []
    for r in csv.DictReader(open(os.path.join(SEG, sess, "objects_left.csv"))):
        if r["classe"] in ("stop sign", "stop line") and float(r["conf"] or 0) >= 0.5:
            out.append(int(r["t_ms"]))
    return sorted(set(out))


def gia_nel_test():
    """indici di fotogramma gia' nel test vero (per non contarli due volte)."""
    import test_vero as TV
    s = {}
    for r in TV.indice():
        s.setdefault(r["sessione"], set()).add(int(os.path.basename(r["file"])[1:7]))
    return s


def campiona():
    sys.path.insert(0, os.path.join(ASM, "logger", "depth"))
    from stereo_common import Calib
    from registro_calib import calib_per_sessione
    sys.path.insert(0, HERE)
    vecchi = gia_nel_test()
    os.makedirs(OUT, exist_ok=True)
    fm = open(MAN, "w", newline=""); wm = csv.DictWriter(fm, fieldnames=CAMPI); wm.writeheader()
    for sess, quando, vid, frc, cam in SESSIONI:
        cp, _ = calib_per_sessione("asmile-001", sess)
        cp = cp or os.path.join(ASM, "logger", "depth", "calib_asmile-001.json")
        R = Calib.load(cp).rectify(); mx, my = (R["m1x"], R["m1y"]) if cam == 1 else (R["m2x"], R["m2y"])
        t = [int(x["t_ms"]) for x in csv.DictReader(open(os.path.join(LOGS, frc)))]
        ts = np.array(tempi_stop(sess))
        cw, ch, y0 = CROP; x0 = (1280 - cw) // 2
        od = os.path.join(OUT, "img", "asmile-001", sess); os.makedirs(od, exist_ok=True)
        ohr = os.path.join(OUT, "hr", "asmile-001", sess); os.makedirs(ohr, exist_ok=True)
        old = vecchi.get(sess, set()); t_next = -1e18; n = 0
        sys.path.insert(0, os.path.join(HERE, "..", "dataset_corridoio"))
        from costruisci import gray_frames
        for i, g in enumerate(gray_frames(os.path.join(LOGS, vid), 1280, 800)):
            if i >= len(t):
                break
            ti = t[i]
            if ti < t_next or not len(ts) or np.abs(ts - ti).min() > FINESTRA_MS:
                continue
            if any(abs(i - j) <= 4 for j in old):
                continue
            crop = cv2.remap(g, mx, my, cv2.INTER_LINEAR)[y0:y0 + ch, x0:x0 + cw]
            lum = float(crop.mean())
            if lum < 15:
                continue
            t_next = ti + PASSO_MS
            fn = os.path.join(od, f"f{i:06d}.png")
            cv2.imwrite(fn, cv2.resize(crop, (512, 288), interpolation=cv2.INTER_AREA))
            cv2.imwrite(os.path.join(ohr, f"f{i:06d}.jpg"), crop, [cv2.IMWRITE_JPEG_QUALITY, 95])
            wm.writerow(dict(unita="asmile-001", sessione=sess, frame=i, t_ms=ti, file=os.path.relpath(fn, OUT),
                             sorgente_corridoio=f"test_allargato {quando} (vicino a stop del maestro)", v_ms="", k_1m="",
                             crop=f"{x0},{y0},{cw},{ch}", luminosita=round(lum, 1), calib=os.path.basename(cp)))
            n += 1
        print(sess, quando, "fotogrammi", n, "calib", os.path.basename(cp), flush=True)
    fm.close()


def etichetta():
    import etichetta_sam3 as E
    E.OUT = OUT; E.MANIFEST = MAN
    sys.argv = ["etichetta_sam3.py", "--logger-ogni", "1"]
    E.main()


if __name__ == "__main__":
    {"campiona": campiona, "etichetta": etichetta}[sys.argv[1]]()
