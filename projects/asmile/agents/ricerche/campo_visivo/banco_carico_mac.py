#!/usr/bin/env python3
"""banco_carico_mac.py — asmile-bordo-snello 15/12 (domanda campo visivo 180-210 gradi).
Misura SUL MAC (M4 Pro, CPU, onnxruntime) il costo dei pezzi in piu' per le camere laterali, accanto al riferimento
(seg in uso 1 thread e depth 2 thread) che e' misurato anche sul Pi (catena_veloce_20261214.md): i ms del Pi si stimano
col rapporto Pi/Mac del riferimento misurato NELLO STESSO giro. Tutto quello che esce dal Pi e' STIMA.
Pezzi: seg 1 ingresso x2 in serie, seg batch 2 (batch reso simbolico), seg a ingresso ridotto 256x160 e 384x224 (H,W simbolici),
panorama 1024x288 (2 ritagli affiancati) nella stessa rete; decodifica MJPEG 640x400 e 1280x800 (cv2.imdecode gray),
remap/rettifica 640x400, panorama cilindrico (remap di 3 camere), rilevatore di movimento a 320x200 (absdiff+soglia+componenti).
Uso: ~/.asmile_depth_venv/bin/python banco_carico_mac.py [--n 60]"""
import argparse, json, os, time
import numpy as np, onnx, onnxruntime as ort, cv2

P = os.path.expanduser("~/.asmile_seg_models/pi/")
SEG = P + "bordo_snello/chirurgia/asmile_seg_ddrnet23slim_r4_512x288_61cl_s4m_s0_int8_nhwc_rs.onnx"
DEP = P + "asmile_piccolino_stereo_fine4_v3d.onnx"
FOTO = P + "prova_pi/fotogrammi_200.npy"
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "banco_carico_mac.json")
TMP = os.environ.get("TMPDIR", "/tmp")


def sess(m, th):
    so = ort.SessionOptions(); so.intra_op_num_threads = th; so.inter_op_num_threads = 1
    so.add_session_config_entry("session.intra_op.allow_spinning", "0")
    so.log_severity_level = 3
    return ort.InferenceSession(m if isinstance(m, str) else m.SerializeToString(), so, providers=["CPUExecutionProvider"])


def simbolico(path, batch=True, hw=False):
    m = onnx.load(path)
    for io in list(m.graph.input) + list(m.graph.output):
        d = io.type.tensor_type.shape.dim
        if batch: d[0].dim_param = "N"
        if hw:
            d[-2].dim_param = "H"; d[-1].dim_param = "W"
    del m.graph.value_info[:]
    return m


