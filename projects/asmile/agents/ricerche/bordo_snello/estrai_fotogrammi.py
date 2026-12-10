#!/usr/bin/env python3
"""estrai_fotogrammi.py — asmile-bordo-snello 10/12 (Daniele: "riporta tutto al maestro"): PIU' FOTOGRAMMI per il maestro M3.
Il dataset del corridoio campiona i video a 2 al secondo. Qui, per ogni fotogramma del manifest di una sessione AMMESSA, si
prendono i fotogrammi a 1/3 e 2/3 dell'intervallo fino al successivo (stesso giro, stesso ritaglio del manifest: x0,y0,w,h),
cosi' la geometria e' la stessa del dataset senza rigiocare i sensori. Sessione senza manifest (145249 del 01/12, sensori persi):
ritaglio al centro, 2 al secondo, con il filtro di moto del video. Uscite (fuori git, radice propria):
  ~/.asmile_seg_models/pi/bordo_snello/maestro/nuovi/img/<unita>/<sess_dir>/fNNNNNN.png (512x288) + hr/...jpg (ritaglio nativo)
  + nuovi.jsonl (file, unita, sessione, frame, origine).
AUTOVERIFICA della calibrazione: il file calib di oggi puo' non essere quello con cui e' stato fatto il dataset (P20: 113802 e
115849 non si ritrovavano). Per ogni sessione rifaccio 3 fotogrammi GIA' nel dataset con ogni calib candidata e tengo quella
con la differenza minore dall'hr esistente; se nessuna scende sotto SOGLIA_DIFF la sessione si salta (scritto nel log).
FUGA DI DATI: mai i 7 giri del rigioco (per nome, anche con suffissi), mai prova/val/test vero/escluse.
Lavoro CPU (ffmpeg). Uso: estrai_fotogrammi.py [--solo-verifica]"""
import argparse, csv, glob, json, os, sys
import numpy as np, cv2

QUI = os.path.dirname(os.path.abspath(__file__))
ASM = os.path.normpath(os.path.join(QUI, "..", "..", ".."))
LOGS = os.path.join(ASM, "asmile-loggers"); DC = os.path.join(LOGS, "_dataset_corridoio")
MAN = os.path.join(ASM, "training", "segmentation", "dataset_corridoio", "manifest.csv")
INV = os.path.join(ASM, "training", "segmentation", "dataset_corridoio", "inventario_sessioni.csv")
MP = os.path.join(ASM, "training", "segmentation", "modello_pi")
sys.path.insert(0, os.path.join(ASM, "logger", "depth"))
from stereo_common import Calib  # noqa: E402
OUT = os.path.expanduser("~/.asmile_seg_models/pi/bordo_snello/maestro/nuovi")
RIGIOCO_ORE = ("20261203_114254", "20261203_171330", "20261203_173452", "20261201_151327", "20261130_155957",
               "20261207_165941", "20261207_171444")
TEST_VERO = ("20261202_154400",)
SOGLIA_DIFF = 4.0          # differenza media 0-255 fra hr rifatto e hr del dataset (JPEG 95: ~1-2 se la calib e' quella)
LUM_MIN, LUM_MAX = 40, 215


def vietata(s):
    sp = json.load(open(os.path.join(MP, "split_round3.json")))
    fuori = set(sp["prova"]) | set(sp["val"]) | set(sp.get("escluse", []))
    return (s in fuori or any(o in s for o in RIGIOCO_ORE + TEST_VERO)), fuori


