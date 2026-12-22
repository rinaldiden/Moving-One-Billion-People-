#!/usr/bin/env python3
"""etichetta_d071.py — D071 Fase 1.1 (fronte cordolo): etichetta del CORDOLO rifatta con la STEREO FINE su tutti i giri #001 del set.
Stessa stereo di visione_passi12_20261222/passo1_etichetta.py (FoundationStereo small ONNX 576x960 sull'intero ritaglio rettificato
1152x648 a 0,833, ridotta a 512 con la media dei soli validi; fuori dalla finestra delle due camere = ignora), stessa ricetta
testa_cordoli/cordoli_geo.etichetta, con tre differenze dichiarate prima:
  - zmax 12 m (non 8): con la stereo fine a 10 m la disparita' e' ~12 px a 512, il gradino si misura ancora;
  - SENZA le classi di Asmile in uso fra i candidati (classi = 255): l'etichetta non deve favorire la rete in uso (passo 1b);
  - il maestro della camera 'left' riportato alla rif con la disparita' fine.
Fotogrammi:
  esame  = esame_d071.json (congelato in Fase 0): il riferimento del giudice;
  allena = fotogrammi della cache set_cordoli nei gruppi 'allena' di prepara_set.gruppo (mai esame, controllo, stacco, vietata), con
           il maestro (m2f) e un indizio di cordolo (>= 30 px sotto l'orizzonte di maestro 'cordolo', etichetta di bordo 1 o classe
           cordolo di Asmile in uso: solo per SCEGLIERE i fotogrammi, mai nell'etichetta), sparsi nel tempo, al massimo --per-sess.
Un lavoro pesante (22 GB, ~27 s a fotogramma, CPU): prende il lucchetto del maestro (coda_maestro/.lock) per UNA sessione alla volta
e lo lascia fra una sessione e l'altra (il fronte stop usa SAM 3); si ferma se la pressione di memoria e' >= 2.
Uscite locali (mai su git): ~/.asmile_seg_models/pi/bordo_snello/d071/lab_fine/<sess>/fNNNNNN.png, info.jsonl, occhio/*.jpg
(campione per giro da guardare a occhio: rif | etichetta fine (verde cordolo, giallo ignora) | maestro 'cordolo').
Uso: etichetta_d071.py --quali allena|esame [--per-sess 45] [--sessioni s1,s2]"""
import argparse, bisect, fcntl, json, os, subprocess, sys, time
import numpy as np, cv2
cv2.utils.logging.setLogLevel(cv2.utils.logging.LOG_LEVEL_ERROR)
QUI = os.path.dirname(os.path.abspath(__file__)); ASM = os.path.abspath(os.path.join(QUI, "..", "..", ".."))
sys.path[:0] = [os.path.join(ASM, "training", "segmentation", "visione_passi12_20261222"), os.path.join(ASM, "training", "segmentation", "testa_cordoli"),
                os.path.join(ASM, "training", "segmentation", "rete_intera_20261221"), os.path.join(ASM, "training", "perception_pipeline", "stop"),
                os.path.join(ASM, "training", "perception_pipeline")]
import passo1_etichetta as P1
import cordoli_geo as G
import cordoli_estrai as E
import prepara_set as PS
import stop_maestro as S
import tempi_video
D71 = os.path.expanduser(os.environ.get("D071_DIR", "~/.asmile_seg_models/pi/bordo_snello/d071/"))
STEREO = os.environ.get("D071_STEREO", "pieno960")   # pieno960 (= passo 1a, arena spenta: 13,9 GB) | basso736 (SCARTATA: IoU 0,83 < 0,85, accordo_736.json)
LOCK = os.path.join(ASM, "training", "perception_pipeline", "coda_maestro", ".lock")


FS736 = P1.FS.replace("576x960", "320x736")
_fs736 = None
SB_W, SB_H, SB_Y = 736, 320, 648 - 500                                     # striscia bassa del ritaglio: righe 148-648, scala 0,639


