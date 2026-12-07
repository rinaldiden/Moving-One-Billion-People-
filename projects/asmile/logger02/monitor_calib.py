#!/usr/bin/env python3
"""monitor_calib.py — per ogni giro di logger02 misura lo scarto verticale fra le camere (dy) e l'altezza camere dal
piano strada, ne tiene lo storico e avvisa Daniele se cambiano (Daniele 27/11: «monitoralo e dimmelo se cambia»).

Perché: il dy cambia fra giorni (−2,3…+1,7 px) e scivola ~1 px dentro un giro. Per Daniele è il coperchio del case
chiuso ogni volta in modo diverso con le viti (la plastica tira le camere). Col case definitivo dovrebbe smettere.

- Calibrazione: logger/depth/calib_logger02.CANDIDATO_v7_20261126.json (rettifica), altezza misurata 0,712 m (metro di Daniele 05/12; era 0,825 il 27/11).
- Coppie A/B: stesso t_a_us (orologio della A) entro 1 ms, come logger02/accoppia_stereo.py.
- Decodifica IN SEQUENZA, mai seek sul .h264 grezzo (il critico ha visto fotogrammi duplicati col seek).
- Un campione ogni PASSO_S secondi; scarto i tratti bui (luminosità media < LUMA_BUIO) e fermi (fotogramma uguale
  al campione prima).
- dy: SIFT sui rettificati, rapporto 0,75, |dy| < 8 e disparità 0-400 px; dy = y(B) − y(A).
- Altezza: SGBM nella fascia bassa + piano RANSAC (stessa logica di logger/depth/calib_rock/logger02_v2/h1_height.py).
Avvisi (avvisa.py info): dy mediano spostato > 1 px dalla sessione valida precedente, deriva nel giro > 1 px,
altezza a più di 3 cm da 0,712 m.

Uso:
  python3 logger02/monitor_calib.py 20261126_162843 20261126_162938     # sessione A, sessione B
  python3 logger02/monitor_calib.py --auto                              # le sessioni nuove complete (A+B scaricate)
  opzioni: --no-avviso (prove/storico di base), --rifai (ricalcola anche se già nello storico)
"""
import argparse, csv, fcntl, glob, json, os, re, subprocess, sys, time
import numpy as np, cv2

ASMILE = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
DIR = os.path.join(ASMILE, "asmile-loggers", "logger02")
sys.path.insert(0, os.path.join(ASMILE, "logger", "depth"))
from registro_calib import calib_per_sessione, sessione_di_calibrazione   # noqa: E402  Daniele 05/12: calib per data
STORICO = os.path.join(os.path.dirname(os.path.abspath(__file__)), "storico_calib.csv")
AVVISA = os.path.join(ASMILE, "agents", "avvisa.py")
H_VERA = 0.712            # metro di Daniele 05/12 (27/11 era 0,825); per sessione: altezza_camere_m del registro (h_vera)
PASSO_S = 10              # un campione ogni 10 s di giro
FINESTRA_S = 120          # deriva: mediana per finestre di 2 minuti
LUMA_BUIO = 45
MIN_COPPIE_VALIDE = 15    # sotto: sessione non valida per il confronto
SOGLIA_DY, SOGLIA_DERIVA, SOGLIA_H = 1.0, 1.0, 0.03
AUTO_DA = "20261126_000000"   # --auto guarda solo i giri da qui (prima: montaggi e calibrazioni diversi)
CAMPI = ["sessione_a", "sessione_b", "ora", "durata_min", "coppie", "dy_mediano", "dy_p95", "frac_sotto_1px",
         "deriva_px", "dy_zone", "altezza_m", "altezza_n", "luce", "esito", "nota"]


def h_vera(sess):
    """altezza camere misurata col metro per il periodo della sessione (registro_calib.json); None se mai misurata"""
    p, v = calib_per_sessione("logger02", sess)
    return float(v["altezza_camere_m"]) if p and "altezza_camere_m" in v else None


