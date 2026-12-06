#!/usr/bin/env python3
"""bordi_misura.py — QUALITA' DEI BORDI del modello Pi contro SAM 3 a risoluzione piena (Daniele 06/12: "bordi netti come il
maestro, senza perdere ms"). Etichette: bordi_etichetta_hr.py (SAM 3 rifatto sul ritaglio 1152x648 del test fisso e del test vero).

Per gruppo di classi (persona, veicolo, bici, palo/ostacolo, marciapiede/cordolo, strada, muro) e per 'tutte' (cambio di classe
qualsiasi), conteggi sommati su tutte le immagini:
  - BOUNDARY F (tolleranza 2 e 3 px a 1152x648): precisione = pixel di bordo predetti entro tol da un bordo vero, richiamo =
    pixel di bordo veri entro tol da un bordo predetto. Bordo = pixel della maschera con un vicino fuori (erosione 3x3).
    Pixel vicini (<= tol) a un 'ignora' di SAM 3 esclusi (non si sa dove sia il bordo).
  - BOUNDARY IoU (Cheng 2021, d = 3 px): IoU fra le fasce interne di larghezza d delle due maschere.
  - IoU del gruppo a 1152x648.
Varianti (stessi logit, nessun costo a bordo se non dichiarato):
  bordo     come sul Pi: logit -> bilineare a 512x288 -> argmax (uint8, dentro il grafo ONNX) -> nearest a 1152x648
  logit_hr  logit -> bilineare direttamente a 1152x648 -> argmax (solo per vedere quanto si perde nel salto 512 -> 1152)
  oracolo   SAM 3 1152x648 -> nearest a 512x288 -> nearest a 1152x648 (il massimo possibile a 512x288: errore di RISOLUZIONE)
  oracolo_area  come oracolo ma la riduzione tiene la classe di maggioranza del blocco (quasi = area-averaging + argmax)
  hr_in     la stessa rete con ingresso 1152x648 (solo Mac: candidato MAESTRO per la distillazione, NON per il Pi)
Uso: bordi_misura.py <checkpoint.pt> [--onnx file.onnx] [--varianti bordo,logit_hr,oracolo] [--out file.json] [--device cpu]
"""
import argparse, json, os, sys, time
import numpy as np, cv2, torch
import torch.nn.functional as F

HERE = os.path.dirname(os.path.abspath(__file__))
PI = os.path.expanduser("~/.asmile_seg_models/pi")
os.environ.setdefault("ASMILE_SEG_DATI", os.path.join(PI, "dati_round4"))
sys.path.insert(0, HERE); sys.path.insert(0, os.path.join(HERE, "..", "copia_veloce"))
IDX = os.path.join(PI, "bordi", "hr_lab", "indice.jsonl")
D4 = os.environ["ASMILE_SEG_DATI"]
GRUPPI = {"persona": (0, 1, 20, 21, 58), "veicolo": (4, 5, 6, 7, 8, 57), "bici": (2, 3),
          "palo_ostacolo": (11, 12, 13, 14, 15, 16, 17, 18, 19, 22, 23, 24, 27, 28, 29, 38, 42, 55, 59, 60),
          "marciapiede_cordolo": (45, 46), "strada": (43, 44, 52, 32, 33, 40, 54), "muro": (49, 50)}
HW, HH = 1152, 648
TOLS = (2, 3, 6)          # 6 px a 1152 = ~2,7 px a 512x288: per vedere anche gli spostamenti medi
DB = 3
K3 = np.ones((3, 3), np.uint8)


def righe(insiemi=("fisso", "vero")):
    import test_vero as TV
    img_vero = {r["file"]: r for r in TV.indice()}
    sc = json.load(open(TV.SCARTI)) if os.path.exists(TV.SCARTI) else {}
    out, seen = [], set()
    for l in open(IDX):
        r = json.loads(l)
        if r["insieme"] not in insiemi or (r["insieme"], r["file"]) in seen:
            continue
        seen.add((r["insieme"], r["file"]))
        if r["insieme"] == "vero":
            v = img_vero.get(r["file"])
            if v is None:
                continue
            r["img"] = v["img"]; r["parte"] = "vero_" + v["quando"]; r["scarti"] = sc.get(r["file"], [])
        else:
            r["img"] = os.path.join(D4, r["file"]); r["parte"] = "fisso"; r["scarti"] = []
        out.append(r)
    return out