def foundation_basso(rif, alt):
    """22/12 ~08:00 (dopo la prima corsa: FS 576x960 = 30 GB di impronta con Fusion aperto -> pressione di memoria 2): stessa rete
    FoundationStereo small, modello 320x736, sulla STRISCIA BASSA del ritaglio (righe 148-648 di 648, scala 0,639: tutto il suolo,
    l'orizzonte sta a ~riga 256) invece che sull'intero ritaglio a 0,833. Uscita come P1.foundation (disparita' 288x512 in pixel a
    512 + finestra delle due camere); sopra la striscia = non valida. Prima di usarla: accordo con le etichette 576x960 del passo 1a."""
    global _fs736
    if _fs736 is None:
        import onnxruntime as ort
        so = ort.SessionOptions(); so.intra_op_num_threads = 10; so.enable_cpu_mem_arena = False; so.enable_mem_pattern = False
        _fs736 = ort.InferenceSession(FS736, so, providers=["CPUExecutionProvider"])
    pr = lambda g: np.repeat((cv2.resize(g[SB_Y:], (SB_W, SB_H), interpolation=cv2.INTER_AREA).astype(np.float32) / 255.0)[None, None], 3, 1)
    d = _fs736.run(None, {"left_image": pr(rif), "right_image": pr(alt)})[0][0, 0]
    fuori = (np.arange(SB_W)[None, :] - d < 0)
    d = np.where(fuori, 0, d).astype(np.float32) * (P1.CW / SB_W)              # pixel del ritaglio 1152
    full = np.zeros((P1.CH, P1.CW), np.float32); fu = np.zeros((P1.CH, P1.CW), np.float32)
    full[SB_Y:] = cv2.resize(d, (P1.CW, P1.CH - SB_Y), interpolation=cv2.INTER_NEAREST)
    fu[SB_Y:] = cv2.resize(fuori.astype(np.float32), (P1.CW, P1.CH - SB_Y), interpolation=cv2.INTER_NEAREST)
    win = cv2.resize(fu, (512, 288), interpolation=cv2.INTER_AREA) < 0.5
    return P1.a512(full), win


_fs960 = None


def foundation_pieno(rif, alt):
    """la stessa stereo del passo 1a (P1.foundation: FS 576x960 sull'intero ritaglio a 0,833), con l'arena di memoria di onnxruntime
    spenta: impronta 13,9 GB invece di 30 GB (misurato 22/12), stessi pesi, stessi conti."""
    global _fs960
    if _fs960 is None:
        import onnxruntime as ort
        so = ort.SessionOptions(); so.intra_op_num_threads = 10; so.enable_cpu_mem_arena = False; so.enable_mem_pattern = False
        _fs960 = ort.InferenceSession(P1.FS, so, providers=["CPUExecutionProvider"])
    P1._fs = _fs960
    return P1.foundation(rif, alt)


def filtro_muri(lab, zz, h_muro=0.45, sopra=0.6, vicino=0.3, quota=0.5):
    """22/12 ~10:40 (a occhio: nei vicoli 16/12 la base dei muri esce 'cordolo': la ricetta guarda riquadri di ~30 cm e il muro sopra il
    piede ha altezza media bassa). 2a versione (la 1a, 'muro entro 0,4 m dall'alto', toglieva anche cordoli veri: 144304 t165):
    per ogni pixel del pezzo guardo la colonna SOPRA nell'immagine fino a ~0,6 m d'altezza a quella distanza; se li' c'e' un punto
    alto 0,45-2,5 m sul piano della bici a meno di 0,3 m in orizzontale dal pixel, sopra il pezzo sale una PARETE. Pezzo con >= meta'
    dei pixel cosi' = base di un muro / oggetto alto -> ignora (255), mai 'non cordolo'. Ritorna (lab, pezzi tolti)."""
    if not (lab == 1).any():
        return lab, 0
    X, Y, Z, D = G.punti(zz); p = G.piano_bici(zz, X, Y, Z)
    if p is None:
        return lab, 0
    n, d, _ = p; H = d - (n[0] * X + n[1] * Y + n[2] * Z); f = float(zz["f"])
    alto = (D > 1.0) & (H > h_muro) & (H < 2.5)
    k, L = cv2.connectedComponents((lab == 1).astype(np.uint8), connectivity=8); tolti = 0; rng = np.random.RandomState(0)
    for c in range(1, k):
        vs, us = np.nonzero(L == c)
        if len(vs) > 200:
            sel = rng.choice(len(vs), 200, replace=False); vs, us = vs[sel], us[sel]
        muro = 0
        for v, u in zip(vs, us):
            kk = int(np.clip(f * sopra / max(Z[v, u], 0.5), 2, 80)); v0 = max(0, v - kk)
            col = slice(v0, v)
            dx = np.hypot(X[col, u] - X[v, u], Z[col, u] - Z[v, u])
            muro += int((alto[col, u] & (dx < vicino)).any())
        if muro >= quota * len(vs):
            lab[L == c] = 255; tolti += 1
    return lab, tolti


def pressione():
    try:
        return int(subprocess.run(["sysctl", "-n", "kern.memorystatus_vm_pressure_level"], capture_output=True, text=True).stdout.strip())
    except Exception:
        return 0


