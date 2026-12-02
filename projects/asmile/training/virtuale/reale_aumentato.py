#!/usr/bin/env python3
"""reale_aumentato.py — fotogrammi di APPRENDIMENTO per il piccolino: scene VERE di #001 con dentro le situazioni rare o
pericolose, messe con la geometria calibrata (Daniele 02/12: "situazioni simili a quelle viste dalle camere o inventate").

Perche' non solo mondo_virtuale.py (piani con texture) ne' Unity/Godot: provati il 02/12, l'aspetto resta da videogioco
(asfalto stirato, muri ripetuti, oggetti a macchia) e lontano dalle nostre camere grigie. Qui lo sfondo e' un fotogramma
vero (strada, muri, luce, compressione veri) e si INSERISCONO oggetti veri ritagliati dai nostri video (banca_reale.py):
  - punto d'appoggio scelto sui pixel di strada/marciapiede del fotogramma; dalla riga e dalla colonna la geometria della
    camera (altezza 0,828 m, beccheggio 7,4 gradi, focale della calib VALIDATA, ritaglio x0 del fotogramma) da' distanza Z e
    posizione X -> altezza e larghezza in pixel ESATTE per l'altezza vera della classe (bambino 0,9-1,3 m, cane 0,4-0,75 m...)
  - le cose vere gia' nel fotogramma restano davanti (non si dipinge sopra un oggetto etichettato)
  - luce dell'oggetto adattata allo sfondo attorno, bordo sfumato di 1 px, ombra morbida al piede
  - situazioni inventate: persona/bambino/cane nel corridoio o che entra di lato, cancello o catena chiusi di traverso,
    buca sulla strada, linea di stop dipinta (banda trasversale sul piano strada)
Etichette = SAM 3 vere + maschera esatta dell'inserito; distanza = inseriti (Z del piede) + piano strada, 0 altrove (ignora).
Solo fotogrammi delle sessioni di ALLENAMENTO (split.json): il test fisso resta reale e pulito.
Uscita: ~/.asmile_seg_models/pi/aumentato/{img,lab,dist}/aNNNNNN.png + indice.jsonl (stesso formato pixel di sam3_index)
Uso: ~/.asmile_depth_venv/bin/python reale_aumentato.py --n 8000 [--processi 6]
"""
import argparse, csv, json, math, os, sys
import numpy as np, cv2

HERE = os.path.dirname(os.path.abspath(__file__)); ASM = os.path.abspath(os.path.join(HERE, "..", ".."))
sys.path.insert(0, HERE)
import mondo_virtuale as MV   # noqa: E402  (banca, altezze, proporzioni, pesi)

D = os.path.join(ASM, "asmile-loggers", "_dataset_corridoio")
MOD = os.path.join(ASM, "training", "segmentation", "modello_pi")
W, H, CW, Y0 = 512, 288, 1152, 152
H_CAM, PITCH = 0.828, math.radians(7.4)
ID = MV.ID
SUOLO = {ID["sfondo:strada"], ID["sfondo:marciapiede"]}
STRADA = ID["sfondo:strada"]
COSE = {v["id"] for v in MV.CL if v["chiave"].startswith("cose:")}
DI_TRAVERSO = ("gate", "metal grille", "chain", "boom barrier", "barrier")


