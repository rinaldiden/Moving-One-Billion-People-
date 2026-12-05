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
GRUPPI_BASE = {"persona": (0, 1, 20, 21, 58), "cartello_stop": (11,), "linea_stop": (33,), "strisce": (44,)}
# 05/12 pomeriggio ("al top" anche segnaletica orizzontale e verticale): gruppi in piu', solo MISURATI (la ricetta della copia
# usa GRUPPI_BASE come bersaglio, cosi' i run vecchi restano confrontabili)
GRUPPI = dict(GRUPPI_BASE, linee_terra=(32, 54), freccia_terra=(40,), cartello_altro=(12,), semaforo=(13,))
MIN_PX, FRAZ_VISTO = 15, 0.2
MIN_OGG = {"persona": 40, "cartello_stop": 15, "linea_stop": 15, "strisce": 30,    # pezzi piu' piccoli: etichetta SAM 3 poco affidabile (controllo 05/12)
           "linee_terra": 30, "freccia_terra": 20, "cartello_altro": 15, "semaforo": 10}
LARG_VERA = {"cartello_stop": 0.6, "cartello_altro": 0.6, "semaforo": 0.3}       # distanza dalla larghezza (m) per le cose in alto
BIN_D = ((0, 5), (5, 10), (10, 15), (15, 20), (20, 1e9))
# "trovato come segno" (richiamo_unione): l'oggetto e' visto se il modello ci mette UNA QUALSIASI classe della famiglia
# (es. la linea di stop chiamata 'strisce' o 'segnaletica orizzontale' = la vede, sbaglia il tipo; il cartello stop chiamato
# 'cartello stradale' = lo vede, sbaglia il tipo). Serve a capire se manca la VISTA (risoluzione) o il TIPO (classificatore).
SEGNI_TERRA = (32, 33, 40, 44, 54)
UNIONE = {"linea_stop": SEGNI_TERRA, "strisce": SEGNI_TERRA, "linee_terra": SEGNI_TERRA, "freccia_terra": SEGNI_TERRA,
          "cartello_stop": (11, 12), "cartello_altro": (11, 12), "semaforo": (13,), "persona": (0, 1, 20, 21, 58)}
D_UTILE = 15.0                                                                   # CRITERIO_AL_TOP.md: richiamo entro 15 m
SCARTI = os.path.join(HERE, "scarti.json")


def fonti():
    """(nome, indice jsonl, cartella immagini, cartella etichette, quando, sessioni)"""
    return [("giorno", os.path.join(PI, "scartati_round5_20261205", "sam3_index_round5.jsonl"), DS,
             os.path.join(PI, "scartati_round5_20261205", "dataset_lab"), ("session_20261202_154400",)),
            ("giorno", os.path.join(PI, "prova_giro0312", "sam3_index.jsonl"), os.path.join(PI, "prova_giro0312"),
             os.path.join(PI, "prova_giro0312", "lab", "asmile-001"), ("session_20261203_114254",)),
            ("sera", os.path.join(PI, "copia_veloce", "test_sera", "sam3_index.jsonl"), DS,
             os.path.join(PI, "copia_veloce", "test_sera", "lab", "asmile-001"), ("session_20261203_171330", "session_20261203_173452")),
            # 05/12 pomeriggio (allarga_test.py): 36 fotogrammi NUOVI del giro 114254 vicini agli stop del maestro
            ("giorno", os.path.join(PI, "copia_veloce", "test_allargato", "sam3_index.jsonl"), os.path.join(PI, "copia_veloce", "test_allargato"),
             os.path.join(PI, "copia_veloce", "test_allargato", "lab", "asmile-001"), ("session_20261203_114254",))]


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
    if g in LARG_VERA:
        w = (xs.max() - xs.min() + 1) / G["sc"]
        return G["f"] * LARG_VERA[g] / max(w, 1)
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


def hr_di(r):
    """fotogramma a risoluzione nativa (ritaglio 1152x648) accanto a img/."""
    return r["img"].replace(os.sep + "img" + os.sep, os.sep + "hr" + os.sep)[:-4] + ".jpg"


