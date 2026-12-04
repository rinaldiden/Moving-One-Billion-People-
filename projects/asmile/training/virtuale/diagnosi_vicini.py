#!/usr/bin/env python3
"""diagnosi_vicini.py — DA DOVE VENGONO gli "oggetti" piu' vicini di 1,5 m nella catena di bordo (rigioco 04/12: ~1/4 delle
frenate di Asmile per muro/vetro/auto a 0,6 m). Stessa catena di rigioca_corridoio_v5.catena_bordo (segmentazione -> SGBM delle
due camere -> oggetti.py) col corridoio di BORDO, sulle sessioni di prova; per ogni oggetto 'dentro' con d < 1,5 m guarda:
  - DOVE sta nell'immagine (righe/colonne delle celle 36x64): in fondo al centro = pezzo di bici? (maschera ego della stereo);
  - la disparita' contro il massimo che SGBM puo' cercare (numDisparities): oltre = l'oggetto non puo' essere cosi' vicino;
  - controllo DESTRA-SINISTRA rifatto a mano (seconda SGBM con le immagini specchiate): la cella regge se le due disparita'
    sono entro 1 px; altrimenti e' un abbinamento sbagliato;
  - la classe di Asmile e la classe 'sfondo' sotto (muro/vetro senza tessitura?).
Salva qualche fotogramma con le celle vicine marcate. Non tocca pi/ (lo importa e basta).
Uso: nice -n 10 ~/.asmile_depth_venv/bin/python training/virtuale/diagnosi_vicini.py [--seg <onnx>] [--max-foto 40]
"""
import argparse, json, os, sys
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__)); ASM = os.path.abspath(os.path.join(HERE, "..", ".."))
sys.path.insert(0, HERE)
import rigioca_corridoio_v5 as RV   # noqa: E402  (aggiunge i percorsi)