def rettifica(sess):
    p, v = calib_per_sessione("logger02", sess)        # la calibrazione valida quando la sessione e' stata girata
    if p is None:
        raise ValueError(v)
    c = json.load(open(p)); sz = tuple(c["size"])
    K1, K2, d1, d2 = (np.array(c[k]) for k in ("K_left", "K_right", "dist_left", "dist_right"))
    R, T = np.array(c["R"]), np.array(c["T"]).reshape(3, 1)
    r = cv2.stereoRectify(K1, d1, K2, d2, sz, R, T, flags=cv2.CALIB_ZERO_DISPARITY, alpha=0)
    m1 = cv2.initUndistortRectifyMap(K1, d1, r[0], r[2], sz, cv2.CV_32FC1)
    m2 = cv2.initUndistortRectifyMap(K2, d2, r[1], r[3], sz, cv2.CV_32FC1)
    return dict(m1=m1, m2=m2, f=r[2][0, 0], cx=r[2][0, 2], cy=r[2][1, 2], B=float(np.linalg.norm(T)),
                d0=float(c.get("d0_px", 0.0)), size=sz)


def pezzi(sess, lato):
    """[(h264, array t_a_us per riga)] dei pezzi completi (video + frames.csv non vuoti)."""
    out = []
    for f in sorted(glob.glob(os.path.join(DIR, f"clip_{sess}_{lato}_*_frames.csv"))):
        h = f.replace("_frames.csv", ".h264")
        if not os.path.exists(h) or os.path.getsize(f) < 40:
            continue
        a = np.loadtxt(f, delimiter=",", skiprows=1, usecols=(2,), ndmin=1)
        if a.size:
            out.append((h, a))
    return out


def coppie(sa, sb):
    """campioni [(t_a, h264_A, riga_A, h264_B, riga_B)] uno ogni PASSO_S, con B allo stesso t_a entro 1 ms."""
    A = [(t, h, i) for h, a in pezzi(sa, "A") for i, t in enumerate(a)]
    B = [(t, h, i) for h, a in pezzi(sb, "B") for i, t in enumerate(a)]
    if not A or not B:
        return []
    A.sort(); B.sort(); bt = np.array([b[0] for b in B])
    out, prossimo = [], -1e18
    for t, h, i in A:
        if t < prossimo:
            continue
        j = np.searchsorted(bt, t)
        for k in (j - 1, j):
            if 0 <= k < len(B) and abs(bt[k] - t) < 1000:
                out.append((t, h, i, B[k][1], B[k][2])); prossimo = t + PASSO_S * 1e6
                break
    return out


def leggi_righe(richieste):
    """{(h264, riga): immagine grigia} decodificando ogni pezzo una volta sola, in sequenza (niente seek)."""
    per_file = {}
    for h, i in richieste:
        per_file.setdefault(h, set()).add(i)
    img = {}
    for h, righe in per_file.items():
        c = cv2.VideoCapture(h); i, ultimo = 0, max(righe)
        while i <= ultimo:
            if i in righe:
                ok, f = c.read()
                if not ok:
                    break
                img[(h, i)] = cv2.cvtColor(f, cv2.COLOR_BGR2GRAY)
            elif not c.grab():
                break
            i += 1
        c.release()
    return img


def misura_dy(ga, gb, sift):
    ka, da = sift.detectAndCompute(ga, None); kb, db = sift.detectAndCompute(gb, None)
    if da is None or db is None or len(da) < 2 or len(db) < 2:
        return None
    r = []
    for p in cv2.BFMatcher().knnMatch(da, db, k=2):
        if len(p) == 2 and p[0].distance < 0.75 * p[1].distance:
            a, b = ka[p[0].queryIdx].pt, kb[p[0].trainIdx].pt
            if abs(b[1] - a[1]) < 8 and 0 < a[0] - b[0] < 400:
                r.append((a[0], a[1], b[1] - a[1]))
    if len(r) < 60:
        return None
    r = np.array(r); md = np.median(r[:, 2])
    return r[np.abs(r[:, 2] - md) < 3]


