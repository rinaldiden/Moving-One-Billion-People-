#!/usr/bin/env python3
"""passo1_etichetta.py — Fonderia 22/12, piano aiengineer passo 1a (fonderia/visione_20261222/aiengineer.md §6).
Quanto cambia l'ETICHETTA DEL CORDOLO se la stereo gira a PIENA RISOLUZIONE invece che a 72x128 (rete stereo di bordo).
Solo misure: niente allenamenti, niente GPU, niente Pi.

Per ~40 fotogrammi con cordolo per ciascun gruppo d'esame (parchetto 21/12 430-660 s, 16/12 17:00, 19/12 notte):
  - dai video grezzi di #001 la coppia (rif = *_right, altra = *_left, abbinata coi tempi veri come cordoli_estrai.py),
    rettificata a piena risoluzione con la calib di #001 e ritagliata come l'Ingresso (1152x648, y0 152);
  - FULL  = FoundationStereo small (NVIDIA, ONNX 576x960, gia' sul Mac: training/depth/fs_onnx_depth.py) sull'intero ritaglio a
           0,833 della piena risoluzione (960x540): 7,5 volte piu' fine della 72x128 in orizzontale. Ridotta alla griglia 512x288
           con la media dei soli pixel validi; dove x < d (il corrispondente esce dall'altra immagine) e' escluso dal confronto.
           (La prima scelta, SGBM 3WAY a 1152x648, copre solo 6-50% della strada liscia delle OV9281: resta come diagnostica SGBM.)
  - SGBM  = SGBM 3WAY + controllo sinistra-destra a 1152x648: solo la copertura (diagnostica);
  - NET   = la disparita' della cache (rete stereo di bordo fine4_v3d, 72x128) = l'etichetta in uso (ricalcolata e confrontata con
           quella salvata).
  Etichetta = cordoli_geo.etichetta(z) con la disparita' sostituita; il maestro della camera 'left' e' riportato alla rif con la
  disparita' nuova (dove FULL non e' valida si usa quella della rete, solo per spostare il maestro).
Somiglianza (scritta prima, decisione 22/12): IoU dei pixel cordolo (=1) fra le due etichette, sommata su tutti i fotogrammi
(principale) e mediana per fotogramma; anche sui soli pixel non-ignora in entrambe. Sensibilita': IoU dell'etichetta FULL con se'
stessa spostata di 1 e 2 px (media su/giu'/destra/sinistra).
Criterio del piano: se IoU(NET, FULL) < 0,80 -> "0,75 irraggiungibile per definizione".
Uscite locali (mai su git): ~/.asmile_seg_models/pi/bordo_snello/visione_passi12/lab_full/<sess>/fNNNNNN.png + passo1_etichetta.json
Uso: passo1_etichetta.py [--per-gruppo 40]
"""
import argparse, bisect, json, os, sys, time
import numpy as np, cv2
cv2.utils.logging.setLogLevel(cv2.utils.logging.LOG_LEVEL_ERROR)

QUI = os.path.dirname(os.path.abspath(__file__)); ASM = os.path.abspath(os.path.join(QUI, "..", "..", ".."))
sys.path[:0] = [os.path.join(ASM, "training", "segmentation", "testa_cordoli"), os.path.join(ASM, "training", "perception_pipeline", "stop"),
                os.path.join(ASM, "training", "perception_pipeline")]
import cordoli_geo as G
import stop_maestro as S
import tempi_video
SETJ = os.path.expanduser("~/.asmile_seg_models/pi/bordo_snello/rete_intera/set.jsonl")
CACHE = os.path.expanduser("~/.asmile_seg_models/pi/bordo_snello/set_cordoli/cache/")
LABC = os.path.expanduser("~/.asmile_seg_models/pi/bordo_snello/set_cordoli/lab/")
OUT = os.path.expanduser("~/.asmile_seg_models/pi/bordo_snello/visione_passi12/")
LOGS = os.path.join(ASM, "asmile-loggers"); SEG = os.path.join(LOGS, "_seg_auto")
CALIB = os.path.join(ASM, "logger", "depth", "calib_asmile-001.json")
CW, CH, Y0 = 1152, 648, 152; X0 = (1280 - CW) // 2; SC = 512 / CW