def allinea(lab, l5, quota=0.6):
    """Le etichette in uso a 512x288 hanno le CORREZIONI di Daniele (correggi_daniele.py: pavimento percorribile = strada, guaina
    = ignora, cordolo incerto, persona sul camion, stop sulle strisce; scarti del test vero) che SAM 3 rifatto non ha. Qui ogni
    pezzo connesso dell'etichetta 1152x648 prende la classe che l'etichetta in uso gli da' a maggioranza (>= quota) sui suoi
    pixel lontani dai bordi del 512: le CLASSI vengono dal 512 in uso, i BORDI dal 1152."""
    h, w = lab.shape
    up5 = cv2.resize(l5, (w, h), interpolation=cv2.INTER_NEAREST)
    dent = cv2.erode((cambio_classe(l5) == 0).astype(np.uint8), K3)            # interno a 512 (2 px dal bordo)
    dent = cv2.resize(dent, (w, h), interpolation=cv2.INTER_NEAREST) > 0
    out = lab.copy()
    for c in np.unique(lab):
        n, cc = cv2.connectedComponents((lab == c).astype(np.uint8), connectivity=8)
        if n <= 1:
            continue
        sel = (cc > 0) & dent
        if not sel.any():
            continue
        cnt = np.bincount(cc[sel].astype(np.int64) * 256 + up5[sel], minlength=n * 256).reshape(n, 256)
        tot = cnt.sum(1); best = cnt.argmax(1)
        for k in range(1, n):
            if tot[k] >= 20 and best[k] != c and cnt[k, best[k]] >= quota * tot[k]:
                out[cc == k] = best[k]
    return out


def leggi_hr(r, allineato=True):
    import test_vero as TV
    lab = cv2.imread(r["lab"], 0)
    if allineato:
        l5 = cv2.imread(r["lab512"], 0)
        if l5 is not None:
            lab = allinea(lab, l5)
    for g in r.get("scarti", []):
        lab[np.isin(lab, TV.GRUPPI[g])] = 255
    return lab


def contorno(m):
    """pixel della maschera con almeno un vicino (8) fuori; il bordo dell'immagine non conta come bordo."""
    m8 = m.astype(np.uint8)
    return (m8 > 0) & (cv2.erode(m8, K3, borderType=cv2.BORDER_REPLICATE) == 0)


def cambio_classe(lab):
    """'tutte': pixel con un vicino (4) di classe diversa (entrambi validi)."""
    b = np.zeros(lab.shape, bool)
    d = lab[1:, :] != lab[:-1, :]; b[1:, :] |= d; b[:-1, :] |= d
    d = lab[:, 1:] != lab[:, :-1]; b[:, 1:] |= d; b[:, :-1] |= d
    return b


_M = json.load(open(os.path.join(HERE, "macro_avoid.json")))
MNOMI = _M["macro"]; I2M = np.array([_M["id_a_macro"][str(i)] for i in range(61)] + [len(MNOMI)])
CLN = [v["it"] for v in json.load(open(os.path.join(HERE, "classi_pi.json")))["classi"]]


