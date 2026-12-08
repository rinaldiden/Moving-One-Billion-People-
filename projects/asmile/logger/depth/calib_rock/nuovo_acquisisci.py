#!/usr/bin/env python3
"""
nuovo_acquisisci.py - ACQUISIZIONE simulata per "calibra da solo un set di camere NUOVO" (08/12/2026).

Per un'istanza casuale del gemello (lenti + montaggio + altezza variati) produce cio' che Daniele puo' dare davvero:
  1. viste del tabellone (ChArUco, detector vero + tassa di rilevazione), come l'operatore con l'app (100 viste + rifacimenti guidati);
  2. UN GIRO: segmenti di guida (4 immagini grezze per segmento -> SIFT -> catene L0-R0-L1-R1 in pixel GREZZI) + ds della ruota
     (con errore: bias 0,4% + rumore 0,3%);
  3. UN'ALTEZZA col metro (errore 7 mm), mai la verita';
  4. (opzionale) 2 marker a distanza nota: emulati dall'analitica (proiezione + rumore 0,25 px), non renderizzati.
Tutto in un pickle (viste + catene: piccolo). La verita' (inst) NON e' nel pickle: si ricostruisce dal seed (make_instance e' deterministico).
Profili ammessi: logger02 (200 mm), logger150 (150 mm, NESSUNA UNITA'). Nessun file calib con nome di unita' reale viene scritto.
"""
import os
import pickle
import sys
import time

import cv2
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
DEPTH = os.path.dirname(HERE)
sys.path.insert(0, HERE)
sys.path.insert(0, DEPTH)

BOARD = "A2_11x8_50mm"
CALIB_BASE = os.path.join(HERE, "calib_TIPICO_OV9281_NESSUNA_UNITA.json")   # LENTE TIPICA (media di 4 camere vere, stessa lente su L e R): NESSUNA UNITA'
CALIB_L02 = os.path.join(DEPTH, "calib_logger02.20261206.json")   # solo per i controlli incrociati (lente di UNA camera)
N_SEG = 10                       # segmenti del giro (6 per la stima, 4 tenuti fuori per la verifica)
STARTS = [0, 3, 6, 9, 12, 15, 18, 21, 24, 27, 30, 33]
DS = [1.2, 1.4, 1.0, 1.3, 1.1, 1.5, 1.2, 1.0, 1.3, 1.1, 1.4, 1.2]
ENC_BIAS, ENC_NOISE = 0.004, 0.003
H_METRO_SIGMA = 0.007            # m: errore dell'altezza misurata col metro
W, H = 1280, 800


TOL_REALISTICA = dict(f_pct=0.5, pp_px=80.0, lens_rel=0.004)   # DICHIARATA (08/12): da 4 camere vere OV9281 (#001 L/R, logger02 L/R): f 1117-1124 (+-0,3%),
# curva di distorsione identica entro 0,001-0,004 su r_d (<= 3 px al bordo), centro ottico cx 645-692, cy 368-496 (fino a +-60 px).
# Uniforme +-80 px copre il cy osservato; +-0,5% copre la f; lens_rel 0,004 = spostamento massimo al bordo mediano 3,4 px (p95 9 px) contro 3,1 px osservato fra le 4 camere vere. La rotazione fra camere resta +-1 grado (logger02: 0,65-0,94).


def registra_profili():
    """Profili di SET NUOVI (NESSUNA UNITA'): lente di logger02, montaggio nominale R=I e baseline di progetto, tolleranze fra unita' realistiche."""
    import twin
    base = twin.PROFILE_LOGGER02
    for nome, B in (("NUOVO_200mm", 200.0), ("NUOVO_150mm", 150.0)):
        p = dict(base)
        p.update(unit=nome, calib_prefix="calib_TIPICO_OV9281", etichetta="NESSUNA UNITA': set nuovo, lente logger02 + montaggio nominale", baseline_mm=B,
                 nominal_override=dict(R="identity", baseline_mm=B), keep_nominal_T=False, detect_tax_file=None,
                 tol=dict(base["tol"], **TOL_REALISTICA, ty_tz_mm=1.5, baseline_mm=2.5))
        p.pop("detect_tax_file")
        twin.PROFILES[nome] = p