class Geo:
    def __init__(self):
        sys.path.insert(0, os.path.join(ASM, "logger", "depth"))
        from stereo_common import Calib
        R = Calib.load(os.path.join(ASM, "logger", "depth", "calib_asmile-001.json")).rectify()
        self.sc = W / CW; self.f = R["focal_px"] * self.sc
        self.cx_full, self.cy = float(R["P1"][0, 2]), (float(R["P1"][1, 2]) - Y0) * self.sc
        self.c, self.s = math.cos(PITCH), math.sin(PITCH)

    def cx(self, x0):
        return (self.cx_full - x0) * self.sc

    def suolo(self, u, v, x0):
        """pixel (u, v) del ritaglio 512x288 -> (X, Z, t) sul piano strada; None sopra l'orizzonte."""
        dx, dy = (u - self.cx(x0)) / self.f, -(v - self.cy) / self.f
        d_y, d_z = self.c * dy - self.s, self.s * dy + self.c
        if d_y >= -1e-4:
            return None
        t = -H_CAM / d_y
        return t * dx, t * d_z, t

    def proietta(self, X, Y, Z, x0):
        """punto del mondo -> (u, v, profondita' lungo l'asse ottico)."""
        wy = Y - H_CAM
        cy_, cz = wy * self.c + Z * self.s, -wy * self.s + Z * self.c
        return self.cx(x0) + self.f * X / cz, self.cy - self.f * cy_ / cz, cz

    def piano(self, x0):
        """distanza lungo l'asse ottico del piano strada per ogni pixel (0 sopra l'orizzonte)."""
        u, v = np.meshgrid(np.arange(W) + 0.5, np.arange(H) + 0.5)
        dx, dy = (u - self.cx(x0)) / self.f, -(v - self.cy) / self.f
        d_y = self.c * dy - self.s
        return np.where(d_y < -1e-4, -H_CAM / np.minimum(d_y, -1e-4), 0).astype(np.float32)


def sfondi():
    sp = json.load(open(os.path.join(MOD, "split.json"))); escl = set(sp["prova"]) | set(sp["val"])
    man = {r["file"]: r for r in csv.DictReader(open(os.path.join(ASM, "training", "segmentation", "dataset_corridoio", "manifest.csv")))}
    out = []
    for l in open(os.path.join(D, "sam3_index.jsonl")):
        r = json.loads(l)
        if r["unita"] == "asmile-001" and r["sessione"] not in escl and r["file"] in man and r.get("frazione_strada", 0) > 0.15:
            out.append((r["file"], int(man[r["file"]]["crop"].split(",")[0])))
    return out


def inserisci(img, lab, dist, q, geo, x0, rng, banca, piede=None):
    """incolla l'oggetto q (dict nome, o, h_m, X, Z) con la sua grandezza vera. -> True se e' entrato nell'immagine."""
    g = banca.img("oggetti", q["o"]["nome"], "_g"); mk = banca.img("oggetti", q["o"]["nome"], "_m")
    uf, vf, zc = geo.proietta(q["X"], 0.0, q["Z"], x0)
    _, vt, _ = geo.proietta(q["X"], q["h"], q["Z"], x0)
    hp = int(round(vf - vt)); wp = int(round(q["w"] * geo.f / zc))
    if hp < 6 or wp < 3 or hp > 2 * H:
        return False
    gs = cv2.resize(g, (wp, hp), interpolation=cv2.INTER_AREA if hp < g.shape[0] else cv2.INTER_LINEAR).astype(np.float32)
    ms = cv2.resize(mk, (wp, hp), interpolation=cv2.INTER_LINEAR).astype(np.float32) / 255
    x1, y1 = int(round(uf - wp / 2)), int(round(vf - hp))
    a0, b0 = max(0, x1), max(0, y1); a1, b1 = min(W, x1 + wp), min(H, y1 + hp)
    if a1 - a0 < 3 or b1 - b0 < 3:
        return False
    gs, ms = gs[b0 - y1:b1 - y1, a0 - x1:a1 - x1], ms[b0 - y1:b1 - y1, a0 - x1:a1 - x1]
    roi_l = lab[b0:b1, a0:a1]
    davanti = np.isin(roi_l, list(COSE)) & (dist[b0:b1, a0:a1] > 0) & (dist[b0:b1, a0:a1] < zc)   # inseriti piu' vicini
    ms[davanti] = 0
    ms = cv2.GaussianBlur(ms, (3, 3), 0.7)
    sotto = img[b0:b1, a0:a1].astype(np.float32)
    att = sotto[ms < 0.1].mean() if (ms < 0.1).any() else sotto.mean()
    gs = np.clip(gs * (att / max(gs[ms > 0.5].mean() if (ms > 0.5).any() else gs.mean(), 1)) ** 0.5 * rng.uniform(0.85, 1.15), 0, 255)
    # ombra morbida al piede (prima dell'oggetto): ellisse schiacciata sul suolo
    om = np.zeros((H, W), np.float32)
    cv2.ellipse(om, (int(uf), int(vf)), (max(2, int(wp * 0.6)), max(1, int(wp * 0.12))), 0, 0, 360, 1.0, -1)
    om = cv2.GaussianBlur(om, (0, 0), max(1.0, wp * 0.08)) * rng.uniform(0.25, 0.5)
    img[:] = np.clip(img.astype(np.float32) * (1 - om * np.isin(lab, list(SUOLO))), 0, 255).astype(np.uint8)
    sotto = img[b0:b1, a0:a1].astype(np.float32)
    img[b0:b1, a0:a1] = np.clip(sotto * (1 - ms) + gs * ms, 0, 255).astype(np.uint8)
    m = ms > 0.5
    lab[b0:b1, a0:a1][m] = q["o"]["classe"]; dist[b0:b1, a0:a1][m] = zc
    return True


