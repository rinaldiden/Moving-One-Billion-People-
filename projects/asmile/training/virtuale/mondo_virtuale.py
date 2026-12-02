#!/usr/bin/env python3
"""mondo_virtuale.py — il MONDO VIRTUALE di #001 per test e apprendimento (Daniele 02/12: "camere simulate: se numpy equivale
a Unity o Godot ok, altrimenti rifai"). Geometria = ray casting esatto della camera calibrata (come camera_001.py, beccheggio
corretto); ASPETTO = i nostri video (banca_reale.py): asfalto/porfido/marciapiede veri visti dall'alto, muri ed edifici veri,
persone/auto/cancelli/cani/paletti veri ritagliati con le maschere di SAM 3 e messi a grandezza giusta come sagome in piedi
(solo proporzioni credibili), texture sfumate per distanza (mipmap). Sopra: ombre proiettate dal sole, ombra di un muro su mezza strada, luce, controluce,
pioggia (asfalto scuro + riflessi), buche, linee di stop, mosso, rumore, quadretti della compressione video.
Esce gia' come il dataset reale (regola d'oro): ritaglio 512x288 di 1152x648 da y0=152 centrato, grigio, etichette con
l'indice classi_pi.json, distanza vera lungo l'asse ottico.
Perche' non Unity/Godot: servirebbero modelli 3D generici (persone e auto finte, colori) lontani dalle nostre camere grigie
OV9281; qui geometria ed etichette sono esatte e l'aspetto e' il nostro.
Uso: ~/.asmile_depth_venv/bin/python mondo_virtuale.py --n 8000 [--out ~/.asmile_seg_models/pi/virtuale] [--processi 6]
"""
import argparse, json, math, os, sys
import numpy as np, cv2

HERE = os.path.dirname(os.path.abspath(__file__)); ASM = os.path.abspath(os.path.join(HERE, "..", ".."))
BANCA = os.path.expanduser("~/.asmile_seg_models/pi/banca_reale")
CL = json.load(open(os.path.join(ASM, "training", "segmentation", "modello_pi", "classi_pi.json")))["classi"]
ID = {v["chiave"]: v["id"] for v in CL}
W, H = 512, 288
CW, CH, Y0 = 1152, 648, 152
H_CAM, PITCH = 0.828, math.radians(7.4)
# altezza vera (m) per classe: (min, max). La larghezza viene dalla forma del ritaglio.
ALTEZZA = {"person": (1.5, 1.9), "child": (0.9, 1.3), "bicycle": (1.0, 1.8), "motorcycle": (1.1, 1.5), "car": (1.35, 1.6),
           "van": (1.9, 2.4), "truck": (2.5, 3.2), "bus": (2.9, 3.3), "dog": (0.4, 0.75), "cat": (0.22, 0.32), "animal": (0.3, 1.0),
           "bird": (0.12, 0.3), "stroller": (0.95, 1.1), "wheelchair": (0.9, 1.3), "bollard": (0.7, 1.1), "pole": (2.2, 3.5),
           "traffic sign": (2.0, 2.8), "traffic light": (2.5, 3.5), "traffic cone": (0.45, 0.75), "barrier": (0.9, 1.2),
           "trash can": (0.9, 1.25), "bench": (0.75, 0.9), "planter": (0.5, 1.0), "gate": (1.2, 2.2), "metal grille": (1.0, 2.0),
           "chain": (0.4, 0.8), "boom barrier": (0.9, 1.2), "step": (0.12, 0.35), "stop sign": (2.0, 2.6)}
# peso nel campionamento: cio' che conta per frenare e che nel reale si vede di rado
PESO = {"person": 6, "child": 6, "dog": 5, "cat": 4, "animal": 4, "bird": 1, "stroller": 4, "wheelchair": 3, "bicycle": 4,
        "motorcycle": 2, "car": 4, "van": 2, "truck": 1, "gate": 4, "metal grille": 3, "chain": 3, "bollard": 3, "pole": 2,
        "barrier": 3, "traffic cone": 2, "trash can": 2, "planter": 2, "bench": 1, "step": 3, "boom barrier": 2}