class Conti:
    def __init__(self):
        self.c = {}
        self.cm = np.zeros((61, 61), np.int64)       # confusione per classe a 1152x648 (pixel validi, fessure riempite)

    def errori_grossi(self):
        """macro vera -> macro predetta (frazione dei pixel veri), le 10 confusioni piu' grandi + IoU di alcune classi."""
        cmm = np.zeros((len(MNOMI), len(MNOMI)), np.int64)
        np.add.at(cmm, (I2M[:61, None].repeat(61, 1), I2M[None, :61].repeat(61, 0)), self.cm)
        fr = cmm / np.maximum(cmm.sum(1, keepdims=True), 1)
        conf = sorted(((fr[i, j], MNOMI[i], MNOMI[j], int(cmm[i, j])) for i in range(len(MNOMI)) for j in range(len(MNOMI)) if i != j),
                      reverse=True)[:10]
        tp = np.diag(self.cm); iou = tp / np.maximum(self.cm.sum(0) + self.cm.sum(1) - tp, 1)
        edif = [49, 50]; veic = [4, 5, 6, 7, 8, 57]
        e2v = self.cm[np.ix_(edif, veic)].sum() / max(1, self.cm[edif].sum())
        v2e = self.cm[np.ix_(veic, edif)].sum() / max(1, self.cm[veic].sum())
        return dict(confusioni_macro=[dict(vero=a, predetto=b, frazione=round(float(f), 4), pixel=n) for f, a, b, n in conf],
                    edifici_muri_come_veicolo=round(float(e2v), 4), veicolo_come_edifici_muri=round(float(v2e), 4),
                    iou_classi={CLN[i]: round(float(iou[i]), 4) for i in (19, 49, 50, 4, 0, 16, 15, 45, 46, 43)},
                    acc_pixel=round(float(tp.sum() / max(1, self.cm.sum())), 4))

    def add(self, k, **kv):
        a = self.c.setdefault(k, {})
        for n, v in kv.items():
            a[n] = a.get(n, 0) + int(v)

    def risultati(self):
        out = {}
        for (parte, g), a in sorted(self.c.items()):
            o = {}
            for t in TOLS:
                p = a.get(f"pp{t}", 0) / max(1, a.get(f"pb{t}", 0)); rc = a.get(f"rr{t}", 0) / max(1, a.get(f"gb{t}", 0))
                o[f"bf{t}"] = round(2 * p * rc / max(1e-9, p + rc), 4); o[f"prec{t}"] = round(p, 4); o[f"rich{t}"] = round(rc, 4)
            for t in (3, 6):
                if a.get(f"gbm{t}"):
                    p = a.get(f"ppm{t}", 0) / max(1, a.get(f"pbm{t}", 0)); rc = a.get(f"rrm{t}", 0) / max(1, a.get(f"gbm{t}", 0))
                    o[f"bf{t}_presi"] = round(2 * p * rc / max(1e-9, p + rc), 4)
            o["biou"] = round(a.get("bi", 0) / max(1, a.get("bu", 0)), 4)
            o["iou"] = round(a.get("i", 0) / max(1, a.get("u", 0)), 4)
            o["px_bordo_veri"] = a.get("gb3", 0)
            out.setdefault(parte, {})[g] = o
        return out


RIM = 6     # px a 1152x648: 'ignora' fino a 6 px da un pixel valido = FESSURA fra due maschere SAM 3 (che non si toccano)


def riempi(lab, rim=RIM):
    """Le maschere di SAM 3 non si toccano: fra auto e strada, strada e muro... resta una fessura di 'ignora' larga 2-12 px
    (94% dei contorni di persone e veicoli la tocca). Qui le fessure (<= rim px dal valido) prendono la classe valida piu'
    vicina (il bordo vero sta nella fessura: lo si mette a meta'); le zone di 'ignora' piu' larghe restano 'ignora'.
    Ritorna (etichetta riempita, mezza larghezza della fessura per pixel (0 fuori), zona larga da escludere)."""
    ign = (lab == 255).astype(np.uint8)
    if not ign.any():
        return lab, np.zeros(lab.shape, np.float32), np.zeros(lab.shape, bool)
    d, lb = cv2.distanceTransformWithLabels(ign, cv2.DIST_L2, 5, labelType=cv2.DIST_LABEL_PIXEL)
    vals = lab[ign == 0]
    if not len(vals):
        return lab, np.zeros(lab.shape, np.float32), ign > 0
    larga = d > rim
    larga = (cv2.dilate(larga.astype(np.uint8), np.ones((2 * rim + 1, 2 * rim + 1), np.uint8)) > 0) & (ign > 0)   # bordo della zona larga compreso
    out = lab.copy(); f = (ign > 0) & ~larga
    out[f] = vals[lb[f] - 1]
    mw = np.where(f, d, 0).astype(np.float32)
    return out, mw, larga


def presi(gt, pp):
    """maschere dei pezzi veri e predetti 'presi': un pezzo vero e' preso se l'unione dei pezzi predetti che tocca ha IoU >= 0,5
    con lui (e viceversa)."""
    gm = np.zeros(gt.shape, bool); pm = np.zeros(gt.shape, bool)
    ng, cg = cv2.connectedComponents(gt.astype(np.uint8), connectivity=8)
    npp, cp = cv2.connectedComponents(pp.astype(np.uint8), connectivity=8)
    if ng <= 1 or npp <= 1:
        return gm, pm
    inter = np.bincount(cg[gt & pp].astype(np.int64) * npp + cp[gt & pp], minlength=ng * npp).reshape(ng, npp)
    ag = np.bincount(cg.ravel(), minlength=ng); ap_ = np.bincount(cp.ravel(), minlength=npp)
    okg = np.zeros(ng, bool); okp = np.zeros(npp, bool)
    for i in range(1, ng):
        js = np.nonzero(inter[i])[0]; js = js[js > 0]
        if not len(js):
            continue
        it = inter[i, js].sum(); un = ag[i] + ap_[js].sum() - it
        if it / un >= 0.5:
            okg[i] = True; okp[js] = True
    return okg[cg], okp[cp]


