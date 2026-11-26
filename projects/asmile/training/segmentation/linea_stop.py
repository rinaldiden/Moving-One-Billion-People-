#!/usr/bin/env python3
"""linea_stop.py — la linea di stop dipinta a terra, vista dalla segmentazione (Daniele 25/11, frenate 11, 21, 22).

Il Mask2Former Mapillary (v1.2, 65 classi) non ha una classe "linea di stop": la vernice finisce tutta in
"Lane Marking - General" (id 24) o "Crosswalk" (id 23). La linea di stop la riconosciamo dalla forma: una banda di
vernice TRASVERSALE (quasi orizzontale nell'immagine), larga, sulla strada davanti alla bici. Le linee di corsia
invece vanno verso l'orizzonte (oblique/verticali nell'immagine) e le strisce pedonali sono tante bande parallele
alla direzione di marcia.

Prova: frenate #001 25/11 con stop vero (11, 21, 22, per Daniele) contro quelle dove il VLM vedeva stop falsi
(17, 29, 30) e tutte le altre. Per ogni frenata guarda da 4 s prima a 0.5 s dopo, ogni 0.5 s.
Uso: ~/.asmile_depth_venv/bin/python training/segmentation/linea_stop.py [--frenate 11,21,22,17,29,30]
"""
import argparse, csv, json, os, subprocess, sys
import numpy as np, cv2
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import seg_teacher_student as S

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
VIDEO = os.path.join(ROOT, "asmile-loggers/asmile-001/session_20261125_095037_left.h264")   # camera destra fisica
FRENATE = os.path.join(ROOT, "asmile-loggers/_clip_frenate_001_20261125/frenate.json")
OUT = os.path.join(ROOT, "asmile-loggers/_seg_sam3/linea_stop_001_20261125")
CSV_OUT = os.path.join(ROOT, "training/set_manovre/linea_stop_frenate_001_20261125.csv")
MARK, CROSS = S.STOP_MARK_IDS
STOP_VERI = {11, 21, 22}         # risposte di Daniele 25/11 (stop_linea_a_terra)


def _frame_at(idx):
    w, h = S.probe_size(VIDEO)
    p = subprocess.run(["ffmpeg", "-v", "error", "-framerate", "15", "-i", VIDEO, "-vf", f"select=eq(n\\,{idx})",
                        "-frames:v", "1", "-f", "rawvideo", "-pix_fmt", "bgr24", "-"], capture_output=True)
    return np.frombuffer(p.stdout[:w * h * 3], np.uint8).reshape(h, w, 3) if len(p.stdout) >= w * h * 3 else None


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--frenate", default="")
    a = ap.parse_args(); os.makedirs(OUT, exist_ok=True)
    fr = json.load(open(FRENATE))
    scelte = {int(x) for x in a.frenate.split(",") if x} or {f["n"] for f in fr}
    st = S.StuffTeacher("mps")
    righe = []
    for f in fr:
        if f["n"] not in scelte:
            continue
        f0 = round(f["t_video_s"] * 15)
        tiles, visti = [], 0
        for dt in np.arange(-4.0, 0.51, 0.5):
            idx = f0 + int(round(dt * 15))
            img = _frame_at(idx) if idx >= 0 else None
            if img is None:
                continue
            st(img)
            seg = st.raw
            bande = S.linee_stop(seg)
            visti += bool(bande)
            vis = img.copy()
            vis[(seg == MARK) | (seg == CROSS)] = (0, 200, 255)
            vis = cv2.addWeighted(img, 0.5, vis, 0.5, 0)
            for b in bande:
                cv2.drawContours(vis, [cv2.boxPoints(b["rect"]).astype(np.int32)], 0, (0, 0, 255), 4)
            cv2.putText(vis, f"#{f['n']} t{dt:+.1f}s {'STOP' if bande else ''}", (10, 40), cv2.FONT_HERSHEY_SIMPLEX, 1.2, (255, 255, 255), 3)
            tiles.append(cv2.resize(vis, (427, 267)))
        while len(tiles) % 5:
            tiles.append(np.zeros_like(tiles[0]))
        cv2.imwrite(os.path.join(OUT, f"frenata_{f['n']:02d}.jpg"),
                    np.vstack([np.hstack(tiles[i:i + 5]) for i in range(0, len(tiles), 5)]), [cv2.IMWRITE_JPEG_QUALITY, 80])
        stop = visti >= 2      # almeno 2 fotogrammi su 10: un solo fotogramma puo' essere rumore
        righe.append(dict(frenata=f["n"], fotogrammi_con_linea=visti, stop_segmentazione=int(stop),
                          stop_daniele=int(f["n"] in STOP_VERI)))
        print(righe[-1], flush=True)
    with open(CSV_OUT, "w", newline="") as o:
        wr = csv.DictWriter(o, fieldnames=list(righe[0])); wr.writeheader(); wr.writerows(righe)
    tp = sum(r["stop_segmentazione"] and r["stop_daniele"] for r in righe)
    fp = sum(r["stop_segmentazione"] and not r["stop_daniele"] for r in righe)
    print(f"stop veri trovati {tp}/{sum(r['stop_daniele'] for r in righe)}, stop falsi {fp}/{sum(1 - r['stop_daniele'] for r in righe)}")


if __name__ == "__main__":
    main()