def camera():
    sys.path.insert(0, os.path.join(ASM, "logger", "depth"))
    from stereo_common import Calib
    cal = Calib.load(os.path.join(ASM, "logger", "depth", "calib_asmile-001.json")); R = cal.rectify()
    B = float(np.linalg.norm(cal.T)) / (1000.0 if np.linalg.norm(cal.T) > 10 else 1.0)
    sc = W / CW; x0 = (1280 - CW) // 2
    return dict(f=R["focal_px"] * sc, cx=(float(R["P1"][0, 2]) - x0) * sc, cy=(float(R["P1"][1, 2]) - Y0) * sc, B=B)


class Banca:
    def __init__(self):
        self.ix = json.load(open(os.path.join(BANCA, "indice.json")))
        self.cache = {}
        self.ogg = {}
        for o in self.ix["oggetti"]:
            nome = o["chiave"].split(":", 1)[1]
            lo, hi = PROPORZIONI.get(nome, (0.1, 50.0))
            riemp = None
            if nome in ALTEZZA and lo <= o["h_px"] / o["w_px"] <= hi and o["h_px"] >= 40:
                mk = cv2.imread(os.path.join(BANCA, "oggetti", o["nome"] + "_m.png"), 0)
                riemp = float((mk > 127).mean()) if mk is not None else 1.0
            if riemp is not None and riemp < 0.92:             # maschera che riempie tutto il riquadro = c'e' dentro lo sfondo
                self.ogg.setdefault(nome, []).append(o)
        # nitidezza: per classe si tengono i ritagli piu' netti (60%) e alti almeno 100 px (02/12: mossi, pezzi di ruota)
        for nome, L in list(self.ogg.items()):
            nit = []
            for o in L:
                g = cv2.imread(os.path.join(BANCA, "oggetti", o["nome"] + "_g.png"), 0)
                nit.append(cv2.Laplacian(g, cv2.CV_32F).var() if g is not None and o["h_px"] >= 100 else -1)
            soglia = np.percentile([x for x in nit if x >= 0] or [0], 40)
            self.ogg[nome] = [o for o, x in zip(L, nit) if x >= soglia and x >= 0]
        self.pir = {}

    def mip(self, gruppo, nome, suff=""):
        k = (gruppo, nome, suff)
        if k not in self.pir:
            self.pir[k] = piramide(self.img(gruppo, nome, suff))
        return self.pir[k]

    def mosaico(self, rng, tipo):
        """2x2 tessere diverse dello stesso suolo, girate a caso, cuciture sfumate: niente disegni ripetuti a specchio."""
        t = [self.img("suolo", self.scegli(rng, "suolo", tipo)["nome"]) for _ in range(4)]
        t = [cv2.flip(x, int(rng.integers(-1, 2))) if rng.random() < 0.7 else x for x in t]
        h, w = t[0].shape
        m = np.vstack([np.hstack(t[:2]), np.hstack(t[2:])]).astype(np.float32)
        b = cv2.GaussianBlur(m, (0, 0), 6); cuc = np.zeros_like(m)
        cuc[:, w - 8:w + 8] = 1; cuc[h - 8:h + 8, :] = 1
        cuc = cv2.GaussianBlur(cuc, (0, 0), 4)
        return m * (1 - cuc) + b * cuc

    def img(self, gruppo, nome, suff=""):
        k = (gruppo, nome, suff)
        if k not in self.cache:
            self.cache[k] = cv2.imread(os.path.join(BANCA, gruppo, nome + suff + ".png"), 0)
        return self.cache[k]

    def scegli(self, rng, gruppo, tipo=None):
        c = [x for x in self.ix[gruppo] if tipo is None or x.get("tipo") == tipo]
        return c[rng.integers(len(c))]


# proporzioni credibili (altezza/larghezza del ritaglio) per classe: fuori = ritaglio parziale o sbagliato (es. una faccia)
PROPORZIONI = {"person": (1.6, 5.0), "child": (1.3, 4.0), "car": (0.25, 0.9), "van": (0.35, 1.1), "truck": (0.3, 1.2),
               "bus": (0.25, 0.9), "dog": (0.35, 1.3), "cat": (0.4, 1.6), "bicycle": (0.45, 1.6), "motorcycle": (0.4, 1.3),
               "stroller": (0.8, 2.2), "pole": (3.0, 40.0), "bollard": (1.5, 8.0), "traffic sign": (1.5, 20.0)}


