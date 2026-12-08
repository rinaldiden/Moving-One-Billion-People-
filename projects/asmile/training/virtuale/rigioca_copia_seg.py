#!/usr/bin/env python3
"""rigioca_copia_seg.py — la catena di bordo di un giro con la segmentazione di una COPIA al posto di round4 c1 (08/12, Daniele:
"allena una copia, non Asmile"; copia con la testa r2 a 1/2 per i bordi). Tutto il resto resta IDENTICO: stessi fotogrammi in moto,
stessa stereo (Z, Zlr presi da ricca_<sess>.npz, fatta da estrai_catena_ricca.py), stesso ritaglio (piccolino.oggetti.CROP,
centrato, come a bordo), stesso ingresso 512x288 INTER_AREA. Cambiano solo le classi.
Uscita: ~/.asmile_seg_models/pi/runs/tempo_v5/ricca_<sess>_<tag>.npz -> poi ASMILE_RICCA=<tag> asmile_nuovo.py / confronto_v11.py.
Controllo: con --onnx = il modello in uso (round4 c1 int8) le classi devono essere quelle di ricca_<sess>.npz (accordo ~1,0).
Serve il video destro .h264 del giro sul Mac (se e' su TeraBox: terabox/riscarica.py sessioni ...). Se non c'e', --da-video prende
l'ingresso VERO della rete (512x288, 1:1) dalla colonna destra del video v11 gia' fatto dal grezzo (_confronti_v11/<sess>_v11.mp4,
h264 crf 18: compresso). In quel caso il confronto onesto e' copia vs c1 SULLO STESSO ingresso compresso: --onnx del modello in uso
con un altro --tag da' la base (es. c1v).
Uso: nice -n 10 ~/.asmile_depth_venv/bin/python training/virtuale/rigioca_copia_seg.py <sess> --onnx copia_int8.onnx --tag r2a
"""
import argparse, os, sys, time
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import rigioca_corridoio_v5 as V5          # noqa: E402  (mette in sys.path pi/autonomous, logger/depth, ...)


def ingressi_da_video_v11(sess, voglio=None, mp4=None):
    """(frame del video destro sorgente, ingresso 512x288 della rete) dalla colonna destra di _confronti_v11/<sess>_v11.mp4.
    Stessa regola di video_asmile_nuovo.py: ogni fotogramma sorgente i entro 0,25 s DOPO un fotogramma in moto del maestro diventa
    un fotogramma del video, in ordine; colonna destra x 1024-1536, y 20-308."""
    import csv, json, subprocess
    testa, fot, *_ = V5.leggi(sess)
    tf = np.array([r["t_ms"] for r in fot]) / 1000.0
    sd = os.path.join(V5.ASM, "asmile-loggers", "asmile-001", sess)
    tms = [int(r["t_ms"]) for r in csv.DictReader(open(os.path.join(sd, "frames_right.csv"))) if (r.get("t_ms") or "").strip().isdigit()]
    mp4 = mp4 or os.path.join(V5.ASM, "asmile-loggers", "_confronti_v11", f"{sess}_v11.mp4")
    info = json.loads(subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=width,height", "-of", "json", mp4],
                                     capture_output=True, text=True).stdout)["streams"][0]
    vw, vh = int(info["width"]), int(info["height"])
    p = subprocess.Popen(["ffmpeg", "-nostdin", "-loglevel", "quiet", "-i", mp4, "-pix_fmt", "gray", "-f", "rawvideo", "-"], stdout=subprocess.PIPE)
    try:
        for i, t in enumerate(tms):
            ti = t / 1000.0
            j = int(np.searchsorted(tf, ti + 1e-3)) - 1
            if j < 0 or ti - tf[j] > 0.25:
                continue
            b = p.stdout.read(vw * vh)
            if len(b) < vw * vh:
                return
            if voglio is None or i in voglio:
                yield i, np.frombuffer(b, np.uint8).reshape(vh, vw)[20:308, 1024:1536].copy()
    finally:
        p.kill()


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("sessione"); ap.add_argument("--onnx", required=True); ap.add_argument("--tag", required=True)
    ap.add_argument("--thread", type=int, default=2); ap.add_argument("--da-video", action="store_true")
    ap.add_argument("--video", default="", help="altro video v3/v4 con la colonna 'cosa vede la rete' (es. _confronti_arancione/<sess>_v4.mp4)")
    a = ap.parse_args()
    import cv2, onnxruntime as ort
    import maestro_video as M
    from stereo_common import Calib
    from piccolino.oggetti import CROP, W_IN, H_IN
    sess = a.sessione; t0 = time.time()
    testa, fot, *_ = V5.leggi(sess)
    R0 = dict(np.load(os.path.join(V5.RUN, f"ricca_{sess}.npz")))
    assert len(R0["classi"]) == len(fot), (len(R0["classi"]), len(fot))
    sd = os.path.join(V5.ASM, "asmile-loggers", "asmile-001", sess)
    so = ort.SessionOptions(); so.intra_op_num_threads = a.thread
    seg = ort.InferenceSession(a.onnx, so, providers=["CPUExecutionProvider"]); nin = seg.get_inputs()[0].name
    voglio = {r["frame"]: n for n, r in enumerate(fot)}
    CL = np.zeros_like(R0["classi"])
    if a.da_video:
        visti = 0
        for i, img in ingressi_da_video_v11(sess, set(voglio), a.video or None):
            CL[voglio[i]] = seg.run(None, {nin: img[None, None].astype(np.float32)})[0][0].astype(np.uint8); visti += 1
        print(f"{sess}: {visti}/{len(fot)} fotogrammi dalla colonna 'cosa vede la rete' del video v11", flush=True)
    else:
        if not os.path.exists(sd + "_right.h264"):
            raise SystemExit(f"manca {sd}_right.h264 (su TeraBox: terabox/riscarica.py sessioni asmile-001 <giorno> {sess}; oppure --da-video)")
        cal = Calib.load(os.path.join(V5.ASM, testa["calib"])); R = cal.rectify()
        cw, ch, y0 = CROP; x0 = (1280 - cw) // 2
        gR = M.gray_frames(sd + "_right.h264")
        for i, g in enumerate(gR):
            if i > max(voglio):
                break
            if i not in voglio:
                continue
            rect = cv2.remap(g, R["m1x"], R["m1y"], cv2.INTER_LINEAR)
            img = cv2.resize(rect[y0:y0 + ch, x0:x0 + cw], (W_IN, H_IN), interpolation=cv2.INTER_AREA)
            CL[voglio[i]] = seg.run(None, {nin: img[None, None].astype(np.float32)})[0][0].astype(np.uint8)
        gR.close()
    acc = float((CL == R0["classi"]).mean())
    R0["classi"] = CL
    out = os.path.join(V5.RUN, f"ricca_{sess}_{a.tag}.npz")
    np.savez_compressed(out, **R0)
    print(f"{sess}: {out}  accordo pixel con la catena di bordo (c1) {acc:.4f}  in {(time.time() - t0) / 60:.1f} min", flush=True)


if __name__ == "__main__":
    main()