def scegli_allena(per_sess):
    import glob
    out = {}
    for sd in sorted(glob.glob(P1.CACHE + "session_*")):
        sess = os.path.basename(sd); cand = []
        for p in sorted(glob.glob(sd + "/f*.npz")):
            z = np.load(p); t = float(z["t_video"])
            if PS.gruppo(sess, t) != "allena" or (z["m2f"] == 255).mean() > 0.95:
                continue
            low = np.zeros((288, 512), bool); low[int(float(z["cy"])) + 3:] = True
            lc = cv2.imread(f"{P1.LABC}{sess}/{os.path.basename(p)[:-4]}.png", 0)
            if ((z["m2f"] == 3) & low).sum() >= 30 or ((z["classi"] == 46) & low).sum() >= 30 or (lc is not None and (lc == 1).sum() >= 30):
                cand.append((t, int(os.path.basename(p)[1:7])))
        if not cand:
            continue
        cand.sort(); k = min(per_sess, len(cand))
        idx = np.unique(np.round(np.linspace(0, len(cand) - 1, k)).astype(int))
        out[sess] = [dict(sessione=sess, frame=cand[i][1], t=cand[i][0], gruppo="allena") for i in idx]
        print(sess, "indizi", len(cand), "scelti", len(out[sess]), flush=True)
    return out


def occhio(sess, i, z, lab):
    rif = cv2.cvtColor(z["rif"], cv2.COLOR_GRAY2BGR)
    a = rif.copy(); a[lab == 1] = (0, 220, 0); a[lab == 255] = (0.6 * a[lab == 255] + 0.4 * np.array([0, 220, 220])).astype(np.uint8)
    b = rif.copy(); b[z["m2f"] == 3] = (220, 0, 220)
    im = np.concatenate([rif, a, b], 1)
    cv2.putText(im, f"{sess[8:]} f{i} t{float(z['t_video']):.0f}s", (5, 15), cv2.FONT_HERSHEY_SIMPLEX, 0.45, (0, 0, 255), 1)
    os.makedirs(D71 + "occhio", exist_ok=True); cv2.imwrite(f"{D71}occhio/{sess}_f{i:06d}.jpg", im, [cv2.IMWRITE_JPEG_QUALITY, 85])