def crea_istanza(tipo, seed, scale=1.0, tol_over=None, extra_rot_deg=None):
    """Ricostruisce istanza (verita') e nominale dal seed. tipo: NUOVO_200mm | NUOVO_150mm | 001_da_logger02 | logger02_da_001.
    Per i due ultimi la verita' e' l'unita' VERA (lente+montaggio dalla sua calib verde) e il nominale e' la lente dell'altra con R=I."""
    import twin
    from stereo_common import Calib
    registra_profili()
    C001 = os.path.join(DEPTH, "calib_asmile-001.20261202.json")
    if tipo in ("NUOVO_200mm", "NUOVO_150mm"):
        if tol_over:
            twin.PROFILES[tipo] = dict(twin.PROFILES[tipo], tol=dict(twin.PROFILES[tipo]["tol"], **tol_over))
        inst, nom = twin.make_instance(CALIB_BASE, seed, scale, lens_var=True, unit=tipo, extra_rot_deg=extra_rot_deg)
    elif tipo == "001_da_logger02":
        inst, _ = twin.make_instance(C001, seed, 0.0, lens_var=False, unit="asmile-001")
        nom = nominale_da(CALIB_L02, 200.0)
    elif tipo == "logger02_da_001":
        inst, _ = twin.make_instance(CALIB_L02, seed, 0.0, lens_var=False, unit="logger02")
        nom = nominale_da(C001, 200.0)
    else:
        raise ValueError(tipo)
    rng = np.random.default_rng(seed + 991)
    h_true = float(inst.profile["cam_height_m"] * rng.uniform(0.88, 1.18))
    inst.profile = dict(inst.profile, cam_height_m=h_true)
    inst.meta["h_true"] = h_true
    return inst, nom


def _fit_lente(cam, nom_K, nom_d):
    """OpenCV (f, cx, cy, k1, k2, k3, p1, p2) che riproduce la lente VERA del gemello su tutta l'immagine (griglia 33x21): e' cio' che
    una buona calibrazione col tabellone (fatta una volta) restituirebbe, con l'errore residuo del modello (campo liscio, prisma)."""
    import cv2
    from scipy.optimize import least_squares
    u, v = np.meshgrid(np.linspace(8, W - 9, 33), np.linspace(8, H - 9, 21))
    u, v = u.ravel(), v.ravel()
    X = cam.rays(u, v)
    X = X / X[:, 2:3]
    tgt = np.stack([u, v], 1)
    asp = float(nom_K[1, 1] / nom_K[0, 0])

    def mod(p):
        K = np.array([[p[0], 0, p[1]], [0, p[0] * asp, p[2]], [0, 0, 1.0]])
        D = np.array([p[3], p[4], p[5], p[6], p[7]]) if False else np.array([p[3], p[4], p[6], p[7], p[5]])
        return cv2.projectPoints(X.reshape(-1, 1, 3), np.zeros(3), np.zeros(3), K, D)[0].reshape(-1, 2), K, D
    p0 = [nom_K[0, 0], nom_K[0, 2], nom_K[1, 2], nom_d[0], nom_d[1], nom_d[4], nom_d[2], nom_d[3]]
    sol = least_squares(lambda p: (mod(p)[0] - tgt).ravel(), p0, x_scale=[10, 10, 10, 0.01, 0.05, 0.05, 1e-3, 1e-3])
    P, K, D = mod(sol.x)
    return K, D, float(np.sqrt(np.mean(np.sum((P - tgt) ** 2, 1))))


