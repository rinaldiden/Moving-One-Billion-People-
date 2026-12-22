#!/usr/bin/env python3
"""accordo_736.py — D071 Fase 1.1, prova PRIMA di usare la stereo a striscia bassa (etichetta_d071.foundation_basso, FS 320x736) al
posto della stereo del passo 1a (FS 576x960 sull'intero ritaglio, 30 GB di impronta). Sugli stessi fotogrammi del passo 1a
(lab_full/, 106) rifaccio l'etichetta con la stessa ricetta del passo 1a (classi di Asmile in uso, zmax 8) e la stereo a striscia.
Criterio scritto prima: IoU dei pixel cordolo (somma sui fotogrammi) fra le due etichette >= 0,85 (spostare la fascia 960 di 1 px
da' 0,88, l'etichetta di bordo 72x128 da' 0,71). Sotto 0,85 la striscia non si usa.
Uso: accordo_736.py -> accordo_736.json (qui)"""
import bisect, fcntl, json, os, sys, time
import numpy as np, cv2
QUI = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, QUI)
import etichetta_d071 as E
P1, G, S = E.P1, E.G, E.S


def main():
    os.nice(5)
    fr = json.load(open(P1.OUT + "passo1_etichetta.json"))["fotogrammi"]
    per = {}
    for f in fr:
        if os.path.exists(f"{P1.OUT}lab_full/{f['sess']}/f{f['i']:06d}.png"):
            per.setdefault(f["sess"], []).append(f["i"])
    U = S.Unita("asmile-001", P1.CALIB); I = Un = 0; per_f = []; t0 = time.time(); mad = []
    lk = open(E.LOCK, "w"); fcntl.flock(lk, fcntl.LOCK_EX)
    for sess, ii in per.items():
        sd = os.path.join(P1.LOGS, "asmile-001", sess); tR = E.tempi_video.tempi(os.path.join(sd, "frames_right.csv"))
        want = {}
        for i in ii:
            z = np.load(f"{P1.CACHE}{sess}/f{i:06d}.npz"); j = bisect.bisect_left(tR, int(z["t_ms"]))
            if j < len(tR) and tR[j] == int(z["t_ms"]):
                want[j] = i
        altre = {}
        for i, g in S.decodifica(E.E.video(sess, "left")):
            if i > max(ii):
                break
            if i in ii:
                altre[i] = cv2.remap(g, U.R["m2x"], U.R["m2y"], cv2.INTER_LINEAR)[P1.Y0:P1.Y0 + P1.CH, P1.X0:P1.X0 + P1.CW]
        for j, g in S.decodifica(E.E.video(sess, "right")):
            if j > max(want):
                break
            if j not in want or want[j] not in altre:
                continue
            i = want[j]; rif = cv2.remap(g, U.R["m1x"], U.R["m1y"], cv2.INTER_LINEAR)[P1.Y0:P1.Y0 + P1.CH, P1.X0:P1.X0 + P1.CW]
            z = dict(np.load(f"{P1.CACHE}{sess}/f{i:06d}.npz")); Dnet = cv2.resize(z["disp"], (512, 288), interpolation=cv2.INTER_LINEAR)
            D, win = E.foundation_basso(rif, altre.pop(i))
            zz = dict(z); zz["disp"] = D
            cn = os.path.join(P1.SEG, sess, "cn_left", f"f{i:06d}.npz")
            if os.path.exists(cn):
                zz["m2f"] = P1.m2f_da(U, np.load(cn, allow_pickle=True)["lab"], np.where(D > 0, D, Dnet))
            lab, _ = G.etichetta(zz)
            ref = cv2.imread(f"{P1.OUT}lab_full/{sess}/f{i:06d}.png", 0)
            if lab is None:
                per_f.append(dict(sess=sess, i=i, piano=False)); continue
            lab = lab.copy(); lab[~win] = 255
            a, b = lab == 1, ref == 1; I += int((a & b).sum()); Un += int((a | b).sum())
            per_f.append(dict(sess=sess, i=i, px736=int(a.sum()), px960=int(b.sum()), iou=(round(float((a & b).sum() / max((a | b).sum(), 1)), 3))))
            print(len(per_f), round(time.time() - t0), "s", per_f[-1], flush=True)
    fcntl.flock(lk, fcntl.LOCK_UN)
    out = dict(iou=round(I / max(Un, 1), 3), n=len(per_f), piano_non_trovato=sum(1 for f in per_f if f.get("piano") is False),
               criterio=0.85, passa=I / max(Un, 1) >= 0.85, secondi=round(time.time() - t0), fotogrammi=per_f)
    json.dump(out, open(os.path.join(QUI, "accordo_736.json"), "w"), indent=1); print("IoU 736 contro 960:", out["iou"], "passa", out["passa"])


if __name__ == "__main__":
    main()