def altezza(ra, rb, S, sg, rng):
    """altezza camere dal piano strada (m) o None: fascia bassa, piano RANSAC con normale quasi verticale."""
    d = sg.compute(ra, rb).astype(np.float32) / 16.0
    H = S["size"][1]
    yy, xx = np.mgrid[H - 250:H - 10:3, 150:1130:3]
    v = d[yy, xx]; ok = v > 3; dd = v[ok] - S["d0"]
    if ok.sum() < 300:
        return None
    Z = S["f"] * S["B"] / dd
    P3 = np.c_[(xx[ok] - S["cx"]) * S["B"] / dd, (yy[ok] - S["cy"]) * S["B"] / dd, Z]
    P3 = P3[(Z > 1.2) & (Z < 10)]
    if len(P3) < 300:
        return None
    best, bn = None, 0
    for _ in range(400):
        i = rng.choice(len(P3), 3, replace=False)
        n = np.cross(P3[i[1]] - P3[i[0]], P3[i[2]] - P3[i[0]]); nr = np.linalg.norm(n)
        if nr < 1e-9:
            continue
        n /= nr
        if n[1] < 0:
            n = -n
        if n[1] < 0.95:
            continue
        h = n @ P3[i[0]]
        if not 0.3 < h < 1.8:
            continue
        inl = np.abs(P3 @ n - h) < 0.02 + 0.006 * P3[:, 2]
        if inl.sum() > bn:
            best, bn = inl, inl.sum()
    if best is None or bn < 0.35 * len(P3):
        return None
    v = np.linalg.svd(np.c_[P3[best], -np.ones(best.sum())], full_matrices=False)[2][-1]
    hh = v[3] / np.linalg.norm(v[:3])
    return float(abs(hh))