def marker_emulati(inst, seed, Zs=(6.5, 13.0), lateral_px=(700.0, 330.0), sigma_px=0.06, sigma_metro=0.01):
    """2 marker a distanza nota (metro, +-1 cm) emulati dall'analitica: centro proiettato con le lenti VERE nelle due camere + rumore di rilevazione
    0,06 px (0,25 px per fotogramma, media di 20 fotogrammi fermi) (marker A4 180 mm a 13 m = ~15 px di lato). Non renderizzati. Ritorna lista di dict(Z, pL, pR)."""
    rng = np.random.default_rng(seed + 4242)
    out = []
    ray = inst.cam1.rays(np.array([lateral_px[0]]), np.array([lateral_px[1]]))[0]
    for Z in Zs:
        X = ray / ray[2] * Z
        pL = inst.cam1.project(X.reshape(1, 3))[0]
        pR = inst.cam2.project((X @ inst.R.T + inst.T.ravel()).reshape(1, 3))[0]
        out.append(dict(Z=float(Z + rng.normal(0, sigma_metro)), pL=(pL + rng.normal(0, sigma_px, 2)).tolist(), pR=(pR + rng.normal(0, sigma_px, 2)).tolist()))
    return out


def calib_iniziale(inst, nom):
    """Calibrazione di UNA unita' fatta una volta (tabellone/banco fisso): lenti, R e T come una buona calibrazione le restituirebbe
    (lente vera approssimata col modello OpenCV; l'errore residuo resta). Serve alla prova 'spostamento in corsa'."""
    from stereo_common import Calib
    K1, D1, e1 = _fit_lente(inst.cam1, nom.K1, nom.d1)
    K2, D2, e2 = _fit_lente(inst.cam2, nom.K2, nom.d2)
    return Calib(K1, D1, K2, D2, inst.R, inst.T, size=(W, H), baseline_mm=float(np.linalg.norm(inst.T)) * 1000)


def nominale_da(path, B_mm):
    """Nominale di un set nuovo: lenti del file, R = I, T = (-B,0,0). Mai la calib di un'altra unita' consegnata."""
    from stereo_common import Calib
    c = Calib.load(path)       # la lente della camera SINISTRA vale per entrambe (la destra di logger02 e' non monotona agli angoli)
    return Calib(c.K1, c.d1, c.K1, c.d1, np.eye(3), np.array([-B_mm / 1000.0, 0.0, 0.0]), size=c.size, baseline_mm=B_mm)


def scena_variabile(rng, inst, s, textures, lat_l, lat_r):
    """Come render.scene_planes ma con muri a distanza laterale variabile (strada larga/stretta) e oggetti vicini anche ai lati
    (palo, siepe): servono punti vicini negli angoli per verificare la depth li'."""
    import render
    Plane = render.Plane
    p = np.radians(inst.meta.get("pitch_deg", inst.profile["pitch_deg"]))
    h = inst.profile["cam_height_m"]
    ex = np.array([1.0, 0, 0])
    g = np.array([0.0, np.cos(p), np.sin(p)])
    fh = np.array([0.0, -np.sin(p), np.cos(p)])
    up = -g
    P = lambda lat, down, fwd: lat * ex + down * g + (fwd - s) * fh
    planes = [Plane(P(-12, h, -3), ex, fh, 24.0, 80.0, textures["ground"], 24.0 / textures["ground"].shape[1]),
              Plane(P(-lat_l, h, -3), fh, up, 80.0, h + 4, textures["wall_l"], 80.0 / textures["wall_l"].shape[1]),
              Plane(P(lat_r, h, -3), fh, up, 80.0, h + 4, textures["wall_r"], 80.0 / textures["wall_r"].shape[1]),
              Plane(P(-12, h, 45), ex, up, 24.0, h + 6, textures["far"], 24.0 / textures["far"].shape[1])]
    objs = []
    for k in range(9):
        fwd = rng.uniform(3.0, 28.0)
        lat = rng.uniform(-min(lat_l, 3.2) + 0.5, min(lat_r, 3.2) - 0.5)
        objs.append((lat, fwd))
    for k, (lat, fwd) in enumerate(objs):
        tx = textures["obj"][k % len(textures["obj"])]
        planes.append(Plane(P(lat - 0.6, h, fwd), ex, up, 1.2, rng.uniform(1.4, 2.4), tx, 1.2 / tx.shape[1]))
    return planes


