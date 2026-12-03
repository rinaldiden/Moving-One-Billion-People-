#!/usr/bin/env python3
"""seg_ombra — il modello piccolino (DDRNet-23-slim INT8, training/segmentation/modello_pi/) sulle camere vere di #001,
in OMBRA: calcola e registra, non comanda niente (Daniele 01/12: "domani mattina esco a provare il modello piccolino sul Pi").

Sorgente: come avoid_collision, segue video_right.h264 della sessione del registratore mentre cresce (riferimento = file
'right', cam0 = DESTRA), dalla FINE del file (serve il registratore con --inline). Stesso ritaglio del dataset corridoio:
rettificato 1280x800 -> 1152x648 da y0=152, centrato -> 512x288 grigio 0..255.
A ogni campione (hz, default 2): classi del modello nella zona corridoio davanti (1,3 m, da 1,5 a 8 m sul piano strada,
geometria della calib VALIDATA: altezza 0,828 m, pitch 7,4 gradi), per macro classe (macro_avoid.json): pixel e distanza
della riga piu' bassa (piano strada), ms del modello, ritardo immagine. Registro: /data/logging/seg_ombra/seg_<ora>.jsonl,
mappa classi PNG 512x288 ogni `salva_ogni_s` in /data/logging/seg_ombra/mappe/<sessione>/.

5V (asmile-sicurezza 01/12): legge l'ultima riga di /data/asmile_health.csv (mai un secondo SMBus). Sotto
`v_lento` (4,80 V) passa a 1 Hz, sotto `v_ferma` (4,75 V) si ferma; riparte sopra soglia + isteresi (0,03 V).
Riga vecchia (> 10 s) = tensione ignota: 1 Hz (prudente, rollback-guardian 02/12) e lo scrive nel registro.
Mai GPIO, mai freno, mai /run/asmile/avoid_collision.json.

Uso (sul Pi, venv /data/seg/venv con onnxruntime+opencv):
  taskset -c 2,3 nice -n 5 /data/seg/venv/bin/python -u -m seg_ombra.servizio [--hz 2] [--modello /data/seg/<modello>.onnx]
"""
import argparse
import csv
import glob
import json
import math
import os
import sys
import time

import numpy as np
import cv2

HERE = os.path.dirname(os.path.abspath(__file__))
AUT = os.path.abspath(os.path.join(HERE, ".."))
ROOT = os.path.abspath(os.path.join(AUT, "..", ".."))
sys.path.insert(0, AUT); sys.path.insert(0, os.path.join(ROOT, "logger", "depth"))
from avoid_collision.servizio import CodaH264, TempiFotogrammi, SESSIONI   # noqa: E402
from montaggio import montaggio                                             # noqa: E402

W_IN, H_IN = 512, 288
CROP = (1152, 648, 152)                     # w, h, y0 sul rettificato 1280x800 (dataset_corridoio/costruisci.py CROP_001)
# 02/12: altezza e pitch dal file di montaggio dell'unita' (stimati dai video; il 7,4 di prima era sbagliato: fondo immagine
# dato a 1,9 m invece di ~3,1 m)
H_CAM, PITCH_DEG, MONTAGGIO = montaggio("asmile-001")
MEZZA_LARGHEZZA_M = 0.65                    # corridoio 1,30 m
Z_MIN, Z_MAX = 1.5, 15.0                     # 02/12 Daniele: corridoio 1,30 m proiettato 10-15 m avanti
SALUTE = "/data/asmile_health.csv"


def sessione_attiva():
    c = [s for b in SESSIONI for s in glob.glob(os.path.join(b, "session_*")) if os.path.isdir(s)]
    c = [s for s in c if os.path.exists(os.path.join(s, "video_right.h264"))]
    return max(c, key=lambda s: os.path.getmtime(os.path.join(s, "video_right.h264"))) if c else None


