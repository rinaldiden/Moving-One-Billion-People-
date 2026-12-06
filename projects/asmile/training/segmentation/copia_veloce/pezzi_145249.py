#!/usr/bin/env python3
"""pezzi_145249.py — PEZZI per il classificatore del tipo (classifica_pezzi.py) dal giro NUOVO 01/12 14:52 (session_20261201_145249,
giorno, molti stop; Daniele 06/12: "usa i due giri riscaricati per allenare la copia"). Il giro 01/12 15:13 (151327) resta FUORI:
e' il giro di prova pulito del rigioco (asmile_nuovo.py). Asmile in uso non si tocca: si allena solo il classificatore della copia.

Etichette = oggetti di SAM 3 gia' fatti dal maestro (asmile-loggers/_seg_auto/<sess>/objects_left.csv, camera *_left.h264 grezza,
3 fotogrammi al secondo; NESSUN SAM 3 nuovo) + CONTROLLO A OCCHIO (SAM 3 scambia strisce pedonali per linee di stop):
  occhio   ritagli di ogni scatola SAM 3 'stop sign' e 'stop line' (conf >= 0,45) sul fotogramma rettificato, in fogli numerati
           (~/.asmile_seg_models/pi/copia_veloce/occhio_145249/) da guardare;
  estrai   segmentazione di Asmile in uso (round4 c1) sui fotogrammi con SAM 3 (rettificato m1 come a bordo, ritaglio 1152x648 ->
           512x288) -> pezzi() di classifica_pezzi.py (cartelli 11/12, segni a terra) -> tipo dalla scatola SAM 3 che ci cade sopra
           (stessa riga, +-100 px in orizzontale per la disparita' fra le due camere), col verdetto a occhio
           (occhio_145249.json accanto a questo file: {"stop sign": {id: "si"|"no"}, "stop line": {id: "linea"|"strisce"|"altro"}}).
           Cartelli: stop (scatola 'stop sign' confermata) / altro_cartello ('traffic sign') / niente (nessuna scatola di cartello).
           Terra: solo i pezzi sotto una scatola 'stop line' guardata a occhio (linea -> linea_stop, strisce -> strisce, altro -> linee).
Uscite: ~/.asmile_seg_models/pi/copia_veloce/pezzi/pezzi_{cartelli,terra}_145249.npz (stesso formato di classifica_pezzi.estrai).
Uso: nice -n 10 ~/.asmile_depth_venv/bin/python training/segmentation/copia_veloce/pezzi_145249.py occhio|estrai
"""
import csv, json, os, sys
import numpy as np, cv2, torch

HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import test_vero as TV            # noqa: E402
import classifica_pezzi as CP     # noqa: E402
sys.path.insert(0, os.path.join(TV.ASM, "logger", "depth"))
from stereo_common import Calib   # noqa: E402

SESS = "session_20261201_145249"
SD = os.path.join(TV.ASM, "asmile-loggers", "asmile-001", SESS)
SAM = os.path.join(TV.ASM, "asmile-loggers", "_seg_auto", SESS, "objects_left.csv")
CAL = os.path.join(TV.ASM, "logger", "depth", "calib_asmile-001.fino_20261201.json")
OCC = os.path.join(TV.PI, "copia_veloce", "occhio_145249")
VERD = os.path.join(HERE, "occhio_145249.json")
CW, CH, Y0 = 1152, 648, 152              # piccolino/oggetti.CROP
X0 = (1280 - CW) // 2
CONF = 0.45


def scatole():
    """{t_ms: [dict(id, classe, conf, x1, y1, x2, y2) in coordinate del RETTIFICATO m2 (camera *_left)]}"""
    cal = Calib.load(CAL); R = cal.rectify()
    out = {}
    for i, r in enumerate(csv.DictReader(open(SAM))):
        if float(r["conf"]) < CONF or r["classe"] not in ("stop sign", "stop line", "traffic sign"):
            continue
        p = np.array([[[float(r["x1"]), float(r["y1"])]], [[float(r["x2"]), float(r["y2"])]],
                      [[float(r["x1"]), float(r["y2"])]], [[float(r["x2"]), float(r["y1"])]]], np.float32)
        q = cv2.undistortPoints(p, cal.K2, cal.d2, R=R["R2"], P=R["P2"]).reshape(-1, 2)
        out.setdefault(int(r["t_ms"]), []).append(dict(id=i, classe=r["classe"], conf=float(r["conf"]), x1=float(q[:, 0].min()),
                                                       y1=float(q[:, 1].min()), x2=float(q[:, 0].max()), y2=float(q[:, 1].max())))
    return out, R


def fotogrammi(voglio_t, R):
    """genera (t_ms, rettificato m1 1280x800) per i fotogrammi della camera *_right piu' vicini ai t_ms voluti."""
    sys.path.insert(0, os.path.join(TV.ASM, "training", "perception_pipeline")); sys.path.insert(0, os.path.join(TV.ASM, "pi", "autonomous")); sys.path.insert(0, os.path.join(TV.ASM, "training", "traiettoria"))
    import maestro_video as M
    tR = M.leggi_tms(os.path.join(SD, "frames_right.csv"))
    idx = {}
    for t in voglio_t:
        j = int(np.argmin(np.abs(tR - t)))
        if abs(tR[j] - t) <= 40:
            idx[j] = t
    for i, g in enumerate(M.gray_frames(SD + "_right.h264")):
        if i > max(idx):
            break
        if i in idx:
            yield idx[i], cv2.remap(g, R["m1x"], R["m1y"], cv2.INTER_LINEAR)