def tempo(f, n):
    for _ in range(3): f()
    t = []
    for _ in range(n):
        a = time.perf_counter(); f(); t.append((time.perf_counter() - a) * 1000)
    t = np.array(t)
    return dict(p50=round(float(np.percentile(t, 50)), 2), p99=round(float(np.percentile(t, 99)), 2), max=round(float(t.max()), 2))


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--n", type=int, default=60); a = ap.parse_args()
    cv2.setNumThreads(1)
    fr = np.load(FOTO, mmap_mode="r")
    g = np.ascontiguousarray(fr[0]).astype(np.float32)[None, None]
    R = {}
    s1 = sess(SEG, 1); R["seg_1t_rif"] = tempo(lambda: s1.run(None, {"gray": g}), a.n)
    d2 = sess(DEP, 2); R["depth_2t_rif"] = tempo(lambda: d2.run(None, {"rif": g, "altra": g}), a.n)
    R["seg_1t_x2_serie"] = tempo(lambda: (s1.run(None, {"gray": g}), s1.run(None, {"gray": g})), a.n)
    try:
        sb = sess(simbolico(SEG, batch=True), 1); g2 = np.concatenate([g, g])
        R["seg_1t_batch2"] = tempo(lambda: sb.run(None, {"gray": g2}), a.n)
    except Exception as e:
        R["seg_1t_batch2"] = f"ERRORE {type(e).__name__}: {str(e)[:200]}"
    try:
        sh = sess(simbolico(SEG, batch=False, hw=True), 1)
        for (h, w) in [(160, 256), (224, 384), (288, 1024)]:
            x = cv2.resize(fr[1], (w, h)).astype(np.float32)[None, None]
            R[f"seg_1t_{w}x{h}"] = tempo(lambda: sh.run(None, {"gray": x}), a.n)
    except Exception as e:
        R["seg_hw"] = f"ERRORE {type(e).__name__}: {str(e)[:200]}"
    # camere: un fotogramma 640x400 e 1280x800 grigio vero, codificato MJPEG q85 come farebbe una UVC
    im400 = cv2.resize(np.ascontiguousarray(fr[2]), (640, 400)); im800 = cv2.resize(im400, (1280, 800))
    j400 = cv2.imencode(".jpg", im400, [cv2.IMWRITE_JPEG_QUALITY, 85])[1]
    j800 = cv2.imencode(".jpg", im800, [cv2.IMWRITE_JPEG_QUALITY, 85])[1]
    j400c = cv2.imencode(".jpg", cv2.cvtColor(im400, cv2.COLOR_GRAY2BGR), [cv2.IMWRITE_JPEG_QUALITY, 85])[1]
    R["kB_mjpeg_640x400"] = round(len(j400) / 1024, 1); R["kB_mjpeg_1280x800"] = round(len(j800) / 1024, 1)
    R["mjpeg_dec_640x400_gray"] = tempo(lambda: cv2.imdecode(j400, cv2.IMREAD_GRAYSCALE), a.n * 3)
    R["mjpeg_dec_640x400_colore->gray"] = tempo(lambda: cv2.imdecode(j400c, cv2.IMREAD_GRAYSCALE), a.n * 3)
    R["mjpeg_dec_1280x800_gray"] = tempo(lambda: cv2.imdecode(j800, cv2.IMREAD_GRAYSCALE), a.n * 3)
    R["mjpeg_dec_1280x800_ridotto2_gray"] = tempo(lambda: cv2.imdecode(j800, cv2.IMREAD_REDUCED_GRAYSCALE_2), a.n * 3)
    yuv = np.zeros((1200, 1280), np.uint8)
    R["yuv420_1280x800_prendi_Y+resize640"] = tempo(lambda: cv2.resize(yuv[:800], (640, 400), interpolation=cv2.INTER_AREA), a.n * 3)
    # rettifica 640x400 (remap mappe fisse) e panorama: 3 camere 640x400 -> cilindro 1536x400 -> 1024x288
    mx, my = np.meshgrid(np.arange(640, dtype=np.float32), np.arange(400, dtype=np.float32))
    mx = mx * 0.98 + 5; my = my * 0.98 + 3
    R["remap_640x400"] = tempo(lambda: cv2.remap(im400, mx, my, cv2.INTER_LINEAR), a.n * 3)
    cx, cy = np.meshgrid(np.arange(1024, dtype=np.float32), np.arange(288, dtype=np.float32))
    cmx = (cx % 342) * 1.87; cmy = cy * 1.39
    def pano():
        p = [cv2.remap(im400, cmx[:, i * 342:(i + 1) * 342], cmy[:, i * 342:(i + 1) * 342], cv2.INTER_LINEAR) for i in range(3)]
        return np.hstack(p)
    R["panorama_3cam_remap_1024x288"] = tempo(pano, a.n * 3)
    # rilevatore di movimento a 320x200: differenza col precedente + soglia + componenti
    a1 = cv2.resize(np.ascontiguousarray(fr[3]), (320, 200)); a2 = cv2.resize(np.ascontiguousarray(fr[4]), (320, 200))
    def moto():
        d = cv2.absdiff(a1, a2); _, b = cv2.threshold(d, 18, 255, cv2.THRESH_BINARY)
        b = cv2.morphologyEx(b, cv2.MORPH_OPEN, np.ones((3, 3), np.uint8))
        return cv2.connectedComponentsWithStats(b)
    R["moto_320x200"] = tempo(moto, a.n * 3)
    mog = cv2.createBackgroundSubtractorMOG2(history=50, detectShadows=False)
    seq = [cv2.resize(np.ascontiguousarray(fr[i]), (320, 200)) for i in range(20)]
    k = [0]
    def mg():
        k[0] = (k[0] + 1) % 20; return mog.apply(seq[k[0]])
    R["mog2_320x200"] = tempo(mg, a.n * 3)
    rs = R["seg_1t_rif"]["p50"]; rd = R["depth_2t_rif"]["p50"]
    R["rapporto_Pi_Mac_seg"] = round(93.9 / rs, 2); R["rapporto_Pi_Mac_depth"] = round(69.3 / rd, 2)
    json.dump(R, open(OUT, "w"), indent=1)
    for k2, v in R.items(): print(k2, v)


if __name__ == "__main__":
    main()
