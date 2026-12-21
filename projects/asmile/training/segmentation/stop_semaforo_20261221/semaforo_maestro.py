#!/usr/bin/env python3
"""semaforo_maestro.py — il MAESTRO etichetta QUALE lampada del semaforo e' accesa sui video di #001 (D063, Daniele 21/12 sera:
«riconoscere la luce del semaforo»). Comparto 1 (vista). Niente Pi, niente guida.

Le camere OV9281 sono MONO: niente colore. Si guarda QUALE lampada e' accesa (alto = rosso, centro = giallo, basso = verde) dalla
posizione e dalla luminosita' dentro il corpo del semaforo, confermata da:
  1. CORPO: riquadro 'traffic light' di SAM 3 del maestro (objects_left.csv, camera *_left, 1 Hz), verticale (alto/largo 1,6-4,5).
  2. LAMPADA: la macchia chiara tonda piu' grande dentro il corpo scuro, al centro in orizzontale; la sua altezza nel corpo dice
     quale (le tre fasce fisse non vanno: da lontano la lampada accesa "sbava" su due fasce). Vedi lampada().
  3. STEREO (le due camere, mai una sola): stesso riquadro cercato sulla riga rettificata della camera di Asmile (*_right) ->
     disparita' -> distanza; altezza da terra (camera a 0,828 m, beccheggio del montaggio) 1,5-7 m, corpo alto 0,45-1,4 m, come
     mediana delle misure buone del semaforo (un fotogramma col corpo al bordo dell'immagine non si misura).
  4. TEMPO: per semaforo (riquadri vicini entro 3 s) lo stato e' tenuto se uguale in >= 2 fotogrammi di fila; i cambi plausibili
     sono rosso->verde, verde->giallo, giallo->rosso (mai verde->rosso senza giallo in meno di 1 s).
Uscite locali (mai su git): ~/.asmile_seg_models/pi/bordo_snello/semaforo/<sessione>.jsonl (una riga per riquadro) e crops/.
Uso:  semaforo_maestro.py [sessione ...]       (senza argomenti: tutte le sessioni con 'traffic light' e video)
      semaforo_maestro.py riassunto             (eventi per sessione e stati: quanti semafori veri ci sono)
      semaforo_maestro.py guida <sessione>      (st['semaforo'] per il rigioco della guida in ombra, D063/D069)
      semaforo_maestro.py banco                 (banco fisso: crop guardati a occhio, lampada giusta / stato inventato)
"""
import csv, glob, json, os, subprocess, sys
import numpy as np, cv2

QUI = os.path.dirname(os.path.abspath(__file__)); ASM = os.path.abspath(os.path.join(QUI, "..", "..", ".."))
sys.path[:0] = [os.path.join(ASM, "training", "perception_pipeline"), os.path.join(ASM, "training", "perception_pipeline", "stop")]
import tempi_video  # noqa: E402
LOGS = os.path.join(ASM, "asmile-loggers"); SEG = os.path.join(LOGS, "_seg_auto")
OUT = os.path.expanduser("~/.asmile_seg_models/pi/bordo_snello/semaforo/")
W, H = 1280, 800
STATI = ("rosso", "giallo", "verde")                 # fascia alta, centrale, bassa


def video(sess, lato):
    for p in (os.path.join(LOGS, "asmile-001", f"{sess}_{lato}.h264"), os.path.join(LOGS, "asmile-001", sess, f"video_{lato}.h264")):
        if os.path.exists(p):
            return p
    return None


def fotogrammi(path, indici):
    """decodifica in serie (1 thread, nice) e restituisce {indice: immagine 800x1280} solo per gli indici voluti."""
    voglio = set(indici); out = {}; fine = max(voglio) if voglio else -1
    pr = subprocess.Popen(["nice", "-n", "10", "ffmpeg", "-nostdin", "-v", "error", "-threads", "1", "-f", "h264", "-i", path,
                           "-fps_mode", "passthrough", "-f", "rawvideo", "-pix_fmt", "gray", "-"], stdout=subprocess.PIPE, bufsize=W * H * 2)
    i = 0
    while i <= fine:
        b = pr.stdout.read(W * H)
        if len(b) < W * H:
            break
        if i in voglio:
            out[i] = np.frombuffer(b, np.uint8).reshape(H, W).copy()
        i += 1
    pr.kill()
    return out