def occhio():
    S, R = scatole()
    os.makedirs(OCC, exist_ok=True)
    tv = sorted(t for t, bs in S.items() if any(b["classe"] in ("stop sign", "stop line") for b in bs))
    tiles = {"stop sign": [], "stop line": []}
    for t, rect in fotogrammi(tv, R):
        for b in S[t]:
            if b["classe"] not in tiles:
                continue
            w, h = b["x2"] - b["x1"], b["y2"] - b["y1"]
            m = max(w, h) * (0.8 if b["classe"] == "stop sign" else 0.4) + 20
            x1, y1 = int(max(0, b["x1"] - m - 60)), int(max(0, b["y1"] - m))       # 60 px in piu' a sinistra: disparita'
            x2, y2 = int(min(1280, b["x2"] + m + 60)), int(min(800, b["y2"] + m))
            if y2 - y1 < 8 or x2 - x1 < 8 or b["y2"] < 0:
                continue                                                      # cartello uscito dall'alto del fotogramma
            cr = cv2.cvtColor(rect[y1:y2, x1:x2], cv2.COLOR_GRAY2BGR)
            cr = cv2.resize(cr, (256, 160) if b["classe"] == "stop line" else (160, 160))
            cv2.putText(cr, str(b["id"]), (3, 14), 0, 0.45, (0, 255, 255), 1)
            tiles[b["classe"]].append(cr)
    for cl, ts in tiles.items():
        per = 8 if cl == "stop sign" else 6
        for k in range(0, len(ts), per * 6):
            blk = ts[k:k + per * 6]
            while len(blk) % per:
                blk.append(np.zeros_like(ts[0]))
            fo = np.vstack([np.hstack(blk[i:i + per]) for i in range(0, len(blk), per)])
            cv2.imwrite(os.path.join(OCC, f"{cl.replace(' ', '_')}_{k // (per * 6)}.jpg"), fo, [cv2.IMWRITE_JPEG_QUALITY, 85])
        print(cl, len(ts), "ritagli")


def estrai():
    S, R = scatole()
    V = json.load(open(VERD))
    tutti = sorted(S)
    con = [t for t in tutti if any(b["classe"] in ("stop sign", "stop line", "traffic sign") for b in S[t])]
    dev = torch.device("cpu"); torch.set_num_threads(4)
    net = TV.carica(os.path.join(TV.PI, "runs", "ddrnet23slim_r4_512x288_c1_guaina", "migliore.pt"), dev)
    D = {f: dict(p=[], x=[], y=[], s=[], v=[]) for f in CP.FAM}
    sc = 512 / CW
    for t, rect in fotogrammi(con, R):
        hr = rect[Y0:Y0 + CH, X0:X0 + CW]
        img = cv2.resize(hr, (512, 288), interpolation=cv2.INTER_AREA)
        with torch.no_grad():
            o = net(torch.from_numpy(img[None, None].astype(np.float32)))
            pred = torch.nn.functional.interpolate(o, size=(288, 512), mode="bilinear", align_corners=False).argmax(1)[0].numpy()
        for fam in CP.FAM:
            for m, p, x in CP.pezzi(pred, fam, hr):
                ys, xs = np.nonzero(m)
                cx, cy = xs.mean() / sc + X0, ys.mean() / sc + Y0           # centro del pezzo nel rettificato 1280x800
                vic = [b for b in S[t] if b["y1"] - 10 <= cy <= b["y2"] + 10 and b["x1"] - 100 <= cx <= b["x2"] + 100]
                if fam == "cartelli":
                    st = [b for b in vic if b["classe"] == "stop sign" and V["stop sign"].get(str(b["id"])) == "si"]
                    ts = [b for b in vic if b["classe"] == "traffic sign"]
                    dub = [b for b in vic if b["classe"] == "stop sign" and V["stop sign"].get(str(b["id"])) != "si"]
                    if st:
                        y = 1
                    elif dub:
                        continue                                         # stop sign NON confermato a occhio: fuori
                    elif ts:
                        y = 2
                    else:
                        y = 0
                else:
                    sl = [V["stop line"].get(str(b["id"])) for b in vic if b["classe"] == "stop line"]
                    sl = [q for q in sl if q]
                    if not sl:
                        continue
                    y = {"linea": 1, "strisce": 2, "altro": 3}[sl[0]]
                d = D[fam]; d["p"].append(p); d["x"].append(x); d["y"].append(y); d["s"].append(SESS); d["v"].append(False)
    for fam, d in D.items():
        if not d["y"]:
            continue
        np.savez_compressed(os.path.join(CP.OUT, f"pezzi_{fam}_145249.npz"), p=np.stack(d["p"]), x=np.stack(d["x"]), y=np.array(d["y"]),
                            s=np.array(d["s"]), v=np.array(d["v"]))
        print(fam, len(d["y"]), "per tipo", np.bincount(d["y"], minlength=len(CP.FAM[fam]["tipi"])).tolist(), CP.FAM[fam]["tipi"])


if __name__ == "__main__":
    {"occhio": occhio, "estrai": estrai}[sys.argv[1]]()