def un_fotogramma(rng, banca, geo, sf):
    f, x0 = sf[rng.integers(len(sf))]
    img = cv2.imread(os.path.join(D, f), 0); lab = cv2.imread(os.path.join(D, "lab", f.split(os.sep, 1)[1]), 0)
    if img is None or lab is None or img.shape != (H, W):
        return None
    piano = geo.piano(x0)
    dist = np.where(np.isin(lab, list(SUOLO)) & (piano > 0.5) & (piano < 15), piano, 0).astype(np.float32)
    vv, uu = np.nonzero(np.isin(lab, list(SUOLO)) & (np.arange(H)[:, None] > geo.cy + 4))
    if len(vv) < 500:
        return None
    # solo classi con abbastanza ritagli SICURI e netti (>= 8); niente "animal" (vago), "chain" (sottile, ritagli rotti), "step" (il
    # ritaglio si porta dietro il pavimento). Cani e bambini: dai nostri video 2 e 5 ritagli sicuri -> per ora fuori (02/12)
    nomi = [k for k in MV.PESO if len(banca.ogg.get(k, [])) >= 8 and k not in ("animal", "chain", "step")]
    p = np.array([MV.PESO[k] for k in nomi], float); p /= p.sum()
    fatti = []
    # buca e linea di stop dipinte sul piano strada (situazioni inventate)
    if rng.random() < 0.15:
        k = rng.integers(len(vv)); r = geo.suolo(uu[k], vv[k], x0)
        if r and lab[vv[k], uu[k]] == STRADA:
            X, Z, _ = r; rr = rng.uniform(0.2, 0.5)
            u, v = np.meshgrid(np.arange(W) + 0.5, np.arange(H) + 0.5)
            pts = [geo.proietta(X + rr * math.cos(a) * (1 + 0.25 * math.sin(5 * a)), 0, Z + 0.7 * rr * math.sin(a), x0)[:2]
                   for a in np.linspace(0, 2 * math.pi, 24)]
            m = np.zeros((H, W), np.uint8); cv2.fillPoly(m, [np.array(pts, np.int32)], 1); m = (m > 0) & (lab == STRADA)
            sf_ = cv2.GaussianBlur(m.astype(np.float32), (0, 0), 1.5)          # bordo sfumato, grana dell'asfalto tenuta
            img[:] = np.clip(img * (1 - 0.45 * sf_) + rng.normal(0, 4, img.shape) * sf_, 0, 255).astype(np.uint8)
            lab[m] = ID["cose:pothole"]; fatti.append("buca")
    if rng.random() < 0.10:
        Zs = rng.uniform(3.5, 12)
        pts = [geo.proietta(X, 0, Z, x0)[:2] for X, Z in ((-3, Zs - 0.25), (3, Zs - 0.25), (3, Zs + 0.25), (-3, Zs + 0.25))]
        m = np.zeros((H, W), np.uint8); cv2.fillPoly(m, [np.array(pts, np.int32)], 1); m = (m > 0) & (lab == STRADA)
        if m.sum() > 30:
            img[m] = np.clip(img[m] * 0.35 + 150, 0, 255).astype(np.uint8); lab[m] = ID["cose:stop line"]; fatti.append("linea_stop")
    for _ in range(int(rng.integers(1, 4))):
        nome = str(rng.choice(nomi, p=p)); o = banca.ogg[nome][rng.integers(len(banca.ogg[nome]))]
        h = rng.uniform(*MV.ALTEZZA[nome]); w = h * o["w_px"] / o["h_px"]
        # mai ingrandire il ritaglio oltre 1,3 volte la sua risoluzione vera (02/12: ingranditi 5x diventavano macchie):
        # distanza minima = altezza vera * focale / (1,3 * pixel veri del ritaglio portati a 512)
        z_min = max(1.8, h * geo.f / (1.3 * o["h_px"] * W / CW))
        cand = [kk for kk in rng.integers(len(vv), size=40)]
        r = None
        for kk in cand:
            rr = geo.suolo(uu[kk], vv[kk], x0)
            if rr and z_min < rr[1] < 16:
                r = rr; break
        if r is None:
            continue
        X, Z, _ = r
        if nome in DI_TRAVERSO and rng.random() < 0.5:
            w = rng.uniform(2.0, 4.5); X = rng.uniform(-0.3, 0.3)          # chiuso di traverso davanti
        q = dict(nome=nome, o=o, h=h, w=w, X=X, Z=Z)
        if inserisci(img, lab, dist, q, geo, x0, rng, banca):
            fatti.append(nome)
    if not fatti:
        return None
    # luce e meteo leggeri sopra (il fotogramma e' gia' vero)
    g = img.astype(np.float32)
    if rng.random() < 0.5:
        g = 255 * np.clip((g / 255) ** rng.uniform(0.8, 1.25), 0, 1) * rng.uniform(0.8, 1.15)
    if rng.random() < 0.1:                                             # pioggia: suolo piu' scuro e lucido
        m = np.isin(lab, list(SUOLO)); g[m] = g[m] * 0.75 + rng.normal(0, 3, m.sum())
    g = np.clip(g + rng.normal(0, rng.uniform(0.5, 2.5), g.shape), 0, 255)
    return g.astype(np.uint8), lab, dist, fatti, f