def _sift_raw(img, nfeat=3000, border=14):
    sift = cv2.SIFT_create(nfeatures=nfeat, contrastThreshold=0.015)
    m = np.zeros(img.shape, np.uint8)
    m[border:-border, border:-border] = 255
    kp, de = sift.detectAndCompute(img, m)
    return np.array([k.pt for k in kp], np.float32).reshape(-1, 2), de


def catene_grezze(seg):
    """SIFT sulle immagini GREZZE: si tengono punti e descrittori (uint8) dei 4 fotogrammi. Gli abbinamenti L-R e il TRACCIAMENTO nel tempo li fa
    la pipeline di stima (il tracciamento ha bisogno della calib corrente per prevedere dove va il punto)."""
    kp, de = [], []
    for nm in ("L0", "R0", "L1", "R1"):
        k, d = _sift_raw(seg[nm])
        kp.append(k.astype(np.float32))
        de.append(np.clip(np.round(d), 0, 255).astype(np.uint8) if d is not None else np.zeros((0, 128), np.uint8))
    return dict(ds=float(seg["ds"]), ds_true=float(seg["ds_true"]), kp=kp, de=de)


def giro(inst, rng, n_seg=N_SEG):
    import render
    tex = render.scene_textures(rng)
    segs = []
    for k in range(n_seg):
        lat_l, lat_r = rng.uniform(2.0, 4.6), rng.uniform(2.0, 4.6)
        s0, ds = STARTS[k], DS[k]
        raw = {}
        for name, s in (("0", s0), ("1", s0 + ds)):
            pl = scena_variabile(rng, inst, s, tex, lat_l, lat_r)
            e = rng.uniform(0.9, 1.1)
            raw["L" + name] = render.render(inst, 1, pl, rng, exposure=e)
            raw["R" + name] = render.render(inst, 2, pl, rng, exposure=e)
        raw["ds_true"] = ds
        raw["ds"] = ds * (1 + ENC_BIAS + rng.normal(0, ENC_NOISE))
        segs.append(catene_grezze(raw))
    return segs


def acquisisci(tipo, seed, scale=1.0, out=None, tol_over=None, n_seg1=12, n_seg2=10):
    """Giro 1 con il montaggio come e'; poi uno SPOSTAMENTO di montaggio (0,1-0,5 gradi su un asse a caso) e giro 2."""
    t0 = time.time()
    inst, nom = crea_istanza(tipo, seed, scale, tol_over)
    segs1 = giro(inst, np.random.default_rng(seed + 31), n_seg1)
    t1 = time.time()
    rng = np.random.default_rng(seed + 77)
    shift = np.zeros(3)
    shift[rng.integers(0, 3)] = rng.choice([-1, 1]) * rng.uniform(0.1, 0.5)
    inst2, _ = crea_istanza(tipo, seed, scale, tol_over, extra_rot_deg=np.array(inst.meta["drot_deg"]) + shift) if tipo.startswith("NUOVO") else (inst, nom)
    segs2 = giro(inst2, np.random.default_rng(seed + 33), n_seg2)
    t2 = time.time()
    h_m = float(inst.meta["h_true"] + np.random.default_rng(seed + 53).normal(0, H_METRO_SIGMA))
    d = dict(tipo=tipo, seed=seed, scale=scale, tol_over=tol_over, segs1=segs1, segs2=segs2, shift_deg=shift.tolist(), h_metro=h_m,
             secondi=dict(giro1=round(t1 - t0, 1), giro2=round(t2 - t1, 1)))
    if out:
        with open(out, "wb") as f:
            pickle.dump(d, f)
    return d


if __name__ == "__main__":
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("--tipo", required=True)
    ap.add_argument("--seed", type=int, required=True)
    ap.add_argument("--scale", type=float, default=1.0)
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    cv2.setNumThreads(1)
    r = acquisisci(a.tipo, a.seed, a.scale, a.out)
    print(a.tipo, a.seed, r["secondi"], "kp", [len(s["kp"][0]) for s in r["segs1"]])
