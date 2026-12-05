#!/usr/bin/env python3
"""test_vero.py — il TEST VERO delle classi che mancano ad Asmile (Daniele 05/12: "vediamo se ... riconosce al top quello che
manca"). Fotogrammi NOSTRI di #001 da sessioni MAI usate per allenare ne' Asmile (round4 c1) ne' la copia veloce:
  GIORNO: session_20261202_154400 (etichette SAM 3 fatte per il round5, poi tolto: mai in nessun allenamento in uso)
          session_20261203_114254 (seconda prova del round4, esclusa da ogni train)
  SERA:   session_20261203_171330 + session_20261203_173452 (i giri di prova del rigioco, etichette da etichetta_test.py)
La copia veloce si allena con session_20261202_144304 (+154213) come "nostri dati nuovi": quelle NON sono qui.

Classi guardate (gruppi di id di classi_pi.json):
  persona = persona/bambino/passeggino/carrozzina/persona(dup)   cartello_stop = 11   linea_stop = 33   strisce = 44
Misure per gruppo, divise giorno/sera:
  - IoU dei pixel (pixel 255 = ignora esclusi);
  - RICHIAMO OGGETTI: ogni pezzo connesso della maschera vera (>= MIN_OGG pixel a 512x288) e' "visto" se il modello mette
    la classe del gruppo su almeno FRAZ_VISTO dei suoi pixel; diviso per distanza stimata (persona/linea/strisce: riga piu'
    bassa del pezzo sul piano strada, altezza camera e pitch di montaggio; cartello: larghezza vera 0,6 m);
  - FALSI per immagine: pezzi predetti (>= MIN_PX) che non toccano la classe vera (maschera vera dilatata 3 px) e non stanno
    per meta' su pixel 'ignora'.
Le etichette dubbie (controllo a occhio delle maschere, scarti.json accanto a questo file: {file: [gruppo, ...]}) diventano
'ignora' per quel gruppo in quell'immagine.
Uso: test_vero.py <checkpoint.pt> [--out risultati.json] [--device mps|cpu]     (oppure come modulo: valuta(net, dev))
     test_vero.py --conta     (quante istanze per classe ci sono davvero)
"""
import argparse, json, math, os, sys
import numpy as np, cv2, torch
import torch.nn.functional as F

HERE = os.path.dirname(os.path.abspath(__file__)); ASM = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
MP = os.path.join(HERE, "..", "modello_pi"); sys.path.insert(0, MP)
PI = os.path.expanduser("~/.asmile_seg_models/pi")
DS = os.path.join(ASM, "asmile-loggers", "_dataset_corridoio")
GRUPPI = {"persona": (0, 1, 20, 21, 58), "cartello_stop": (11,), "linea_stop": (33,), "strisce": (44,)}
MIN_PX, FRAZ_VISTO = 15, 0.2
MIN_OGG = {"persona": 40, "cartello_stop": 15, "linea_stop": 15, "strisce": 30}   # pezzi piu' piccoli: etichetta SAM 3 poco affidabile (controllo 05/12)
BIN_D = ((0, 5), (5, 10), (10, 20), (20, 1e9))
SCARTI = os.path.join(HERE, "scarti.json")


def fonti():
    """(nome, indice jsonl, cartella immagini, cartella etichette, quando, sessioni)"""
    return [("giorno", os.path.join(PI, "scartati_round5_20261205", "sam3_index_round5.jsonl"), DS,
             os.path.join(PI, "scartati_round5_20261205", "dataset_lab"), ("session_20261202_154400",)),
            ("giorno", os.path.join(PI, "prova_giro0312", "sam3_index.jsonl"), os.path.join(PI, "prova_giro0312"),
             os.path.join(PI, "prova_giro0312", "lab", "asmile-001"), ("session_20261203_114254",)),
            ("sera", os.path.join(PI, "copia_veloce", "test_sera", "sam3_index.jsonl"), DS,
             os.path.join(PI, "copia_veloce", "test_sera", "lab", "asmile-001"), ("session_20261203_171330", "session_20261203_173452"))]


def indice():
    out, seen = [], set()
    for quando, idx, dimg, dlab, sess in fonti():
        if not os.path.exists(idx):
            continue
        for l in open(idx):
            r = json.loads(l)
            if r["sessione"] not in sess or r["file"] in seen:
                continue
            rel = r["file"].split(os.sep, 2)[2]           # session_x/f000123.png
            lab = os.path.join(dlab, rel)
            if not os.path.exists(lab):
                continue
            seen.add(r["file"])
            out.append(dict(file=r["file"], img=os.path.join(dimg, r["file"]), lab=lab, quando=quando, sessione=r["sessione"]))
    return out


_Z = {}


def geometria():
    if not _Z:
        import cancello_sam3 as CS
        sys.path.insert(0, os.path.join(ASM, "logger", "depth"))
        from stereo_common import Calib
        R = Calib.load(CS.CALIB_001).rectify(); f = float(R["focal_px"]); cy = float(R["P1"][1, 2])
        cw, ch, y0 = CS.CROP; sc = CS.W_IN / cw; p = math.radians(CS.PITCH_DEG)
        z = np.full(CS.H_IN, np.inf)
        for r in range(CS.H_IN):
            ang = math.atan2(y0 + (r + 0.5) / sc - cy, f) + p
            if ang > 1e-3:
                z[r] = CS.H_CAM / math.tan(ang)
        _Z.update(z_riga=z, f=f, sc=sc)
    return _Z