OUT = os.path.expanduser("~/.asmile_seg_models/pi/runs/round5/vicini")
D_VICINO = 1.5


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--seg", default=RV.SEG_INT8); ap.add_argument("--max-foto", type=int, default=40)
    a = ap.parse_args()
    import cv2, onnxruntime as ort
    import maestro_video as M
    from stereo_common import Calib
    from avoid_collision.percezione import Percezione, carica_config
    from piccolino.oggetti import CROP, W_IN, H_IN
    os.makedirs(OUT, exist_ok=True)
    ego = np.load(os.path.expanduser("~/.asmile_seg_models/pi/maschera_ego_stereo_512x288.npy")).astype(bool)
    ego_c = cv2.resize(ego.astype(np.float32), (64, 36), interpolation=cv2.INTER_AREA) >= 0.3
    righe, foto = [], 0
    for sess, _ in RV.PROVA:
        testa, fot, ev, tf, Xv5, Xb, Xvero = RV.leggi(sess)
        sd = os.path.join(ASM, "asmile-loggers", "asmile-001", sess)
        cal = Calib.load(os.path.join(ASM, testa["calib"])); R = cal.rectify()
        f, cx, cy = R["focal_px"], R["P1"][0, 2], R["P1"][1, 2]; nT = float(np.linalg.norm(cal.T)); B = nT / (1000.0 if nT > 10 else 1.0)
        cfg = carica_config(); per = Percezione(cfg, f, cx, B, fattore=0.5, cy_full=cy); dmin = per.c["disp_min_px"]
        ndisp = per.sgbm.getNumDisparities()
        print(f"{sess}: f={f:.1f} B={B:.4f} fh={per.fh:.1f} numDisp={ndisp} -> Z minima cercata {per.fh * B / ndisp:.2f} m, muso {RV.MUSO}", flush=True)
        # SGBM con destra come riferimento (immagini specchiate): stessa configurazione
        sg2 = per.sgbm
        ogg = M.OggettiStereo(f, cx, cy, montaggio_path=os.path.join(ASM, testa["montaggio"]))
        so = ort.SessionOptions(); so.intra_op_num_threads = 2
        seg = ort.InferenceSession(a.seg, so, providers=["CPUExecutionProvider"]); nin = seg.get_inputs()[0].name
        tR = M.leggi_tms(os.path.join(sd, "frames_right.csv")); tL = M.leggi_tms(os.path.join(sd, "frames_left.csv"))
        voglio = {r["frame"]: n for n, r in enumerate(fot)}
        cw, ch, y0 = CROP; x0 = (1280 - cw) // 2
        gR = M.gray_frames(sd + "_right.h264"); gL = M.gray_frames(sd + "_left.h264"); jL, Lf = -1, None
        for i, g in enumerate(gR):
            if i > max(voglio):
                break
            while jL < len(tL) - 1 and (jL < 0 or abs(tL[jL + 1] - tR[i]) <= abs(tL[jL] - tR[i])):
                Lf = next(gL); jL += 1
            if i not in voglio:
                continue
            n = voglio[i]; r = fot[n]
            if r["v"] < 0.8:
                continue
            rect = cv2.remap(g, R["m1x"], R["m1y"], cv2.INTER_LINEAR); rectR = cv2.remap(Lf, R["m2x"], R["m2y"], cv2.INTER_LINEAR)
            img = cv2.resize(rect[y0:y0 + ch, x0:x0 + cw], (W_IN, H_IN), interpolation=cv2.INTER_AREA)
            classi = seg.run(None, {nin: img[None, None].astype(np.float32)})[0][0].astype(np.uint8)
            Lh = cv2.resize(rect, (640, 400), interpolation=cv2.INTER_AREA); Rh = cv2.resize(rectR, (640, 400), interpolation=cv2.INTER_AREA)
            disp = per.disparita_ridotta(Lh, Rh)
            Z = M.distanza_celle(disp, per.valida, per.fh, B, x0 // 2, y0 // 2, cw // 2, ch // 2, dmin)
            x = RV.riempi(Xb[n]) if Xb[n] is not None else None
            cv_ = M.CorVero(x if x is not None else np.zeros(len(RV.ZG)), RV.MUSO)
            bl = [b for b in ogg.misura(classi, Z, cv_) if b["zona"] == "dentro" and b["d"] < D_VICINO and b["fonte"] != "sfondo"]
            if not bl:
                continue
            # disparita' con la DESTRA come riferimento: specchio, SGBM, specchio
            dR = sg2.compute(cv2.flip(Rh, 1), cv2.flip(Lh, 1)).astype(np.float32)[:, ::-1] / 16.0
            # celle vicine (stesso criterio di oggetti.misura)
            cel = ogg.celle(classi); hh = ogg.h_cam - Z * np.tan(ogg.ang)[:, None]
            X = (ogg.u[None, :] - ogg.cx) * Z / ogg.f; xp = cv_.x_percorso(np.clip(Z, RV.MUSO, 15))
            vic = (cel != 255) & (Z >= RV.MUSO) & (Z < RV.MUSO + D_VICINO) & (np.abs(X - xp) <= 0.65) & (hh >= 0.1) & (hh <= 2.0)
            if not vic.any():
                continue
            rr, cc = np.nonzero(vic)
            # controllo L-R per pixel nelle celle vicine (mezza ris.)
            ok_lr, tot = 0, 0
            for r_, c_ in zip(rr, cc):
                ys = slice(y0 // 2 + r_ * 9, y0 // 2 + (r_ + 1) * 9); xs = slice(x0 // 2 + c_ * 9, x0 // 2 + (c_ + 1) * 9)
                dl = disp[ys, xs]; v = per.valida[ys, xs] & (dl > dmin)
                uu = np.arange(xs.start, xs.stop)[None, :].repeat(9, 0)
                ur = np.clip(np.round(uu - dl).astype(int), 0, 639)
                yy = np.arange(ys.start, ys.stop)[:, None].repeat(9, 1)
                dr = dR[yy, ur]
                ok = v & (np.abs(dl - dr) <= 1.0)
                ok_lr += int(ok.sum()); tot += int(v.sum())
            dmed = float(np.median(per.fh * B / Z[vic]))
            nomi = sorted({ogg.nomi[k] for k in cel[vic]})
            riga = dict(sessione=sess, t=round(r["t_ms"] / 1000, 2), v=round(r["v"], 2), d_min=min(b["d"] for b in bl),
                        classi=[b["classe"] for b in bl], celle=int(vic.sum()), righe_celle=[int(rr.min()), int(rr.max())],
                        colonne_celle=[int(cc.min()), int(cc.max())], in_ego=round(float(ego_c[vic].mean()), 2),
                        disp_med=round(dmed, 1), lr_ok=round(ok_lr / max(tot, 1), 2), macro=nomi,
                        classi_pixel=sorted(set(np.unique(cv2.resize(classi, (64, 36), interpolation=cv2.INTER_NEAREST)[vic]).tolist())))
            righe.append(riga)
            if foto < a.max_foto and len(righe) % 3 == 1:
                vis = cv2.cvtColor(img, cv2.COLOR_GRAY2BGR)
                for r_, c_ in zip(rr, cc):
                    cv2.rectangle(vis, (c_ * 8, r_ * 8), (c_ * 8 + 7, r_ * 8 + 7), (0, 0, 255), 1)
                ov = (ego.astype(np.uint8) * 80)
                vis[..., 1] = np.clip(vis[..., 1].astype(int) + ov, 0, 255).astype(np.uint8)
                cv2.putText(vis, f"{sess[-6:]} t={riga['t']} d={riga['d_min']} {riga['classi']} LR={riga['lr_ok']} disp={riga['disp_med']}",
                            (4, 14), cv2.FONT_HERSHEY_SIMPLEX, 0.4, (0, 255, 255), 1)
                cv2.imwrite(os.path.join(OUT, f"{sess[-6:]}_{riga['t']:.1f}.jpg"), vis); foto += 1
        gR.close(); gL.close()
    json.dump(righe, open(os.path.join(OUT, "vicini.json"), "w"), indent=0)
    import collections
    print("fotogrammi in moto con un oggetto dentro < 1,5 m:", len(righe))
    print("classi:", collections.Counter(c for r in righe for c in r["classi"]).most_common())
    print("righe celle (min):", collections.Counter(r["righe_celle"][0] // 6 * 6 for r in righe).most_common())
    print("frazione in maschera ego (mediana):", np.median([r["in_ego"] for r in righe]))
    print("L-R ok (mediana):", np.median([r["lr_ok"] for r in righe]), " <0.5:", sum(r["lr_ok"] < 0.5 for r in righe))
    print("disparita' mediana:", np.percentile([r["disp_med"] for r in righe], [10, 50, 90]))


if __name__ == "__main__":
    main()