class Geo:
    """rettifica a piena risoluzione dell'unita' (calib PER UNITA', mai fallback): rif = *_right (m1), altra = *_left (m2)."""
    def __init__(self):
        import stop_maestro as S
        U = S.Unita("asmile-001", os.path.join(ASM, "logger", "depth", "calib_asmile-001.json")); R = U.R
        self.m1 = (R["m1x"].astype(np.float32), R["m1y"].astype(np.float32)); self.m2 = (R["m2x"].astype(np.float32), R["m2y"].astype(np.float32))
        self.f = float(R["focal_px"]); self.B = float(R["baseline_m"]); self.cy = float(R["P1"][1, 2])
        self.h0, self.pitch = U.h0, U.pitch0
        # inversa grezza->rettificata della camera 'altra' (per portare il riquadro del maestro): griglia ogni 4 px
        g = np.stack([self.m2[0][::4, ::4].ravel(), self.m2[1][::4, ::4].ravel()], 1)
        self._g = g; self._gy, self._gx = np.mgrid[0:H:4, 0:W:4]; self._gy = self._gy.ravel(); self._gx = self._gx.ravel()

    def a_rett_altra(self, x, y):
        k = int(np.argmin((self._g[:, 0] - x) ** 2 + (self._g[:, 1] - y) ** 2)); return float(self._gx[k]), float(self._gy[k])

    def rett(self, img, chi):
        m = self.m1 if chi == "rif" else self.m2
        return cv2.remap(img, m[0], m[1], cv2.INTER_LINEAR)


def lampada(crop):
    """crop del corpo (grezzo, camera left): stato dalla POSIZIONE della lampada accesa nel corpo. Lampada = la macchia chiara piu'
    grande (>= mediana del corpo + 60 e >= 140), tonda (riempie >= 45% del suo riquadro, larga/alta 0,5-2), non al bordo del
    riquadro (15-90% della larghezza), il corpo scuro (mediana <= 110) e scura la sua colonna sopra/sotto (le lampade spente). Posizione verticale
    del centro nel riquadro: < 0,40 alto = rosso, 0,40-0,60 centro = giallo, > 0,60 basso = verde.
    Ritorna (stato|None, misure, perche)."""
    h, w = crop.shape
    if h < 16 or w < 6:
        return None, None, "troppo piccolo"
    base = float(np.median(crop))
    if base > 110:
        return None, dict(base=round(base)), "corpo non scuro (non un semaforo visto davanti)"
    soglia = max(base + 60, 140)
    n, lab, st, cen = cv2.connectedComponentsWithStats((crop >= soglia).astype(np.uint8), 8)
    if n <= 1:
        return None, dict(base=round(base)), "nessuna lampada accesa (spento, di spalle o di lato)"
    k = 1 + int(np.argmax(st[1:, cv2.CC_STAT_AREA])); x, y, bw, bh, area = st[k]
    cx, cy = cen[k]
    mis = dict(base=round(base), area=int(area), riempie=round(area / max(bw * bh, 1), 2), forma=round(bw / max(bh, 1), 2),
               px=round(cx / w, 2), py=round(cy / h, 2), r_rel=round(max(bw, bh) / w, 2))
    if area < 6:
        return None, mis, "lampada troppo piccola"
    if mis["riempie"] < 0.45 or not 0.5 <= mis["forma"] <= 2.0:
        return None, mis, "macchia chiara non tonda (riflesso o cielo)"
    if not 0.15 <= mis["px"] <= 0.90:                   # il riquadro di SAM 3 prende spesso la tabella o il palo da un lato
        return None, mis, "macchia al bordo del riquadro (semaforo di lato o lampada di un altro)"
    # la lampada sta DENTRO il corpo: nella sua colonna, sopra e sotto di lei (le altre due lampade spente) e' scuro
    col = crop[:, max(0, x):x + bw]; fuori = np.ones(h, bool); fuori[max(0, y - 1):y + bh + 1] = False
    mis["colonna"] = round(float(np.median(col[fuori]))) if fuori.sum() >= 3 else None
    if mis["colonna"] is None or mis["colonna"] > 90:
        return None, mis, "intorno alla macchia non c'e' il corpo scuro del semaforo"
    seconde = sorted(st[1:, cv2.CC_STAT_AREA])[-2] if n > 2 else 0
    if seconde > 0.6 * area:
        return None, mis, "due lampade accese uguali (dubbio)"
    py = mis["py"]
    return ("rosso" if py < 0.40 else "giallo" if py <= 0.60 else "verde"), mis, "una lampada accesa"