def misura_una(C, parte, pred, lab):
    """pred, lab: uint8 HHxHW (255 in lab = ignora). Bordi 'a zona': un bordo predetto DENTRO una fessura di SAM 3 e' giusto
    (li' non si sa dove sia il bordo); un bordo vero (meta' fessura) e' preso se un bordo predetto sta entro tol + mezza fessura."""
    fil, mw, larga = riempi(lab)
    valid = ~larga
    lontano = {t: cv2.dilate(larga.astype(np.uint8), np.ones((2 * t + 1, 2 * t + 1), np.uint8)) == 0 for t in TOLS}
    fess = mw > 0
    m = valid & (fil != 255)
    C.cm += np.bincount(fil[m].astype(np.int64) * 61 + np.minimum(pred[m], 60), minlength=61 * 61).reshape(61, 61)
    for g, ids in list(GRUPPI.items()) + [("tutte", None)]:
        if g == "tutte":
            gb = cambio_classe(fil) & valid; pb = cambio_classe(pred) & valid
        else:
            gt = np.isin(fil, ids) & valid; pp = np.isin(pred, ids) & valid
            if not gt.any() and not pp.any():
                continue
            gb, pb = contorno(gt), contorno(pp)
        dg = cv2.distanceTransform((~gb).astype(np.uint8), cv2.DIST_L2, 3)
        dp = cv2.distanceTransform((~pb).astype(np.uint8), cv2.DIST_L2, 3)
        kv = {}
        for t in TOLS:
            L = lontano[t]
            kv[f"pp{t}"] = (pb & L & ((dg <= t) | fess)).sum(); kv[f"rr{t}"] = (gb & L & (dp <= t + mw)).sum()
            kv[f"pb{t}"] = (pb & L).sum(); kv[f"gb{t}"] = (gb & L).sum()
        if g != "tutte":
            # bordo dei SOLI oggetti presi (pezzo vero e pezzo predetto si sovrappongono per IoU >= 0,5): separa "contorno
            # brutto" da "oggetto mancato / inventato"
            gm, pm = presi(gt, pp)
            if gm.any():
                for t in (3, 6):
                    L = lontano[t]; gbm = gb & gm & L; pbm = pb & pm & L
                    kv[f"ppm{t}"] = (pbm & ((dg <= t) | fess)).sum(); kv[f"pbm{t}"] = pbm.sum()
                    kv[f"rrm{t}"] = (gbm & (dp <= t + mw)).sum(); kv[f"gbm{t}"] = gbm.sum()
            fg = gt & (dg <= DB); fp_ = pp & (dp <= DB)
            kv["bi"] = (fg & fp_ & ~fess).sum(); kv["bu"] = ((fg | fp_) & ~fess).sum()
            kv["i"] = (gt & pp).sum(); kv["u"] = (gt | pp).sum()
        C.add((parte, g), **kv); C.add(("tutti", g), **kv)


def up_nearest(m, w=HW, h=HH):
    return cv2.resize(m, (w, h), interpolation=cv2.INTER_NEAREST)


def giu_maggioranza(lab, w=512, h=288, nc=61):
    """riduzione a classe di maggioranza (area-averaging dell'one-hot + argmax); 255 vince solo se e' la maggioranza."""
    l = lab.astype(np.int64).copy(); l[l == 255] = nc
    # area-averaging per classe presente
    out = np.zeros((nc + 1, h, w), np.float32)
    for c in np.unique(l):
        out[c] = cv2.resize((l == c).astype(np.float32), (w, h), interpolation=cv2.INTER_AREA)
    a = out.argmax(0).astype(np.uint8); a[a == nc] = 255
    return a


def carica_rete(ck, dev):
    from reti import RETI
    c = torch.load(ck, map_location="cpu", weights_only=False)
    net = RETI[c.get("rete", "ddrnet23slim_r4")](c.get("nc", 61)); net.load_state_dict(c["modello"])
    return net.to(dev).eval()


