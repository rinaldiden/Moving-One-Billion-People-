#!/usr/bin/env python3
"""muro_veloce.py — PROVVISORIO (Daniele 30/11): "in tempo reale dal Pi, una cosa veloce che vede il muro gia' pronta, stima
la distanza e frena". Per la prima prova a passo d'uomo contro un muro, finche' avoid_collision completo non e' a bordo.

  - fotogrammi DIRETTI dalle due camere (picamera2, 640x400 grigio): niente h264/file (dal file: 1,75 s di ritardo)
    -> durante la prova il registratore va fermato (le camere le tiene un solo programma)
  - rettifica con calib_asmile-001.json (mappe scalate a 640x400), StereoBM solo sulle righe basse (dove passa la bici)
  - piano strada FISSO: camera a 82,8 cm, inclinata di 7,4 gradi (corridoio_001.json / selfcalib #001)
  - ostacolo = il punto piu' vicino dentro la sagoma (1,10 m, dritta) fra 0,10 e 1,8 m da terra
  - decisione = avoid_collision/decisione.py (frenata/emergenza, REGOLA FERREA da 0,1 km/h), velocita' dal sensor_hub
  - frenata PROVVISORIA: con --frena crea /tmp/emergency_brake (via di emergenza gia' nel limiter: rampa fino a 50,
    anti-impuntata attiva) finche' serve frenare; senza --frena e' OMBRA (stampa e registra soltanto)
Uso sul Pi:  python3 -m avoid_collision.muro_veloce [--frena]      (Ctrl-C ferma; il flag viene sempre tolto all'uscita)
"""
import argparse, json, math, os, signal, sys, time
import numpy as np
import cv2

HERE = os.path.dirname(os.path.abspath(__file__)); AUT = os.path.abspath(os.path.join(HERE, ".."))
ROOT = os.path.abspath(os.path.join(AUT, "..", ".."))
sys.path.insert(0, AUT); sys.path.insert(0, os.path.join(ROOT, "logger", "depth"))
from corridoio import VelRuota                                 # noqa: E402
from avoid_collision.decisione import Decisore, profili        # noqa: E402
from avoid_collision.percezione import carica_config           # noqa: E402
from avoid_collision.registro import Registro                  # noqa: E402

W, H = 640, 400
FLAG = "/tmp/emergency_brake"
HUB = "/dev/shm/asmile_hub.json"


def mappe(calib_path):
    from stereo_common import Calib
    c = Calib.load(calib_path); r = c.rectify()
    sc = lambda m, k: (cv2.resize(m, (W, H), interpolation=cv2.INTER_LINEAR) / 2.0).astype(np.float32)
    return (sc(r["m1x"], 0), sc(r["m1y"], 0), sc(r["m2x"], 0), sc(r["m2y"], 0),
            r["focal_px"] / 2.0, r["P1"][0, 2] / 2.0, r["P1"][1, 2] / 2.0, float(np.linalg.norm(c.T)) / (1000.0 if np.linalg.norm(c.T) > 10 else 1.0))