def stereo(G, rif_r, alt_r, box):
    """riquadro del maestro (camera left grezza) -> rettificata 'altra' -> stessa riga nella 'rif': disparita' (NCC) -> Z, altezza."""
    x1, y1, x2, y2 = box
    ax1, ay1 = G.a_rett_altra(x1, y1); ax2, ay2 = G.a_rett_altra(x2, y2)
    ax1, ax2, ay1, ay2 = int(min(ax1, ax2)), int(max(ax1, ax2)), int(min(ay1, ay2)), int(max(ay1, ay2))
    m = 6; ax1, ay1, ax2, ay2 = max(0, ax1 - m), max(0, ay1 - m), min(W - 1, ax2 + m), min(H - 1, ay2 + m)
    if ax2 - ax1 < 8 or ay2 - ay1 < 12:
        return None
    t = alt_r[ay1:ay2, ax1:ax2]
    if t.std() < 8:
        return None
    s0, s1 = ax1 + 1, min(W, ax2 + 160)                                        # rif = fisicamente a sinistra: x_rif = x_altra + d
    striscia = rif_r[ay1:ay2, s0 - 0:s1]
    if striscia.shape[1] < t.shape[1] + 2:
        return None
    r = cv2.matchTemplate(striscia, t, cv2.TM_CCOEFF_NORMED)[0]
    k = int(np.argmax(r)); d = (s0 + k) - ax1
    if r[k] < 0.6 or d < 1:
        return dict(ncc=round(float(r[k]), 2), d=d, ok=False)
    Z = G.f * G.B / d
    vc = (ay1 + ay2) / 2 - G.cy
    y_giu = vc * Z / G.f
    alto = G.h0 - (y_giu * np.cos(G.pitch) - Z * np.sin(G.pitch))
    corpo = (ay2 - ay1 - 2 * m) * Z / G.f
    return dict(ncc=round(float(r[k]), 2), d=int(d), z=round(float(Z), 1), altezza=round(float(alto), 2), corpo_m=round(float(corpo), 2),
                ok=bool(1.8 <= alto <= 7.0 and 0.45 <= corpo <= 1.4 and 3 <= Z <= 60))


def sessioni():
    out = []
    for f in sorted(glob.glob(os.path.join(SEG, "session_*", "objects_left.csv"))):
        s = f.split(os.sep)[-2]
        if video(s, "left") and video(s, "right") and os.path.exists(os.path.join(LOGS, "asmile-001", s, "frames_left.csv")):
            if any(r["classe"] == "traffic light" for r in csv.DictReader(open(f))):
                out.append(s)
    return out