class Geometria:
    """zona corridoio nel ritaglio 512x288 e distanza sul piano strada per riga."""
    def __init__(self, f, cx, cy):
        cw, ch, y0 = CROP; x0 = (1280 - cw) // 2; sc = W_IN / cw
        pitch = math.radians(PITCH_DEG)
        self.z_riga = np.full(H_IN, np.inf)
        for r in range(H_IN):
            v = y0 + (r + 0.5) / sc                      # riga nel rettificato
            ang = math.atan2(v - cy, f) + pitch          # angolo sotto l'orizzonte
            if ang > 1e-3:
                self.z_riga[r] = H_CAM / math.tan(ang)
        self.maschera = np.zeros((H_IN, W_IN), bool)
        for r in range(H_IN):
            z = self.z_riga[r]
            if Z_MIN <= z <= Z_MAX:
                du = f * MEZZA_LARGHEZZA_M / z
                a = int(max(0, ((cx - du) - x0) * sc)); b = int(min(W_IN, ((cx + du) - x0) * sc) + 1)
                self.maschera[r, a:b] = True
        self.x0, self.sc = x0, sc
        self.maschera_8 = cv2.resize(self.maschera.astype(np.uint8), (W_IN // 8, H_IN // 8), interpolation=cv2.INTER_NEAREST) > 0


class Salute:
    def __init__(self, v_lento, v_ferma, ist=0.03):
        self.v_lento, self.v_ferma, self.ist, self.stato = v_lento, v_ferma, ist, "normale"

    def leggi(self):
        try:
            with open(SALUTE, "rb") as f:
                f.seek(0, 2); n = f.tell(); f.seek(max(0, n - 600))
                riga = f.read().decode(errors="ignore").strip().splitlines()[-1].split(",")
            t = time.mktime(time.strptime(riga[0][:19], "%Y-%m-%dT%H:%M:%S"))
            v = float(riga[10])
            return (v if time.time() - t < 10 else None), riga[0]
        except Exception:
            return None, None

    def passo(self):
        v, _ = self.leggi()
        if v is None:                                   # tensione ignota (registro salute fermo): prudente, 1 Hz
            self.stato = "lento" if self.stato != "ferma" else "ferma"
            return self.stato, None
        s = self.stato
        if v < self.v_ferma:
            s = "ferma"
        elif v < self.v_lento:
            s = "lento" if s != "ferma" or v >= self.v_ferma + self.ist else "ferma"
        elif v >= self.v_lento + self.ist:
            s = "normale"
        self.stato = s
        return s, v


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--modello", default=None, help="ONNX INT8 (default: /data/seg/MODELLO_GIRO, poi il round2)")
    ap.add_argument("--hz", type=float, default=2.0)
    ap.add_argument("--thread", type=int, default=2)
    ap.add_argument("--calib", default=os.path.join(ROOT, "logger", "depth", "calib_asmile-001.json"))
    ap.add_argument("--registro", default="/data/logging/seg_ombra")
    ap.add_argument("--salva-ogni-s", type=float, default=2.0)
    ap.add_argument("--v-lento", type=float, default=4.80); ap.add_argument("--v-ferma", type=float, default=4.75)
    ap.add_argument("--sessione", default=None, help="(prova a banco) cartella sessione")
    ap.add_argument("--dall-inizio", action="store_true", help="(prova a banco) legge il video dall'inizio")
    ap.add_argument("--max-campioni", type=int, default=None)
    a = ap.parse_args()

    import onnxruntime as ort
    mod = a.modello
    if mod is None:
        p = "/data/seg/MODELLO_GIRO"
        mod = open(p).read().split()[0] if os.path.exists(p) else "/data/seg/asmile_seg_ddrnet23slim_512x288_61cl_round2_int8.onnx"
    so = ort.SessionOptions(); so.intra_op_num_threads = a.thread; so.inter_op_num_threads = 1
    sess = ort.InferenceSession(mod, so, providers=["CPUExecutionProvider"]); nome_in = sess.get_inputs()[0].name

    macro = json.load(open(os.path.join(ROOT, "training", "segmentation", "modello_pi", "macro_avoid.json")))
    lut = np.full(256, 255, np.uint8)
    for k, nm in enumerate(macro["macro"]):
        for c in macro["mappa"][nm]:
            lut[c] = k

    from stereo_common import Calib
    R = Calib.load(a.calib).rectify()
    f, cx, cy = R["focal_px"], R["P1"][0, 2], R["P1"][1, 2]
    geo = Geometria(f, cx, cy); cw, ch, y0 = CROP

    os.makedirs(a.registro, exist_ok=True)
    reg = open(os.path.join(a.registro, time.strftime("seg_%Y%m%d_%H%M%S.jsonl")), "a", buffering=1)
    # 03/12: t_ms_reg = CLOCK_BOOTTIME ms (stesso orologio di sensor_hub e camere; "t_ms" dei campioni = istante del FOTOGRAMMA, non della riga)
    scrivi = lambda **d: reg.write(json.dumps(dict(t_ms_reg=int(time.clock_gettime(time.CLOCK_BOOTTIME) * 1000), t_wall=round(time.time(), 3), **d),
                                              separators=(",", ":")) + "\n")
    scrivi(cosa="avvio", modello=os.path.basename(mod), hz=a.hz, thread=a.thread, comanda=False,
           corridoio_px=int(geo.maschera.sum()), v_lento=a.v_lento, v_ferma=a.v_ferma,
           h_cam=H_CAM, pitch_deg=PITCH_DEG, montaggio=MONTAGGIO)
    sal = Salute(a.v_lento, a.v_ferma)
    seq, t_salva = 0, 0.0

    while True:
        sd = a.sessione or sessione_attiva()
        if sd is None:
            time.sleep(2); continue
        scrivi(cosa="sessione", sessione=os.path.basename(sd))
        vid = os.path.join(sd, "video_right.h264")
        if not os.path.exists(vid):                      # sul Mac i video stanno accanto alla cartella
            vid = sd + "_right.h264"
        q = CodaH264(vid, da_fine=not a.dall_inizio)
        tf = TempiFotogrammi(os.path.join(sd, "frames_left.csv"))
        cart_mappe = os.path.join(a.registro, "mappe", os.path.basename(sd)); os.makedirs(cart_mappe, exist_ok=True)
        t_prossimo, i = 0.0, -1
        try:
            while True:
                g = q.leggi()
                if g is None:
                    scrivi(cosa="errore", motivo="video finito o decoder fermo"); break
                i += 1
                stato, v5 = sal.passo()
                hz = {"normale": a.hz, "lento": min(1.0, a.hz)}.get(stato, 0.0)
                adesso = time.monotonic()
                if hz == 0.0:
                    if adesso >= t_prossimo:
                        scrivi(cosa="fermo_5v", v=v5); t_prossimo = adesso + 5.0
                    continue
                if adesso < t_prossimo:
                    continue
                t_prossimo = adesso + 1.0 / hz
                t_ms = tf.ultimo() if not a.dall_inizio else tf.get(i)
                t0 = time.monotonic()
                rect = cv2.remap(g, R["m1x"], R["m1y"], cv2.INTER_LINEAR)
                img = cv2.resize(rect[y0:y0 + ch, geo.x0:geo.x0 + cw], (W_IN, H_IN), interpolation=cv2.INTER_AREA)
                t1 = time.monotonic()
                usc = sess.run(None, {nome_in: img[None, None].astype(np.float32)})
                cls = usc[0][0]
                dist = usc[1][0] if len(usc) > 1 else None        # modello con la testa distanza: metri a 1/8 (36x64)
                ms_mod = (time.monotonic() - t1) * 1000
                mac = lut[cls]
                zona = {}
                for k, nm in enumerate(macro["macro"]):
                    m = (mac == k) & geo.maschera
                    n = int(m.sum())
                    if n:
                        r = int(np.nonzero(m.any(1))[0].max())          # riga piu' bassa = piu' vicina sul piano strada
                        zona[nm] = [n, round(float(geo.z_riga[r]), 2)]
                d_mod = None
                if dist is not None:                              # distanza minima (5 percentile) del modello nel corridoio
                    zc = dist[geo.maschera_8]
                    d_mod = round(float(np.percentile(zc, 5)), 2) if zc.size else None
                eta = (time.clock_gettime(time.CLOCK_BOOTTIME) - t_ms / 1000.0) if (t_ms and not a.dall_inizio) else None
                seq += 1
                scrivi(cosa="campione", seq=seq, f=i, t_ms=t_ms, ms_modello=round(ms_mod, 1),
                       ms_totale=round((time.monotonic() - t0) * 1000, 1), eta_img_s=None if eta is None else round(eta, 3),
                       stato_5v=stato, v5=v5, zona=zona, d_modello_corridoio=d_mod, comanda=False)
                if adesso - t_salva >= a.salva_ogni_s:
                    t_salva = adesso
                    cv2.imwrite(os.path.join(cart_mappe, f"f{i:06d}_{t_ms}.png"), cls)
                if a.max_campioni and seq >= a.max_campioni:
                    return
        finally:
            q.chiudi()
        if a.sessione:
            break
        time.sleep(1.0)


if __name__ == "__main__":
    main()
