#!/usr/bin/env python3
"""p0_geometria.py — prova P0 (agents/ricerche/segmenti_nuovi_senza_rifare/RAPPORTO.md, proposta dallo scettico, 21/12 notte):
il CORDOLO come REGOLA GEOMETRICA sulla STEREO DI BORDO, senza allenare niente.
  - disparita' rifatta con la rete stereo che gira su #001 (asmile_piccolino_stereo_fine4_v3d_veloce.onnx) sulle coppie di bordo
    della cache (rif/altra 288x512);
  - regola di testa_cordoli/cordoli_geo.py: gradino 6-40 cm sopra il piano della bici, lungo almeno 1 m, fascia = alzata;
  - due varianti: GEO (solo stereo: candidati = piede del rialzo) e FUSA (la rete in uso dice dove cercare: classe cordolo e confine
    strada|marciapiede/prato, la stereo conferma). Il maestro NON entra in nessuna delle due.
Misura sull'esame del PARCHETTO (21/12 430-660 s) contro il SOLO MAESTRO (sfondo 'cordolo' portato alla rif), per dichiarare il
giro circolare: le etichette dell'esame della rete erano maestro E stereo Mac; qui la stereo e' la prova, il maestro il metro.
Riporta anche Asmile in uso e (se c'e') la rete ri21b col metro identico. Criterio dichiarato: IoU col maestro >= 0,75.
ms: tempo della sola parte geometrica (Python, Mac, 1 processo) per fotogramma, p50/p99.
Uso: p0_geometria.py [onnx_rete_da_confrontare ...]"""
import json, os, sys, time
import numpy as np, cv2, onnxruntime as ort
cv2.utils.logging.setLogLevel(cv2.utils.logging.LOG_LEVEL_ERROR)
QUI = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, QUI)
import prepara_set as P
T = P.T
G = __import__("cordoli_geo")
VELOCE = os.path.expanduser("~/.asmile_seg_models/pi/asmile_piccolino_stereo_fine4_v3d_veloce.onnx")


def sessione(p):
    so = ort.SessionOptions(); so.intra_op_num_threads = 2
    return ort.InferenceSession(p, so, providers=["CPUExecutionProvider"])


def acc_new():
    return dict(tp=0, fp=0, fn=0, pezzi=0, visti=0, inv=0, n=0)


def aggiungi(a, pred, m2):
    """metro = SOLO maestro: positivo = maestro 'cordolo' (3); valutati i pixel dove il maestro ha un'etichetta (m2 != 255)."""
    ok = m2 != 255; Tm = (m2 == 3) & ok
    a["tp"] += int((pred & Tm).sum()); a["fp"] += int((pred & ~Tm & ok).sum()); a["fn"] += int((~pred & Tm).sum())
    nk, L = cv2.connectedComponents(Tm.astype(np.uint8), connectivity=8)
    pd = cv2.dilate(pred.astype(np.uint8), np.ones((7, 7), np.uint8)) > 0
    for i in range(1, nk):
        mm = L == i
        if mm.sum() >= 30:
            a["pezzi"] += 1; a["visti"] += int((pd & mm).sum() >= 0.3 * mm.sum())
    lontano = cv2.dilate(Tm.astype(np.uint8), np.ones((31, 31), np.uint8)) == 0
    a["inv"] += int((pred & ok & ~Tm & T.COR & lontano).sum() >= 150); a["n"] += 1


def chiudi(a):
    return dict(iou_maestro=round(a["tp"] / max(a["tp"] + a["fp"] + a["fn"], 1), 3), precisione=round(a["tp"] / max(a["tp"] + a["fp"], 1), 3),
                recall=round(a["tp"] / max(a["tp"] + a["fn"], 1), 3), pezzi=round(a["visti"] / max(a["pezzi"], 1), 3), n_pezzi=a["pezzi"],
                inventati=a["inv"], n=a["n"])


def main(reti):
    R = [json.loads(l) for l in open(P.OUT + "set.jsonl")]; R = [r for r in R if r["insieme"] == "esame_parco"]
    st = sessione(VELOCE); S = {os.path.basename(p): sessione(p) for p in [T.IN_USO] + reti}
    A = {k: acc_new() for k in ["geo", "fusa"] + list(S)}; ms = []; diff_disp = []
    for r in R:
        z = dict(np.load(f"{T.CACHE}{r['sessione']}/f{r['frame']:06d}.npz"))
        d = st.run(None, {"rif": z["rif"][None, None].astype(np.float32), "altra": z["alt"][None, None].astype(np.float32)})[0][0, 0]
        diff_disp.append(float(np.abs(d - z["disp"]).max())); z["disp"] = d
        m2 = z["m2f"].copy()
        t0 = time.perf_counter()
        zg = dict(z); zg["m2f"] = np.full_like(m2, 255); zg["classi"] = np.full_like(z["classi"], 255)
        lg, _ = G.etichetta(zg)
        ms.append((time.perf_counter() - t0) * 1000)
        zf = dict(z); zf["m2f"] = np.full_like(m2, 255)
        lf, _ = G.etichetta(zf)
        aggiungi(A["geo"], (lg == 1) if lg is not None else np.zeros(m2.shape, bool), m2)
        aggiungi(A["fusa"], (lf == 1) if lf is not None else np.zeros(m2.shape, bool), m2)
        for k, s in S.items():
            c = s.run(None, {"gray": z["rif"].astype(np.float32)[None, None]})[0].reshape(288, 512)
            aggiungi(A[k], c == 46, m2)
    out = {k: chiudi(a) for k, a in A.items()}
    out["ms_geometria_mac"] = dict(p50=round(float(np.percentile(ms, 50)), 1), p99=round(float(np.percentile(ms, 99)), 1))
    out["disparita_veloce_vs_cache_max_px"] = round(float(np.max(diff_disp)), 4)
    out["nota"] = ("metro = SOLO maestro (sfondo 'cordolo'); le varianti geo/fusa non usano il maestro; la rete stereo e' quella di "
                   "bordo (veloce). Criterio dichiarato: IoU col maestro >= 0,75.")
    for k, v in out.items():
        print(k, v)
    json.dump(out, open(os.path.join(P.OUT, "p0_geometria.json"), "w"), indent=1, ensure_ascii=False)


if __name__ == "__main__":
    sys.path.insert(0, os.path.join(P.ASM, "training", "segmentation", "testa_cordoli"))
    main(sys.argv[1:])