@torch.no_grad()
def logit(net, img, dev):
    x = torch.from_numpy(img.astype(np.float32))[None, None].to(dev)
    return net(x)


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("ck", nargs="?"); ap.add_argument("--onnx"); ap.add_argument("--out")
    ap.add_argument("--varianti", default="bordo,logit_hr"); ap.add_argument("--device", default="cpu"); ap.add_argument("--max", type=int, default=0)
    ap.add_argument("--insiemi", default="fisso,vero")
    a = ap.parse_args()
    torch.set_num_threads(4)
    dev = torch.device(a.device)
    var = a.varianti.split(",")
    rows = righe(tuple(a.insiemi.split(",")))
    if a.max:
        rows = rows[:a.max]
    net = carica_rete(a.ck, dev) if a.ck else None
    sess = None
    if a.onnx:
        import onnxruntime as ort
        so = ort.SessionOptions(); so.intra_op_num_threads = 4
        sess = ort.InferenceSession(a.onnx, so, providers=["CPUExecutionProvider"])
    C = {v: Conti() for v in var}
    t0 = time.time()
    for n, r in enumerate(rows, 1):
        lab = leggi_hr(r)
        img = cv2.imread(r["img"], 0)
        o = None
        for v in var:
            if v in ("bordo", "logit_hr"):
                if o is None:
                    o = logit(net, img, dev)
                if v == "bordo":
                    p = F.interpolate(o, size=(288, 512), mode="bilinear", align_corners=False).argmax(1)[0].cpu().numpy().astype(np.uint8)
                    p = up_nearest(p)
                else:
                    p = F.interpolate(o, size=(HH, HW), mode="bilinear", align_corners=False).argmax(1)[0].cpu().numpy().astype(np.uint8)
            elif v == "onnx":
                p = up_nearest(sess.run(None, {sess.get_inputs()[0].name: img.astype(np.float32)[None, None]})[0][0].astype(np.uint8))
            elif v == "oracolo":
                p = up_nearest(cv2.resize(riempi(lab)[0], (512, 288), interpolation=cv2.INTER_NEAREST))
            elif v == "oracolo_area":
                p = up_nearest(giu_maggioranza(riempi(lab)[0]))
            elif v == "lab512":     # etichetta in uso (con le correzioni di Daniele) riportata su
                l5 = cv2.imread(r["lab512"], 0); p = up_nearest(l5)
            elif v == "hr_in":
                hr = cv2.imread(r["hr"], 0)
                oh = logit(net, hr, dev)
                p = F.interpolate(oh, size=(HH, HW), mode="bilinear", align_corners=False).argmax(1)[0].cpu().numpy().astype(np.uint8)
            p = p.copy()
            misura_una(C[v], r["parte"], p, lab)
        if n % 50 == 0:
            print(f"{n}/{len(rows)} {time.time() - t0:.0f} s", flush=True)
    res = {v: C[v].risultati() for v in var}
    for v in var:
        res[v]["_errori_grossi"] = C[v].errori_grossi()
    res["_n"] = {p: sum(1 for r in rows if r["parte"] == p) for p in sorted({r["parte"] for r in rows})}
    res["_ck"] = a.ck; res["_onnx"] = a.onnx
    stampa(res, var)
    if a.out:
        json.dump(res, open(a.out, "w"), indent=1)


def stampa(res, var):
    for v in var:
        print(f"== {v}")
        eg = res[v].get("_errori_grossi", {})
        print("  errori grossi: edifici/muri->veicolo", eg.get("edifici_muri_come_veicolo"), " veicolo->edifici/muri", eg.get("veicolo_come_edifici_muri"),
              " acc", eg.get("acc_pixel"), " IoU", eg.get("iou_classi"))
        print("  confusioni:", "; ".join(f"{c['vero']}->{c['predetto']} {c['frazione']:.3f}" for c in eg.get("confusioni_macro", [])[:6]))
        for parte in ["tutti"] + sorted(p for p in res[v] if p not in ("tutti", "_errori_grossi")):
            print(f"  [{parte}]")
            for g, o in res[v][parte].items():
                print(f"    {g:20s} BF2 {o['bf2']:.3f} BF3 {o['bf3']:.3f} BF6 {o['bf6']:.3f} (prec3 {o['prec3']:.3f} rich3 {o['rich3']:.3f})"
                      + ("" if g == "tutte" else f"  bIoU {o['biou']:.3f}  IoU {o['iou']:.3f}  BF3 presi {o.get('bf3_presi')} BF6 presi {o.get('bf6_presi')}"))


if __name__ == "__main__":
    main()
