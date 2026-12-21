#!/usr/bin/env python3
"""cordoli_estrai.py — D056 (Daniele 21/12: «fai gia' partire una testa che prende quei cordoli, marciapiedi e simili per evitarli
in marcia. e' superimportante»). Passo 1 di 3: per ogni fotogramma di #001 che il maestro ha gia' segmentato (asmile-loggers/
_seg_auto/<sessione>/cn_left/fNNNNNN.npz, 1 Hz, camera 'left' = l'ALTRA camera di Asmile) prende la COPPIA stereo e mette in cache,
nell'ingresso di Asmile (rif 288x512 rettificato):
  rif         immagine di Asmile (camera *_right.h264 = rif, come a bordo)
  disp        disparita' della rete stereo di bordo (fine4_v3d, 72x128, pixel a 512): da qui il piano strada e l'altezza
  classi      Asmile in uso (s4m_s0 int8 nhwc_rs, congelato) = la base da battere
  m2f, cose   etichette del maestro (sfondo Mask2Former 'cordolo'/'marciapiede' + cose SAM 3) portate dalla camera 'left' grezza
              alla rif: rettifica 'altra' (stesse mappe dell'Ingresso) + spostamento della disparita' (u_altra = u_rif - d)
  n, d, piano piano strada (RANSAC sulla disparita', o montaggio misurato)
Calib SOLO di #001 (logger/depth/calib_asmile-001.json, valida dal 02/12). Niente sul Pi, niente video su git: la cache va in
~/.asmile_seg_models/pi/bordo_snello/set_cordoli/cache/<sessione>/.
Uso: cordoli_estrai.py <sessione> [--da t0 --a t1]   (t in secondi di video dall'inizio della sessione)
Un lavoro leggero: 2 thread, nice 10, ffmpeg 1 thread. Non usa la GPU (SAM 3 puo' girare intanto).
"""
import argparse, bisect, csv, glob, json, os, sys, time
import numpy as np, cv2

QUI = os.path.dirname(os.path.abspath(__file__))
ASM = os.path.abspath(os.path.join(QUI, "..", "..", ".."))
sys.path.insert(0, os.path.join(ASM, "training", "perception_pipeline", "stop"))
import stop_maestro as S                                                    # Unita, piano, decodifica, ort_sess (stesso ingresso)

LOGS = os.path.join(ASM, "asmile-loggers")
SEG = os.path.join(LOGS, "_seg_auto")
CACHE = os.path.expanduser("~/.asmile_seg_models/pi/bordo_snello/set_cordoli/cache/")
CALIB = os.path.join(ASM, "logger", "depth", "calib_asmile-001.json")


def video(sess, lato):
    for p in (os.path.join(LOGS, "asmile-001", f"{sess}_{lato}.h264"), os.path.join(LOGS, "asmile-001", sess, f"video_{lato}.h264")):
        if os.path.exists(p):
            return p
    return None


