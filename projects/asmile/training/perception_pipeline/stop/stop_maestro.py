#!/usr/bin/env python3
"""stop_maestro.py — il MAESTRO riconosce gli STOP da solo su ogni video nuovo (Daniele 14/12: «troviamo il modo di migliorare sugli
stop, molto importante. Tra poco arrivano tanti video dai logger: tu maestro devi fare tutto da solo»).

Perche': SAM 3 da solo sbaglia gli stop (scritta STOP a terra presa per freccia/segnaletica, zebrature prese per linea di stop,
linee consumate scartate: agents/ricerche/bordo_snello/stop_mirato_20261214.md). Qui l'etichetta dello stop NON viene da un solo
modello: i candidati (Asmile in uso, la testa stop, SAM 3 dove c'e') vengono confermati o smentiti da CONTROLLI INDIPENDENTI.

  1. GEOMETRIA dalle DUE camere (regola: distanza sempre dalla coppia stereo): piano della strada dalla disparita' della stereo di
     Asmile (o SGBM per le unita' senza rete), vernice bianca proiettata sul piano (vista dall'alto, x laterale / z avanti):
       linea di stop = striscia piena TRASVERSALE alla direzione di marcia (< 25 gradi), spessa 0,2-0,75 m, lunga >= 1 m
                       (attraversa la corsia); strisce oblique ripetute (zebrature) o lungo la marcia ripetute (pedonali) = NO;
       scritta STOP  = 3-5 lettere allungate lungo la marcia (1-2,8 m), affiancate, prima della linea (modello di forma, niente OCR:
                       sulle camere mono una freccia e' UNA sola macchia, la parola sono 4);
       cartello      = ottagono (forma: 8 lati, pieno 0,83 del riquadro, regolare), con distanza stereo -> diametro fisico 0,4-1,1 m e
                       centro 0,9-3,3 m sopra il piano strada (le camere di #001 sono mono: niente rosso, forma + misura).
  2. TEMPO: la linea si avvicina coerente col moto (z che scende di v*dt dalla ruota; senza ruota: monotona) per >= 2 fotogrammi.
  3. PROVE ESTERNE: GPS (#001) contro OpenStreetMap scaricato una volta (osm_stop_tirano.json: segnali stop/precedenza e incroci);
     comportamento di Daniele (rallenta sotto 1,5 m/s o frena nei 6 s dopo, a meno di ~2 s dalla linea).

Decisione per EVENTO (una linea/cartello seguito nel tempo):
  POSITIVO  = geometria in >= 2 fotogrammi + tempo coerente + almeno 2 prove fra (scritta STOP, rete/SAM 3 d'accordo, OSM, Daniele
              rallenta/si ferma); il cartello: ottagono misurato in >= 2 fotogrammi + 1 prova.
  NEGATIVO DIFFICILE = un candidato della rete (in uso / testa / SAM 3) vede stop davanti ma la geometria dice NO (niente striscia
              trasversale, o zebratura/pedonali/frecce) E le prove esterne non lo sostengono (nessuna fermata, lontano da incroci).
  DUBBIO    = le prove non sono d'accordo (geometria si' ma nessuna prova; o geometria no ma Daniele si ferma a un incrocio):
              vanno nella coda casi dubbi RAGGRUPPATI per sessione (uno per sessione, max 6 eventi), con video.

Uscite (locali, mai su git): ~/.asmile_seg_models/pi/bordo_snello/set_stop/<unita>/<sessione>/
  img/<t>.png (ingresso del Pi 288x512), lab/<t>.png (1 = stop, 0 = non stop, 255 = ignora), eventi.json, e una riga per fotogramma
  in set_stop/indice.jsonl con la PROVENIENZA (unita', sessione, t, evento, prove, perche'). Su git solo il codice e i riassunti.
Uso:  stop_maestro.py sessione <unita> <percorso> [--hz 2] [--finestre a-b,c-d]   (#001: cartella sessione; logger02: prefisso clip)
      stop_maestro.py nuove        (tutte le sessioni non ancora fatte: lo chiama maestro_logger.py dopo la segmentazione)
"""
import bisect, csv, glob, hashlib, json, math, os, subprocess, sys, time
import numpy as np, cv2

QUI = os.path.dirname(os.path.abspath(__file__))
ASM = os.path.abspath(os.path.join(QUI, "..", "..", ".."))
LOGS = os.path.join(ASM, "asmile-loggers")
MOD = os.path.expanduser("~/.asmile_seg_models/pi/")
SEG_IN_USO = MOD + "bordo_snello/chirurgia/asmile_seg_ddrnet23slim_r4_512x288_61cl_s4m_s0_int8_nhwc_rs.onnx"
TESTA = MOD + "bordo_snello/testa_stop/asmile_seg_s4m_s0_int8_nhwc_rs_testastop_tutti.onnx"
STEREO = MOD + "asmile_piccolino_stereo_fine4_v3d.onnx"
SET = os.environ.get("STOP_SET", MOD + "bordo_snello/set_stop/")
OSM = os.path.join(QUI, "osm_stop_tirano.json")
THREADS = int(os.environ.get("STOP_THREADS", "2"))           # 14/12: il rigioco della v1.2.5 gira insieme -> pochi thread
W512, H512, CW, CH, CY0 = 512, 288, 1152, 648, 152
SC = W512 / CW
STRADA = {30, 32, 33, 40, 43, 44, 52, 53, 54}                 # classi sul piano strada (vernice compresa)
NON_PIANO = {0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 15, 16, 17, 18, 19, 22, 23, 24, 25, 26, 37, 39, 41, 42, 47, 48, 49, 50, 51, 55, 56, 57, 58, 59, 60}
# corridoio davanti (stesso trapezio di testa_stop_valuta: "stop falso davanti")
COR = np.zeros((H512, W512), np.uint8); cv2.fillPoly(COR, [np.array([[96, 287], [416, 287], [296, 150], [216, 150]], np.int32)], 1); COR = COR > 0
# vista dall'alto: x -4..4 m (2 cm), z 1,2..16 m (4 cm)
BX0, BX1, BZ0, BZ1, DX, DZ = -4.0, 4.0, 1.2, 16.0, 0.02, 0.04
NBX, NBZ = int((BX1 - BX0) / DX), int((BZ1 - BZ0) / DZ)


def ort_sess(p, th=THREADS):
    import onnxruntime as ort
    so = ort.SessionOptions(); so.intra_op_num_threads = th; so.inter_op_num_threads = 1
    so.add_session_config_entry("session.intra_op.allow_spinning", "0")
    return ort.InferenceSession(p, so, providers=["CPUExecutionProvider"])