def piramide(src, livelli=5):
    """versioni sempre piu' sfocate della texture (stessa dimensione): da lontano un texel copre piu' pixel (mipmap)."""
    out, x = [src.astype(np.float32)], src.astype(np.float32)
    for _ in range(livelli - 1):
        x = cv2.GaussianBlur(x, (0, 0), 1.2); x = cv2.GaussianBlur(x, (0, 0), 1.2)
        out.append(x)
    return out


def campiona_mip(pir, uu, vv, texel_px):
    """texel_px = quanti texel cadono in un pixel (per pixel): sceglie il livello della piramide."""
    liv = np.clip(np.log2(np.maximum(texel_px, 1e-3)), 0, len(pir) - 1)
    lo = np.floor(liv).astype(int); fr = (liv - lo).astype(np.float32)
    uu, vv = uu.astype(np.float32), vv.astype(np.float32)
    s = [cv2.remap(p, uu, vv, cv2.INTER_LINEAR) for p in pir]
    S = np.stack(s, 0); hi = np.minimum(lo + 1, len(pir) - 1)
    return np.take_along_axis(S, lo[None], 0)[0] * (1 - fr) + np.take_along_axis(S, hi[None], 0)[0] * fr


def specchio(x, L):
    """coordinate texture con ripetizione a specchio (niente cuciture)."""
    m = np.mod(x, 2 * L)
    return np.where(m > L, 2 * L - m, m)


def raggi(cam, x_cam=0.0):
    u, v = np.meshgrid(np.arange(W) + 0.5, np.arange(H) + 0.5)
    dcx, dcy = (u - cam["cx"]) / cam["f"], -(v - cam["cy"]) / cam["f"]
    c, s = math.cos(PITCH), math.sin(PITCH)
    d = np.stack([dcx, c * dcy - s, s * dcy + c], -1)            # asse ottico nel mondo = (0, -sin p, cos p): camera in giu'
    return np.array([x_cam, H_CAM, 0.0]), d


def scena(rng, banca):
    mezza = rng.uniform(0.9, 3.5)                                  # meta' carreggiata
    marc = rng.uniform(0.6, 1.8) if rng.random() < 0.55 else 0.0  # marciapiede (un lato o due)
    lati = [rng.random() < 0.5, rng.random() < 0.5] if marc else [False, False]
    sc = dict(mezza=mezza, marc=marc, lati=lati,
              muro_sx=-(mezza + (marc if lati[0] else 0) + rng.uniform(0, 0.8)) if rng.random() < 0.85 else None,
              muro_dx=(mezza + (marc if lati[1] else 0) + rng.uniform(0, 0.8)) if rng.random() < 0.85 else None,
              h_muri=(rng.uniform(2.0, 12.0), rng.uniform(2.0, 12.0)),
              fondo=rng.uniform(12, 45) if rng.random() < 0.4 else None,
              suolo=banca.mosaico(rng, "strada"), suolo_m=banca.mosaico(rng, "marciapiede"),
              pareti=[banca.scegli(rng, "pareti") for _ in range(3)], cielo=banca.scegli(rng, "cielo"),
              sfondo=banca.scegli(rng, "sfondo"),
              luce=rng.uniform(0.55, 1.35), gamma=rng.uniform(0.75, 1.3), contrasto=rng.uniform(0.75, 1.2),
              sole=(rng.uniform(0, 2 * math.pi), rng.uniform(math.radians(20), math.radians(65))) if rng.random() < 0.6 else None,
              ombra_muro=rng.uniform(-mezza, mezza) if rng.random() < 0.35 else None,
              pioggia=rng.random() < 0.15, mosso=rng.random() < 0.3, rumore=rng.uniform(1.0, 5.0),
              stop=rng.uniform(4, 14) if rng.random() < 0.12 else None,
              buche=[(rng.uniform(-mezza + 0.3, mezza - 0.3), rng.uniform(2.5, 12), rng.uniform(0.2, 0.6)) for _ in range(rng.integers(0, 3))]
              if rng.random() < 0.3 else [],
              oggetti=[])
    nomi = [k for k in PESO if k in banca.ogg]
    p = np.array([PESO[k] for k in nomi], float); p /= p.sum()
    for _ in range(rng.integers(0, 6)):
        nome = str(rng.choice(nomi, p=p)); o = banca.ogg[nome][rng.integers(len(banca.ogg[nome]))]
        h = rng.uniform(*ALTEZZA[nome]); w = h * o["w_px"] / o["h_px"]
        if nome in ("gate", "metal grille", "chain", "boom barrier") and rng.random() < 0.6:
            w = 2 * mezza + 0.2; xc = 0.0                            # chiuso di traverso sulla strada
        else:
            lim = mezza + (marc if (lati[0] or lati[1]) else 0) - w / 2
            xc = rng.uniform(-max(0.1, lim), max(0.1, lim))
        sc["oggetti"].append(dict(nome=nome, o=o, x0=xc - w / 2, x1=xc + w / 2, z=rng.uniform(1.8, 16.0), h=h))
    sc["oggetti"].sort(key=lambda q: -q["z"])
    return sc