def distanza(g, ys, xs):
    G = geometria()
    if g == "cartello_stop":
        w = (xs.max() - xs.min() + 1) / G["sc"]
        return G["f"] * 0.6 / max(w, 1)
    return float(G["z_riga"][int(ys.max())])


def leggi_lab(r, scarti):
    lab = cv2.imread(r["lab"], 0)
    for g in scarti.get(r["file"], []):
        lab[np.isin(lab, GRUPPI[g])] = 255
    return lab


def conta():
    sc = json.load(open(SCARTI)) if os.path.exists(SCARTI) else {}
    rows = indice(); tot = {}
    for r in rows:
        lab = leggi_lab(r, sc)
        for g, ids in GRUPPI.items():
            m = np.isin(lab, ids).astype(np.uint8)
            n, cc, st, _ = cv2.connectedComponentsWithStats(m)
            k = sum(1 for i in range(1, n) if st[i, cv2.CC_STAT_AREA] >= MIN_OGG[g])
            t = tot.setdefault((r["quando"], g), [0, 0]); t[0] += k; t[1] += int(k > 0)
    print(f"immagini: giorno {sum(r['quando'] == 'giorno' for r in rows)}, sera {sum(r['quando'] == 'sera' for r in rows)}")
    for (q, g), (k, i) in sorted(tot.items()):
        print(f"{q:6s} {g:14s} istanze {k:4d}  immagini {i:4d}")
    return tot


@torch.no_grad()
def predici(net, rows, dev, bs=16):
    for k in range(0, len(rows), bs):
        b = rows[k:k + bs]
        X = np.stack([cv2.imread(r["img"], 0) for r in b]).astype(np.float32)
        o = net(torch.from_numpy(X[:, None]).to(dev))
        o = F.interpolate(o, size=X.shape[1:], mode="bilinear", align_corners=False).argmax(1).cpu().numpy()
        yield from zip(b, o)


def valuta(net, dev, rows=None):
    net.eval()
    sc = json.load(open(SCARTI)) if os.path.exists(SCARTI) else {}
    rows = rows or indice()
    A = {}
    ker = np.ones((7, 7), np.uint8)
    for r, pr in predici(net, rows, dev):
        lab = leggi_lab(r, sc); v = lab != 255
        for g, ids in GRUPPI.items():
            a = A.setdefault((r["quando"], g), dict(tp=0, fp=0, fn=0, ogg=0, visti=0, falsi=0, img=0,
                                                       per_d={str(b): [0, 0] for b in BIN_D}))
            gt = np.isin(lab, ids); pp = np.isin(pr, ids)
            a["tp"] += int((gt & pp & v).sum()); a["fp"] += int((~gt & pp & v).sum()); a["fn"] += int((gt & ~pp).sum())
            a["img"] += 1
            n, cc, st, _ = cv2.connectedComponentsWithStats(gt.astype(np.uint8))
            for i in range(1, n):
                if st[i, cv2.CC_STAT_AREA] < MIN_OGG[g]:
                    continue
                m = cc == i; visto = pp[m].mean() >= FRAZ_VISTO
                a["ogg"] += 1; a["visti"] += int(visto)
                ys, xs = np.nonzero(m); d = distanza(g, ys, xs)
                for b in BIN_D:
                    if b[0] <= d < b[1]:
                        a["per_d"][str(b)][0] += 1; a["per_d"][str(b)][1] += int(visto)
            gd = cv2.dilate(gt.astype(np.uint8), ker) > 0
            n, cc, st, _ = cv2.connectedComponentsWithStats(pp.astype(np.uint8))
            for i in range(1, n):
                if st[i, cv2.CC_STAT_AREA] < MIN_PX:
                    continue
                m = cc == i
                if gd[m].any() or (~v[m]).mean() > 0.5:
                    continue
                a["falsi"] += 1
    out = {}
    for (q, g), a in A.items():
        out.setdefault(q, {})[g] = dict(iou=round(a["tp"] / max(1, a["tp"] + a["fp"] + a["fn"]), 4),
                                        richiamo_oggetti=round(a["visti"] / max(1, a["ogg"]), 4), oggetti=a["ogg"],
                                        falsi_per_img=round(a["falsi"] / max(1, a["img"]), 4), immagini=a["img"],
                                        per_distanza={k: dict(n=n_, richiamo=round(vv / n_, 3) if n_ else None)
                                                      for k, (n_, vv) in a["per_d"].items()})
    return out


def carica(ck_path, dev):
    from reti import RETI
    ck = torch.load(ck_path, map_location="cpu", weights_only=False)
    net = RETI[ck.get("rete", "ddrnet23slim_r4")](ck.get("nc", 61)); net.load_state_dict(ck["modello"])
    return net.to(dev).eval()


def stampa(res):
    for q in ("giorno", "sera"):
        for g in GRUPPI:
            x = res.get(q, {}).get(g)
            if x:
                print(f"{q:6s} {g:14s} IoU {x['iou']:.3f}  richiamo oggetti {x['richiamo_oggetti']:.3f} ({x['oggetti']})  "
                      f"falsi/img {x['falsi_per_img']:.3f}  per distanza " +
                      " ".join(f"{k}:{d['richiamo']}/{d['n']}" for k, d in x["per_distanza"].items()))


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("ck", nargs="?"); ap.add_argument("--out"); ap.add_argument("--device", default="mps")
    ap.add_argument("--conta", action="store_true")
    a = ap.parse_args()
    if a.conta:
        conta(); return
    dev = torch.device(a.device)
    res = valuta(carica(a.ck, dev), dev)
    stampa(res)
    if a.out:
        json.dump(res, open(a.out, "w"), indent=1)


if __name__ == "__main__":
    main()