def gray_frames(path, w, h):
    import subprocess
    p = subprocess.Popen(["ffmpeg", "-v", "error", "-i", path, "-fps_mode", "passthrough", "-f", "rawvideo", "-pix_fmt", "gray", "-"],
                         stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
    try:
        while True:
            b = p.stdout.read(w * h)
            if len(b) < w * h:
                return
            yield np.frombuffer(b, np.uint8).reshape(h, w)
    finally:
        p.kill()


def mappe_001(nome):
    R = Calib.load(os.path.join(ASM, "logger", "depth", nome)).rectify()
    return R["m1x"], R["m1y"]


def mappe_l02(nome):
    c = json.load(open(os.path.join(ASM, "logger", "depth", nome))); K = np.array(c["K_left"]); dd = np.array(c["dist_left"])
    return cv2.initUndistortRectifyMap(K, dd, None, K, (1280, 720), cv2.CV_32FC1)


def candidate(unita, nome_man):
    pat = "calib_asmile-001*.json" if unita == "asmile-001" else "calib_logger02*.json"
    tutte = [os.path.basename(p) for p in sorted(glob.glob(os.path.join(ASM, "logger", "depth", pat))) if not p.endswith(".report.json")]
    return [nome_man] + [n for n in tutte if n != nome_man]


def leggi_n(path, quali, w, h):
    """dict frame -> immagine grezza per gli indici richiesti (un solo passaggio del video)."""
    quali = set(quali); out = {}; mx = max(quali)
    for i, g in enumerate(gray_frames(path, w, h)):
        if i in quali:
            out[i] = g.copy()
        if i >= mx:
            break
    return out


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--solo-verifica", action="store_true"); a = ap.parse_args()
    inv = {r["sessione"]: r for r in csv.DictReader(open(INV))}
    per = {}
    for r in csv.DictReader(open(MAN)):
        k = (r["unita"], r["sessione"], os.path.dirname(r["file"]))
        per.setdefault(k, []).append(r)
    os.makedirs(OUT, exist_ok=True); ind = os.path.join(OUT, "nuovi.jsonl")
    fatti = {json.loads(l)["file"] for l in open(ind)} if os.path.exists(ind) else set()
    log = open(os.path.join(OUT, "estrai.log"), "a"); n_tot = 0
    def scrivi(*x):
        s = " ".join(str(y) for y in x); print(s, flush=True); log.write(s + "\n"); log.flush()
    lavori = []
    for (u, s, d), rows in sorted(per.items()):
        no, _ = vietata(s)
        if no:
            scrivi("SALTO (rigioco/prova/val/test vero):", s); continue
        if u == "asmile-001":
            v = inv.get(s, {}).get("video", ""); v = os.path.join(ASM, v) if v else ""
            if not (v and os.path.exists(v)):        # giri riportati da TeraBox (02/12): video accanto alla cartella
                c = [q for q in (os.path.join(LOGS, u, s + "_right.h264"), os.path.join(LOGS, u, s, "video_right.h264")) if os.path.exists(q)]
                v = max(c, key=os.path.getsize) if c else ""
            W0, H0 = 1280, 800
        else:
            v = os.path.join(LOGS, d.split("/")[-1].replace("__", "/") + ".h264"); W0, H0 = 1280, 720
        if not v or not os.path.exists(v):
            continue
        lavori.append((u, s, d, rows, v, W0, H0))
    with open(ind, "a") as fo:
        for u, s, d, rows, v, W0, H0 in lavori:
            rows = sorted(rows, key=lambda r: int(r["frame"]))
            # 1) autoverifica della calib su 3 fotogrammi gia' nel dataset
            prova = [rows[len(rows) // 5], rows[len(rows) // 2], rows[(4 * len(rows)) // 5]]
            grezzi = leggi_n(v, [int(r["frame"]) for r in prova], W0, H0)
            best = (1e9, None)
            for nome in candidate(u, rows[0]["calib"]):
                try:
                    mx, my = mappe_001(nome) if u == "asmile-001" else mappe_l02(nome)
                except Exception:
                    continue
                dd = []
                for r in prova:
                    x0, y0, cw, ch = map(int, r["crop"].split(","))
                    hr = cv2.imread(os.path.join(DC, "hr", r["file"].split(os.sep, 1)[1])[:-4] + ".jpg", 0)
                    g = grezzi.get(int(r["frame"]))
                    if hr is None or g is None:
                        continue
                    c = cv2.remap(g, mx, my, cv2.INTER_LINEAR)[y0:y0 + ch, x0:x0 + cw]
                    dd.append(float(np.abs(c.astype(np.int16) - hr.astype(np.int16)).mean()))
                if dd and np.mean(dd) < best[0]:
                    best = (float(np.mean(dd)), nome)
                if best[0] < 2.5:
                    break
            if best[1] is None or best[0] > SOGLIA_DIFF:
                scrivi(f"SALTO {s} {d}: nessuna calib ritrova il ritaglio del dataset (diff minima {best[0]:.1f} con {best[1]})"); continue
            scrivi(f"{s} {d}: calib {best[1]} diff {best[0]:.2f} ({len(rows)} fotogrammi nel manifest)")
            if a.solo_verifica:
                continue
            mx, my = mappe_001(best[1]) if u == "asmile-001" else mappe_l02(best[1])
            # 2) fotogrammi a 1/3 e 2/3 dell'intervallo fino al successivo (stesso ritaglio); intervalli > 1 s = salto (filtrati)
            vuoi = {}
            for r0, r1 in zip(rows, rows[1:] + [None]):
                f0 = int(r0["frame"]); gap = (int(r1["frame"]) - f0) if r1 else 8
                if gap < 3 or gap > 15:
                    gap = 8 if r1 is None else 0
                for q in ((gap // 3, (2 * gap) // 3) if gap else ()):
                    if q > 0:
                        vuoi[f0 + q] = r0["crop"]
            sd = d.split("/")[-1]; n = 0
            od = os.path.join(OUT, "img", u, sd); oh = os.path.join(OUT, "hr", u, sd); os.makedirs(od, exist_ok=True); os.makedirs(oh, exist_ok=True)
            mxf = max(vuoi) if vuoi else -1
            for i, g in enumerate(gray_frames(v, W0, H0)):
                if i > mxf:
                    break
                if i not in vuoi:
                    continue
                rel = os.path.join("img", u, sd, f"f{i:06d}.png")
                if rel in fatti:
                    continue
                x0, y0, cw, ch = map(int, vuoi[i].split(","))
                c = cv2.remap(g, mx, my, cv2.INTER_LINEAR)[y0:y0 + ch, x0:x0 + cw]
                if not (LUM_MIN <= float(c.mean()) <= LUM_MAX):
                    continue
                cv2.imwrite(os.path.join(OUT, rel), cv2.resize(c, (512, 288), interpolation=cv2.INTER_AREA))
                cv2.imwrite(os.path.join(oh, f"f{i:06d}.jpg"), c, [cv2.IMWRITE_JPEG_QUALITY, 95])
                fo.write(json.dumps(dict(file=rel, unita=u, sessione=s, frame=i, hr=os.path.join(oh, f"f{i:06d}.jpg"),
                                         img=os.path.join(OUT, rel), origine=f"tra i fotogrammi del manifest, calib {best[1]}")) + "\n")
                n += 1
            fo.flush(); n_tot += n
            scrivi(f"  -> {n} nuovi (tot {n_tot})")
    scrivi(f"FINE: {n_tot} fotogrammi nuovi")


if __name__ == "__main__":
    main()