def rendi(sc, cam, banca, rng, x_cam=0.0):
    o, d = raggi(cam, x_cam)
    t_best = np.full((H, W), np.inf, np.float32); lab = np.full((H, W), ID["sfondo:cielo"], np.uint8); img = np.zeros((H, W), np.float32)

    def metti(t, m, cl, tex):
        m = m & (t > 0.05) & (t < t_best)
        t_best[m] = t[m]; lab[m] = cl if np.isscalar(cl) else cl[m]; img[m] = tex[m]

    def campiona(src, uu, vv):
        return cv2.remap(src.astype(np.float32), uu.astype(np.float32), vv.astype(np.float32), cv2.INTER_LINEAR)

    # cielo / sfondo lontano (piano a 60 m): cielo sopra, alberi o edifici sotto una linea d'orizzonte urbano
    with np.errstate(divide="ignore", invalid="ignore"):
        tf = (60.0 - o[2]) / d[..., 2]
    Y = o[1] + tf * d[..., 1]; X = o[0] + tf * d[..., 0]
    cielo = banca.img("cielo", sc["cielo"]["nome"]); sf = banca.img("sfondo", sc["sfondo"]["nome"])
    linea = rng.uniform(4, 18)
    tex_c = campiona(cielo, specchio(X * 4, 159), specchio(Y * 4, 159)) * rng.uniform(1.0, 1.4)
    tex_s = campiona(sf, specchio(X * 8, 159), specchio(Y * 8, 159))
    metti(tf, Y >= linea, ID["sfondo:cielo"], tex_c)
    metti(tf, (Y < linea) & (Y > -1), ID[sc["sfondo"]["classe"] and CL[sc["sfondo"]["classe"]]["chiave"]], tex_s)
    # suolo y = 0: strada, marciapiede ai lati, cordolo al bordo (15 cm)
    with np.errstate(divide="ignore", invalid="ignore"):
        tg = -o[1] / d[..., 1]
    X = o[0] + tg * d[..., 0]; Z = o[2] + tg * d[..., 2]
    ts, tm = sc["suolo"], sc["suolo_m"]
    fpx = np.abs(tg) / cam["f"] * 100 / np.maximum(np.abs(d[..., 1]) / np.linalg.norm(d, axis=-1), 0.05)   # texel per pixel
    tex_r = campiona_mip(sc.setdefault("_pr", piramide(ts)), specchio(X * 100, ts.shape[1] - 1), specchio(Z * 100, ts.shape[0] - 1), fpx)
    tex_m = campiona_mip(sc.setdefault("_pm", piramide(tm)), specchio(X * 100, tm.shape[1] - 1), specchio(Z * 100, tm.shape[0] - 1), fpx)
    cl_g = np.full((H, W), ID["sfondo:strada"], np.uint8); tex_g = tex_r.copy()
    for k, segno in ((0, -1), (1, 1)):
        if sc["lati"][k]:
            fuori = segno * X > sc["mezza"]
            cl_g[fuori] = ID["sfondo:marciapiede"]; tex_g[fuori] = tex_m[fuori]
            bordo = (segno * X > sc["mezza"]) & (segno * X < sc["mezza"] + 0.15)
            cl_g[bordo] = ID["sfondo:cordolo"]; tex_g[bordo] = np.clip(tex_m[bordo] * 1.15 + 10, 0, 255)
    for (bx, bz, br) in sc["buche"]:                                 # buca: macchia scura irregolare sulla strada
        rr = np.hypot((X - bx) / br, (Z - bz) / (br * 0.7)) + 0.25 * np.sin(7 * np.arctan2(Z - bz, X - bx))
        m = (rr < 1.0) & (cl_g == ID["sfondo:strada"])
        cl_g[m] = ID["cose:pothole"]; tex_g[m] = tex_g[m] * 0.45
    if sc["stop"] is not None:                                       # linea di stop: banda bianca di traverso, 50 cm
        m = (np.abs(Z - sc["stop"]) < 0.25) & (np.abs(X) < sc["mezza"]) & (cl_g == ID["sfondo:strada"])
        cl_g[m] = ID["cose:stop line"]; tex_g[m] = np.clip(tex_g[m] * 0.4 + 150, 0, 255)
    if sc["pioggia"]:
        tex_g = tex_g * 0.7
    metti(tg, d[..., 1] < 0, cl_g, tex_g)
    Xg, Zg = X, Z
    # muri laterali x = cost e muro di fondo z = cost
    for k, xm in enumerate((sc["muro_sx"], sc["muro_dx"])):
        if xm is None:
            continue
        with np.errstate(divide="ignore", invalid="ignore"):
            t = (xm - o[0]) / d[..., 0]
        Y, Z = o[1] + t * d[..., 1], o[2] + t * d[..., 2]
        pz = sc["pareti"][k]
        fpx = np.abs(t) / cam["f"] * 80 / np.maximum(np.abs(d[..., 0]) / np.linalg.norm(d, axis=-1), 0.05)
        metti(t, (Y >= 0) & (Y <= sc["h_muri"][k]), pz["classe"],
              campiona_mip(banca.mip("pareti", pz["nome"]), specchio(Z * 80, 159), specchio((10 - Y) * 80, 159), fpx))
    if sc["fondo"] is not None:
        with np.errstate(divide="ignore", invalid="ignore"):
            t = (sc["fondo"] - o[2]) / d[..., 2]
        Y, X = o[1] + t * d[..., 1], o[0] + t * d[..., 0]
        pz = sc["pareti"][2]
        metti(t, (Y >= 0) & (Y <= rng.uniform(5, 14)), pz["classe"],
              campiona_mip(banca.mip("pareti", pz["nome"]), specchio(X * 60, 159), specchio((10 - Y) * 60, 159), np.abs(t) / cam["f"] * 60))
    # ombre sul suolo (prima degli oggetti: gli oggetti le coprono)
    om = np.ones((H, W), np.float32)
    if sc["ombra_muro"] is not None:
        om[(Xg > sc["ombra_muro"]) & np.isfinite(tg)] *= 0.55
    if sc["sole"] is not None:
        az, el = sc["sole"]; dx, dz = math.cos(az) / math.tan(el), math.sin(az) / math.tan(el)
        for q in sc["oggetti"]:
            for a in np.linspace(0, 1, 6):                           # sagoma dell'ombra = segmento base spostato lungo il sole
                cx_, cz_ = (q["x0"] + q["x1"]) / 2 + dx * q["h"] * a, q["z"] + dz * q["h"] * a
                m = (np.abs(Xg - cx_) < (q["x1"] - q["x0"]) / 2 * (1 - 0.3 * a)) & (np.abs(Zg - cz_) < 0.08 + 0.06 * q["h"])
                om[m] = np.minimum(om[m], 0.55)
        om = cv2.GaussianBlur(om, (7, 7), 0)
    suolo = (lab == ID["sfondo:strada"]) | (lab == ID["sfondo:marciapiede"]) | (lab == ID["sfondo:cordolo"]) | (lab == ID["cose:pothole"]) | (lab == ID["cose:stop line"])
    img[suolo] *= om[suolo]
    # oggetti: sagome in piedi a distanza z (da lontano a vicino)
    for q in sc["oggetti"]:
        g = banca.img("oggetti", q["o"]["nome"], "_g"); mk = banca.img("oggetti", q["o"]["nome"], "_m")
        tpx = q["z"] / cam["f"] * g.shape[0] / q["h"]                    # texel del ritaglio per pixel a quella distanza
        with np.errstate(divide="ignore", invalid="ignore"):
            t = (q["z"] - o[2]) / d[..., 2]
        X, Y = o[0] + t * d[..., 0], o[1] + t * d[..., 1]
        uu = (X - q["x0"]) / (q["x1"] - q["x0"]) * (g.shape[1] - 1); vv = (q["h"] - Y) / q["h"] * (g.shape[0] - 1)
        dentro = (uu >= 0) & (uu <= g.shape[1] - 1) & (vv >= 0) & (vv <= g.shape[0] - 1)
        a = campiona(mk, uu, vv) > 127
        metti(t, dentro & a, q["o"]["classe"], campiona_mip(banca.mip("oggetti", q["o"]["nome"], "_g"), uu, vv, np.full((H, W), tpx)) * rng.uniform(0.85, 1.15))
    if sc["pioggia"]:                                                # riflesso tenue di cio' che sta sopra, sulla strada bagnata
        rifl = cv2.GaussianBlur(cv2.flip(img, 0), (0, 0), 3); m = suolo & (np.arange(H)[:, None] > H * 0.45)
        img[m] = 0.88 * img[m] + 0.12 * rifl[m]
    # luce e camera
    img = np.clip(img * sc["luce"], 0, 255)
    img = 255 * np.clip((img / 255) ** sc["gamma"], 0, 1)
    img = np.clip((img - 128) * sc["contrasto"] + 128, 0, 255)
    yy, xx = np.mgrid[0:H, 0:W]; vign = 1 - 0.25 * (((xx - W / 2) / (W / 2)) ** 2 + ((yy - H / 2) / (H / 2)) ** 2) / 2
    img *= vign
    if sc["mosso"]:
        k = int(rng.integers(3, 7)); ker = np.zeros((k, k), np.float32)
        ker[k // 2, :] = 1 if rng.random() < 0.5 else 0
        if ker.sum() == 0:
            ker[:, k // 2] = 1
        img = cv2.filter2D(img, -1, ker / ker.sum())
    img = cv2.GaussianBlur(img, (3, 3), 0.6) + rng.normal(0, sc["rumore"], img.shape)
    # quadretti della compressione video come nel reale (h264 a basso bitrate): JPEG a qualita' bassa sul fotogramma pieno
    ok, buf = cv2.imencode(".jpg", np.clip(img, 0, 255).astype(np.uint8), [cv2.IMWRITE_JPEG_QUALITY, int(rng.integers(25, 70))])
    img = cv2.imdecode(buf, 0).astype(np.float32)
    z = np.where(np.isfinite(t_best) & (t_best < 60), t_best, 0).astype(np.float32)
    return np.clip(img, 0, 255).astype(np.uint8), lab, z


def genera(args):
    k0, n, out, seme = args
    rng = np.random.default_rng(seme); banca = Banca(); cam = camera(); righe = []
    for i in range(k0, k0 + n):
        sc = scena(rng, banca)
        img, lab, z = rendi(sc, cam, banca, rng)
        # niente pezzo di bici: nel ritaglio del dataset (che segue il percorso) non c'e' una sagoma fissa (02/12)
        nome = f"v{i:06d}.png"
        cv2.imwrite(os.path.join(out, "img", nome), img); cv2.imwrite(os.path.join(out, "lab", nome), lab)
        zz = cv2.resize(np.where((z >= 0.5) & (z <= 15), z, 0), (256, 144), interpolation=cv2.INTER_NEAREST)
        cv2.imwrite(os.path.join(out, "dist", nome), np.round(zz * 1000).astype(np.uint16))
        px = {str(int(c)): int(nn) for c, nn in zip(*np.unique(lab, return_counts=True)) if c != 255}
        righe.append(dict(file=nome, oggetti=[q["nome"] for q in sc["oggetti"]], pioggia=sc["pioggia"], luce=round(sc["luce"], 2),
                          stop=sc["stop"] is not None, buche=len(sc["buche"]), pixel=px))
    return righe


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--n", type=int, default=8000)
    ap.add_argument("--out", default=os.path.expanduser("~/.asmile_seg_models/pi/virtuale")); ap.add_argument("--processi", type=int, default=6)
    a = ap.parse_args()
    for k in ("img", "lab", "dist"):
        os.makedirs(os.path.join(a.out, k), exist_ok=True)
    blocchi = [(k, min(250, a.n - k), a.out, 1000 + k) for k in range(0, a.n, 250)]
    from multiprocessing import Pool
    with Pool(a.processi) as p:
        righe = sum(p.map(genera, blocchi), [])
    with open(os.path.join(a.out, "indice.jsonl"), "w") as fh:
        for r in righe:
            fh.write(json.dumps(r) + "\n")
    print(f"{len(righe)} fotogrammi in {a.out}")


if __name__ == "__main__":
    main()
