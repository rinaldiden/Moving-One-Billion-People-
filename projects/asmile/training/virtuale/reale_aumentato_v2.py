#!/usr/bin/env python3
"""reale_aumentato_v2.py — reale aumentato VALIDO come le sessioni vere (piano agents/piani/virtuale_valido_20261202.md, passo 1).

Cosa cambia dalla v1 (che peggiorava linea di stop 0,14->0,10, persona 0,26->0,24, falsi allarmi 0,35->0,54):
  - SOLO OGGETTI: niente linee di stop ne' buche dipinte (il reale le da' gia', e dipinte insegnano il finto);
  - ritagli SOLO INTERI E NETTI: persone/bambini con la testa (la parte alta della maschera e' stretta), piedi a terra,
    niente mosso (nitidezza della banca), altezza minima; anche dal logger02 (stessa camera grigia);
  - OCCLUSIONI: una cosa vera che tocca terra piu' in basso del piede dell'inserito e' piu' vicina e resta davanti; per muri,
    edifici, alberi e veicoli la stessa regola colonna per colonna;
  - ARMONIZZAZIONE col fotogramma ospite: sfocatura (nitidezza misurata attorno), rumore del sensore, compressione video sul
    riquadro allineato ai blocchi 8x8, luce (media e contrasto locali);
  - POSIZIONI VERE: punto d'appoggio campionato dalle posizioni (X, Z) che quella classe ha nei nostri video; in piu' una quota
    QUOTA_PERICOLO di casi pericolosi nel corridoio 1,30 m fra 2 e 10 m (persona, bambino, bici, passeggino, cancello).
Uscita come la v1: ~/.asmile_seg_models/pi/aumentato_v2/{img,lab,dist}/ + indice.jsonl (stesso formato).
Uso: ~/.asmile_depth_venv/bin/python reale_aumentato_v2.py --n 8000 [--processi 4]
"""
import argparse, json, math, os, sys
import numpy as np, cv2

HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import mondo_virtuale as MV        # noqa: E402
import reale_aumentato as RA       # noqa: E402

W, H, CW = RA.W, RA.H, RA.CW
ID, COSE, SUOLO = RA.ID, RA.COSE, RA.SUOLO
OCCLUDONO_COLONNA = {ID[k] for k in ("sfondo:muri", "sfondo:edifici", "sfondo:alberi", "sfondo:veicolo", "sfondo:palo_cartello")}
PRIORI = os.path.expanduser("~/.asmile_seg_models/pi/aumentato_v2_priori.json")
QUOTA_PERICOLO = 0.3
PERICOLO = ("person", "child", "bicycle", "stroller", "gate", "metal grille", "dog")


