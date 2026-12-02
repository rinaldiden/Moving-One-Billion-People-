#!/usr/bin/env python3
"""camera_001.py — mock delle camere stereo di asmile #001 (Daniele 01/12 notte: "pipeline virtuale di training, sfruttando
mock delle telecamere calibrate di 001"). Ray casting in numpy, niente motori grafici: stessa geometria della camera vera.

Camera: rettificata come sul Pi (calib VALIDATA logger/depth/calib_asmile-001.json: focale, centro, baseline), montata a
0,828 m, beccheggio 7,4 gradi verso il basso. Vista di riferimento = camera sinistra in rettifica (file 'right' di #001),
la seconda spostata di B a destra. Scena = piano strada + muri laterali + scatole verticali (auto, cancello, persona,
cordolo, sasso, paletto), ognuna con una texture procedurale fissata nello spazio (stessa texture vista dalle due camere,
cosi' la stereo ha qualcosa da accoppiare). Escono: due immagini grigie 1280x800, profondita' vera (m, lungo l'asse ottico
della camera di riferimento) e classi (indice classi_pi.json) per pixel.
"""
import json, math, os
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__)); ASM = os.path.abspath(os.path.join(HERE, "..", ".."))
W, H = 1280, 800
H_CAM, PITCH_DEG = 0.828, 7.4
CL = {v["chiave"]: v["id"] for v in json.load(open(os.path.join(ASM, "training", "segmentation", "modello_pi", "classi_pi.json")))["classi"]}
ID = dict(strada=CL["sfondo:strada"], muri=CL["sfondo:muri"], cielo=CL["sfondo:cielo"], auto=CL["cose:car"], persona=CL["cose:person"],
          cancello=CL["cose:gate"], cordolo=CL["sfondo:cordolo"], sasso=CL["cose:step"], paletto=CL["cose:bollard"],
          marciapiede=CL["sfondo:marciapiede"])


def calib():
    import sys
    sys.path.insert(0, os.path.join(ASM, "logger", "depth"))
    from stereo_common import Calib
    cal = Calib.load(os.path.join(ASM, "logger", "depth", "calib_asmile-001.json")); R = cal.rectify()
    B = float(np.linalg.norm(cal.T)) / (1000.0 if np.linalg.norm(cal.T) > 10 else 1.0)
    return dict(f=R["focal_px"], cx=float(R["P1"][0, 2]), cy=float(R["P1"][1, 2]), B=B)


def _rumore(x, y, seme, scala):
    """value noise 2D a 3 ottave, deterministica nello spazio (stessa texture per le due camere)."""
    out = np.zeros_like(x)
    for k, s in enumerate((scala, scala / 2.7, scala / 7.3)):
        xi, yi = x / s, y / s
        x0, y0 = np.floor(xi), np.floor(yi); fx, fy = xi - x0, yi - y0
        def h(a, b):
            v = np.sin((a * 127.1 + b * 311.7 + seme * 74.7)) * 43758.5453
            return v - np.floor(v)
        fx, fy = fx * fx * (3 - 2 * fx), fy * fy * (3 - 2 * fy)
        v = (h(x0, y0) * (1 - fx) + h(x0 + 1, y0) * fx) * (1 - fy) + (h(x0, y0 + 1) * (1 - fx) + h(x0 + 1, y0 + 1) * fx) * fy
        out += v / (2 ** k)
    return out / 1.75


