#!/usr/bin/env python3
"""metriche_sicurezza.py — le misure che contano per FRENARE, oltre al mIoU (piano 02/12 punto 6). Per un allenamento (run):

1. PIXEL, test fisso #001 (sessioni 'prova' di split.json, etichette SAM 3): precisione e richiamo della macro PERICOLO
   (cose delle macro di avoid: ostacolo/veicolo/persona/bici/animale; muri ed edifici esclusi come nel cancello SAM 3).
2. FOTOGRAMMA, stesso test: "c'e' un pericolo nel corridoio?" (zona 1,30 m fra 1,5 e 8 m, >= PX_PERICOLO pixel):
   precisione, richiamo, FALSI ALLARMI (il modello lo vede, SAM 3 no) sui fotogrammi senza pericolo.
3. EVENTI VERI (aggiungi_difficili.py: scatti di avoid, stop/frenate forti di Daniele): il modello vede un pericolo nel
   corridoio in almeno un fotogramma fra 2 s prima e l'evento? + FALSI ALLARMI su fotogrammi normali in moto (v >= 2 m/s,
   nessun evento entro 5 s). Qui non serve l'etichetta: e' "avrebbe frenato quando Daniele/avoid hanno frenato".
   Attenzione: avoid frena anche per muri in curva (rigioco 30/11), quindi il richiamo sugli eventi di avoid e' un tetto.
Scrive <run>/sicurezza.json. Uso: metriche_sicurezza.py <run> [<run2> ...]
"""
import csv, json, os, sys
import numpy as np, cv2, torch

HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import train as T, metriche                       # noqa: E402
import cancello_sam3 as CS                        # noqa: E402
from reti import RETI                             # noqa: E402

PX_PERICOLO = 200
MAN = os.path.join(HERE, "..", "dataset_corridoio", "manifest.csv")
EVENTI = os.path.join(HERE, "..", "dataset_corridoio", "esempi_difficili.csv")


PILA = False


def leggi(r):
    return metriche.leggi_img(T.D, r, PILA)


@torch.no_grad()
def predici(net, img):
    x = torch.from_numpy(img.astype(np.float32))
    x = x.permute(2, 0, 1)[None] if x.ndim == 3 else x[None, None]
    o = net(x)
    return torch.nn.functional.interpolate(o, size=img.shape[:2], mode="bilinear", align_corners=False).argmax(1)[0].numpy()


def valuta(run):
    global PILA
    PILA = bool(json.load(open(os.path.join(run, "risultati.json"))).get("pila3")) if os.path.exists(os.path.join(run, "risultati.json")) else False
    ck = torch.load(os.path.join(run, "migliore.pt"), map_location="cpu", weights_only=False)
    rete = ck.get("rete") or json.load(open(os.path.join(run, "risultati.json"))).get("rete", "ddrnet23slim")   # round4/5: ddrnet23slim_r4
    net = RETI[rete](T.NC); net.load_state_dict(ck["modello"])
    net.eval(); torch.set_num_threads(4)
    sys.path.insert(0, os.path.join(CS.ASM, "logger", "depth"))
    from stereo_common import Calib
    R = Calib.load(CS.CALIB_001).rectify(); zona = CS.zona_corridoio(R["focal_px"], float(R["P1"][0, 2]), float(R["P1"][1, 2]))
    P = np.array(CS.PERICOLO_IDS)
    # 1-2: test fisso
    sp = json.load(open(T.SPLIT)); idx, _ = T.carica_indice(0.0)
    te = [r for r in idx if r["unita"] == "asmile-001" and r["sessione"] in sp["prova"]]
    tp = fp = fn = 0; fr = dict(tp=0, fp=0, fn=0, tn=0)
    for r in te:
        img = leggi(r); lab = metriche.leggi_lab(T.D, r)
        if img is None or lab is None:
            continue
        pr = predici(net, img); v = lab != 255
        gp, pp = np.isin(lab, P) & v, np.isin(pr, P) & v
        tp += int((gp & pp).sum()); fp += int((~gp & pp & v).sum()); fn += int((gp & ~pp).sum())
        g_f, p_f = int((gp & zona).sum()) >= PX_PERICOLO, int((pp & zona).sum()) >= PX_PERICOLO
        fr["tp" if g_f and p_f else "fn" if g_f else "fp" if p_f else "tn"] += 1
    out = dict(run=run, n_prova=len(te),
               pixel_pericolo=dict(precisione=round(tp / max(1, tp + fp), 4), richiamo=round(tp / max(1, tp + fn), 4)),
               fotogramma_pericolo_corridoio=dict(precisione=round(fr["tp"] / max(1, fr["tp"] + fr["fp"]), 4),
                                                  richiamo=round(fr["tp"] / max(1, fr["tp"] + fr["fn"]), 4),
                                                  falsi_allarmi=round(fr["fp"] / max(1, fr["fp"] + fr["tn"]), 4), **fr))
    # 3: eventi veri
    if os.path.exists(EVENTI):
        man = [r for r in csv.DictReader(open(MAN)) if r["unita"] == "asmile-001"]
        per_ses = {}
        for r in man:
            per_ses.setdefault(r["sessione"], []).append(r)
        ev = list(csv.DictReader(open(EVENTI)))
        vede = {}
        for e in ev:
            fs = [r for r in per_ses.get(e["sessione"], []) if int(e["frame"]) - 30 <= int(r["frame"]) <= int(e["frame"])]
            ok = False
            for r in fs:
                img = leggi(r)
                if img is not None and int((np.isin(predici(net, img), P) & zona).sum()) >= PX_PERICOLO:
                    ok = True; break
            if fs:
                vede.setdefault(e["motivo"], []).append(ok)
        evf = {(e["sessione"], int(e["frame"])) for e in ev}
        normali = [r for r in man if r["sorgente_corridoio"].startswith("vero") and float(r["v_ms"] or 0) >= 2.0
                   and r["sessione"] not in sp["prova"] + sp["val"] or (r["sessione"] in sp["prova"] and float(r["v_ms"] or 0) >= 2.0)]
        normali = [r for r in normali if not any(s == r["sessione"] and abs(f - int(r["frame"])) <= 75 for s, f in evf)]
        normali = normali[::max(1, len(normali) // 400)]
        fa = 0
        for r in normali:
            img = leggi(r)
            fa += img is not None and int((np.isin(predici(net, img), P) & zona).sum()) >= PX_PERICOLO
        out["eventi_veri"] = {m: dict(n=len(v), visti=round(float(np.mean(v)), 3)) for m, v in vede.items()}
        out["normali_in_moto"] = dict(n=len(normali), allarme=round(fa / max(1, len(normali)), 3),
                                      nota="tetto: nei tratti normali ci possono essere pericoli veri (persone che si incrociano)")
    json.dump(out, open(os.path.join(run, "sicurezza.json"), "w"), indent=1)
    return out


if __name__ == "__main__":
    for run in sys.argv[1:]:
        print(json.dumps(valuta(run), indent=1))