def intera(nome, mk):
    """persona/bambino: con la testa (il 15% alto della maschera e' stretto rispetto al resto) e coi piedi (in basso c'e' maschera)."""
    if nome not in ("person", "child"):
        return True
    m = mk > 127; h = m.shape[0]
    if h < 20:
        return False
    larg = m.sum(1)
    alto, mezzo = larg[: max(1, int(0.15 * h))].mean(), larg[int(0.3 * h): int(0.7 * h)].mean()
    return mezzo > 0 and alto < 0.75 * mezzo and larg[-max(1, h // 20):].mean() > 0


def priori(geo, banca):
    """posizioni (X, Z) del punto d'appoggio per classe, dai nostri fotogrammi #001 di allenamento (cache su disco)."""
    if os.path.exists(PRIORI):
        return {k: np.array(v) for k, v in json.load(open(PRIORI)).items()}
    nome_di = {v["id"]: v["chiave"].split(":", 1)[1] for v in MV.CL}
    out = {}
    for f, x0 in RA.sfondi():
        lab = cv2.imread(os.path.join(RA.D, "lab", f.split(os.sep, 1)[1]), 0)
        if lab is None:
            continue
        for cid in set(np.unique(lab).tolist()) & set(COSE):
            nome = nome_di[cid]
            if nome not in MV.ALTEZZA:
                continue
            n, cc, st, _ = cv2.connectedComponentsWithStats((lab == cid).astype(np.uint8))
            for j in range(1, n):
                x, y, w, h, a = st[j]
                if a < 60 or y + h >= H - 1:
                    continue
                r = geo.suolo(x + w / 2, y + h, x0)
                if r and 1.5 < r[1] < 25:
                    out.setdefault(nome, []).append([round(r[0], 2), round(r[1], 2)])
    json.dump(out, open(PRIORI, "w"))
    return {k: np.array(v) for k, v in out.items()}


def davanti(lab, vf, a0, a1, b0, b1):
    """maschera (nel riquadro) dei pixel veri piu' vicini del piede dell'inserito (riga vf)."""
    occ = np.zeros((b1 - b0, a1 - a0), bool)
    roi = lab[:, a0:a1]
    # cose vere: componenti che toccano terra sotto il piede
    cose = np.isin(roi, list(COSE))
    if cose.any():
        n, cc, st, _ = cv2.connectedComponentsWithStats(cose.astype(np.uint8))
        for j in range(1, n):
            if st[j, 1] + st[j, 3] - 1 > vf:
                occ |= (cc[b0:b1] == j)
    # muri, edifici, alberi, veicoli: per colonna, se la classe arriva piu' in basso del piede in quella colonna
    col = np.isin(roi, list(OCCLUDONO_COLONNA))
    if col.any():
        righe = np.arange(H)[:, None]
        fondo = np.where(col, righe, -1).max(0)
        vicine = fondo > vf
        occ |= col[b0:b1] & vicine[None, :]
    return occ


def armonizza(gs, ms, img_roi, rng):
    """sfocatura, rumore, luce come il fotogramma attorno."""
    attorno = img_roi[ms < 0.1].astype(np.float32) if (ms < 0.1).sum() > 30 else img_roi.astype(np.float32).ravel()
    lap = lambda x: cv2.Laplacian(x.astype(np.float32), cv2.CV_32F).var()
    nit_bg = lap(img_roi) if img_roi.size > 64 else 50.0
    for s in (0.0, 0.6, 1.0, 1.5, 2.2):              # sfoca finche' non e' netto come lo sfondo
        g2 = cv2.GaussianBlur(gs, (0, 0), s) if s > 0 else gs
        if lap(g2) <= nit_bg * 1.2:
            break
    gs = g2
    m = ms > 0.5
    if m.sum() > 10:
        mu, sd = gs[m].mean(), gs[m].std() + 1e-3
        mu_t = 0.6 * mu + 0.4 * attorno.mean(); sd_t = 0.7 * sd + 0.3 * attorno.std()
        gs = (gs - mu) / sd * sd_t + mu_t
    res = img_roi.astype(np.float32) - cv2.medianBlur(img_roi, 3).astype(np.float32)
    gs = gs + rng.normal(0, max(0.5, float(res.std()) * 0.8), gs.shape)
    return np.clip(gs * rng.uniform(0.92, 1.08), 0, 255)


def comprimi_riquadro(img, a0, a1, b0, b1, rng):
    """compressione video sul riquadro allineato ai blocchi 8x8 (come h264 a basso bitrate)."""
    A0, B0 = (a0 // 8) * 8, (b0 // 8) * 8; A1, B1 = min(W, -(-a1 // 8) * 8), min(H, -(-b1 // 8) * 8)
    ok, buf = cv2.imencode(".jpg", img[B0:B1, A0:A1], [cv2.IMWRITE_JPEG_QUALITY, int(rng.integers(35, 70))])
    if ok:
        img[B0:B1, A0:A1] = cv2.imdecode(buf, 0)


def inserisci(img, lab, dist, q, geo, x0, rng, banca):
    g = banca.img("oggetti", q["o"]["nome"], "_g"); mk = banca.img("oggetti", q["o"]["nome"], "_m")
    uf, vf, zc = geo.proietta(q["X"], 0.0, q["Z"], x0)
    _, vt, _ = geo.proietta(q["X"], q["h"], q["Z"], x0)
    hp = int(round(vf - vt)); wp = int(round(q["w"] * geo.f / zc))
    if hp < 8 or wp < 3 or hp > 2 * H:
        return False
    gs = cv2.resize(g, (wp, hp), interpolation=cv2.INTER_AREA if hp < g.shape[0] else cv2.INTER_LINEAR).astype(np.float32)
    ms = cv2.resize(mk, (wp, hp), interpolation=cv2.INTER_LINEAR).astype(np.float32) / 255
    x1, y1 = int(round(uf - wp / 2)), int(round(vf - hp))
    a0, b0 = max(0, x1), max(0, y1); a1, b1 = min(W, x1 + wp), min(H, y1 + hp)
    if a1 - a0 < 3 or b1 - b0 < 6:
        return False
    gs, ms = gs[b0 - y1:b1 - y1, a0 - x1:a1 - x1], ms[b0 - y1:b1 - y1, a0 - x1:a1 - x1]
    ms[davanti(lab, vf, a0, a1, b0, b1)] = 0
    if (ms > 0.5).sum() < 0.35 * ms.size * 0.5:      # quasi tutto nascosto: non vale come esempio
        return False
    ms = cv2.GaussianBlur(ms, (3, 3), 0.7)
    gs = armonizza(gs, ms, img[b0:b1, a0:a1], rng)
    om = np.zeros((H, W), np.float32)                # ombra morbida al piede, solo sul suolo
    cv2.ellipse(om, (int(uf), int(vf)), (max(2, int(wp * 0.6)), max(1, int(wp * 0.12))), 0, 0, 360, 1.0, -1)
    om = cv2.GaussianBlur(om, (0, 0), max(1.0, wp * 0.08)) * rng.uniform(0.2, 0.45)
    img[:] = np.clip(img.astype(np.float32) * (1 - om * np.isin(lab, list(SUOLO))), 0, 255).astype(np.uint8)
    sotto = img[b0:b1, a0:a1].astype(np.float32)
    img[b0:b1, a0:a1] = np.clip(sotto * (1 - ms) + gs * ms, 0, 255).astype(np.uint8)
    comprimi_riquadro(img, a0, a1, b0, b1, rng)
    m = ms > 0.5
    lab[b0:b1, a0:a1][m] = q["o"]["classe"]; dist[b0:b1, a0:a1][m] = zc
    return True


def un_fotogramma(rng, banca, geo, sf, pri, nomi, p):
    f, x0 = sf[rng.integers(len(sf))]
    img = cv2.imread(os.path.join(RA.D, f), 0); lab = cv2.imread(os.path.join(RA.D, "lab", f.split(os.sep, 1)[1]), 0)
    if img is None or lab is None or img.shape != (H, W):
        return None
    piano = geo.piano(x0)
    dist = np.where(np.isin(lab, list(SUOLO)) & (piano > 0.5) & (piano < 15), piano, 0).astype(np.float32)
    suolo = np.isin(lab, list(SUOLO))
    fatti = []
    for _ in range(int(rng.integers(1, 4))):
        pericolo = rng.random() < QUOTA_PERICOLO
        cand = [k for k in nomi if k in PERICOLO] if pericolo else nomi
        if not cand:
            continue
        pp = np.array([p[nomi.index(k)] for k in cand], float); pp /= pp.sum()
        nome = str(rng.choice(cand, p=pp)); o = banca.ogg[nome][rng.integers(len(banca.ogg[nome]))]
        h = rng.uniform(*MV.ALTEZZA[nome]); w = h * o["w_px"] / o["h_px"]
        # distanza minima = risoluzione del ritaglio (mai ingrandito oltre 1,3x): i nostri ritagli sono piccoli, quindi si
        # campiona fra le posizioni vere di quella classe che il ritaglio puo' coprire (02/12: rifiutare scartava quasi tutto)
        z_min = max(1.8, h * geo.f / (1.3 * o["h_px"] * W / CW))
        if pericolo:
            if z_min > 10:
                continue
            X, Z = rng.uniform(-0.65, 0.65), rng.uniform(max(2.0, z_min), 10.0)
            if nome in RA.DI_TRAVERSO:
                w, X = rng.uniform(2.0, 4.5), rng.uniform(-0.3, 0.3)
        elif nome in pri and len(pri[nome]) > 10:
            ok_ = pri[nome][(pri[nome][:, 1] >= z_min) & (pri[nome][:, 1] <= 16)]
            if not len(ok_):
                continue
            X, Z = ok_[rng.integers(len(ok_))] + rng.normal(0, [0.3, 0.5])
        else:
            continue
        if Z < z_min or Z > 16:
            continue
        u, v, _ = geo.proietta(X, 0.0, Z, x0)
        if not (0 <= int(u) < W and 0 <= int(v) < H) or not suolo[int(v), int(u)]:
            continue                                   # il piede deve stare su strada/marciapiede veri
        if inserisci(img, lab, dist, dict(nome=nome, o=o, h=h, w=w, X=X, Z=Z), geo, x0, rng, banca):
            fatti.append(nome + ("*" if pericolo else ""))
    if not fatti:
        return None
    return img, lab, dist, fatti, f


def genera(args):
    k0, n, out, seme = args
    rng = np.random.default_rng(seme); banca = MV.Banca(); geo = RA.Geo(); sf = RA.sfondi(); pri = priori(geo, banca)
    for nome in list(banca.ogg):
        banca.ogg[nome] = [o for o in banca.ogg[nome] if intera(nome, banca.img("oggetti", o["nome"], "_m"))]
    nomi = [k for k in MV.PESO if len(banca.ogg.get(k, [])) >= 8 and k not in ("animal", "chain", "step")]
    p = [MV.PESO[k] for k in nomi]
    righe = []; i = k0; tent = 0
    while i < k0 + n and tent < 20 * n:
        tent += 1
        r = un_fotogramma(rng, banca, geo, sf, pri, nomi, p)
        if r is None:
            continue
        img, lab, dist, fatti, f = r
        nome = f"b{i:06d}.png"
        cv2.imwrite(os.path.join(out, "img", nome), img); cv2.imwrite(os.path.join(out, "lab", nome), lab)
        cv2.imwrite(os.path.join(out, "dist", nome), np.round(cv2.resize(dist, (256, 144), interpolation=cv2.INTER_NEAREST) * 1000).astype(np.uint16))
        px = {str(int(c)): int(nn) for c, nn in zip(*np.unique(lab, return_counts=True)) if c != 255}
        righe.append(dict(file=nome, sfondo=f, inseriti=fatti, pixel=px)); i += 1
    return righe


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--n", type=int, default=8000)
    ap.add_argument("--out", default=os.path.expanduser("~/.asmile_seg_models/pi/aumentato_v2")); ap.add_argument("--processi", type=int, default=4)
    a = ap.parse_args()
    for k in ("img", "lab", "dist"):
        os.makedirs(os.path.join(a.out, k), exist_ok=True)
    priori(RA.Geo(), MV.Banca())                       # cache prima dei processi
    blocchi = [(k, min(250, a.n - k), a.out, 3000 + k) for k in range(0, a.n, 250)]
    if a.processi > 1:
        from multiprocessing import Pool
        with Pool(a.processi) as pl:
            righe = sum(pl.map(genera, blocchi), [])
    else:
        righe = sum(map(genera, blocchi), [])
    with open(os.path.join(a.out, "indice.jsonl"), "w") as fh:
        for r in righe:
            fh.write(json.dumps(r) + "\n")
    print(f"{len(righe)} fotogrammi in {a.out}")


if __name__ == "__main__":
    main()