# ------------------------------------------------------------------------------------------------ unita' e video
class Unita:
    """geometria per unita' (calib PER UNITA', mai fallback): ingresso 512x288 come a bordo, f/cx/cy a 512, f*B."""
    def __init__(self, unita, calib_path):
        sys.path[:0] = [os.path.join(ASM, "logger", "depth"), os.path.join(ASM, "pi", "autonomous")]
        from stereo_common import Calib
        from asmile.ingresso import Ingresso
        c = Calib.load(calib_path); R = c.rectify()
        n = float(np.linalg.norm(c.T)); B = n / (1000.0 if n > 10 else 1.0)
        self.unita, self.R, self.ing = unita, R, Ingresso(R)
        self.f = R["focal_px"] * SC; self.cx = (R["P1"][0, 2] - (1280 - CW) // 2) * SC; self.cy = (R["P1"][1, 2] - CY0) * SC
        self.fB = self.f * B
        mp = os.path.join(ASM, "config", "montaggio_camera_001.json") if unita == "asmile-001" else None
        m = json.load(open(mp)) if mp and os.path.exists(mp) else {}
        self.h0 = float(m.get("altezza_m", 0.828 if unita == "asmile-001" else 0.712)); self.pitch0 = math.radians(float(m.get("pitch_deg", 0.0)))


sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import tempi_video  # noqa: E402


def leggi_frames(p):
    out = []
    for r in csv.DictReader(open(p)):
        t = r.get("t_ms") or (str(int(r["t_us"]) // 1000) if r.get("t_us") else None)
        if t:
            out.append(int(t))
    return out


def decodifica(path, w=1280, h=800):
    pr = subprocess.Popen(["nice", "-n", "10", "ffmpeg", "-nostdin", "-v", "error", "-threads", "1", "-f", "h264", "-i", path,
                           "-fps_mode", "passthrough", "-f", "rawvideo", "-pix_fmt", "gray", "-"], stdout=subprocess.PIPE, bufsize=w * h * 2)
    i = 0
    while True:
        b = pr.stdout.read(w * h)
        if len(b) < w * h:
            break
        yield i, np.frombuffer(b, np.uint8).reshape(h, w)
        i += 1
    pr.kill()


def coppie_001(sd, pezzo="", hz=2.0, finestre=None, indici=None):
    """#001: camera di Asmile = *_right.h264 (fisicamente sinistra) = 'rif'; *_left = 'altra'. Coppie per t_ms piu' vicino."""
    pre = (pezzo + "_") if pezzo else ""
    vr = os.path.join(sd, f"{pre}right.h264") if pezzo else os.path.join(sd, "video_right.h264")
    vl = os.path.join(sd, f"{pre}left.h264") if pezzo else os.path.join(sd, "video_left.h264")
    if not pezzo and not os.path.exists(vr) and os.path.exists(sd.rstrip("/") + "_right.h264"):
        vr, vl = sd.rstrip("/") + "_right.h264", sd.rstrip("/") + "_left.h264"      # dal 19/12 i video stanno accanto alla cartella
    # 21/12: t_ms del fotogramma DECODIFICATO (tempi_video: pts + scarto), non della riga del csv (la right ha perso 12 fotogrammi)
    tR = tempi_video.tempi(os.path.join(sd, f"{pre}frames_right.csv")); tL = tempi_video.tempi(os.path.join(sd, f"{pre}frames_left.csv"))
    passo = 1000.0 / hz; voglio = {}; ult = -1e9
    for i, t in enumerate(tR):
        if finestre and not any(a * 1000 <= t <= b * 1000 for a, b in finestre):
            continue
        if t - ult >= passo - 1:
            voglio[i] = t; ult = t
    if indici is not None:
        voglio = {i: tR[i] for i in indici if i < len(tR)}
    if not voglio:
        return
    ij = {}
    for i, t in voglio.items():
        j = bisect.bisect_left(tL, t); j = min(range(max(0, j - 1), min(len(tL), j + 1)), key=lambda k: abs(tL[k] - t))
        if abs(tL[j] - t) <= 40:
            ij[i] = j
    gl = decodifica(vl); cur = (-1, None); fine = max(ij) if ij else -1
    for i, g in decodifica(vr):
        if i > fine:
            break
        if i not in ij:
            continue
        j = ij[i]
        while cur[0] < j:
            try:
                cur = next(gl)
            except StopIteration:
                return
        if cur[0] == j:
            yield voglio[i] / 1000.0, g, cur[1]


def coppie_logger02(prefA, hz=2.0):
    """logger02: camera A (= 'rif', lente K_left della calib) clip_<data>_A_<n> e camera B ('altra') dalle clip _B_ della stessa
    sessione, accoppiate per t_a_us (orologio di A) entro 5 ms. Se la B manca: solo A (niente stereo: piano dal montaggio)."""
    sess = os.path.dirname(prefA); data = os.path.basename(prefA).replace("clip_", "")[:8]
    hms = lambda x: int(x[:2]) * 3600 + int(x[2:4]) * 60 + int(x[4:6])
    oraA = hms(os.path.basename(prefA).split("_")[2])
    Bc = []
    for vb in sorted(glob.glob(os.path.join(sess, f"clip_{data}_*_B_*.h264"))):
        if abs(hms(os.path.basename(vb).split("_")[2]) - oraA) > 60:
            continue                                                             # la B della STESSA accensione (t_a_us riparte ogni volta)
        fb = vb[:-5] + "_frames.csv"
        if os.path.exists(fb):
            tb = [int(r["t_a_us"]) // 1000 for r in csv.DictReader(open(fb))]
            if tb:
                Bc.append((tb[0], tb[-1], vb, tb))
    for vA in sorted(glob.glob(prefA + "_A_*.h264")):
        fa = vA[:-5] + "_frames.csv"
        if not os.path.exists(fa):
            continue
        tA = [int(r["t_a_us"]) // 1000 for r in csv.DictReader(open(fa))]
        passo = 1000.0 / hz; ult = -1e9; voglio = {}
        for i, t in enumerate(tA):
            if t - ult >= passo - 1:
                voglio[i] = t; ult = t
        if not voglio:
            continue
        cand = [c for c in Bc if c[0] <= tA[-1] and c[1] >= tA[0]]
        ij = {}
        if cand:
            c = max(cand, key=lambda c: min(c[1], tA[-1]) - max(c[0], tA[0])); tb = c[3]
            for i, t in voglio.items():
                j = bisect.bisect_left(tb, t); j = min(range(max(0, j - 1), min(len(tb), j + 1)), key=lambda k: abs(tb[k] - t))
                if abs(tb[j] - t) <= 5:
                    ij[i] = j
            gb = decodifica(c[2])
        cur = (-1, None)
        for i, g in decodifica(vA):
            if i > max(voglio):
                break
            if i not in voglio or g.shape != (800, 1280):
                continue
            altra = None
            if i in ij:
                while cur[0] < ij[i]:
                    try:
                        cur = next(gb)
                    except StopIteration:
                        break
                if cur[0] == ij[i]:
                    altra = cur[1]
            yield voglio[i] / 1000.0, g, altra


# ------------------------------------------------------------------------------------------------ piano strada dalla stereo
def piano(U, disp, classi):
    """piano strada nelle coordinate camera rettificata (x destra, y giu', z avanti): n.X = d, con n ~ (0, 1, 0).
    Dalla DISPARITA' della stereo (72x128, pixel a 512) sui pixel strada sotto l'orizzonte, RANSAC; se fallisce: montaggio misurato."""
    if disp is not None:
        hd, wd = disp.shape; s = W512 / wd
        cl = cv2.resize(classi.astype(np.uint8), (wd, hd), interpolation=cv2.INTER_NEAREST)
        vv, uu = np.mgrid[0:hd, 0:wd]; u = (uu + 0.5) * s - 0.5; v = (vv + 0.5) * s - 0.5
        ok = np.isin(cl, list(STRADA)) & (disp > 1.0) & (v > U.cy + 8)
        if ok.sum() > 60:
            z = U.fB / disp[ok]; x = (u[ok] - U.cx) * z / U.f; y = (v[ok] - U.cy) * z / U.f
            P = np.stack([x, y, z], 1); P = P[(z > 1.0) & (z < 14)]
            best = None; rng = np.random.RandomState(0)
            for _ in range(80):
                if len(P) < 30:
                    break
                a = P[rng.choice(len(P), 3, replace=False)]; n = np.cross(a[1] - a[0], a[2] - a[0]); nn = np.linalg.norm(n)
                if nn < 1e-6:
                    continue
                n = n / nn; n = n if n[1] > 0 else -n
                if n[1] < 0.9:
                    continue
                d = float(n @ a[0]); inl = np.abs(P @ n - d) < 0.05
                if best is None or inl.sum() > best[2]:
                    best = (n, d, int(inl.sum()))
            if best and best[2] > 0.4 * len(P) and abs(best[1] - U.h0) < 0.1 and abs(best[0][0]) < 0.06:
                Q = P[np.abs(P @ best[0] - best[1]) < 0.05]                     # rifinitura: minimi quadrati y = a z + b x + c
                A = np.stack([Q[:, 2], Q[:, 0], np.ones(len(Q))], 1); a_, b_, c_ = np.linalg.lstsq(A, Q[:, 1], rcond=None)[0]
                n = np.array([-b_, 1.0, -a_]); k = np.linalg.norm(n)
                if abs(c_ / k - U.h0) < 0.1 and abs(n[0] / k) < 0.06:
                    return n / k, c_ / k, "stereo"
    th = U.pitch0
    return np.array([0.0, math.cos(th), math.sin(th)]), U.h0, "montaggio"


def mappa_bev(U, n, d):
    """per ogni cella (x, z) della vista dall'alto il pixel (u, v) a 512: il punto X sul piano con x, z dati."""
    xs = BX0 + (np.arange(NBX) + 0.5) * DX; zs = BZ0 + (np.arange(NBZ) + 0.5) * DZ
    X, Z = np.meshgrid(xs, zs)
    Y = (d - n[0] * X - n[2] * Z) / n[1]
    mu = (U.f * X / Z + U.cx).astype(np.float32); mv = (U.f * Y / Z + U.cy).astype(np.float32)
    return mu[::-1], mv[::-1]                                                  # riga 0 = lontano


def bev_a_img(U, n, d, x, z):
    Y = (d - n[0] * x - n[2] * z) / n[1]
    return U.f * x / z + U.cx, U.f * Y / z + U.cy


# ------------------------------------------------------------------------------------------------ vernice e forme
def vernice_bev(rif, classi, mu, mv):
    """vernice bianca sulla strada nella vista dall'alto: top-hat locale (piu' chiara dell'intorno) dentro le classi del piano."""
    B = cv2.remap(rif, mu, mv, cv2.INTER_LINEAR, borderValue=0)
    Cl = cv2.remap(classi.astype(np.uint8), mu, mv, cv2.INTER_NEAREST, borderValue=255)
    dentro = (mu >= 0) & (mu < W512) & (mv >= 0) & (mv < H512) & np.isin(Cl, list(STRADA))
    fondo = cv2.medianBlur(B, 51)
    th = cv2.morphologyEx(B, cv2.MORPH_TOPHAT, cv2.getStructuringElement(cv2.MORPH_RECT, (61, 31)))
    m = (th > 28) & (B.astype(np.int16) - fondo > 22) & dentro
    m = cv2.morphologyEx(m.astype(np.uint8), cv2.MORPH_OPEN, np.ones((3, 3), np.uint8))
    m = cv2.morphologyEx(m, cv2.MORPH_CLOSE, cv2.getStructuringElement(cv2.MORPH_RECT, (9, 3)))
    return m, dentro, Cl


def macchie(m):
    """componenti della vernice con forma in metri: angolo dell'asse lungo rispetto all'asse x (laterale), spessore, lunghezza."""
    k, L, st, _ = cv2.connectedComponentsWithStats(m, connectivity=8); out = []
    for i in range(1, k):
        if st[i, 4] < 40:
            continue
        ys, xs = np.nonzero(L[st[i, 1]:st[i, 1] + st[i, 3], st[i, 0]:st[i, 0] + st[i, 2]] == i)
        X = BX0 + (xs + st[i, 0] + 0.5) * DX; Z = BZ1 - (ys + st[i, 1] + 0.5) * DZ
        P = np.stack([X, Z], 1); c = P.mean(0); C = np.cov((P - c).T)
        w, V = np.linalg.eigh(C); a = V[:, 1]                                     # asse lungo
        ang = math.degrees(math.atan2(abs(a[1]), abs(a[0])))                      # 0 = trasversale, 90 = lungo la marcia
        theta = math.degrees(math.atan2(a[1], a[0])) % 180
        pl = (P - c) @ a; pc = (P - c) @ V[:, 0]
        lung = float(np.percentile(pl, 97) - np.percentile(pl, 3)); spess = float(np.percentile(pc, 95) - np.percentile(pc, 5))
        area = len(P) * DX * DZ
        sub = (L[st[i, 1]:st[i, 1] + st[i, 3], st[i, 0]:st[i, 0] + st[i, 2]] == i).astype(np.uint8)
        cs, hi = cv2.findContours(sub, cv2.RETR_CCOMP, cv2.CHAIN_APPROX_SIMPLE)
        buchi = sum(1 for k_, c_ in enumerate(cs) if hi is not None and hi[0][k_][3] >= 0 and cv2.contourArea(c_) * DX * DZ > 0.01)
        out.append(dict(i=i, x=float(c[0]), z=float(c[1]), ang=ang, lung=lung, spess=spess, area=area,
                        z0=float(Z.min()), z1=float(Z.max()), x0=float(X.min()), x1=float(X.max()), pieno=area / max(lung * spess, 1e-3), buchi=buchi, theta=theta))
    return out, L


def _dang(a, b):
    d = abs(a - b) % 180
    return min(d, 180 - d)


def strada_oltre(m, Cl):
    """frazione di strada (classi del piano) subito OLTRE la striscia (0,4-1,4 m piu' lontano, stesse x): una linea di stop ha la
    strada dall'altra parte; il bordo di un marciapiede o di un cordolo no."""
    r0 = int((BZ1 - (m["z1"] + 1.4)) / DZ); r1 = int((BZ1 - (m["z1"] + 0.4)) / DZ)
    c0 = int((m["x0"] - BX0) / DX); c1 = int((m["x1"] - BX0) / DX)
    r0, r1 = max(0, r0), max(0, r1); c0, c1 = max(0, c0), min(NBX, c1)
    if r1 - r0 < 3 or c1 - c0 < 5:
        return None
    w = Cl[r0:r1, c0:c1]; v = w[w != 255]
    if v.size < 30:
        return None
    return float(np.isin(v, list(STRADA)).mean())


def parole(M, strisce=None):
    """scritta STOP sul piano: 2-5 lettere (macchie alte 0,6-2,8 m) affiancate lungo una riga, ognuna col suo asse lungo
    PERPENDICOLARE alla riga, riga lunga 1,0-3,6 m. Una freccia e' una macchia sola; una zebratura ha strisce parallele alla fila
    ma non 'lettere' perpendicolari a una riga corta. Vale a qualunque angolo (la bici arriva spesso di lato, 14:44:45)."""
    L = [m for m in M if 0.5 <= m["lung"] <= 3.0 and 0.04 <= m["area"] <= 1.2 and m["z"] < 13]
    out = []
    usate = set()
    for m in L:
        if m["i"] in usate:
            continue
        g = [m]
        for o in L:
            if o is not m and o["i"] not in usate and min(math.hypot(o["x"] - q["x"], o["z"] - q["z"]) for q in g) < 1.2:
                g.append(o)
        if not (3 <= len(g) <= 6 or (len(g) == 2 and sum(q.get("buchi", 0) for q in g) >= 1)):
            continue                                                             # STOP = 4 lettere (2-3 se si toccano: allora una O/P col buco)
        hs = [q["lung"] for q in g]; ws = [q["spess"] for q in g]
        md = float(np.median(hs)); simili = sum(1 for h_ in hs if 0.6 * md <= h_ <= 1.6 * md)
        if simili < min(3, len(g)) or not all(0.1 <= w <= 1.0 for w in ws):
            continue                                                             # lettere della stessa altezza, larghe 0,15-1 m
        C = np.array([[q["x"], q["z"]] for q in g]); c = C.mean(0)
        if len(g) == 2:
            ax = C[1] - C[0]
        else:
            ax = np.linalg.eigh(np.cov((C - c).T))[1][:, 1]
        th = math.degrees(math.atan2(ax[1], ax[0])) % 180
        perp = sum(1 for q in g if _dang(q["theta"], th) > 55)
        span = float(np.ptp((C - c) @ (ax / max(np.linalg.norm(ax), 1e-6)))) + 0.4
        alt = float(np.median([q["lung"] for q in g]))
        # 21/12: le STRISCE PEDONALI viste di fronte sono 3-6 barre lunghe lungo la marcia, perpendicolari alla fila, come le lettere.
        # Le lettere S, T, O, P non riempiono il loro rettangolo (S e T ~0,6, O e P col buco); le barre si' (>= 0,8). 10:03: 9 "scritte"
        # su 11 erano strisce (251, 276, 369, 751, 877, 1011, 1040, 1050 s); la sola scritta vera (333 s) ha una lettera a 0,59.
        if perp >= len(g) - 1 and min(q["pieno"] for q in g) >= 0.75 and sum(q.get("buchi", 0) for q in g) == 0:
            if strisce is not None:
                strisce.append([q["i"] for q in g])
            continue
        if perp >= len(g) - 1 and 1.2 <= span <= 3.6 and 0.6 <= alt <= 2.8:
            out.append(dict(x=float(c[0]), z=float(c[1]), theta=th, n=len(g), ids=[q["i"] for q in g], alt=alt))
            usate |= {q["i"] for q in g}
    return out


def classifica_vernice(M, larghezza_strada, Cl=None):
    """-> linee di stop, parola STOP, zebrature, pedonali, oblique.
    Linea di stop = striscia piena (spessa 0,25-0,75 m, lunga >= 1 m) che ha la strada OLTRE e che e' TRASVERSALE alla marcia
    (asse lungo entro 35 gradi dalla laterale: in curva la linea arriva a 25-30 gradi, 14:48:28) OPPURE parallela alla riga di una
    scritta STOP vicina (entro 4,5 m; la bici che entra di lato vede linea e scritta girate, 14:44:45).
    Una striscia con >= 2 compagne PARALLELE vicine (zebratura, pedonali, tratteggio) non e' una linea di stop."""
    ST = []; P = parole(M, ST)
    in_parola = {i for p in P for i in p["ids"]}
    linee, oblique, lungo, frecce = [], [], [], []
    parola = None
    for m in M:
        if m["i"] in in_parola:
            continue
        z = m["z"]; tol_sp = 0.9 + max(0.0, z - 7) * 0.12                        # lontano la vista dall'alto allunga lo spessore
        # (21/12: 0,75 -> 0,9: la linea vera della 10:03 a 752 s misura 0,84 da vicino)
        # D064 (Daniele 21/12): «quella di traverso larga come questa e' stop, solo per la corsia di marcia»: basta che copra la
        # NOSTRA corsia (>= 1 m, larga >= 0,3 m, davanti alla bici |x| <= 2 m), non tutta la strada (16:55, 50-52 s: 1,4 m su 3,8)
        corsia = m["lung"] >= 1.0 and m["spess"] >= 0.3 and abs(m["x"]) <= 2.0
        forma = (m["lung"] >= max(1.0, 0.4 * larghezza_strada) or corsia) and 0.25 <= m["spess"] <= tol_sp and m["pieno"] > 0.4
        if m["pieno"] < 0.45 and m["spess"] > 0.7 and m["lung"] >= 1.5:          # (10:03 741-742 s: freccia a T 0,30-0,34;
                                                                                  #  la linea vera fusa col bordo a 751 s 0,58)
            frecce.append(m); continue                                            # D064: freccia/segnaletica di direzione, non stop
        comp = [o for o in M if o is not m and o["i"] not in in_parola and _dang(o["theta"], m["theta"]) < 12 and o["lung"] > 0.6
                and math.hypot(o["x"] - m["x"], o["z"] - m["z"]) < 2.0]
        pw = [p for p in P if _dang(p["theta"], m["theta"]) < 25 and math.hypot(p["x"] - m["x"], p["z"] - m["z"]) < 4.5]
        so = strada_oltre(m, Cl) if Cl is not None else None
        if forma and len(comp) < 2 and (m["ang"] < 45 or pw) and (so is None or so >= 0.6):   # 21/12: 35 -> 45 (si entra di sbieco, 16:55 50 s)
            m["strada_oltre"] = so; linee.append(m)
            if pw and parola is None:
                parola = dict(pw[0], linea=m["i"])
        elif 25 <= m["ang"] <= 65 and m["lung"] > 0.6:
            oblique.append(m)
        elif m["ang"] > 60:
            lungo.append(m)
    if parola is None and P:
        parola = dict(P[0], linea=None)                                           # scritta senza linea vista: prova, e la si etichetta
    obl = sorted(oblique, key=lambda m: m["theta"])
    zebra = any(sum(1 for o in obl if _dang(o["theta"], m["theta"]) < 12) >= 3 for m in obl)
    # zona zebrata col bordo: le strisce si toccano col contorno -> UNA macchia a pettine lunga e poco piena (14:44:58)
    pettine = [m for m in M if m["lung"] >= 3.0 and m["spess"] >= 0.8 and m["pieno"] < 0.6]
    zebra = zebra or bool(pettine)
    ped = [m for m in lungo if m["lung"] > 1.5 and 0.3 <= m["spess"] <= 0.8]
    pedonali = (len(ped) >= 3 and parola is None) or bool(ST)                 # 21/12: barre piene in fila = strisce pedonali
    no_ids = [i for g in ST for i in g] + [m["i"] for m in pettine] + [m["i"] for m in frecce] \
        + ([m["i"] for m in obl if sum(1 for o in obl if _dang(o["theta"], m["theta"]) < 12) >= 3]) \
        + ([m["i"] for m in ped] if pedonali else [])
    classifica_vernice.extra = dict(frecce=[dict(z=m["z"], x=m["x"]) for m in frecce],
                                    ped_z0=min([m["z0"] for m in ped] + [q["z0"] for g in ST for q in M if q["i"] in g], default=None))
    return linee, parola, zebra, pedonali, oblique, no_ids


def ottagoni(U, rif, disp, n, d, classi=None):
    """cartelli STOP: forma (ottagono regolare e pieno) + misura dalle DUE camere (diametro e altezza sul piano)."""
    out = []
    e = cv2.Canny(cv2.GaussianBlur(rif, (3, 3), 0), 40, 120)
    cs, _ = cv2.findContours(e, cv2.RETR_LIST, cv2.CHAIN_APPROX_SIMPLE)
    for c in cs:
        a = cv2.contourArea(c)
        if a < 120 or a > 9000:
            continue
        hull = cv2.convexHull(c); ah = cv2.contourArea(hull)
        if ah <= 0 or a / ah < 0.9:
            continue
        p = cv2.approxPolyDP(hull, 0.035 * cv2.arcLength(hull, True), True)
        x, y, w, h = cv2.boundingRect(hull)
        if not (7 <= len(p) <= 9) or not (0.75 <= w / max(h, 1) <= 1.33) or not (0.76 <= ah / (w * h) <= 0.9):
            continue
        lati = np.linalg.norm(np.diff(np.vstack([p[:, 0], p[:1, 0]]), axis=0), axis=1)
        if lati.std() / lati.mean() > 0.35:
            continue
        if y + h / 2 > U.cy + 40:
            continue                                                             # un cartello sta sopra l'orizzonte o poco sotto
        dist = None
        if disp is not None:
            s = disp.shape[1] / W512
            r = disp[int(y * s):int((y + h) * s) + 1, int(x * s):int((x + w) * s) + 1]
            r = r[r > 0.5]
            if len(r) >= 2:
                dist = U.fB / float(np.median(r))
        if dist is None or not (1.0 < dist < 25):
            continue
        diam = w * dist / U.f
        X = np.array([(x + w / 2 - U.cx) * dist / U.f, (y + h / 2 - U.cy) * dist / U.f, dist])
        alt = float(d - n @ X)                                                   # sopra il piano strada
        if 0.4 <= diam <= 1.1 and 0.9 <= alt <= 3.3:
            rete = float(np.isin(classi[y:y + h, x:x + w], (11,)).mean()) if classi is not None else 0.0
            out.append(dict(box=[int(x), int(y), int(w), int(h)], z=round(dist, 2), diam=round(diam, 2), alt=round(alt, 2), poli=p[:, 0].tolist(),
                            rete=round(rete, 2)))
    return out


# ------------------------------------------------------------------------------------------------ prove esterne
def dist_m(a, b, c, e):
    return 6371000 * math.hypot(math.radians(c - a), math.radians(e - b) * math.cos(math.radians(a)))


class Esterne:
    """#001: GPS + velocita' dalla ruota (sensors_*.csv del registro); logger: niente (None)."""
    def __init__(self, sens_csv=None, m_count=2.1219e-05):
        self.ok = False
        if not sens_csv or not os.path.exists(sens_csv):
            return
        T, S, G = [], [], []
        for r in csv.DictReader(open(sens_csv, errors="ignore")):
            try:
                t = int(r["t_ms"]) / 1000.0; s = float(r["enc_wheel_cum"]) * m_count
            except (ValueError, KeyError, TypeError):
                continue
            if t <= 0:                                                            # 21/12: i giri nella prima ora dall avvio hanno t < 1000 s
                continue
            T.append(t); S.append(s)
            if r.get("gps_lat") and r.get("gps_fix") not in ("", "0", None):
                try:
                    G.append((t, float(r["gps_lat"]), float(r["gps_lon"]), float(r.get("gps_hdop") or 9)))
                except ValueError:
                    pass
        if len(T) < 100:
            return
        T, S = np.array(T), np.array(S); o = np.argsort(T); T, S = T[o], S[o]
        k = 25; ss = np.convolve(S, np.ones(k) / k, mode="same")
        # 21/12: velocita' SOLO da velocita_ruota.py (unica fonte, encoder ruota); i buchi si riempiono per interpolazione
        sys.path.insert(0, os.path.join(ASM, "training", "virtuale")); from velocita_ruota import velocita_ruota
        v = np.array([np.nan if x is None else x for x in velocita_ruota((T * 1000).tolist(), (S / m_count).tolist())], float)
        ok = np.isfinite(v); v = np.interp(T, T[ok], v[ok]) if ok.sum() > 10 else np.zeros_like(T)
        self.T, self.v, self.S = T, np.clip(v, 0, None), ss
        self.G = G; self.gt = [g[0] for g in G]; self.osm = json.load(open(OSM)); self.ok = True

    def strada(self, t):
        """metri percorsi (ruota) al tempo t"""
        if not self.ok:
            return None
        return float(np.interp(t, self.T, self.S))

    def vel(self, t):
        if not self.ok:
            return None
        i = int(np.clip(np.searchsorted(self.T, t), 0, len(self.T) - 1)); return float(self.v[i])

    def rallenta(self, t0, t1):
        """Daniele rallenta sotto 1,5 m/s (o si ferma) fra t0 e t1."""
        if not self.ok:
            return None
        a, b = np.searchsorted(self.T, [t0, t1]); w = self.v[a:b]
        return bool(len(w) and w.min() < 1.5)

    def osm_vicino(self, t):
        if not self.ok or not self.G:
            return None
        j = int(np.clip(bisect.bisect_left(self.gt, t), 0, len(self.G) - 1)); g = self.G[j]
        if abs(g[0] - t) > 3 or g[3] > 3:
            return None
        st = min((dist_m(g[1], g[2], s["lat"], s["lon"]) for s in self.osm["segnali"] if s["tipo"] in ("stop", "give_way")), default=1e9)
        inc = min(dist_m(g[1], g[2], s["lat"], s["lon"]) for s in self.osm["incroci"])
        return dict(stop_osm=round(st), incrocio=round(inc), lat=g[1], lon=g[2])


class ImuLogger:
    """logger02 (niente GPS ne' ruota nei file: solo IMU): 'Daniele si ferma' = la vibrazione dell'accelerometro (dev. std del
    modulo su 1 s) scende sotto 0,02 g. Misurato su clip_20261217_094149: fermo 0,001-0,002 g, in moto 0,06-0,3 g. Stesso orologio
    delle clip (t_us = t_a_us della camera A)."""
    ok = False

    def __init__(self, pref):
        T, M = [], []
        for f in sorted(glob.glob(pref.replace("clip_", "sensors_") + "_*.csv")):
            for r in csv.DictReader(open(f, errors="ignore")):
                try:
                    T.append(int(r["t_us"]) / 1e6); M.append(math.sqrt(sum(float(r[k]) ** 2 for k in ("imu_ax_g", "imu_ay_g", "imu_az_g"))))
                except (ValueError, KeyError, TypeError):
                    continue
        self.n = len(T)
        if self.n < 200:
            self.T = None; return
        T, M = np.array(T), np.array(M); o = np.argsort(T); T, M = T[o], M[o]
        b = np.floor(T).astype(np.int64); u, inv = np.unique(b, return_inverse=True)
        s1 = np.bincount(inv, M); s2 = np.bincount(inv, M * M); n = np.bincount(inv)
        self.T = u.astype(float) + 0.5; self.sd = np.sqrt(np.maximum(s2 / np.maximum(n, 1) - (s1 / np.maximum(n, 1)) ** 2, 0))

    def fermo(self, t0, t1):
        if self.T is None:
            return None
        w = self.sd[(self.T >= t0) & (self.T <= t1)]
        return bool(len(w) and w.min() < 0.02)


# ------------------------------------------------------------------------------------------------ analisi di una sessione
class Maestro:
    def __init__(self, U, con_stereo=True):
        self.U = U
        self.seg = ort_sess(TESTA if os.path.exists(TESTA) else SEG_IN_USO)
        self.ha_testa = len(self.seg.get_outputs()) > 1
        self.st = ort_sess(STEREO) if con_stereo and os.path.exists(STEREO) else None

    def fotogramma(self, t, grezza_rif, grezza_altra, sam3_stop=None):
        U = self.U
        rif = U.ing(grezza_rif, "rif"); altra = U.ing(grezza_altra, "altra") if grezza_altra is not None else None
        o = self.seg.run(None, {"gray": rif.astype(np.float32)[None, None]})
        classi = o[0].reshape(H512, W512); testa_p = o[1][0, 0] if self.ha_testa else None
        disp = None
        if self.st is not None and altra is not None:
            disp = self.st.run(None, {"rif": rif[None, None].astype(np.float32), "altra": altra[None, None].astype(np.float32)})[0][0, 0]
        n, d, fonte = piano(U, disp, classi)
        mu, mv = mappa_bev(U, n, d)
        m, dentro, Clb = vernice_bev(rif, classi, mu, mv)
        # larghezza della strada visibile a 4-8 m (per "attraversa la corsia")
        rr = dentro[int((BZ1 - 8) / DZ):int((BZ1 - 4) / DZ)]
        larg = float(np.median(rr.sum(1)) * DX) if rr.size else 3.0
        M, Lab = macchie(m)
        linee, parola, zebra, pedonali, oblique, no_ids = classifica_vernice(M, max(1.5, min(larg, 6.0)), Clb)
        ex = getattr(classifica_vernice, "extra", {})
        ott = ottagoni(U, rif, disp, n, d, classi)
        cand = dict(in_uso=int((np.isin(classi, (33, 11)) & COR).sum()),
                    testa=int(((testa_p > 0.95) & COR).sum()) if testa_p is not None else 0,
                    sam3=int(sam3_stop) if sam3_stop is not None else None)
        return dict(t=round(t, 3), rif=rif, classi=classi, testa_p=testa_p, piano=fonte, n=n, d=d, linee=linee, parola=parola, zebra=zebra,
                    pedonali=pedonali, no_ids=no_ids, frecce=ex.get("frecce", []), ped_z0=ex.get("ped_z0"), n_oblique=len(oblique), ottagoni=ott, cand=cand, Lab=Lab, mu=mu, mv=mv, larg=larg)


def maschera_ids(F, ids, dil=3):
    """macchie della vista dall'alto (per id) riportate sull'immagine 288x512."""
    m = np.zeros((H512, W512), np.uint8)
    for i_ in ids:
        ys, xs = np.nonzero(F["Lab"] == i_)
        u = F["mu"][ys, xs]; v = F["mv"][ys, xs]; ok = (u >= 0) & (u < W512) & (v >= 0) & (v < H512)
        m[v[ok].astype(int), u[ok].astype(int)] = 1
    if m.any():
        m = cv2.morphologyEx(m, cv2.MORPH_CLOSE, np.ones((5, 5), np.uint8)); m = cv2.dilate(m, np.ones((dil, dil), np.uint8))
    return m.astype(bool)


def maschera_linea(U, F, linee):
    """maschera 288x512 della/e linea/e di stop riconosciute (dalla vista dall'alto all'immagine), dilatata di 1 px."""
    m = np.zeros((H512, W512), np.uint8)
    ids = [l["i"] for l in linee]
    if F.get("parola") and (F["parola"].get("linea") in ids or F.get("con_parola")):
        ids += F["parola"]["ids"]                                                # la scritta STOP e' parte dello stop a terra (classe 33)
    for i_ in ids:
        ys, xs = np.nonzero(F["Lab"] == i_)
        u = F["mu"][ys, xs]; v = F["mv"][ys, xs]
        ok = (u >= 0) & (u < W512) & (v >= 0) & (v < H512)
        m[v[ok].astype(int), u[ok].astype(int)] = 1
    if m.any():
        m = cv2.morphologyEx(m, cv2.MORPH_CLOSE, np.ones((5, 5), np.uint8)); m = cv2.dilate(m, np.ones((3, 3), np.uint8))
    for o in F.get("ott_ok", []):
        cv2.fillPoly(m, [np.array(o["poli"], np.int32)], 1)
    return m.astype(bool)


def senno_di_poi(U, F, z, x, sp=None):
    """etichetta col SENNO DI POI: la linea confermata da vicino, riportata indietro nel tempo con la ruota (o la velocita' stimata
    dall'evento), in un fotogramma in cui era lontana. Banda di righe del piano strada a z +- tolleranza, colonne x +- 2,5 m:
    i pixel di vernice chiara (top-hat) o gia' 'vernice' per la rete. Ritorna la maschera o None se la banda non ha vernice."""
    n, d = F["n"], F["d"]
    tol = 0.5 + 0.06 * z
    _, va = bev_a_img(U, n, d, np.array([x]), np.array([z + tol])); _, vb = bev_a_img(U, n, d, np.array([x]), np.array([max(z - tol, 1.5)]))
    v0, v1 = int(max(0, va[0] - 1)), int(min(H512 - 1, vb[0] + 1))
    if v1 <= v0 or v0 >= H512:
        return None
    u0 = int(max(0, U.cx + U.f * (x - 2.5) / z)); u1 = int(min(W512, U.cx + U.f * (x + 2.5) / z))
    if u1 - u0 < 8:
        return None
    rif = F["rif"]; th = cv2.morphologyEx(rif, cv2.MORPH_TOPHAT, cv2.getStructuringElement(cv2.MORPH_RECT, (25, 7)))
    vern = (th > 22) & (np.isin(F["classi"], (33, 40, 32, 54, 44, 11)) | ((F["testa_p"] > 0.5) if F.get("testa_p") is not None else False))
    # la vernice deve essere chiara E vista come vernice dalla rete (o dalla testa): una macchia di sole sui ciottoli no (14:46:07)
    m = np.zeros((H512, W512), bool); m[v0:v1 + 1, u0:u1] = vern[v0:v1 + 1, u0:u1] & np.isin(F["classi"][v0:v1 + 1, u0:u1], list(STRADA))
    if m.sum() < 25:
        return None
    m = cv2.morphologyEx(m.astype(np.uint8), cv2.MORPH_OPEN, np.ones((2, 2), np.uint8)).astype(bool)
    return m if m.sum() >= 25 else None


def eventi_da(Fs, E):
    """raggruppa nel tempo: una linea (o un cartello) che si avvicina. Ritorna la lista degli eventi con le prove."""
    ev = []
    for F in Fs:
        oggetti = [("linea", l["z"], l["x"]) for l in F["linee"] if abs(l["x"]) < 2.5] + [("cartello", o["z"], 0.0) for o in F["ottagoni"]]
        if F["parola"] and F["parola"].get("linea") is None and abs(F["parola"]["x"]) < 3:
            oggetti.append(("scritta", F["parola"]["z"], F["parola"]["x"]))
        for tipo, z, x in oggetti:
            ag = None
            for e in ev:
                if e["tipo"] != tipo or F["t"] - e["f"][-1]["t"] > 2.6:
                    continue
                dt = F["t"] - e["f"][-1]["t"]; v = E.vel(F["t"]) if E and E.ok else None
                atteso = e["f"][-1]["z"] - (v * dt if v is not None else 0)
                if abs(z - atteso) < 1.2 + 0.25 * e["f"][-1]["z"] and (v is not None or z <= e["f"][-1]["z"] + 0.6):
                    ag = e; break
            if ag is None:
                ag = dict(tipo=tipo, f=[]); ev.append(ag)
            if not ag["f"] or ag["f"][-1]["t"] != F["t"]:
                ag["f"].append(dict(t=F["t"], z=round(z, 2), x=round(x, 2)))
    for e in ev:
        e["t0"], e["t1"] = e["f"][0]["t"], e["f"][-1]["t"]
        zs = [f["z"] for f in e["f"]]
        e["coerente"] = len(e["f"]) >= 2 and zs[0] - zs[-1] >= 0.3              # si avvicina davvero (bici ferma = niente evento)
        e["z_min"] = min(zs)
    return ev


def strisce_maestro(nome):
    """21/12: pixel 'strisce' (pedonali) del MAESTRO (Mask2Former, camera left, 1 Hz) nella strada davanti, per t (s). Sulla 10:03 le
    strisce pedonali prese per linea/scritta STOP hanno 5 000-28 000 px, le due linee di stop vere 0-16. None se il maestro non c'e'."""
    fs = sorted(glob.glob(os.path.join(LOGS, "_seg_auto", nome, "cn_left", "f*.npz")))
    tlog = {}
    if not fs and nome.startswith("clip_"):                                       # logger02: maestro sulla camera A per clip
        for d in sorted(glob.glob(os.path.join(LOGS, "_seg_auto", "loggers", "logger02", nome, "cn_A_*"))):
            n = d.rsplit("_", 1)[1]; fa = os.path.join(LOGS, "logger02", f"{nome}_A_{n}_frames.csv")
            if os.path.exists(fa):
                tA = [int(r["t_a_us"]) // 1000 for r in csv.DictReader(open(fa))]
                for f in sorted(glob.glob(os.path.join(d, "f*.npz"))):
                    i = int(os.path.basename(f)[1:-4])
                    if i < len(tA):
                        fs.append(f); tlog[f] = tA[i] / 1000.0
    if not fs:
        return None
    trap = np.zeros((400, 640), np.uint8); cv2.fillPoly(trap, [np.array([[80, 399], [560, 399], [380, 230], [260, 230]], np.int32)], 1)
    trap = trap > 0; out = []
    k = None
    for f in fs:
        try:
            z = np.load(f, allow_pickle=True)
            if k is None:
                k = json.loads(str(z["stuff"])).index("strisce")
            out.append((tlog.get(f, int(z["t_ms"]) / 1000.0), ((z["lab"] == k) & trap).sum(1).astype(np.int32)))   # per riga (400)
        except (OSError, ValueError, KeyError):
            continue
    return out or None


SOGLIA_STRISCE = 5000
OCCHIO = os.path.join(QUI, "verifiche_a_occhio.json")


def verifiche_occhio(nome):
    """eventi guardati a occhio o decisi da Daniele (verifiche_a_occhio.json): [(t0 assoluto, t1 assoluto, esito, perche)]."""
    try:
        V = json.load(open(OCCHIO)).get(nome, [])
    except (OSError, ValueError):
        return []
    if V and nome.startswith("clip_"):                                           # logger02: tempi assoluti (s) dell'orologio di A
        return [(v["ta"], v["tb"], v["esito"], v["perche"]) for v in V]
    if not V or not nome.startswith("session_"):
        return []
    t = tempi_video.tempi(os.path.join(LOGS, "asmile-001", nome, "frames_right.csv"))
    if not t:
        return []
    return [(t[0] / 1000.0 + v["a"], t[0] / 1000.0 + v["b"], v["esito"], v["perche"]) for v in V]


def decidi(ev, Fs, E, strisce=None, occhio=()):
    """prove per evento -> positivo / dubbio / scartato; e negativi difficili per fotogramma."""
    byt = {F["t"]: F for F in Fs}
    for e in ev:
        fin = [byt[f["t"]] for f in e["f"]]
        vicini = [F for F in Fs if e["t0"] - 1.5 <= F["t"] <= e["t1"] + 1.5]
        prove = []
        if e["tipo"] != "cartello" and any(F["parola"] and abs(F["parola"]["x"]) < 2.5 for F in vicini):
            prove.append("scritta STOP")
        if e["tipo"] == "cartello":
            if any(o["rete"] >= 0.2 for F in fin for o in F["ottagoni"]):
                prove.append("rete d'accordo (cartello)")
        elif any(F["cand"]["in_uso"] >= 150 or F["cand"]["testa"] >= 150 or (F["cand"]["sam3"] or 0) >= 150 for F in vicini):
            prove.append("rete/SAM 3 d'accordo")
        o = E.osm_vicino(e["t1"]) if E and E.ok else None
        if o and (o["stop_osm"] <= 40 or o["incrocio"] <= 25):
            prove.append(f"OSM (stop {o['stop_osm']} m, incrocio {o['incrocio']} m)")
        if E is not None and not E.ok and hasattr(E, "fermo") and E.fermo(e["t1"], e["t1"] + 6.0):
            prove.append("Daniele si ferma (IMU del logger)")
        v = E.vel(e["t1"]) if E and E.ok else None
        if v is not None:
            arrivo = e["t1"] + e["f"][-1]["z"] / max(v, 0.8)
            if E.rallenta(e["t1"], arrivo + 3.0):
                prove.append("Daniele rallenta/si ferma")
        e["prove"] = prove; e["osm"] = o
        # le strisce DOPO la linea (linea d'arresto prima delle pedonali, 10:03 752 s) non smentiscono: solo se la linea non sta davanti
        zf = {f["t"]: f["z"] for f in e["f"]}
        contro = [F for F in fin if F["zebra"] or (F["pedonali"] and not (F.get("ped_z0") is not None and zf[F["t"]] < F["ped_z0"] - 0.3))]
        e["contro"] = (["zebratura/pedonali nello stesso fotogramma"] if len(contro) > len(fin) / 2 else [])
        if strisce:
            # D064: solo le strisce ALLA linea o piu' vicine (righe sotto la linea): le pedonali subito DOPO una linea d'arresto vera
            # (10:03 752 s) non la smentiscono; una striscia pedonale presa per linea si' (e' la linea stessa)
            sm = 0
            for f in e["f"]:
                r0 = max(0, int(f.get("v400", 0)) - 8)
                sm = max([sm] + [int(px[r0:].sum()) for t, px in strisce if abs(t - f["t"]) <= 1.0])
            e["strisce_maestro_px"] = sm
            if sm >= SOGLIA_STRISCE:
                e["contro"].append(f"strisce pedonali per il maestro ({sm} px davanti)")
        ng = len(e["f"])
        vis = [p for p in prove if p.startswith("scritta") or p.startswith("rete")]
        est = [p for p in prove if p.startswith("OSM") or p.startswith("Daniele")]
        senza_est = not (E and E.ok)                                              # logger: niente GPS/ruota -> due prove visive
        ok_prove = (len(vis) >= 1 and len(est) >= 1) or (senza_est and len(vis) >= 2)
        if e["tipo"] == "linea":
            pos = ng >= 2 and e["coerente"] and ok_prove and not e["contro"]
            dub = (not pos) and ng >= 2 and e["coerente"] and len(prove) >= 1 and not e["contro"]
        elif e["tipo"] == "scritta":                                              # la scritta e' gia' una prova visiva forte
            pos = ng >= 2 and e["coerente"] and (len(est) >= 1 or "rete/SAM 3 d'accordo" in vis) and not e["contro"]
            dub = (not pos) and ng >= 2 and e["coerente"] and not e["contro"]
        else:
            pos = ng >= 2 and e["coerente"] and ok_prove
            dub = (not pos) and ng >= 2 and len(prove) >= 1
        e["esito"] = "positivo" if pos else ("dubbio" if dub else "scartato")
        if e["esito"] == "positivo" and E is not None and not E.ok and hasattr(E, "fermo") \
                and not any(e["t0"] <= b and e["t1"] >= a and es == "si" for a, b, es, _ in occhio):
            # 21/12: sulle clip del logger02 i 6 "stop" automatici erano tutti falsi (selciato, sole, gradini, abbagliamento):
            # sul logger un positivo entra nel set solo se confermato a occhio o da Daniele
            e["esito"] = "dubbio"; e["contro"].append("logger02: positivo solo dopo verifica a occhio")
        for a, b, esito, perche in occhio:                                       # verifica a occhio / risposta di Daniele: vince
            if e["t0"] <= b and e["t1"] >= a:
                if esito == "no":
                    e["esito"] = "scartato"; e["contro"].append("smentito: " + perche)
                elif esito == "dubbio" and e["esito"] == "positivo":
                    e["esito"] = "dubbio"; e["contro"].append("dubbio: " + perche)
                elif esito == "si" and ng >= 2:
                    e["esito"] = "positivo"; e["prove"].append("confermato: " + perche)
    # negativi difficili: un candidato vede stop davanti, nessun evento positivo/dubbio vicino, e le prove esterne non sostengono
    finestre = [(e["t0"] - 10, e["t1"] + 2) for e in ev if e["esito"] in ("positivo", "dubbio")]   # -10 s: lo stop era gia' li', lontano
    neg, dub_neg = [], []
    for F in Fs:
        c = F["cand"]
        if not (c["in_uso"] >= 150 or c["testa"] >= 150 or (c["sam3"] or 0) >= 150):
            continue
        smentito = any(a <= F["t"] <= b and es == "no" for a, b, es, _ in occhio)
        if any(a <= F["t"] <= b for a, b in finestre) and not F.get("frecce") and not smentito:   # D064: la freccia e' un negativo
            continue
        o = E.osm_vicino(F["t"]) if E and E.ok else None
        v = E.vel(F["t"]) if E and E.ok else None
        ferma = E.rallenta(F["t"], F["t"] + 6) if E and E.ok else (E.fermo(F["t"], F["t"] + 6) if hasattr(E, "fermo") else None)
        perche = []
        if F["zebra"]:
            perche.append("zebratura")
        if F["pedonali"]:
            perche.append("strisce pedonali")
        if F.get("frecce"):
            perche.append("freccia/segnaletica di direzione a terra (D064)")
        if not F["linee"]:
            perche.append("nessuna striscia trasversale sul piano strada")
        sostegno = bool(ferma) and (o is None or o["incrocio"] <= 25 or o["stop_osm"] <= 40) and not smentito
        r = dict(t=F["t"], cand=c, perche=perche, osm=o, v=v, ferma=ferma)
        (dub_neg if sostegno else neg).append(r)
    return neg, dub_neg


def analizza(unita, nome, coppie, U, E=None, sam3=None, salva=True, nota=""):
    """sessione intera -> eventi, set stop (positivi + negativi difficili) con la provenienza, dubbi raggruppati."""
    Mae = Maestro(U); Fs = []; t0 = time.time()
    for t, gr, ga in coppie:
        F = Mae.fotogramma(t, gr, ga, sam3(t) if sam3 else None)
        F["ott_ok"] = []
        Fs.append(F)
    Fs.sort(key=lambda F: F["t"])
    ev = eventi_da(Fs, E)
    byt0 = {F["t"]: F for F in Fs}
    for e in ev:                                                                  # riga della linea nell'immagine del maestro (400x640)
        for f in e["f"]:
            F = byt0[f["t"]]
            try:
                _, vv = bev_a_img(U, F["n"], F["d"], np.array([f["x"]]), np.array([max(f["z"], 1.3)]))
                f["v400"] = round((float(vv[0]) / SC + CY0) / 2.0, 1)
            except Exception:
                f["v400"] = 0
    occhio = verifiche_occhio(nome)
    neg, dub_neg = decidi(ev, Fs, E, strisce_maestro(nome), occhio)
    # SENNO DI POI: per ogni linea positiva, i 10 s prima (fino a 25 m) con la posizione riportata indietro dalla ruota
    for e in ev:
        if e["tipo"] != "linea" or e["esito"] != "positivo":
            continue
        an = min(e["f"], key=lambda f: f["z"]); dz = [(a["z"] - b["z"]) / max(b["t"] - a["t"], 1e-3) for a, b in zip(e["f"], e["f"][1:])]
        v_ev = max(0.3, float(np.median(dz))) if dz else 1.0
        e["indietro"] = []
        for F in Fs:
            if not (an["t"] - 10 <= F["t"] < an["t"]) or any(f["t"] == F["t"] for f in e["f"]):
                continue
            if any(a <= F["t"] <= b and es == "no" for a, b, es, _ in occhio):  # 21/12: smentito a occhio = niente senno di poi
                continue
            ds = (E.strada(an["t"]) - E.strada(F["t"])) if E and E.ok else v_ev * (an["t"] - F["t"])
            z = an["z"] + ds
            if z > 25 or z < 2.0:
                continue
            m = senno_di_poi(U, F, z, an["x"])
            if m is not None:
                F.setdefault("indietro", []).append(m); e["indietro"].append(dict(t=F["t"], z=round(z, 2), px=int(m.sum())))
    for e in ev:
        if e["tipo"] == "cartello" and e["esito"] == "positivo":
            for f in e["f"]:
                F = next(F for F in Fs if F["t"] == f["t"]); F["ott_ok"] += [o for o in F["ottagoni"] if abs(o["z"] - f["z"]) < 0.01]
    res = dict(unita=unita, sessione=nome, fotogrammi=len(Fs), secondi=round(time.time() - t0, 1), nota=nota,
               piano_stereo=sum(F["piano"] == "stereo" for F in Fs),
               eventi=[{k: v for k, v in e.items()} for e in ev if e["esito"] != "scartato"],
               scartati=sum(e["esito"] == "scartato" for e in ev), negativi=neg, dubbi_negativi=dub_neg)
    if salva and not Fs:                                                          # 21/12: video assente (es. 11/12 su TeraBox) -> non
        res["saltata"] = "nessun fotogramma (video non sul Mac): set della sessione lasciato com'era"   # cancellare il set vecchio
        print(res["saltata"], flush=True)
    elif salva:
        scrivi_set(unita, nome, Fs, ev, neg, res)
    return res, Fs, ev


def scrivi_set(unita, nome, Fs, ev, neg, res):
    """img + lab (1 stop, 0 non stop, 255 ignora) + provenienza. Positivi: maschera geometrica (linea/cartello) = 1, i candidati
    della rete fuori dalla maschera = 0 (i falsi vicini), resto ignora. Negativi: i pixel candidati = 0, il resto ignora."""
    D = os.path.join(SET, unita, nome); os.makedirs(os.path.join(D, "img"), exist_ok=True); os.makedirs(os.path.join(D, "lab"), exist_ok=True)
    righe = []
    byt = {F["t"]: F for F in Fs}
    for e in ev:
        if e["esito"] != "positivo":
            continue
        for f in e["f"]:
            F = byt[f["t"]]
            lin = [l for l in F["linee"] if abs(l["z"] - f["z"]) < 0.01] if e["tipo"] == "linea" else []
            F["con_parola"] = bool(F.get("parola"))                               # in un evento positivo la scritta e' parte dello stop
            m = maschera_linea(None, F, lin)
            if m.sum() < 30:
                continue
            lab = np.full((H512, W512), 255, np.uint8)                            # nei positivi solo 1 (lo stop) e ignora: i "non stop"
            lab[m] = 1                                                            # li danno i negativi, non i dintorni di uno stop vero
            righe.append(_salva(D, unita, nome, F, lab, "positivo", e))
        for b in e.get("indietro", []):
            F = byt[b["t"]]
            if any(f["t"] == F["t"] for f in e["f"]):
                continue
            m = np.zeros((H512, W512), bool)
            for mm in F.get("indietro", []):
                m |= mm
            lab = np.full((H512, W512), 255, np.uint8); lab[m] = 1
            righe.append(_salva(D, unita, nome, F, lab, "positivo", dict(e, prove=e["prove"] + ["senno di poi (ruota)"])))
    gia = {r["t"] for r in righe}                                                 # 21/12: un fotogramma gia' positivo (senno di poi)
    for r in neg:                                                                 # non si sovrascrive con un negativo (stesso file)
        if r["t"] in gia:
            continue
        F = byt[r["t"]]
        lab = np.full((H512, W512), 255, np.uint8)
        c = np.isin(F["classi"], (33, 11)) | (False if "testa_p" not in F else False)
        c = c | np.isin(F["classi"], (32, 40, 44, 54, 46, 52))                     # cordoli, tombini, frecce, zebrature, scritte
        lab[c & COR] = 0
        if (lab == 0).sum() < 50:
            continue
        righe.append(_salva(D, unita, nome, F, lab, "negativo", dict(perche=r["perche"], osm=r["osm"], v=r["v"])))
    idx = os.path.join(SET, "indice.jsonl")
    vecchie = [l for l in open(idx)] if os.path.exists(idx) else []
    vecchie = [l for l in vecchie if json.loads(l)["sessione"] != nome or json.loads(l)["unita"] != unita]
    with open(idx + ".tmp", "w") as fh:                                           # 21/12: atomico (prepara_set lo legge mentre gira)
        fh.write("".join(vecchie) + "".join(json.dumps(r, default=float) + "\n" for r in righe))
    os.replace(idx + ".tmp", idx)
    res["set"] = dict(positivi=sum(r["tipo"] == "positivo" for r in righe), negativi=sum(r["tipo"] == "negativo" for r in righe),
                      eventi_positivi=sum(e["esito"] == "positivo" for e in ev))
    json.dump(res, open(os.path.join(D, "eventi.json"), "w"), indent=1, default=float)


def _salva(D, unita, nome, F, lab, tipo, e):
    k = f"{F['t']:.3f}".replace(".", "_")
    cv2.imwrite(os.path.join(D, "img", k + ".png"), F["rif"]); cv2.imwrite(os.path.join(D, "lab", k + ".png"), lab)
    prov = {kk: e.get(kk) for kk in ("tipo", "t0", "t1", "prove", "contro", "perche", "osm", "v", "z_min") if kk in e}
    return dict(unita=unita, sessione=nome, t=F["t"], tipo=tipo, img=os.path.relpath(os.path.join(D, "img", k + ".png"), SET),
                lab=os.path.relpath(os.path.join(D, "lab", k + ".png"), SET), px1=int((lab == 1).sum()), px0=int((lab == 0).sum()),
                provenienza=prov, piano=F["piano"], quando=time.strftime("%Y-%m-%dT%H:%M"))


def dubbi_in_coda(res, video_hint=""):
    """casi davvero dubbi RAGGRUPPATI: un file per sessione nella coda casi dubbi (max 4 momenti), solo se ce ne sono."""
    ds = [e for e in res["eventi"] if e["esito"] == "dubbio"] + [dict(tipo="negativo?", t0=r["t"], t1=r["t"], prove=["Daniele rallenta"],
                                                                     perche=r["perche"]) for r in res["dubbi_negativi"]]
    if not ds:
        return None
    ds = sorted(ds, key=lambda e: e["t0"])
    if not ds:
        return None
    gr = []                                                                       # fusione: eventi a meno di 8 s = un caso
    for e in ds:
        if gr and e["t0"] - gr[-1][-1]["t1"] < 8:
            gr[-1].append(e)
        else:
            gr.append([e])
    # POCHISSIMI: al massimo 4 momenti per sessione; prima quelli con un evento geometrico (linea/scritta/cartello), poi i negativi
    # "forse" ripetuti (>= 2 fotogrammi); un fotogramma isolato senza geometria non si chiede
    gr = [g for g in gr if any(x["tipo"] != "negativo?" for x in g) or len(g) >= 2]
    gr = sorted(sorted(gr, key=lambda g: (-any(x["tipo"] != "negativo?" for x in g), -len(g)))[:4], key=lambda g: g[0]["t0"])
    if not gr:
        return None
    Q = os.path.join(ASM, "training", "perception_pipeline", "casi_dubbi", "queue")
    os.makedirs(Q, exist_ok=True)
    cid = "stop_" + hashlib.md5(f"{res['unita']}/{res['sessione']}".encode()).hexdigest()[:8]
    casi = [dict(t0=round(g[0]["t0"], 1), t1=round(g[-1]["t1"], 1), cosa=[x["tipo"] for x in g],
                 prove=sorted({p for x in g for p in x.get("prove", [])}), contro=sorted({p for x in g for p in x.get("contro", []) + x.get("perche", [])}))
            for g in gr]
    caso = dict(id=cid, session=res["sessione"], frame_range=[casi[0]["t0"], casi[-1]["t1"]], stage="stop", created=time.strftime("%Y-%m-%d"),
                scene_summary=dict(n_momenti=len(casi)),
                candidate_interpretations=[dict(reading=f"{c['t0']}-{c['t1']} s: {', '.join(c['cosa'])}; prove: {', '.join(c['prove']) or '-'}; "
                                                        f"contro: {', '.join(c['contro']) or '-'}", confidence=0.5) for c in casi],
                question=f"{res['unita']} {res['sessione']}: in questi {len(casi)} momenti c'e' uno STOP da rispettare (linea a terra, scritta o "
                         f"cartello)? Guarda il video da 6 s prima. Una risposta per momento.",
                options=["si', stop", "no: zebratura / segnaletica", "no: bordo marciapiede / cordolo / ombra", "no: altro", "non so"],
                is_general=False, status="open",
                contesto=dict(unita=res["unita"], sessione=res["sessione"], video=video_hint, momenti=casi, fonte="stop_maestro.py"))
    p = os.path.join(Q, cid + ".json")
    json.dump(caso, open(p, "w"), indent=1, default=float)
    return p


# ------------------------------------------------------------------------------------------------ sessioni nuove (aggancio)
FATTE = os.path.join(SET, "fatte.json")


DAL = os.environ.get("STOP_DAL", "20261211")                                    # il modulo nasce il 14/12: sessioni dall'11/12 in poi


def sessioni_nuove():
    """#001: cartelle session_<data>_* (data >= DAL) con video_right/left + frames (o pezzi moto_*); logger02: sessioni clip_<data_ora>
    con TUTTE le clip della camera A gia' segmentate dal maestro (segni .fatto di maestro_logger, non di calibrazione).
    Una sessione si fa una volta (fatte.json)."""
    fatte = json.load(open(FATTE)) if os.path.exists(FATTE) else {}
    out = []
    seg = os.path.join(LOGS, "_seg_auto", "loggers", "logger02")
    for f in sorted(glob.glob(os.path.join(seg, "clip_*_A_*.fatto"))):
        pref = os.path.basename(f).split("_A_")[0]
        if "logger02/" + pref in fatte or pref.split("_")[1] < DAL or "CALIBRAZIONE" in open(f).read():
            continue
        clip = glob.glob(os.path.join(LOGS, "logger02", pref + "_A_*.h264"))
        if clip and all(os.path.exists(os.path.join(seg, os.path.basename(c)[:-5] + ".fatto")) for c in clip):
            out.append(("logger02", pref))
    for sd in sorted(glob.glob(os.path.join(LOGS, "asmile-001", "session_2*"))):
        nome = os.path.basename(sd)
        data = nome.split("_")[1]
        if data == "20261030":                                                    # orologio finto di #001 all'avvio: conta la data del file
            data = time.strftime("%Y%m%d", time.localtime(os.path.getmtime(sd)))
        if data < DAL or "asmile-001/" + nome in fatte or not os.path.isdir(sd):
            continue
        if os.path.exists(os.path.join(sd, "video_right.h264")) or glob.glob(os.path.join(sd, "moto_*_right.h264")):
            out.append(("asmile-001", nome))
    return list(dict.fromkeys(out))


def registro_sensori_001(nome):
    """il registro sensori del giro: cartella giro_<data>_registri (sensors_*.csv) con la stessa data della sessione; se non c'e'
    (dal 19/12), il file sensor_hub della STESSA accensione agganciato per t_ms + wall (cercatore.file_sensori, mai per nome: dopo
    un avvio l'orologio di #001 parte finto)."""
    data = nome.split("_")[1]
    c = sorted(glob.glob(os.path.join(LOGS, "asmile-001", f"giro_{data}_registri", "sensors_*.csv")))
    if c:
        return c[0]
    try:
        sys.path.insert(0, os.path.join(QUI, "..", "cercatore")); import cercatore as CE
        t = tempi_video.tempi(os.path.join(LOGS, "asmile-001", nome, "frames_right.csv"))
        reg = CE.registro_di(nome); sc = CE.leggi_registro(reg)[2] if reg else None   # scarto dal registro di bordo (come il cercatore)
        return CE.file_sensori(t[0], t[-1], sc if sc is not None else CE.scarto_sessione(nome)) if t else None
    except Exception:
        return None


def fai_sessione(unita, nome, hz=2.0, finestre=None):
    if unita == "asmile-001":
        U = Unita(unita, os.path.join(ASM, "logger", "depth", "calib_asmile-001.json"))
        sd = os.path.join(LOGS, "asmile-001", nome)
        pezzi = sorted(glob.glob(os.path.join(sd, "moto_*_right.h264")), key=lambda p: int(os.path.basename(p).split("_")[1]))
        E = Esterne(registro_sensori_001(nome))
        if pezzi:
            def cp():
                for p in pezzi:
                    yield from coppie_001(sd, os.path.basename(p)[:-len("_right.h264")], hz, finestre)
        else:
            def cp():
                yield from coppie_001(sd, "", hz, finestre)
        res, Fs, ev = analizza(unita, nome, cp(), U, E, nota="GPS+ruota" if E.ok else "senza registro sensori")
    else:
        sys.path.insert(0, os.path.join(ASM, "logger", "depth"))
        from registro_calib import calib_per_sessione
        p, _ = calib_per_sessione("logger02", nome.replace("clip_", ""))
        if p is None:
            return dict(unita=unita, sessione=nome, saltata="nessuna calib validata per la sessione")
        U = Unita(unita, os.path.join(ASM, "logger", "depth", p) if not os.path.isabs(p) else p)
        res, Fs, ev = analizza(unita, nome, coppie_logger02(os.path.join(LOGS, "logger02", nome), hz), U,
                               ImuLogger(os.path.join(LOGS, "logger02", nome)),
                               nota="logger02: A+B (stereo per piano e cartelli), niente GPS/ruota: geometria + tempo + rete, due prove visive")
    res["coda_dubbi"] = dubbi_in_coda(res) if os.environ.get("STOP_DUBBI", "1") != "0" else None   # 21/12: lotti -> max 5 a mano
    return res


def nuove(massimo=None):
    fatte = json.load(open(FATTE)) if os.path.exists(FATTE) else {}
    n = 0
    for u, s in sessioni_nuove():
        try:
            r = fai_sessione(u, s)
            fatte[f"{u}/{s}"] = dict(quando=time.strftime("%Y-%m-%dT%H:%M"), eventi=len(r.get("eventi", [])), set=r.get("set"),
                                    saltata=r.get("saltata"))
        except Exception as ex:                                                   # una sessione che fallisce non ferma le altre
            fatte[f"{u}/{s}"] = dict(quando=time.strftime("%Y-%m-%dT%H:%M"), errore=repr(ex)[:300])
        os.makedirs(SET, exist_ok=True); json.dump(fatte, open(FATTE, "w"), indent=1, default=float)
        print(time.strftime("%H:%M:%S"), u, s, fatte[f"{u}/{s}"], flush=True)
        n += 1
        if massimo and n >= massimo:
            break
    return n


if __name__ == "__main__":
    c = sys.argv[1]
    if c == "sessione":
        fin = None
        if "--finestre" in sys.argv:
            fin = [tuple(float(x) for x in w.split("-")) for w in sys.argv[sys.argv.index("--finestre") + 1].split(",")]
        hz = float(sys.argv[sys.argv.index("--hz") + 1]) if "--hz" in sys.argv else 2.0
        r = fai_sessione(sys.argv[2], sys.argv[3], hz, fin)
        if not fin and not r.get("saltata"):
            fatte = json.load(open(FATTE)) if os.path.exists(FATTE) else {}
            fatte[f"{sys.argv[2]}/{sys.argv[3]}"] = dict(quando=time.strftime("%Y-%m-%dT%H:%M"), eventi=len(r.get("eventi", [])), set=r.get("set"))
            json.dump(fatte, open(FATTE, "w"), indent=1, default=float)
        print(json.dumps({k: v for k, v in r.items() if k not in ("negativi", "dubbi_negativi")}, default=float, indent=1)[:4000])
        print("negativi", len(r.get("negativi", [])), "dubbi negativi", len(r.get("dubbi_negativi", [])))
    elif c == "nuove":
        nuove(int(sys.argv[2]) if len(sys.argv) > 2 else None)