def tempi(sd, lato):
    """t_ms VERO del fotogramma decodificato k: funzione unica training/perception_pipeline/tempi_video.py (pts + scarto iniziale;
    21/12: la right del 10:03 ha perso 12 fotogrammi a k=6287 e il numero di riga del csv sbagliava di 0,8 s)."""
    sys.path.insert(0, os.path.join(ASM, "training", "perception_pipeline"))
    import tempi_video
    return tempi_video.tempi(os.path.join(sd, f"frames_{lato}.csv"))


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("sess"); ap.add_argument("--da", type=float, default=0); ap.add_argument("--a", type=float, default=1e9)
    ap.add_argument("--rifai", action="store_true", help="rifa i fotogrammi in cache senza maestro se ora la maschera c'e'")
    ap.add_argument("--hz", type=float, default=0, help="fotogrammi in piu' a questa frequenza anche senza maschere del maestro (m2f = 255)")
    a = ap.parse_args()
    os.nice(10)
    sd = os.path.join(LOGS, "asmile-001", a.sess); cn = os.path.join(SEG, a.sess, "cn_left")
    tL = tempi(sd, "left"); tR = tempi(sd, "right")
    t0 = min(tL[0], tR[0])
    voglio = {}                                                                # indice left -> npz
    for p in sorted(glob.glob(os.path.join(cn, "f*.npz"))):
        i = int(os.path.basename(p)[1:7])
        if i < len(tL) and a.da <= (tL[i] - t0) / 1000.0 <= a.a:
            voglio[i] = p
    if a.hz > 0:                                                               # 21/12 (2o giro): anche dove il maestro non c'e'
        passo = 1000.0 / a.hz; ult = -1e9
        for i, t in enumerate(tL):
            if a.da <= (t - t0) / 1000.0 <= a.a and t - ult >= passo - 1:
                voglio.setdefault(i, None); ult = t
    out = os.path.join(CACHE, a.sess); os.makedirs(out, exist_ok=True)
    fatti = {int(os.path.basename(p)[1:7]) for p in glob.glob(os.path.join(out, "f*.npz"))}
    if a.rifai:                                                                # maestro arrivato dopo: rifare quelli con m2f vuoto
        for i in [i for i in fatti if voglio.get(i)]:
            if (np.load(os.path.join(out, f"f{i:06d}.npz"))["m2f"] == 255).mean() > 0.95:
                fatti.discard(i)
    voglio = {i: p for i, p in voglio.items() if i not in fatti}
    if not voglio:
        print(a.sess, "niente da fare"); return
    # left i -> right j piu' vicino nel tempo (entro 40 ms)
    ij = {}
    for i in voglio:
        t = tL[i]; j = bisect.bisect_left(tR, t); j = min(range(max(0, j - 1), min(len(tR), j + 1)), key=lambda k: abs(tR[k] - t))
        if abs(tR[j] - t) <= 40:
            ij[i] = j
    ji = {j: i for i, j in ij.items()}
    U = S.Unita("asmile-001", CALIB)
    seg = S.ort_sess(S.SEG_IN_USO, 2); st = S.ort_sess(S.STEREO, 2)
    # altre: decodifico la left (altra) e tengo in memoria solo i fotogrammi voluti; poi scorro la right (rif)
    altre = {}
    fine_l = max(ij) if ij else -1
    for i, g in S.decodifica(video(a.sess, "left")):
        if i > fine_l:
            break
        if i in ij:
            altre[i] = g
    n = 0; t_inizio = time.time(); fine_r = max(ji) if ji else -1
    for j, g in S.decodifica(video(a.sess, "right")):
        if j > fine_r:
            break
        if j not in ji:
            continue
        i = ji[j]; ga = altre.pop(i, None)
        if ga is None:
            continue
        rif = U.ing(g, "rif"); alt = U.ing(ga, "altra")
        classi = seg.run(None, {"gray": rif.astype(np.float32)[None, None]})[0].reshape(288, 512).astype(np.uint8)
        disp = st.run(None, {"rif": rif[None, None].astype(np.float32), "altra": alt[None, None].astype(np.float32)})[0][0, 0]
        nn, dd, fonte = S.piano(U, disp, classi)
        if voglio[i] is not None:
            z = np.load(voglio[i], allow_pickle=True)
            lab = z["lab"]; cose = z["cose_cls"] if "cose_cls" in z.files else np.zeros_like(lab)
        else:
            lab = np.full((400, 640), 255, np.uint8); cose = np.zeros((400, 640), np.uint8)
        # maestro (camera left grezza 640x400) -> altra rettificata 288x512 -> rif con la disparita'
        la = cv2.remap(lab, U.ing.m["altra"][0], U.ing.m["altra"][1], cv2.INTER_NEAREST, borderValue=255)
        ca = cv2.remap(cose, U.ing.m["altra"][0], U.ing.m["altra"][1], cv2.INTER_NEAREST, borderValue=0)
        D = cv2.resize(disp, (512, 288), interpolation=cv2.INTER_LINEAR)
        uu = (np.arange(512, dtype=np.float32)[None, :] - D).astype(np.float32); vv = np.repeat(np.arange(288, dtype=np.float32)[:, None], 512, 1)
        m2f = cv2.remap(la, uu, vv, cv2.INTER_NEAREST, borderValue=255); cr = cv2.remap(ca, uu, vv, cv2.INTER_NEAREST, borderValue=0)
        np.savez_compressed(os.path.join(out, f"f{i:06d}.npz"), rif=rif, alt=alt, disp=disp.astype(np.float32), classi=classi, m2f=m2f, cose=cr,
                            n=nn, d=dd, piano=fonte, t_ms=tR[j], t_video=(tR[j] - t0) / 1000.0, f=U.f, cx=U.cx, cy=U.cy, fB=U.fB, h0=U.h0)
        n += 1
        if n % 50 == 0:
            print(a.sess, n, "/", len(ji), round(time.time() - t_inizio), "s", flush=True)
    print(a.sess, "fatti", n, "in", round(time.time() - t_inizio), "s")


if __name__ == "__main__":
    main()