def genera(args):
    k0, n, out, seme = args
    rng = np.random.default_rng(seme); banca = MV.Banca(); geo = Geo(); sf = sfondi(); righe = []; i = k0
    while i < k0 + n:
        r = un_fotogramma(rng, banca, geo, sf)
        if r is None:
            continue
        img, lab, dist, fatti, f = r
        nome = f"a{i:06d}.png"
        cv2.imwrite(os.path.join(out, "img", nome), img); cv2.imwrite(os.path.join(out, "lab", nome), lab)
        cv2.imwrite(os.path.join(out, "dist", nome), np.round(cv2.resize(dist, (256, 144), interpolation=cv2.INTER_NEAREST) * 1000).astype(np.uint16))
        px = {str(int(c)): int(nn) for c, nn in zip(*np.unique(lab, return_counts=True)) if c != 255}
        righe.append(dict(file=nome, sfondo=f, inseriti=fatti, pixel=px)); i += 1
    return righe


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--n", type=int, default=8000)
    ap.add_argument("--out", default=os.path.expanduser("~/.asmile_seg_models/pi/aumentato")); ap.add_argument("--processi", type=int, default=6)
    a = ap.parse_args()
    for k in ("img", "lab", "dist"):
        os.makedirs(os.path.join(a.out, k), exist_ok=True)
    blocchi = [(k, min(250, a.n - k), a.out, 2000 + k) for k in range(0, a.n, 250)]
    if a.processi > 1:
        from multiprocessing import Pool
        with Pool(a.processi) as p:
            righe = sum(p.map(genera, blocchi), [])
    else:
        righe = sum(map(genera, blocchi), [])
    with open(os.path.join(a.out, "indice.jsonl"), "w") as fh:
        for r in righe:
            fh.write(json.dumps(r) + "\n")
    print(f"{len(righe)} fotogrammi in {a.out}")


if __name__ == "__main__":
    main()