class Muro:
    """distanza dalla punta del muso del punto piu' vicino dentro la sagoma (dritta), 0.10-1.8 m da terra."""
    def __init__(self, cfg, geo):
        self.h_cam, self.muso = geo["altezza_cam_da_terra_cm"] / 100.0, geo["sporgenza_muso_cm"] / 100.0
        from soglie import Soglie                        # 04/12 REGOLA Daniele: corridoio 1,30 m (era la sagoma 1,10)
        self.hw = Soglie("asmile-001").p.get("larghezza_corridoio_m", 1.30) / 2.0
        try:                                             # 02/12: pitch del montaggio dell'unita' (il 7,4 era sbagliato)
            import sys; sys.path.insert(0, os.path.join(ROOT, "pi", "autonomous"))
            from montaggio import montaggio
            self.pitch = math.radians(montaggio("asmile-001")[1])
        except ImportError:
            self.pitch = 0.0
        self.m1x, self.m1y, self.m2x, self.m2y, self.f, self.cx, self.cy, self.B = mappe(os.path.join(ROOT, cfg["camera"]["calib"]))
        self.xoff = cfg["camera"]["x_off_m"]
        self.r0 = int(self.cy - 20)
        self.bm = cv2.StereoBM_create(numDisparities=128, blockSize=15)
        self.bm.setUniquenessRatio(10); self.bm.setTextureThreshold(10); self.bm.setSpeckleWindowSize(50); self.bm.setSpeckleRange(2)
        self.vv, self.uu = np.mgrid[self.r0:H, 0:W].astype(np.float32)

    def misura(self, L_full, R_full):
        L = cv2.resize(L_full, (W, H), interpolation=cv2.INTER_AREA); R = cv2.resize(R_full, (W, H), interpolation=cv2.INTER_AREA)
        Lr = cv2.remap(L, self.m1x, self.m1y, cv2.INTER_LINEAR); Rr = cv2.remap(R, self.m2x, self.m2y, cv2.INTER_LINEAR)
        d = self.bm.compute(Lr[self.r0:], Rr[self.r0:]).astype(np.float32) / 16.0
        ok = d > 1.0
        Zc = np.where(ok, self.f * self.B / np.maximum(d, 1e-3), 0)
        Yc = (self.vv - self.cy) * Zc / self.f; Xc = (self.uu - self.cx) * Zc / self.f
        cp, sp = math.cos(self.pitch), math.sin(self.pitch)
        Zg = Zc * cp - Yc * sp
        Hg = self.h_cam - (Yc * cp + Zc * sp)
        X = Xc - self.xoff
        m = ok & (np.abs(X) <= self.hw) & (Hg >= 0.10) & (Hg <= 1.8) & (Zg > self.muso) & (Zg < 20)
        if m.sum() < 150:
            return None
        # il primo GRUPPO compatto di punti (fascia di 20 cm con almeno 60 pixel), non il percentile: il rumore sparso vicino
        # non deve fare frenare (prova sui fotogrammi del 30/11: col 5 percentile 5,5 m -> 0,99 m in mezzo secondo)
        h, e = np.histogram(Zg[m], bins=np.arange(self.muso, 20.0, 0.2))
        k = np.nonzero(h >= 60)[0]
        return None if not len(k) else float(e[k[0]]) - self.muso


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--frena", action="store_true"); ap.add_argument("--unita", default="asmile-001")
    ap.add_argument("--fps", type=int, default=30); a = ap.parse_args()
    cfg = carica_config(a.unita)
    geo = json.load(open(os.path.join(ROOT, "config", "corridoio_001.json")))["geometria"]
    mu = Muro(cfg, geo); hw = mu.hw
    from picamera2 import Picamera2
    cams = []
    for idx in (1, 0):                                         # 1 = fisicamente SINISTRA = riferimento (come 'right.h264')
        p = Picamera2(idx)
        p.configure(p.create_video_configuration(main={"size": (1280, 800), "format": "YUV420"},
                                                 controls={"FrameRate": a.fps}))
        p.start(); cams.append(p)
    dec = Decisore(cfg, profili(a.unita), hw)
    reg = Registro("/tmp/avoid/registro", "muro_veloce"); reg.scrivi("avvio", frena=a.frena)
    vr = VelRuota(2.1219e-5); v, t_hub_prec = 0.0, None
    frenando = False
    stop = [False]
    signal.signal(signal.SIGINT, lambda *x: stop.__setitem__(0, True)); signal.signal(signal.SIGTERM, lambda *x: stop.__setitem__(0, True))
    try:
        while not stop[0]:
            t0 = time.monotonic()
            L = cams[0].capture_array("main")[:800, :]; R = cams[1].capture_array("main")[:800, :]   # piano Y = grigio
            t_img = time.monotonic()
            dist = mu.misura(L, R)
            # velocita' dall'encoder ruota (sensor_hub)
            try:
                h = json.load(open(HUB)); th = int(h["t_ms"]) / 1000.0
                if th != t_hub_prec:
                    v = vr.update(th, int(float(h["enc_wheel_cum"]))); t_hub_prec = th
            except Exception:
                pass
            blobs = [] if dist is None else [dict(d=round(dist, 2), xr0=-0.3, xr1=0.3, xs0=-0.3, xs1=0.3, fonte="stereo")]
            x = dec.passo(time.monotonic(), v, blobs, False)
            serve = x["livello"] in ("frenata", "emergenza")
            if a.frena and serve and not frenando:
                open(FLAG, "w").close(); frenando = True
            elif a.frena and frenando and not serve:
                os.remove(FLAG); frenando = False
            calc = time.monotonic() - t_img
            reg.scrivi(x["livello"] or "campione", d=None if dist is None else round(dist, 2), v=round(v, 2),
                       cattura_s=round(t_img - t0, 3), calcolo_s=round(calc, 3), frena=frenando)
            print(f"muro {'-' if dist is None else f'{dist:5.2f} m'} | v {v * 3.6:4.1f} km/h | {x['livello'] or 'libero':9s} "
                  f"| calcolo {calc * 1000:4.0f} ms | {'FRENA' if frenando else ''}", flush=True)
    finally:
        if os.path.exists(FLAG):
            os.remove(FLAG)                                        # MAI lasciare il flag acceso
        for p in cams:
            p.stop(); p.close()
        reg.scrivi("stop"); reg.chiudi()


if __name__ == "__main__":
    main()