def valuta(net, dev, rows=None, post=None, preds=None):
    """post(r, pred) -> pred: dopo-elaborazione da misurare (classificatore del cartello, regola della linea...).
    preds: iterabile (r, pred) gia' calcolato (per provare piu' dopo-elaborazioni senza rifare la rete)."""
    net.eval()
    sc = json.load(open(SCARTI)) if os.path.exists(SCARTI) else {}
    rows = rows or indice()
    A = {}
    ker = np.ones((7, 7), np.uint8)
    for r, pr in (preds if preds is not None else predici(net, rows, dev)):
        if post is not None:
            pr = post(r, pr)
        lab = leggi_lab(r, sc); v = lab != 255
        for g, ids in GRUPPI.items():
            a = A.setdefault((r["quando"], g), dict(tp=0, fp=0, fn=0, ogg=0, visti=0, falsi=0, img=0, ogg15=0, visti15=0, vistiu=0, vistiu15=0,
                                                       per_d={str(b): [0, 0] for b in BIN_D}))
            gt = np.isin(lab, ids); pp = np.isin(pr, ids); pu = np.isin(pr, UNIONE.get(g, ids))
            a["tp"] += int((gt & pp & v).sum()); a["fp"] += int((~gt & pp & v).sum()); a["fn"] += int((gt & ~pp).sum())
            a["img"] += 1
            n, cc, st, _ = cv2.connectedComponentsWithStats(gt.astype(np.uint8))
            for i in range(1, n):
                if st[i, cv2.CC_STAT_AREA] < MIN_OGG[g]:
                    continue
                m = cc == i; visto = pp[m].mean() >= FRAZ_VISTO; vu = pu[m].mean() >= FRAZ_VISTO
                a["ogg"] += 1; a["visti"] += int(visto); a["vistiu"] += int(vu)
                ys, xs = np.nonzero(m); d = distanza(g, ys, xs)
                if d <= D_UTILE:
                    a["ogg15"] += 1; a["visti15"] += int(visto); a["vistiu15"] += int(vu)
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
                                        richiamo_entro15=round(a["visti15"] / a["ogg15"], 4) if a["ogg15"] else None,
                                        oggetti_entro15=a["ogg15"],
                                        richiamo_unione=round(a["vistiu"] / max(1, a["ogg"]), 4),
                                        richiamo_unione_entro15=round(a["vistiu15"] / a["ogg15"], 4) if a["ogg15"] else None,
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
                      f"entro 15 m {x.get('richiamo_entro15')} ({x.get('oggetti_entro15')}) [come segno {x.get('richiamo_unione_entro15')}]  "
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


# ---------------------------------------------------------------------------------------------- linea di stop A OCCHIO (05/12)
# Le maschere SAM 3 'linea di stop' del test erano quasi tutte strisce pedonali (controllo sulla vista dall'alto,
# linea_stop_a_occhio.json): la linea di stop si misura per FOTOGRAMMA contro il controllo a occhio.
#   preso:  nel fotogramma con la linea vera (z_m <= 15) c'e' un pezzo 33 (>= 15 px) a meno di TOLL_Z m dalla distanza vera;
#   falsi:  pezzi 33 entro 20 m che non corrispondono a una linea vera, per immagine (su TUTTI i fotogrammi del test).
TOLL_Z = 3.0


def valuta_linea_occhio(net, dev, rows=None, post=None, preds=None):
    occ = json.load(open(os.path.join(HERE, "linea_stop_a_occhio.json")))["fotogrammi"]
    z = geometria()["z_riga"]
    rows = rows or indice()
    A = {q: dict(vere=0, prese=0, falsi=0, img=0) for q in ("giorno", "sera")}
    for r, pr in (preds if preds is not None else predici(net, rows, dev)):
        if post is not None:
            pr = post(r, pr)
        a = A[r["quando"]]; a["img"] += 1
        o = occ.get(r["file"], {})
        zv = o.get("z_m") if o.get("vera") else None
        n, cc, st, _ = cv2.connectedComponentsWithStats((pr == 33).astype(np.uint8))
        preso = False
        for i in range(1, n):
            if st[i, cv2.CC_STAT_AREA] < MIN_PX:
                continue
            ys = np.nonzero((cc == i).any(1))[0]; zz = z[ys]; zz = zz[np.isfinite(zz)]
            if not len(zz) or zz.min() > 20:
                continue
            if zv is not None and np.abs(zz - zv).min() <= TOLL_Z:
                preso = True
            else:
                a["falsi"] += 1
        if zv is not None and zv <= D_UTILE:
            a["vere"] += 1; a["prese"] += int(preso)
    return {q: dict(fotogrammi_con_linea=a["vere"], presi=a["prese"], richiamo=round(a["prese"] / a["vere"], 3) if a["vere"] else None,
                    falsi_per_img=round(a["falsi"] / max(1, a["img"]), 4), immagini=a["img"]) for q, a in A.items()}