def fai(sess, G):
    R = [r for r in csv.DictReader(open(os.path.join(SEG, sess, "objects_left.csv"))) if r["classe"] == "traffic light"]
    tL = tempi_video.tempi(os.path.join(LOGS, "asmile-001", sess, "frames_left.csv"))
    tR = tempi_video.tempi(os.path.join(LOGS, "asmile-001", sess, "frames_right.csv"))
    t0 = tR[0] if tR else 0
    iL = sorted({int(r["frame"]) for r in R})
    iR = {}
    for i in iL:
        if i >= len(tL):
            continue
        j = int(np.argmin(np.abs(np.asarray(tR) - tL[i])))
        if abs(tR[j] - tL[i]) <= 40:
            iR[i] = j
    FL = fotogrammi(video(sess, "left"), iL); FR = fotogrammi(video(sess, "right"), list(iR.values()))
    os.makedirs(os.path.join(OUT, "crops", sess), exist_ok=True)
    righe = []
    for r in R:
        i = int(r["frame"])
        if i not in FL:
            continue
        x1, y1, x2, y2 = [int(float(r[k])) for k in ("x1", "y1", "x2", "y2")]
        x1, y1, x2, y2 = max(0, x1), max(0, y1), min(W, x2), min(H, y2)
        w, h = x2 - x1, y2 - y1
        riga = dict(sessione=sess, frame=i, t_ms=int(r["t_ms"]), t_s=round((int(r["t_ms"]) - t0) / 1000, 1), box=[x1, y1, x2, y2],
                    conf=float(r["conf"]), forma_ok=bool(w > 0 and 1.6 <= h / max(w, 1) <= 4.5 and h >= 16))
        crop = FL[i][y1:y2, x1:x2]
        riga["stato"], riga["contrasti"], riga["perche"] = lampada(crop) if riga["forma_ok"] else (None, None, "forma non da semaforo verticale")
        if i in iR and iR[i] in FR:
            riga["stereo"] = stereo(G, G.rett(FR[iR[i]], "rif"), G.rett(FL[i], "altra"), (x1, y1, x2, y2))
        else:
            riga["stereo"] = None
        k = f"{i:06d}_{x1}_{y1}"
        m = max(w, h) // 3 + 4
        cv2.imwrite(os.path.join(OUT, "crops", sess, k + ".png"), FL[i][max(0, y1 - m):y2 + m, max(0, x1 - m):x2 + m])
        riga["crop"] = f"crops/{sess}/{k}.png"
        righe.append(riga)
    # TEMPO: tracce (riquadri vicini entro 3 s) e stato tenuto se uguale in >= 2 fotogrammi di fila
    righe.sort(key=lambda r: r["t_ms"]); tracce = []
    for r in righe:
        cx, cy = (r["box"][0] + r["box"][2]) / 2, (r["box"][1] + r["box"][3]) / 2
        best = None
        for tr in tracce:
            u = tr[-1]
            if 0 < r["t_ms"] - u["t_ms"] <= 3000:
                ux, uy = (u["box"][0] + u["box"][2]) / 2, (u["box"][1] + u["box"][3]) / 2
                dd = abs(cx - ux) + abs(cy - uy)
                if dd < 160 and (best is None or dd < best[0]):
                    best = (dd, tr)
        (best[1] if best else tracce.append([]) or tracce[-1]).append(r)
    for n, tr in enumerate(tracce):
        # stereo per SEMAFORO: la mediana delle misure buone della traccia (un fotogramma col corpo al bordo non si misura)
        buone = [x["stereo"] for x in tr if x["stereo"] and x["stereo"].get("ncc", 0) >= 0.6 and "altezza" in x["stereo"]]
        alt = float(np.median([b["altezza"] for b in buone])) if buone else None
        corpo = float(np.median([b["corpo_m"] for b in buone])) if buone else None
        st_ok = bool(buone and 1.5 <= alt <= 7.0 and 0.45 <= corpo <= 1.4)
        for k, r in enumerate(tr):
            r["traccia"] = n
            r["stereo_traccia"] = dict(n=len(buone), altezza=alt and round(alt, 2), corpo_m=corpo and round(corpo, 2), ok=st_ok)
            vicini = [x["stato"] for x in tr[max(0, k - 1):k + 2] if x is not r]
            r["tenuto"] = bool(r["stato"] and r["stato"] in vicini)
            r["confermato"] = bool(r["tenuto"] and st_ok)
    os.makedirs(OUT, exist_ok=True)
    with open(os.path.join(OUT, sess + ".jsonl"), "w") as f:
        for r in righe:
            f.write(json.dumps(r) + "\n")
    return righe