def sgbm(a, b, nd, bs):
    p = dict(minDisparity=0, numDisparities=nd, blockSize=bs, P1=8 * bs * bs, P2=32 * bs * bs, disp12MaxDiff=1, uniquenessRatio=8,
             speckleWindowSize=100, speckleRange=2, preFilterCap=63, mode=cv2.STEREO_SGBM_MODE_SGBM_3WAY)
    sg = cv2.StereoSGBM_create(**p)
    dl = sg.compute(a, b).astype(np.float32) / 16.0
    dr = np.fliplr(sg.compute(np.fliplr(b).copy(), np.fliplr(a).copy()).astype(np.float32) / 16.0)
    h, w = dl.shape; xs = np.arange(w)[None, :].repeat(h, 0); xr = np.round(xs - dl).astype(np.int32)
    dra = np.take_along_axis(dr, np.clip(xr, 0, w - 1), axis=1)
    ok = (dl > 0) & (xr >= 0) & (np.abs(dl - dra) <= 1.5) & (dl < nd - 1)
    return np.where(ok, dl, 0).astype(np.float32)


def a512(dfull):
    """disparita' 648x1152 (pixel pieni) -> 288x512 in pixel a 512: media dei soli validi, cella valida se >= 50% validi."""
    v = (dfull > 0).astype(np.float32)
    s = cv2.resize(dfull * v, (512, 288), interpolation=cv2.INTER_AREA); n = cv2.resize(v, (512, 288), interpolation=cv2.INTER_AREA)
    return np.where(n >= 0.5, s / np.maximum(n, 1e-6) * SC, 0).astype(np.float32)


FS = os.path.expanduser("~/.cache/huggingface/hub/models--nvidia--c-foundationstereo-s/snapshots/d776ba855977e99cc9f16246f911d701da0bbc7a/onnx/deployable_foundationstereo_small_576x960_v2.0.onnx")
GW, GH, PAD = 960, 540, 36                                                 # ritaglio 1152x648 a 0,833 -> 960x540 (+36 righe sopra)
_fs = None


def foundation(rif, alt):
    """FoundationStereo small 576x960 sull'intero ritaglio a 0,833 della piena risoluzione (una passata, niente cuciture).
    -> disparita' 288x512 in pixel a 512 (0 = non valida) e maschera 'win' 288x512 dei pixel il cui corrispondente sta
    nell'altra immagine (x - d >= 0; fuori = fisicamente non visibile da due camere, escluso dal confronto per tutti)."""
    global _fs
    if _fs is None:
        import onnxruntime as ort
        _fs = ort.InferenceSession(FS, providers=["CPUExecutionProvider"])
    pr = lambda g: np.repeat((cv2.copyMakeBorder(cv2.resize(g, (GW, GH), interpolation=cv2.INTER_AREA), PAD, 0, 0, 0,
                                                 cv2.BORDER_REPLICATE).astype(np.float32) / 255.0)[None, None], 3, 1)
    d = _fs.run(None, {"left_image": pr(rif), "right_image": pr(alt)})[0][0, 0][PAD:]
    fuori = (np.arange(GW)[None, :] - d < 0).astype(np.float32)
    d = np.where(fuori > 0, 0, d).astype(np.float32)
    v = (d > 0).astype(np.float32)
    s_ = cv2.resize(d * v, (512, 288), interpolation=cv2.INTER_AREA); n = cv2.resize(v, (512, 288), interpolation=cv2.INTER_AREA)
    win = cv2.resize(fuori, (512, 288), interpolation=cv2.INTER_AREA) < 0.5
    D = np.where(n >= 0.5, s_ / np.maximum(n, 1e-6) * (512.0 / GW), 0).astype(np.float32)
    return D, win


def m2f_da(U, lab_m, D):
    la = cv2.remap(lab_m, U.ing.m["altra"][0], U.ing.m["altra"][1], cv2.INTER_NEAREST, borderValue=255)
    uu = (np.arange(512, dtype=np.float32)[None, :] - D).astype(np.float32); vv = np.repeat(np.arange(288, dtype=np.float32)[:, None], 512, 1)
    return cv2.remap(la, uu, vv, cv2.INTER_NEAREST, borderValue=255)