def rendi(scena, cam, x_cam=0.0, rng=None):
    """scena: dict(muro_sx, muro_dx (x laterale, None = niente), luce, oggetti=[dict(tipo, x0, x1, z0, z1, h)]).
    Coordinate mondo: x a destra, y in alto (strada a 0), z avanti. Ritorna (img uint8, z_ottico m, classi uint8)."""
    f, cx, cy = cam["f"], cam["cx"], cam["cy"]
    u, v = np.meshgrid(np.arange(W) + 0.5, np.arange(H) + 0.5)
    dc = np.stack([(u - cx) / f, -(v - cy) / f, np.ones_like(u)], -1)            # camera: x dx, y su, z avanti
    p = math.radians(PITCH_DEG)                                                   # beccheggio verso il basso
    # 02/12: segno corretto (prima la camera guardava in SU di 7,4 gradi: orizzonte a riga 194/288 invece di 34; la stereo
    # non se ne accorgeva perche' la distanza non dipende dal beccheggio). Asse ottico nel mondo = (0, -sin p, cos p).
    Rm = np.array([[1, 0, 0], [0, math.cos(p), -math.sin(p)], [0, math.sin(p), math.cos(p)]])
    d = dc @ Rm.T
    o = np.array([x_cam, H_CAM, 0.0])
    t_best = np.full((H, W), np.inf); cls = np.full((H, W), ID["cielo"], np.uint8); tex = np.zeros((H, W))
    def colpisci(t, mask, c, tx):
        nonlocal t_best
        m = mask & (t > 0.05) & (t < t_best)
        t_best = np.where(m, t, t_best); cls[m] = c; tex[m] = tx[m]
    # piano strada y = 0
    with np.errstate(divide="ignore", invalid="ignore"):
        t = -o[1] / d[..., 1]
    X, Z = o[0] + t * d[..., 0], o[2] + t * d[..., 2]
    lat = scena.get("marciapiede_da")
    strada_c = np.where((lat is not None) & (np.abs(X) > (lat or 99)), ID["marciapiede"], ID["strada"]) if lat else ID["strada"]
    colpisci(t, d[..., 1] < 0, 0, 0.35 + 0.4 * _rumore(X, Z, 1, 0.25))
    cls[(t_best == t) & (d[..., 1] < 0)] = strada_c if np.isscalar(strada_c) else strada_c[(t_best == t) & (d[..., 1] < 0)]
    # muri laterali x = cost
    for k, xm in enumerate((scena.get("muro_sx"), scena.get("muro_dx"))):
        if xm is None:
            continue
        with np.errstate(divide="ignore", invalid="ignore"):
            t = (xm - o[0]) / d[..., 0]
        Y, Z = o[1] + t * d[..., 1], o[2] + t * d[..., 2]
        colpisci(t, (Y >= 0) & (Y <= 4.0), ID["muri"], 0.45 + 0.35 * _rumore(Z, Y, 10 + k, 0.4))
    # scatole: 4 facce verticali + sopra
    for j, ob in enumerate(scena.get("oggetti", [])):
        c = ID[ob["tipo"]]; s0 = 20 + j
        for asse, val, a1, a2 in (("z", ob["z0"], "x", "y"), ("z", ob["z1"], "x", "y"), ("x", ob["x0"], "z", "y"), ("x", ob["x1"], "z", "y")):
            k = 2 if asse == "z" else 0
            with np.errstate(divide="ignore", invalid="ignore"):
                t = (val - o[k]) / d[..., k]
            P = {n: o[i] + t * d[..., i] for i, n in enumerate("xyz")}
            m = (P["y"] >= 0) & (P["y"] <= ob["h"]) & (P["x"] >= ob["x0"] - 1e-6) & (P["x"] <= ob["x1"] + 1e-6) & (P["z"] >= ob["z0"] - 1e-6) & (P["z"] <= ob["z1"] + 1e-6)
            colpisci(t, m, c, ob.get("albedo", 0.5) + 0.3 * _rumore(P[a1], P[a2], s0, 0.08))
        with np.errstate(divide="ignore", invalid="ignore"):
            t = (ob["h"] - o[1]) / d[..., 1]
        P = {n: o[i] + t * d[..., i] for i, n in enumerate("xyz")}
        colpisci(t, (P["x"] >= ob["x0"]) & (P["x"] <= ob["x1"]) & (P["z"] >= ob["z0"]) & (P["z"] <= ob["z1"]), c,
                 ob.get("albedo", 0.5) + 0.3 * _rumore(P["x"], P["z"], s0 + 50, 0.08))
    cielo = ~np.isfinite(t_best)
    tex[cielo] = 0.85
    img = np.clip(tex * scena.get("luce", 1.0), 0, 1)
    if rng is not None:
        img = img + rng.normal(0, scena.get("rumore", 0.01), img.shape)
    z_ott = np.where(cielo, 0.0, t_best)        # dc ha z = 1 e la rotazione conserva t: distanza lungo l'asse ottico = t
    return (np.clip(img, 0, 1) * 255).astype(np.uint8), z_ott.astype(np.float32), cls


def coppia(scena, cam, seme=0):
    rng = np.random.default_rng(seme)
    a, z, c = rendi(scena, cam, 0.0, rng)
    b, _, _ = rendi(scena, cam, cam["B"], rng)
    return a, b, z, c