def riassunto():
    tot = dict(riquadri=0, forma=0, stato=0, stereo=0, confermati=0)
    per = {}
    for p in sorted(glob.glob(os.path.join(OUT, "session_*.jsonl"))):
        R = [json.loads(l) for l in open(p)]; s = os.path.basename(p)[:-6]
        tr = {}
        for r in R:
            tr.setdefault(r["traccia"], []).append(r)
        semafori = {k: v for k, v in tr.items() if any(x["confermato"] for x in v)}
        stati = {}
        for v in semafori.values():
            for x in v:
                if x["confermato"]:
                    stati[x["stato"]] = stati.get(x["stato"], 0) + 1
        per[s] = dict(riquadri=len(R), tracce=len(tr), semafori_confermati=len(semafori), fotogrammi_confermati=stati,
                      quando=[(min(x["t_s"] for x in v), max(x["t_s"] for x in v)) for v in semafori.values()])
        tot["riquadri"] += len(R); tot["forma"] += sum(r["forma_ok"] for r in R); tot["stato"] += sum(bool(r["stato"]) for r in R)
        tot["stereo"] += sum(bool(r["stereo"] and r["stereo"].get("ok")) for r in R); tot["confermati"] += sum(r["confermato"] for r in R)
    tot["semafori_confermati"] = sum(v["semafori_confermati"] for v in per.values())
    json.dump(dict(totale=tot, sessioni=per), open(os.path.join(OUT, "riassunto.json"), "w"), indent=1)
    print(json.dumps(tot)); [print(k, json.dumps(v)) for k, v in per.items() if v["riquadri"]]


# ------------------------------------------------------------------------------------------------ uscita per la GUIDA (D063/D069)
class StatoPerGuida:
    """stato della lampada nel formato della regola in ombra della guida (training/virtuale/guida_v1212.semaforo):
    st['semaforo'] = dict(stato 'rosso'|'giallo'|'verde', d_linea m|None, conferme n, d_semaforo_m, t). Una istanza per semaforo
    seguito. A bordo: crop a PIENA risoluzione del riquadro 'traffic light' della segmentazione (camera di Asmile) + distanza dalla
    stereo; costo ~0,06 ms. 'conferme' = fotogrammi di fila con lo stesso stato (la regola chiede >= 2). Lo stato si dimentica
    dopo 'ricorda_s' senza vederlo: da fermi alla linea il semaforo vicino esce dall'inquadratura (10:03 756-829 s), per questo la
    guida ricorda (SEM_RICORDA_S) e il passaggio rosso -> verde da fermi va preso dal semaforo lontano o dal movimento delle auto."""
    def __init__(self, ricorda_s=12.0):
        self.ricorda_s = ricorda_s; self.ult = None

    def aggiorna(self, t, crop=None, d_semaforo_m=None, d_linea=None):
        st = lampada(crop)[0] if crop is not None else None
        if st is None:
            if self.ult and t - self.ult["t"] <= self.ricorda_s:
                return dict(self.ult, visto=False)
            return None
        n = self.ult["conferme"] + 1 if self.ult and self.ult["stato"] == st and t - self.ult["t"] <= 2.0 else 1
        self.ult = dict(stato=st, conferme=n, d_semaforo_m=d_semaforo_m, d_linea=d_linea, t=t, visto=True)
        return self.ult