def scegli(per):
    R = [json.loads(l) for l in open(SETJ)]
    R = [r for r in R if r["insieme"] in ("esame_parco", "esame") and r.get("cordolo_stereo", 0) > 0]
    rng = np.random.RandomState(22); out = []
    for g in ("esame_parco", "session_20261216_170033", "session_20261219_180454"):
        rr = [r for r in R if (r["insieme"] == g if g == "esame_parco" else r["sessione"] == g and r["insieme"] == "esame")]
        idx = sorted(rng.choice(len(rr), min(per, len(rr)), replace=False))
        out += [dict(rr[i], gruppo=("parchetto" if g == "esame_parco" else g)) for i in idx]
    return out


def iou(a, b):
    u = int((a | b).sum()); return (int((a & b).sum()) / u) if u else None


def sposta(m, dy, dx):
    return np.roll(np.roll(m, dy, 0), dx, 1)


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--per-gruppo", type=int, default=40); a = ap.parse_args()
    os.nice(5); cv2.setNumThreads(4)
    U = S.Unita("asmile-001", CALIB); R = U.R
    righe = scegli(a.per_gruppo); per_sess = {}
    for r in righe:
        per_sess.setdefault(r["sessione"], []).append(r)
    acc = {}; frames = []; t0 = time.time()
    for sess, rows in per_sess.items():
        sd = os.path.join(LOGS, "asmile-001", sess)
        tR = tempi_video.tempi(os.path.join(sd, "frames_right.csv"))
        want = {}
        for r in rows:
            z = np.load(f"{CACHE}{sess}/f{r['frame']:06d}.npz"); j = bisect.bisect_left(tR, int(z["t_ms"]))
            if j < len(tR) and tR[j] == int(z["t_ms"]):
                want[j] = (r, r["frame"])
        need_l = {i for _, i in want.values()}
        altre = {}
        for i, g in S.decodifica(sd + "_left.h264"):
            if i > max(need_l):
                break
            if i in need_l:
                altre[i] = cv2.remap(g, R["m2x"], R["m2y"], cv2.INTER_LINEAR)[Y0:Y0 + CH, X0:X0 + CW]
        for j, g in S.decodifica(sd + "_right.h264"):
            if j > max(want):
                break
            if j not in want:
                continue
            r, i = want[j]
            if i not in altre:
                continue
            rif = cv2.remap(g, R["m1x"], R["m1y"], cv2.INTER_LINEAR)[Y0:Y0 + CH, X0:X0 + CW]; alt = altre.pop(i)
            z = dict(np.load(f"{CACHE}{sess}/f{i:06d}.npz"))
            chk = float(np.corrcoef(cv2.resize(rif, (512, 288), interpolation=cv2.INTER_AREA).ravel().astype(np.float32), z["rif"].ravel().astype(np.float32))[0, 1])
            Dnet = cv2.resize(z["disp"], (512, 288), interpolation=cv2.INTER_LINEAR)
            Dfull, win = foundation(rif, alt)
            Dsg = a512(sgbm(rif, alt, 256, 7))
            cn = os.path.join(SEG, sess, "cn_left", f"f{i:06d}.npz")
            lab_m = np.load(cn, allow_pickle=True)["lab"] if os.path.exists(cn) else None
            labs = {}
            labs["net"], _ = G.etichetta(z)
            salv0 = None if labs["net"] is None else labs["net"].copy()
            for k, D in (("full", Dfull),):
                zz = dict(z); zz["disp"] = D
                if lab_m is not None:
                    zz["m2f"] = m2f_da(U, lab_m, np.where(D > 0, D, Dnet))
                labs[k], _ = G.etichetta(zz)
                if k == "full":
                    zz2 = dict(z); zz2["disp"] = Dfull; labs["full_m2vecchio"], _ = G.etichetta(zz2)
            fuori = ~win
            for k in list(labs):
                if labs[k] is not None:
                    labs[k] = labs[k].copy(); labs[k][fuori] = 255
            salv = cv2.imread(f"{LABC}{sess}/f{i:06d}.png", 0)
            os.makedirs(f"{OUT}lab_full/{sess}", exist_ok=True)
            if labs["full"] is not None:
                cv2.imwrite(f"{OUT}lab_full/{sess}/f{i:06d}.png", labs["full"])
            # accordo della disparita' sul piano davanti (strada della cache): mediana |FULL - NET| in px a 512
            strada = np.isin(z["classi"], list(S.STRADA)) & (Dfull > 0) & S.COR & win
            dd = float(np.median(np.abs(Dfull - Dnet)[strada])) if strada.sum() > 200 else None
            frames.append(dict(sess=sess, i=i, gruppo=r["gruppo"], corr_rif=round(chk, 4), disp_mad_px512=dd,
                               valid_full=round(float((Dfull > 0)[120:][win[120:]].mean()), 3),
                               salvata_uguale=(None if salv is None or salv0 is None else round(float((salv == salv0).mean()), 4)), finestra=round(float(win.mean()), 3),
                               valid_sgbm=round(float((Dsg > 0)[120:].mean()), 3),
                               px={k: (None if v is None else int((v == 1).sum())) for k, v in labs.items()}))
            for g in (r["gruppo"], "tutti"):
                A = acc.setdefault(g, {})
                for cmp in (("net", "full"), ("full_m2vecchio", "full"), ("net", "full_m2vecchio")):
                    x, y = labs[cmp[0]], labs[cmp[1]]
                    if x is None or y is None:
                        continue
                    k = f"{cmp[0]}~{cmp[1]}"; c = A.setdefault(k, dict(I=0, U=0, Iv=0, Uv=0, per=[]))
                    p, q = x == 1, y == 1; vb = (x != 255) & (y != 255)
                    c["I"] += int((p & q).sum()); c["U"] += int((p | q).sum())
                    c["Iv"] += int((p & q & vb).sum()); c["Uv"] += int(((p | q) & vb).sum())
                    f1 = iou(p, q)
                    if f1 is not None and (p.sum() + q.sum()) >= 50:
                        c["per"].append(f1)
                if labs["full"] is not None and (labs["full"] == 1).sum() >= 50:
                    m = labs["full"] == 1; s = A.setdefault("spostamento", {1: [0, 0], 2: [0, 0]})
                    for px in (1, 2):
                        for dy, dx in ((px, 0), (-px, 0), (0, px), (0, -px)):
                            n_ = sposta(m, dy, dx); s[px][0] += int((m & n_).sum()); s[px][1] += int((m | n_).sum())
            if len(frames) % 20 == 0:
                print(len(frames), "/", len(righe), round(time.time() - t0), "s", flush=True)
    res = {}
    for g, A in acc.items():
        res[g] = {k: (dict(iou=round(c["I"] / max(c["U"], 1), 3), iou_non_ignora=round(c["Iv"] / max(c["Uv"], 1), 3),
                           iou_mediana_fotogramma=(round(float(np.median(c["per"])), 3) if c["per"] else None), n=len(c["per"]))
                      if k != "spostamento" else {str(px): round(v[0] / max(v[1], 1), 3) for px, v in c.items()}) for k, c in A.items()}
    fr = frames
    out = dict(risultati=res, n_fotogrammi=len(fr),
               controlli=dict(finestra_mediana=float(np.median([f["finestra"] for f in fr])), valid_sgbm_mediana=float(np.median([f["valid_sgbm"] for f in fr])), corr_rif_min=min(f["corr_rif"] for f in fr), corr_rif_mediana=float(np.median([f["corr_rif"] for f in fr])),
                              disp_mad_px512_mediana=float(np.median([f["disp_mad_px512"] for f in fr if f["disp_mad_px512"] is not None])),
                              valid_full_mediana=float(np.median([f["valid_full"] for f in fr])),
                              etichetta_net_uguale_salvata_min=min([f["salvata_uguale"] for f in fr if f["salvata_uguale"] is not None], default=None),
                              piano_non_trovato={k: sum(1 for f in fr if f["px"][k] is None) for k in fr[0]["px"]}),
               px_cordolo_totali={k: sum((f["px"][k] or 0) for f in fr) for k in fr[0]["px"]}, fotogrammi=fr, secondi=round(time.time() - t0))
    os.makedirs(OUT, exist_ok=True); json.dump(out, open(OUT + "passo1_etichetta.json", "w"), indent=1)
    json.dump({k: v for k, v in out.items() if k != "fotogrammi"}, open(os.path.join(QUI, "passo1_etichetta.json"), "w"), indent=1)
    print(json.dumps({k: v for k, v in out.items() if k != "fotogrammi"}, indent=1))


if __name__ == "__main__":
    main()