def una_sessione(U, sess, rows, quali, n_occhio=6):
    sd = os.path.join(P1.LOGS, "asmile-001", sess)
    tR = tempi_video.tempi(os.path.join(sd, "frames_right.csv"))
    gia = set()
    if os.path.exists(D71 + "info.jsonl"):                                   # gia' provati (anche quelli senza piano): non si rifanno
        gia = {(x["sessione"], x["frame"]) for x in map(json.loads, open(D71 + "info.jsonl"))}
    rows = [r for r in rows if not os.path.exists(f"{D71}lab_fine/{sess}/f{r['frame']:06d}.png") and (sess, r["frame"]) not in gia]
    if not rows:
        return 0
    want = {}
    for r in rows:
        z = np.load(f"{P1.CACHE}{sess}/f{r['frame']:06d}.npz"); j = bisect.bisect_left(tR, int(z["t_ms"]))
        if j < len(tR) and tR[j] == int(z["t_ms"]):
            want[j] = (r, r["frame"])
    if not want:
        return 0
    need_l = {i for _, i in want.values()}; altre = {}
    for i, g in S.decodifica(E.video(sess, "left")):
        if i > max(need_l):
            break
        if i in need_l:
            altre[i] = cv2.remap(g, U.R["m2x"], U.R["m2y"], cv2.INTER_LINEAR)[P1.Y0:P1.Y0 + P1.CH, P1.X0:P1.X0 + P1.CW]
    fatti = 0; occ = set(sorted(want)[::max(1, len(want) // n_occhio)][:n_occhio])
    os.makedirs(f"{D71}lab_fine/{sess}", exist_ok=True)
    for j, g in S.decodifica(E.video(sess, "right")):
        if j > max(want):
            break
        if j not in want:
            continue
        r, i = want[j]
        if i not in altre:
            continue
        while pressione() >= 2:
            print("pressione di memoria >= 2: aspetto 60 s", flush=True); time.sleep(60)
        rif = cv2.remap(g, U.R["m1x"], U.R["m1y"], cv2.INTER_LINEAR)[P1.Y0:P1.Y0 + P1.CH, P1.X0:P1.X0 + P1.CW]; alt = altre.pop(i)
        z = dict(np.load(f"{P1.CACHE}{sess}/f{i:06d}.npz"))
        chk = float(np.corrcoef(cv2.resize(rif, (512, 288), interpolation=cv2.INTER_AREA).ravel().astype(np.float32), z["rif"].ravel().astype(np.float32))[0, 1])
        Dnet = cv2.resize(z["disp"], (512, 288), interpolation=cv2.INTER_LINEAR)
        Df, win = (foundation_basso(rif, alt) if STEREO == "basso736" else foundation_pieno(rif, alt))
        zz = dict(z); zz["disp"] = Df; zz["classi"] = np.full_like(z["classi"], 255)
        cn = os.path.join(P1.SEG, sess, "cn_left", f"f{i:06d}.npz")
        if os.path.exists(cn):
            zz["m2f"] = P1.m2f_da(U, np.load(cn, allow_pickle=True)["lab"], np.where(Df > 0, Df, Dnet))
        lab, info = G.etichetta(zz, zmax=12.0)
        rec = dict(sessione=sess, frame=i, t=r["t"], quali=quali, corr_rif=round(chk, 4), piano=lab is not None)
        if lab is not None and chk >= 0.99:
            lab = lab.copy(); lab[~win] = 255
            np.savez_compressed(f"{D71}lab_fine/{sess}/f{i:06d}_disp.npz", disp=Df.astype(np.float16), win=win)
            lab, nm = filtro_muri(lab, zz); rec["muri_tolti"] = nm
            cv2.imwrite(f"{D71}lab_fine/{sess}/f{i:06d}.png", lab)
            Z = info.get("pezzi", [])
            rec.update(px_cordolo=int((lab == 1).sum()), px_zero=int((lab == 0).sum()), pezzi=[p for p in Z if p["ok"]],
                       oltre8=sum(1 for p in Z if p["ok"] and p["z"] > 8))
            if j in occ:
                occhio(sess, i, z, lab)
        with open(D71 + "info.jsonl", "a") as f:
            f.write(json.dumps(rec) + "\n")
        fatti += 1
    return fatti


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--quali", choices=["allena", "allena2", "esame"], required=True)
    ap.add_argument("--per-sess", type=int, default=45); ap.add_argument("--max-per-sess", type=int, default=0); ap.add_argument("--sessioni", default="")
    a = ap.parse_args()
    os.nice(5); cv2.setNumThreads(4); os.makedirs(D71, exist_ok=True)
    if a.quali == "esame":
        per = {}
        po = os.path.join(QUI, "esame_occhio.json"); esc = set(json.load(open(po))["esclusi"]) if os.path.exists(po) else set()
        for r in json.load(open(os.path.join(QUI, "esame_d071.json"))):
            if r["gruppo"] not in esc:
                per.setdefault(r["sessione"], []).append(r)
        if a.max_per_sess:
            per = {k: sorted(v, key=lambda r: r["t"])[:a.max_per_sess] for k, v in per.items()}
    elif a.quali == "allena2":                                               # 22/12: giri tenuti a occhio, fotogrammi in piu' (mai gli stessi)
        sj = D71 + os.environ.get("D071_LISTA", "scelti_allena2.json")
        if not os.path.exists(sj):
            import glob as _g
            gia = {(r["sessione"], r["frame"]) for q in _g.glob(D71 + "scelti_allena*.json") for v in json.load(open(q)).values() for r in v}
            tutti = scegli_allena(10 ** 6); per = {}
            for sess in a.sessioni.split(","):
                cand = [r for r in tutti.get(sess, []) if (sess, r["frame"]) not in gia]
                idx = np.unique(np.round(np.linspace(0, len(cand) - 1, min(a.per_sess, len(cand)))).astype(int)) if cand else []
                per[sess] = [cand[i] for i in idx]
            json.dump(per, open(sj, "w"), indent=0)
        per = json.load(open(sj))
    else:
        sj = D71 + "scelti_allena.json"
        if not os.path.exists(sj):
            json.dump(scegli_allena(a.per_sess), open(sj, "w"), indent=0)
        per = json.load(open(sj))
    if a.sessioni and a.quali != "allena2":
        per = {k: v for k, v in per.items() if k in a.sessioni.split(",")}
    if a.quali != "esame" and os.path.exists(D71 + "occhio_note.json"):     # giri scartati o saltati a occhio: niente stereo
        no = {k for k, v in json.load(open(D71 + "occhio_note.json")).items() if v.startswith(("SCARTATA", "NON etichettata"))}
        per = {k: v for k, v in per.items() if k not in no}
    U = S.Unita("asmile-001", P1.CALIB); t0 = time.time(); tot = 0
    for sess, rows in per.items():
        lk = open(LOCK, "w"); print(f"{sess}: aspetto il lucchetto del maestro", flush=True); fcntl.flock(lk, fcntl.LOCK_EX)
        try:
            n = una_sessione(U, sess, rows, a.quali)
        finally:
            fcntl.flock(lk, fcntl.LOCK_UN); lk.close()
        tot += n; print(f"{sess}: {n} fotogrammi, totale {tot}, {round(time.time() - t0)} s", flush=True)
        time.sleep(20)                                                        # lascia passare chi aspetta il lucchetto (SAM 3)
    print("FINITO", a.quali, tot, round(time.time() - t0), "s", flush=True)


if __name__ == "__main__":
    main()