def misura_sessione(sa, sb):
    S = rettifica(sa)
    C = coppie(sa, sb)
    riga = dict(sessione_a=sa, sessione_b=sb, ora=time.strftime("%Y-%m-%dT%H:%M:%S"), coppie=0, esito="", nota="")
    if not C:
        riga.update(esito="niente_coppie", nota="nessuna coppia A/B allo stesso istante"); return riga
    img = leggi_righe([(c[1], c[2]) for c in C] + [(c[3], c[4]) for c in C])
    sift = cv2.SIFT_create(4000)
    sg = cv2.StereoSGBM_create(minDisparity=0, numDisparities=192, blockSize=7, P1=8 * 49, P2=32 * 49, uniquenessRatio=8,
                               speckleWindowSize=100, speckleRange=2, disp12MaxDiff=1, mode=cv2.STEREO_SGBM_MODE_SGBM_3WAY)
    rng = np.random.default_rng(11)
    tutti, per_coppia, alt, lumi, buie, ferme, prima = [], [], [], [], 0, 0, None
    for k, (t, ha, ia, hb, ib) in enumerate(C):
        ga, gb = img.get((ha, ia)), img.get((hb, ib))
        if ga is None or gb is None:
            continue
        lu = float(ga.mean()); lumi.append(lu)
        if lu < LUMA_BUIO:
            buie += 1; continue
        piccola = cv2.resize(ga, (160, 100))
        if prima is not None and float(np.abs(piccola.astype(np.int16) - prima).mean()) < 2.0:
            ferme += 1; continue
        prima = piccola.astype(np.int16)
        ra = cv2.remap(ga, *S["m1"], cv2.INTER_LINEAR); rb = cv2.remap(gb, *S["m2"], cv2.INTER_LINEAR)
        r = misura_dy(ra, rb, sift)
        if r is None:
            continue
        tutti.append(r); per_coppia.append((t / 1e6, float(np.median(r[:, 2]))))
        h = altezza(ra, rb, S, sg, rng)                  # su ogni campione valido (strada visibile in basso)
        if h is not None:
            alt.append(h)
    t0, t1 = C[0][0] / 1e6, C[-1][0] / 1e6
    riga["durata_min"] = round((t1 - t0) / 60, 1)
    riga["coppie"] = len(per_coppia)
    riga["luce"] = round(float(np.median(lumi)), 0) if lumi else ""
    riga["nota"] = f"campioni {len(C)}, bui {buie}, fermi {ferme}"
    if len(per_coppia) < MIN_COPPIE_VALIDE:
        riga["esito"] = "buio" if buie > len(C) / 2 else "pochi_dati"; return riga
    r = np.vstack(tutti); dy = r[:, 2]
    riga["dy_mediano"] = round(float(np.median(dy)), 2)
    riga["dy_p95"] = round(float(np.percentile(np.abs(dy), 95)), 2)
    riga["frac_sotto_1px"] = round(float((np.abs(dy) < 1).mean()), 2)
    W, H = S["size"]
    zone = []
    for zy in range(3):
        for zx in range(3):
            m = (r[:, 0] // (W / 3) == zx) & (r[:, 1] // (H / 3) == zy)
            zone.append(round(float(np.median(dy[m])), 2) if m.sum() >= 20 else None)
    riga["dy_zone"] = json.dumps(zone)
    tc = np.array([p[0] for p in per_coppia]); mc = np.array([p[1] for p in per_coppia])
    fin = [float(np.median(mc[(tc >= a) & (tc < a + FINESTRA_S)])) for a in np.arange(tc[0], tc[-1] + 1, FINESTRA_S)
           if ((tc >= a) & (tc < a + FINESTRA_S)).sum() >= 3]
    riga["deriva_px"] = round(max(fin) - min(fin), 2) if len(fin) >= 2 else ""
    if alt:
        riga["altezza_m"] = round(float(np.median(alt)), 3); riga["altezza_n"] = len(alt)
    riga["esito"] = "ok"
    return riga


def storico():
    if not os.path.exists(STORICO):
        return []
    return list(csv.DictReader(open(STORICO)))


def scrivi_storico(righe):
    with open(STORICO + ".tmp", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=CAMPI, extrasaction="ignore"); w.writeheader(); w.writerows(righe)
    os.replace(STORICO + ".tmp", STORICO)


def avvisi(riga, prec):
    """frasi semplici per Daniele (vuoto = niente da dire)."""
    if riga.get("esito") != "ok":
        return []
    msg, ora = [], f"giro delle {riga['sessione_a'][9:11]}:{riga['sessione_a'][11:13]}"
    if prec and prec.get("dy_mediano") not in ("", None):
        d = float(riga["dy_mediano"]) - float(prec["dy_mediano"])
        if abs(d) > SOGLIA_DY:
            msg.append(f"le due camere si sono spostate fra loro di {abs(d):.1f} pixel rispetto al giro prima "
                       f"(da {float(prec['dy_mediano']):+.1f} a {float(riga['dy_mediano']):+.1f})")
    if riga.get("deriva_px") not in ("", None) and float(riga["deriva_px"]) > SOGLIA_DERIVA:
        msg.append(f"durante il giro le camere si sono mosse di {float(riga['deriva_px']):.1f} pixel")
    out = [f"logger02, {ora}: " + "; ".join(msg) + ". Forse il coperchio del case è chiuso diverso."] if msg else []
    # altezza: serve un numero di stime decente; uno scarto FISSO dall'altezza misurata è più probabilmente la scala della calibrazione
    # (d0 ancora provvisorio) che il montaggio: lo dico così, senza dare la colpa al case
    hv = h_vera(riga["sessione_a"])
    if (hv and riga.get("altezza_m") not in ("", None) and int(riga.get("altezza_n") or 0) >= 10
            and abs(float(riga["altezza_m"]) - hv) > SOGLIA_H):
        out.append(f"logger02, {ora}: dalla strada le camere risultano a {float(riga['altezza_m']) * 100:.0f} cm invece "
                   f"di {hv * 100:.1f}: o il logger è montato più alto/basso, o la scala della calibrazione non è ancora giusta.")
    return out


def precedente_valida(righe, sa):
    ok = [r for r in righe if r.get("esito") == "ok" and r["sessione_a"] < sa]
    return max(ok, key=lambda r: r["sessione_a"]) if ok else None


def secondi(s):
    return time.mktime(time.strptime(s, "%Y%m%d_%H%M%S"))


def coppie_sessioni():
    """(sessione A, sessione B) complete. t_a_us e' l'orologio della A dall'accensione (riparte a ogni avvio): da solo
    non basta, quindi la B deve anche avere il nome entro -1/+5 minuti da quello della A, e in comune almeno un minuto
    di t_a. Nessun file toccato negli ultimi 10 minuti e nessun .part (scarico finito)."""
    def sess(lato):                                    # solo nomi con data e ora (niente clip_boot...)
        m = (re.search(rf"clip_(\d{{8}}_\d{{6}})_{lato}_", f) for f in glob.glob(os.path.join(DIR, f"clip_*_{lato}_*_frames.csv")))
        return sorted({x.group(1) for x in m if x})
    span = {}
    for lato in "AB":
        for s in sess(lato):
            t = [a for _, a in pezzi(s, lato)]
            if t:
                span[(lato, s)] = (min(a.min() for a in t), max(a.max() for a in t))
    adesso = time.time(); out = []
    for (lato, sa), (a0, a1) in span.items():
        if lato != "A" or sa < AUTO_DA or sessione_di_calibrazione("logger02", sa):
            continue                                   # Daniele 05/12: il tabellone e' calibrazione, non un giro
        best, bo = None, 0
        for (lb, sb), (b0, b1) in span.items():
            if lb == "B" and -60 <= secondi(sb) - secondi(sa) <= 300:
                o = min(a1, b1) - max(a0, b0)
                if o > bo:
                    best, bo = sb, o
        if not best or bo < 60e6:                      # meno di un minuto in comune: niente coppia
            continue
        files = glob.glob(os.path.join(DIR, f"*{sa}*")) + glob.glob(os.path.join(DIR, f"*{best}*"))
        if any(f.endswith(".part") for f in files) or any(adesso - os.path.getmtime(f) < 600 for f in files):
            continue
        out.append((sa, best))
    return sorted(out)


def lavora(sa, sb, avviso, rifai):
    righe = storico()
    if not rifai and any(r["sessione_a"] == sa for r in righe):
        return None
    riga = misura_sessione(sa, sb)
    righe = [r for r in righe if r["sessione_a"] != sa] + [riga]
    righe.sort(key=lambda r: r["sessione_a"]); scrivi_storico(righe)
    print(json.dumps(riga, ensure_ascii=False))
    for m in avvisi(riga, precedente_valida(righe, sa)):
        print("AVVISO:", m)
        if avviso:
            subprocess.run([sys.executable, AVVISA, "info", m])
    return riga


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("sessione_a", nargs="?"); ap.add_argument("sessione_b", nargs="?")
    ap.add_argument("--auto", action="store_true"); ap.add_argument("--no-avviso", action="store_true")
    ap.add_argument("--rifai", action="store_true")
    a = ap.parse_args()
    lock = open(STORICO + ".lock", "w")
    try:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError:
        print("monitor già al lavoro: salto"); return
    if a.auto:
        fatte = {r["sessione_a"] for r in storico()}
        for sa, sb in coppie_sessioni():
            if sa not in fatte or a.rifai:
                lavora(sa, sb, not a.no_avviso, a.rifai)
    elif a.sessione_a and a.sessione_b:
        lavora(a.sessione_a, a.sessione_b, not a.no_avviso, a.rifai)
    else:
        ap.error("servono sessione_a e sessione_b, oppure --auto")


if __name__ == "__main__":
    main()