def per_guida(sess):
    """rigioco: per ogni riquadro CONFERMATO dal maestro (lampada + tempo + due camere) la riga st['semaforo'] col t_ms, e d_linea
    dalla linea di stop confermata dal maestro dello stop nello stesso momento (se c'e'). -> OUT/<sess>_guida.jsonl"""
    R = [json.loads(l) for l in open(os.path.join(OUT, sess + ".jsonl"))]
    ev = os.path.expanduser(f"~/.asmile_seg_models/pi/bordo_snello/set_stop/asmile-001/{sess}/eventi.json")
    linee = []
    if os.path.exists(ev):
        for e in json.load(open(ev)).get("eventi", []):
            if e["tipo"] == "linea" and e["esito"] == "positivo":
                linee += [(f["t"], f["z"]) for f in e["f"]]
    out = []
    for r in sorted((r for r in R if r["confermato"]), key=lambda r: r["t_ms"]):
        t = r["t_ms"] / 1000.0
        dl = min(linee, key=lambda x: abs(x[0] - t)) if linee else None
        out.append(dict(t_ms=r["t_ms"], t_s=r["t_s"], semaforo=dict(stato=r["stato"], conferme=2, d_linea=(dl[1] if dl and abs(dl[0] - t) <= 1.0 else None),
                                                                    d_semaforo_m=(r["stereo"] or {}).get("z"))))
    with open(os.path.join(OUT, sess + "_guida.jsonl"), "w") as f:
        for o in out:
            f.write(json.dumps(o) + "\n")
    print(sess, len(out), "righe per la guida in ombra")
    return out


# BANCO FISSO del semaforo (21/12): riquadri guardati a occhio dall'agente sui crop (verita' provvisoria finche' non la vede Daniele).
# rosso = le 14 lampade alte accese confermate della 10:03 (incrocio Mazzini/Pedrotti/Viale Italia, 738-750 s); None = riquadri a
# cui il solo controllo della lampada dava uno stato ma non c'e' un semaforo acceso leggibile (finestre, sole, sfocati, di lato).
INCERTI = {("session_20261207_165941", 2070), ("session_20261207_165941", 2490)}


def banco_scrivi():
    righe = []
    for p in sorted(glob.glob(os.path.join(OUT, "session_*.jsonl"))):
        for l in open(p):
            r = json.loads(l)
            if (r["sessione"], r["frame"]) in INCERTI or not r["stato"]:
                continue
            righe.append(dict(sessione=r["sessione"], frame=r["frame"], box=r["box"], crop=r["crop"],
                              atteso=r["stato"] if r["confermato"] else None))
    json.dump(righe, open(os.path.join(OUT, "banco_semaforo.json"), "w"), indent=0)
    print("banco:", len(righe), "riquadri,", sum(1 for r in righe if r["atteso"]), "con lampada")


def banco_misura():
    """lampada() sui crop del banco: stato giusto sui positivi; stato inventato sui negativi (prima del filtro tempo+stereo)."""
    B = json.load(open(os.path.join(OUT, "banco_semaforo.json"))); ok = inv = 0
    for r in B:
        c = cv2.imread(os.path.join(OUT, r["crop"]), 0); x1, y1, x2, y2 = r["box"]; h, w = c.shape
        m = (c.shape[0] - (y2 - y1)) // 2; mx = (c.shape[1] - (x2 - x1)) // 2
        st = lampada(c[max(0, m):h - m if m else h, max(0, mx):w - mx if mx else w])[0]
        if r["atteso"]:
            ok += st == r["atteso"]
        else:
            inv += st is not None
    n1 = sum(1 for r in B if r["atteso"]); n0 = len(B) - n1
    print(f"banco semaforo: lampada giusta {ok}/{n1}; stato inventato (senza tempo e stereo) {inv}/{n0}")
    return ok, n1, inv, n0


if __name__ == "__main__":
    if sys.argv[1:2] == ["riassunto"]:
        riassunto(); sys.exit()
    if sys.argv[1:2] == ["guida"]:
        for s_ in sys.argv[2:]:
            per_guida(s_)
        sys.exit()
    if sys.argv[1:2] == ["banco"]:
        if not os.path.exists(os.path.join(OUT, "banco_semaforo.json")):
            banco_scrivi()
        banco_misura(); sys.exit()
    G = Geo()
    for s in (sys.argv[1:] or sessioni()):
        R = fai(s, G)
        print(s, len(R), "riquadri,", sum(r["confermato"] for r in R), "confermati", flush=True)
    riassunto()
