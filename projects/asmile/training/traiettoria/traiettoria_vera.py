#!/usr/bin/env python3
"""traiettoria_vera.py — pipeline della TRAIETTORIA, stadio 1 (gemella di quella del freno). SOLO Mac, sola lettura dei dati.
Impara DOVE passa Daniele: la linea che sceglie, la distanza da muri/paletti/auto, come entra in curva.

Unita': SOLO asmile #001, giro 25/11 09:50 (session_20261125_095037). Calib VALIDATA logger/depth/calib_asmile-001.json
(order RL: file *_left = camera fisicamente DESTRA = quella pulita, usata per segmentazione e disegno; file *_right = sinistra
fisica, con la barra sfocata nelle colonne 230-680, serve solo allo stereo). Mai calib di un'altra unita'.

1. TRAIETTORIA VERA (sensor_hub 50 Hz, stesso orologio dei fotogrammi):
   CURVATURA = encoder STERZO (Daniele 25/11; centro, verso e gradi/passo dall'EPOCA sterzo del giro, config/epoche_sterzo_001.json:
   per il 25/11 centro 4112, 0.02197 gradi/passo, finecorsa 2028/6168; dal 07/12 verso invertito), ritardato 40 ms, con la
   TABELLA sterzo->curvatura misurata sul giro (mediana gz/v per fasce di 2.5 gradi, v>1.5 m/s). Il modello Ackermann
   k = tan(0.672*(sterzo-0.92))/1.15 (passo 1.15 m dal config, rapporto e zero FIT, corr 0.99) sbaglia +25% a sx e -6% a dx
   oltre 20 gradi: resta come controllo. Distanza = encoder ruota (0.3374 m per giro ENCODER). IMU gz = controllo + correzione
   della deriva (parte lenta di gz - v*k_sterzo, sigma 1 s). [non held-out: tabella fittata sullo stesso giro]
   L'encoder e' sulla ruota posteriore (singola, sull'asse): il punto che integro e' il centro dietro, che si muove lungo la prua.
   Il punto che conta per i passaggi e' l'ASSE ANTERIORE (due ruote, larghezza esterna 1.10 m) = centro dietro + PASSO*prua.
   [presunto] camera sopra l'asse anteriore (muso 0.30 m davanti alla camera): origine del riferimento bici = camera = asse ant.
   Per ogni fotogramma: percorso futuro dell'asse anteriore per FUT_S secondi, nel riferimento della bici in quell'istante.
2. PROIEZIONE sull'immagine rettificata DESTRA: piano strada FISSO della pipeline freno (mezza ris.: d = a (v - vh), a=0.249,
   vh=227.5, da RANSAC sullo stereo), camera destra a +0.098 m dall'asse, imbardata della camera rispetto alla bici stimata
   dal punto di fuga del moto sui rettilinei (sottocomando `fuga`).
3. SPAZIO LIBERO per i fotogrammi gia' segmentati (asmile-loggers/_seg_sam3/frenate_001_20261125, 3 Hz attorno alle frenate):
   PRINCIPALE = segmentazione: libero = sfondo calpestabile meno le maschere SAM 3; lungo il percorso, primo pixel non libero
   a sx/dx sulla riga della strada = piede dell'ostacolo -> distanza laterale; margine = distanza - 0.55 m (dal BORDO bici).
   Lo stereo (sotto) e' SECONDARIO: a 500 kbps e' rado (14% dei pixel) e dava falsi ostacoli; colonne stereo_* nel CSV.
   - ostacoli = punti stereo (SGBM mezza ris., riferimento DESTRO e SINISTRO, barra esclusa, controllo sinistra-destra +-1 px)
     alti 0.20-1.50 m sul piano, in gruppi BEV >= 25 punti, non su cielo/asfalto (salvo cosa SAM 3),
     classe dalla maschera SAM 3 (cose) o dalla mappa sfondo Mask2Former (muri, edifici, veicolo, palo...);
   - per ogni punto: distanza perpendicolare dal percorso futuro (centro asse anteriore), lato sx/dx;
   - varco = minimo, lungo il percorso, di (ostacolo sx + ostacolo dx); curvatura futura; scarto laterale a 10 m.
   Distanze solo fra 3 e 10 m davanti alla camera (sotto i 3.2 m la strada e' fuori dall'immagine; oltre 10 m lo stereo sbanda).
4. VERIFICA (sottocomando `verifica`): punti a terra seguiti con KLT per 10 fotogrammi; la posizione prevista con odometria +
   piano + imbardata camera contro quella vista -> errore laterale in cm per distanza.
5. CASI DUBBI: casi_dubbi_traiettoria() prepara (NON mette in coda) passaggi stretti e scarti per auto ferma, formato
   training/perception_pipeline/casi_dubbi/queue/*.json, stage "traiettoria".

Uso (python3 di sistema: serve pandas):
  python3 training/traiettoria/traiettoria_vera.py fuga       # imbardata camera + orizzonte dai rettilinei
  python3 training/traiettoria/traiettoria_vera.py verifica   # errore della proiezione (KLT su punti a terra)
  python3 training/traiettoria/traiettoria_vera.py run        # CSV + immagini di controllo + conteggio casi dubbi
"""
import argparse, csv, glob, json, os, re, sys, hashlib
from collections import deque
import numpy as np, cv2

HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
sys.path.insert(0, os.path.join(ROOT, "training", "depth")); sys.path.insert(0, os.path.join(ROOT, "training", "set_manovre"))
import depth_seg_001 as D            # Rect (calib VALIDATA #001), gray_frames, LOGS
import perche_frenate_001 as P       # carica_sensori: encoder ruota C=0.3374, sterzo 4112, gz segno, i 2 file sensori del giro
sys.path.insert(0, os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")))
import coppie_stereo as CS   # noqa: E402  09/12: sinistra/destra per orario di scatto, mai per indice
sys.path.insert(0, os.path.join(ROOT, "training", "virtuale"))
import percorso_vero as PV   # noqa: E402  21/12: UNICA regola della fine del percorso vero (fermata 0,5 s)

SESS = "session_20261125_095037"
SEG = os.path.join(ROOT, "asmile-loggers", "_seg_sam3", "frenate_001_20261125")
OUT_CSV = os.path.join(HERE, "traiettoria_001_20261125.csv")
GEO_JSON = os.path.join(HERE, "geometria_camera_001.json")
IMG_DIR = os.path.join(ROOT, "agents", "rapporti", "img")
CLASSI = json.load(open(os.path.join(ROOT, "training", "segmentation", "classi.json")))
STUFF = [c["nome"] for c in CLASSI["sfondo"]]
GUIDABILE = [i for i, c in enumerate(CLASSI["sfondo"]) if c.get("guidabile")]
# dove la bici PUO' passare (sfondo): guidabile + marciapiede/selciato pedonale + tombino (in centro a Tirano il selciato esce 'marciapiede')
# prato e buca: bordi MORBIDI, non ostacoli alti; su selciato Mask2Former mette chiazze di 'prato'/'buca' fra i ciottoli (visto su
# f4735, f110) che davano margini di -0.5 m inventati -> per le distanze laterali si scavalcano (si misura fino al primo ostacolo duro)
LIBERO = GUIDABILE + [STUFF.index(n) for n in ("marciapiede", "tombino", "prato", "buca") if n in STUFF]
# cose SAM 3 che stanno a terra ma si possono calpestare
COSE_CALPESTABILI = {"road marking", "stop line", "bird"}

# --- geometria #001 (config/corridoio_001.json, follow_me/asmile_config.yaml) ---
_GEO = {}
for _l in open(os.path.join(ROOT, "follow_me", "asmile_config.yaml")):       # blocco asmile: ingombri misurati
    _m = re.match(r"\s+(\w+_cm):\s*([\d.]+)", _l)
    if _m and _m.group(1) not in _GEO: _GEO[_m.group(1)] = float(_m.group(2))
PASSO = 1.15            # m, asse posteriore -> asse anteriore (config/corridoio_001.json passo_mm 1150)
RAPPORTO = 0.672        # ruota/colonna, FIT sul giro 25/11 (v>2 m/s, 39655 campioni): k_imu = tan(R*(sterzo-off))/PASSO, rms 0.0093 1/m, corr 0.99
STEER_OFF_DEG_1311 = 0.92   # FIT sul giro 25/11: zero vero dello sterzo +0.92 gradi dal centro 4112 (ripetibilita' 0.44 gradi). Vale SOLO
                            # per l'epoca sterzo 13/11-04/12; per le altre epoche si usa il dritto vero dell'epoca (Odo.steer_off)
STEER_OFF_DEG = STEER_OFF_DEG_1311   # usato dalla tabella (mappa_sterzo) come allora; Odo lo rimette per l'epoca del giro
LC_CAM = PASSO          # m, camera davanti alla ruota posteriore [presunto: sopra l'asse anteriore]; vedi `verifica`
STEER_LAG_S = 0.04      # lo sterzo anticipa l'imbardata di 40 ms (picco di correlazione sterzo-gz)
TAU_DERIVA_S = 1.0      # sotto questa scala comanda lo sterzo, sopra il giroscopio (correzione deriva/offset)
MEZZA_LARG = 0.65     # m, meta' CORRIDOIO 1,30 m (REGOLA Daniele 04/12; la sagoma dei mozzi e' 1,10 m)
MUSO = _GEO.get("sporgenza_muso_cm", 30) / 100           # m davanti alla camera
XOFF_R, XOFF_L = _GEO.get("cam_offset_laterale_cm", 10) / 100 * 0.98, -_GEO.get("cam_offset_laterale_cm", 10) / 100 * 0.98   # 0.098 = meta' baseline calib (196.6 mm)
A_PL, VH_PL = 0.249, 227.5           # piano strada fisso (mezza risoluzione), lo stesso della pipeline freno
FUT_S = 5.0
Z_MIN, Z_MAX = 3.0, 10.0
H_LO, H_HI = 0.20, 1.50
MIN_GRUPPO = 25         # punti minimi di un gruppo di celle BEV contigue (8-connesse, 10 cm) per essere un ostacolo
BAR = (230, 680)

# --- soglie dei casi dubbi (dichiarate PRIMA di guardare i conteggi) ---
STRETTO_MARGINE_M = 0.40     # margine (distanza dal bordo ruota anteriore) < 40 cm da ostacolo alto su un lato
STRETTO_VARCO_M = 2.00       # oppure varco fra ostacoli sx e dx < 2.0 m (bici 1.10 + 45 cm per lato)
SCARTO_DRITTO_M = 0.60       # auto ferma: sulla linea dritta (|x| < 0.55+0.05) entro 3-12 m...
SCARTO_LAT_M = 0.70          # ...e il percorso vero se ne scosta di almeno 0.70 m a quella distanza
EPISODIO_GAP_S = 1.5

CAT = {  # categoria per il rapporto
    "muro": {"edifici", "muri", "ringhiera", "alberi", "fence", "gate", "railing", "metal grille", "wall", "barrier", "glass door", "shop window"},
    "paletto": {"pole", "bollard", "palo_cartello", "traffic sign", "traffic light", "traffic cone", "stop sign", "bidone", "trash can", "bench"},
    "auto": {"car", "van", "truck", "bus", "tractor", "motorcycle", "veicolo"},
    "persona": {"person", "child", "persona", "bicycle", "stroller", "wheelchair"},
}


def categoria(c):
    for k, s in CAT.items():
        if c in s: return k
    return "altro" if c else ""


# ============================== 1. traiettoria vera ==============================
def mappa_sterzo(st, v, gz, k_tan):
    """tabella monotona sterzo (gradi) -> curvatura (1/m) dai campioni in moto; fuori dai dati: modello tan raccordato"""
    from scipy.ndimage import uniform_filter1d
    g = uniform_filter1d(gz, 10); s_ = uniform_filter1d(st, 10)
    m = v > 1.5; k = np.radians(g[m]) / v[m]; s_ = s_[m]
    xs, ys = [], []
    for lo in np.arange(-45, 45, 2.5):
        mm = (s_ >= lo) & (s_ < lo + 2.5)
        if mm.sum() >= 40: xs.append(float(np.median(s_[mm]))); ys.append(float(np.median(k[mm])))
    xs, ys = np.array(xs), np.maximum.accumulate(np.array(ys))
    ends = np.array([-50.0, 50.0]); ke = np.tan(np.radians(RAPPORTO * (ends - STEER_OFF_DEG))) / PASSO
    ke = ke - (np.tan(np.radians(RAPPORTO * (np.array([xs[0], xs[-1]]) - STEER_OFF_DEG))) / PASSO - np.array([ys[0], ys[-1]]))
    return np.concatenate([[ends[0]], xs, [ends[1]]]), np.concatenate([[ke[0]], ys, [ke[1]]])


def sensori_sessione(sess):
    """(file sensori, offset orologio, centro sterzo) di una sessione #001 qualsiasi, da manovre_001.csv (come build_set.py).
    Per il giro del 25/11 09:50 restano i due file fissi di perche_frenate_001 (default invariato)."""
    off = json.load(open(os.path.join(D.LOGS, sess, "metadata.json")))["clock_map_start"]["wall_minus_boottime_s"]
    if sess == "session_20261125_095037":
        return None, off, None
    m = [r for r in csv.DictReader(open(os.path.join(ROOT, "training", "set_manovre", "manovre_001.csv"))) if r["sessione_video"] == sess]
    files = sorted({os.path.join(ROOT, r["file_sensori"]) for r in m})
    if not files:
        raise SystemExit(f"{sess}: nessun file sensori in manovre_001.csv")
    # 07/12: centro e VERSO dall'epoca sterzo dei file (perche_frenate_001.carica_sensori -> sterzo_calib); il centro non si passa piu'
    return files, off, None


class Odo:
    def __init__(self):
        files, off, cen = sensori_sessione(SESS)
        d, self.bias = P.carica_sensori(files, off=off, center=cen) if files else P.carica_sensori()
        global STEER_OFF_DEG                                        # zero vero dello sterzo dell'epoca del giro (07/12)
        STEER_OFF_DEG = STEER_OFF_DEG_1311 if d.attrs.get("epoca_sterzo") == "13/11-04/12" else \
            P.SC.dritto_vero_deg(P.SC.epoca_nome(d.attrs["epoca_sterzo"]))[0]
        self.off = json.load(open(os.path.join(D.LOGS, SESS, "metadata.json")))["clock_map_start"]["wall_minus_boottime_s"]
        self.t = d.tw.values; self.s = d.s.values; self.v = d.v.values; self.gz = d.gz.values; self.steer = d.steer.values
        dt = np.diff(self.t, prepend=self.t[0])
        # CURVATURA DALLO STERZO (Daniele 25/11): k = tan(RAPPORTO*(sterzo - OFFSET))/PASSO; la ruota da' solo i metri.
        self.k_st_tan = np.tan(np.radians(RAPPORTO * (self.steer - STEER_OFF_DEG))) / PASSO   # modello Ackermann (controllo)
        # mappa sterzo -> curvatura MISURATA (mediana di gz/v per fasce di 2.5 gradi, v>1.5 m/s, sterzo ritardato di STEER_LAG_S):
        # il modello tan sbaglia di +25% a sx e -6% a dx oltre 20 gradi (geometria asimmetrica), la tabella no.
        st_l = np.interp(self.t - STEER_LAG_S, self.t, self.steer)
        self.mappa = mappa_sterzo(st_l, self.v, self.gz, self.k_st_tan)
        self.k_st = np.interp(st_l, *self.mappa)
        r_st = self.k_st * np.maximum(self.v, 0.0)                        # imbardata da sterzo, rad/s
        # IMU gz = controllo + correzione della deriva: aggiungo la parte LENTA di (gz - sterzo) (filtro gaussiano, sigma TAU_DERIVA_S)
        from scipy.ndimage import gaussian_filter1d
        diff = np.radians(self.gz) - r_st
        self.corr = gaussian_filter1d(diff, TAU_DERIVA_S / 0.02, mode="nearest")
        self.psi = np.cumsum((r_st + self.corr) * dt)                   # + = destra (orario visto dall'alto)
        self.psi_imu = np.cumsum(np.radians(self.gz) * dt)               # solo controllo
        ds = np.diff(self.s, prepend=self.s[0]); ds = np.where(np.abs(ds) > 0.5, 0.0, ds)   # salti encoder -> 0
        self.ds = ds
        self.F = np.cumsum(np.cos(self.psi) * ds); self.R = np.cumsum(np.sin(self.psi) * ds)   # centro DIETRO (avanti, destra)
        self.Fa = self.F + LC_CAM * np.cos(self.psi); self.Ra = self.R + LC_CAM * np.sin(self.psi)  # punto camera (~asse ANTERIORE)

    def at(self, tt, arr): return np.interp(tt, self.t, arr)

    def pose(self, tt):
        return self.at(tt, self.Fa), self.at(tt, self.Ra), self.at(tt, self.psi)

    def to_body(self, tt, F, R):
        """punti mondo (F avanti, R destra) -> riferimento bici al tempo tt (Z avanti, X destra, origine asse anteriore)"""
        F0, R0, p0 = self.pose(tt)
        dF, dR = np.asarray(F) - F0, np.asarray(R) - R0
        return -dF * np.sin(p0) + dR * np.cos(p0), dF * np.cos(p0) + dR * np.sin(p0)

    def fine(self, tt, T=FUT_S):
        """istante in cui finisce il percorso vero da tt: UNICA regola di training/virtuale/percorso_vero.py (la bici resta ferma
        0,5 s -> finisce li'; Daniele 21/12 22:13, 11:34 a 596 s: la svolta fatta da fermo non e' la curva che la bici faceva)."""
        return PV.fine_percorso(self.t, self.v, tt, smax=1e9, tmax=T, s=self.s)[0]

    def futuro(self, tt, T=FUT_S, step=0.05):
        ts = np.arange(tt, max(self.fine(tt, T), tt) + 1e-9, step)
        X, Z = self.to_body(tt, self.at(ts, self.Fa), self.at(ts, self.Ra))
        return ts, X, Z

    def stato(self, tt):
        v = float(self.at(tt, self.v)); gz = float(self.at(tt, self.gz)); st = float(self.at(tt, self.steer))
        return v, gz, st


# ============================== 2. proiezione ==============================
class Cam:
    def __init__(self, rc, yaw_cam=0.0, vh=VH_PL, a=A_PL):
        self.rc = rc; self.f = rc.f; self.cx = rc.cx; self.yaw = yaw_cam; self.vh = vh; self.a = a
        self.B = 0.19656; self.fh = rc.f / 2

    def bici_a_cam(self, X, Z):
        c, s = np.cos(self.yaw), np.sin(self.yaw)
        return X * c - Z * s, X * s + Z * c

    def cam_a_bici(self, Xc, Zc):
        c, s = np.cos(self.yaw), np.sin(self.yaw)
        return Xc * c + Zc * s, -Xc * s + Zc * c

    def proietta(self, X, Z, xoff=XOFF_R):
        """punto a terra nel riferimento bici -> pixel (piena ris.) della camera rettificata (destra di default)"""
        Xc, Zc = self.bici_a_cam(np.asarray(X, float), np.asarray(Z, float))
        with np.errstate(all="ignore"):
            u = self.cx + self.f * (Xc - xoff) / Zc
            v = 2 * (self.vh + self.fh * self.B / (self.a * Zc))
        return u, v, Zc

    def terra(self, u, v, xoff=XOFF_R):
        """pixel (piena ris.) sotto l'orizzonte -> punto a terra nel riferimento bici"""
        dg = self.a * (np.asarray(v, float) / 2 - self.vh)
        with np.errstate(all="ignore"):
            Zc = self.fh * self.B / dg
            Xc = (np.asarray(u, float) - self.cx) * Zc / self.f + xoff
        return self.cam_a_bici(Xc, Zc)


def carica_geo():
    if os.path.exists(GEO_JSON):
        g = json.load(open(GEO_JSON)); return g.get("yaw_cam_rad", 0.0), g
    return 0.0, {}


# ============================== stereo (come frenate_estrai_001) ==============================
def setup_stereo():
    rc = D.Rect(D.CALIB)
    rc.sgbm = cv2.StereoSGBM_create(minDisparity=0, numDisparities=160, blockSize=9, P1=8 * 81, P2=24 * 81, disp12MaxDiff=2,
                                    uniquenessRatio=5, speckleWindowSize=100, speckleRange=1, preFilterCap=31, mode=cv2.STEREO_SGBM_MODE_SGBM_3WAY)
    rc.fh, rc.cxh = rc.f / 2, rc.cx / 2
    return rc


def disparita(rc, L, R):
    Lh = cv2.resize(L, None, fx=.5, fy=.5, interpolation=cv2.INTER_AREA); Rh = cv2.resize(R, None, fx=.5, fy=.5, interpolation=cv2.INTER_AREA)
    dR = rc.sgbm.compute(np.ascontiguousarray(Rh[:, ::-1]), np.ascontiguousarray(Lh[:, ::-1])).astype(np.float32) / 16.0
    dR = dR[:, ::-1].copy()
    xs = np.arange(dR.shape[1], dtype=np.float32)[None, :] + np.maximum(dR, 0)
    dR[(xs >= BAR[0] / 2) & (xs <= BAR[1] / 2)] = -1
    dL = rc.sgbm.compute(Lh, Rh).astype(np.float32) / 16.0
    dL[:, BAR[0] // 2:BAR[1] // 2 + 1] = -1
    return dL, dR


def mappa_classi(js, shape_h):
    """etichetta a mezza ris. della camera destra: indice cosa SAM 3 (>=0) per pixel, -1 = nessuna; per conf crescente (vince la piu' alta)"""
    h, w = shape_h
    lab = np.full((h, w), -1, np.int16); names = []
    for k, dt in enumerate(sorted(js["dets"], key=lambda d: d["cf"])):
        if dt.get("ego") or len(dt["poly"]) < 3 or dt["cf"] < 0.30: continue
        pts = (np.array(dt["poly"], np.float32) / 2).astype(np.int32)
        cv2.fillPoly(lab, [pts], len(names)); names.append(dt["c"])
    return lab, names


def ostacoli(rc, cam, dL, dR, js, stuff):
    """punti stereo alti sul piano -> array (X, Z bici, H, uR, vR (mezza ris. camera destra), classe str)"""
    lab, names = mappa_classi(js, dR.shape)
    out = []
    for disp, xoff, ref in ((dR, XOFF_R, "R"), (dL, XOFF_L, "L")):
        vs, us = np.nonzero(disp > 4.5)
        d = disp[vs, us]
        # controllo sinistra-destra: la disparita' vista dall'altra camera deve tornare (+-1 px). Toglie i falsi abbinamenti
        # sulle facciate ripetitive (finestre) che davano "edifici a 3 m" sul percorso (visto sul f600).
        other = dL if ref == "R" else dR
        uo = np.round(us + d).astype(int) if ref == "R" else np.round(us - d).astype(int)
        inb = (uo >= 0) & (uo < disp.shape[1])
        lr = np.zeros(len(d), bool); lr[inb] = np.abs(other[vs[inb], uo[inb]] - d[inb]) <= 1.0
        vs, us, d = vs[lr], us[lr], d[lr]
        Zc = rc.fh * cam.B / d
        Hh = cam.B * (d - A_PL * (vs - cam.vh)) / (A_PL * d)
        ok = (Hh > H_LO) & (Hh < H_HI) & (Zc > Z_MIN - 0.5) & (Zc < Z_MAX + 1.5)
        vs, us, d, Zc, Hh = vs[ok], us[ok], d[ok], Zc[ok], Hh[ok]
        Xc = (us - rc.cxh) * Zc / rc.fh + xoff
        uR = us if ref == "R" else np.round(us - d).astype(int)
        good = (uR >= 0) & (uR < dR.shape[1])
        X, Z = cam.cam_a_bici(Xc[good], Zc[good])
        out.append((X, Z, Hh[good], uR[good], vs[good]))
    X = np.concatenate([o[0] for o in out]); Z = np.concatenate([o[1] for o in out]); Hh = np.concatenate([o[2] for o in out])
    uR = np.concatenate([o[3] for o in out]); vR = np.concatenate([o[4] for o in out])
    # celle 10 cm: tengo solo celle con >= 4 punti (toglie lo sparpaglio dello stereo)
    if len(X) == 0: return None
    gx = np.floor(X / 0.1).astype(int); gz = np.floor(Z / 0.1).astype(int)
    key = gx * 100000 + gz
    uk, inv, cnt = np.unique(key, return_inverse=True, return_counts=True)
    keep = cnt[inv] >= 4
    X, Z, Hh, uR, vR = X[keep], Z[keep], Hh[keep], uR[keep], vR[keep]
    if len(X) == 0: return None
    # gruppi di celle contigue: un gruppo piccolo e isolato e' rumore stereo (lampione lontano dato a 8 m, visto su f1700)
    gx = np.floor(X / 0.1).astype(int); gz = np.floor(Z / 0.1).astype(int); gx0, gz0 = gx.min(), gz.min()
    grid = np.zeros((gz.max() - gz0 + 1, gx.max() - gx0 + 1), np.int32); np.add.at(grid, (gz - gz0, gx - gx0), 1)
    ncc, cc = cv2.connectedComponents((grid > 0).astype(np.uint8), connectivity=8)
    tot = np.bincount(cc.ravel(), weights=grid.ravel(), minlength=ncc)
    keep = tot[cc[gz - gz0, gx - gx0]] >= MIN_GRUPPO
    X, Z, Hh, uR, vR = X[keep], Z[keep], Hh[keep], uR[keep], vR[keep]
    th = lab[vR, uR]
    st = stuff[np.clip(vR * 100 // dR.shape[0], 0, 99), np.clip(uR * 160 // dR.shape[1], 0, 159)]
    cls = np.array([names[t] if t >= 0 else (STUFF[s] if s < len(STUFF) else "") for t, s in zip(th, st)], dtype=object)
    # via i punti "alti" che la segmentazione dice cielo / niente / superficie guidabile (riflessi sull'asfalto bagnato, lampioni
    # contro il cielo: visti su f1700 e f2600), salvo che una cosa SAM 3 li copra
    no = np.isin(cls, ["cielo", ""] + [STUFF[g] for g in GUIDABILE]) & (th < 0)
    X, Z, Hh, uR, vR, cls = X[~no], Z[~no], Hh[~no], uR[~no], vR[~no], cls[~no]
    return dict(X=X, Z=Z, H=Hh, u=uR, v=vR, c=cls)


# ============================== 3. distanze lungo il percorso ==============================
def percorso_visibile(cam, X, Z):
    """indici del percorso futuro fra Z_MIN e Z_MAX davanti alla camera e dentro l'immagine"""
    u, v, Zc = cam.proietta(X, Z)
    ok = (Zc >= Z_MIN) & (Zc <= Z_MAX) & (u >= 0) & (u < 1280) & (v < 800)
    # mi fermo alla prima uscita dal campo (dopo una curva stretta il percorso rientra da dietro un muro)
    if ok.any():
        first = int(np.argmax(ok)); end = first
        while end + 1 < len(ok) and ok[end + 1]: end += 1
        ok[:] = False; ok[first:end + 1] = True
    return ok


def distanze(obs, Xp, Zp, vis):
    """per ogni punto ostacolo: punto del percorso piu' vicino (solo tratto visibile), distanza perpendicolare con segno (- sx, + dx)"""
    res = dict(sx=None, dx=None, varco=None, sul_percorso=0)
    if obs is None or vis.sum() < 3: return res
    px, pz = Xp[vis], Zp[vis]
    # tratto ricampionato ogni 10 cm
    seg = np.hypot(np.diff(px), np.diff(pz)); sacc = np.concatenate([[0], np.cumsum(seg)])
    if sacc[-1] < 0.5: return res
    ss = np.arange(0, sacc[-1], 0.1); qx = np.interp(ss, sacc, px); qz = np.interp(ss, sacc, pz)
    tx = np.gradient(qx); tz = np.gradient(qz); n = np.hypot(tx, tz) + 1e-9; tx, tz = tx / n, tz / n
    m = (np.abs(obs["X"] - qx.mean()) < 6) & (obs["Z"] > qz.min() - 1) & (obs["Z"] < qz.max() + 1)
    if m.sum() == 0: return res
    OX, OZ, OC = obs["X"][m], obs["Z"][m], obs["c"][m]
    dx = OX[:, None] - qx[None, :]; dz = OZ[:, None] - qz[None, :]
    dd = dx ** 2 + dz ** 2; k = np.argmin(dd, axis=1); dist = np.sqrt(dd[np.arange(len(k)), k])
    side = np.sign(dx[np.arange(len(k)), k] * tz[k] - dz[np.arange(len(k)), k] * tx[k])   # + = a destra del percorso
    interno = (k > 0) & (k < len(qx) - 1)
    sel = interno & (dist < 3.0)
    res["sul_percorso"] = int((sel & (dist < MEZZA_LARG)).sum())
    best = {}
    for lato, sg in (("sx", -1), ("dx", 1)):
        mm = sel & (side == sg)
        if mm.sum() < 3: continue
        # il minimo robusto: 3o punto piu' vicino (un punto isolato non basta)
        o = np.argsort(dist[mm]); j = np.nonzero(mm)[0][o[min(2, len(o) - 1)]]
        cs = OC[np.nonzero(mm)[0][o[:15]]]; cl = max(set(cs), key=list(cs).count) if len(cs) else ""
        res[lato] = dict(d=float(dist[j]), z=float(qz[k[j]]), x=float(qx[k[j]]), c=cl, ox=float(OX[j]), oz=float(OZ[j]))
        best[lato] = (k[mm], dist[mm])
    if "sx" in best and "dx" in best:
        L = np.full(len(qx), np.inf); R = np.full(len(qx), np.inf)
        np.minimum.at(L, best["sx"][0], best["sx"][1]); np.minimum.at(R, best["dx"][0], best["dx"][1])
        g = L + R; kk = int(np.argmin(g))
        if np.isfinite(g[kk]): res["varco"] = dict(w=float(g[kk]), z=float(qz[kk]))
    return res


def mappa_libero(js, stuff):
    """libero (100x160, 1/8 ris. camera destra) = sfondo calpestabile MENO le maschere SAM 3 delle cose (veicoli, persone, paletti,
    cancelli...). Le maschere si disegnano a 1/2 e si riducono con 'basta un pixel' (i pali sottili non spariscono). Ritorna (libero, nome)"""
    nome = np.array([STUFF[v] if v < len(STUFF) else "" for v in stuff.ravel()], dtype=object).reshape(stuff.shape)
    lib = np.isin(stuff, LIBERO)
    occ = np.zeros((400, 640), np.uint8); lab = np.full((400, 640), -1, np.int16); names = []
    for dt in sorted(js["dets"], key=lambda d: d["cf"]):
        if dt.get("ego") or dt["cf"] < 0.35 or len(dt["poly"]) < 3 or dt["c"] in COSE_CALPESTABILI: continue
        pts = (np.array(dt["poly"], np.float32) / 2).astype(np.int32)
        cv2.fillPoly(lab, [pts], len(names)); names.append(dt["c"])
    occ = (lab >= 0).astype(np.uint8)
    occ8 = occ.reshape(100, 4, 160, 4).max(axis=(1, 3)) > 0
    lab8 = lab.reshape(100, 4, 160, 4).max(axis=(1, 3))
    for r, c in zip(*np.nonzero(occ8)): nome[r, c] = names[lab8[r, c]]
    return lib & ~occ8, nome


def spazio_libero(cam, libero, nome, Xp, Zp, vis):
    """lungo il percorso visibile (3-10 m): dalla colonna del percorso cerco a sx e a dx il primo punto NON libero sulla riga della
    strada a quella distanza = punto di contatto a terra di muro/auto/paletto/cordolo -> distanza laterale vera (per un ostacolo con
    fianco verticale il primo pixel non libero sulla riga e' proprio il suo piede a quella Z). Il bordo immagine NON e' un ostacolo."""
    out = dict(sx=None, dx=None, varco=None, frac_libero=None)
    if vis.sum() == 0: return out
    u, v, Zc = cam.proietta(Xp[vis], Zp[vis])
    best = {"sx": None, "dx": None}; nl = 0; nt = 0; cand = {"sx": [], "dx": []}; gaps = []; righe_viste = set()
    for ui, vi, zc, xp, zp in zip(u, v, Zc, Xp[vis], Zp[vis]):
        r = int(vi // 8); c = int(ui // 8)
        if not (0 <= r < 100 and 0 <= c < 160) or (r, c) in righe_viste: continue
        righe_viste.add((r, c)); nt += 1
        if not libero[r, c]: continue
        nl += 1
        l = c
        while l > 0 and libero[r, l - 1]: l -= 1
        rr = c
        while rr < 159 and libero[r, rr + 1]: rr += 1
        dd = {}
        for lato, col, nxt in (("sx", l * 8, l - 1), ("dx", (rr + 1) * 8, rr + 1)):
            if nxt < 0 or nxt > 159: continue
            # il bordo vale solo se e' il PIEDE dell'ostacolo a questa distanza: sotto (1-2 celle) dev'esserci di nuovo libero.
            # Se sotto e' ancora occupato, l'ostacolo e' piu' VICINO e copre la strada dietro (paletto a 4 m che copre il percorso a 8 m)
            # (misuro la colonna di bordo e quella dopo, verso l'ostacolo: un palo inclinato nell'immagine sfugge a una colonna sola).
            # Soglia 4 celle (32 px): un muro parallelo scende di 1-2 celle in 2 colonne, un palo a 4 m che copre gli 8 m di ~17.
            corsa = 0
            for cc in ((nxt, nxt + 1) if lato == "dx" else (nxt, nxt - 1)):
                if not 0 <= cc <= 159: continue
                k = r
                while k + 1 <= 99 and not libero[k + 1, cc]: k += 1
                corsa = max(corsa, k - r)
            if corsa > 4: continue
            Xe, Ze = cam.terra(col, vi)
            dd[lato] = abs(float(Xe) - xp)
            cand[lato].append(dict(d=dd[lato], z=float(zc), x=xp, ox=float(Xe), oz=float(Ze), c=str(nome[r, nxt])))
        if len(dd) == 2: gaps.append(dict(w=dd["sx"] + dd["dx"], z=float(zc)))
    # minimo ROBUSTO: il 2o valore piu' piccolo lungo il percorso (una riga sola di segmentazione sbagliata non basta)
    for lato in ("sx", "dx"):
        c = sorted(cand[lato], key=lambda o: o["d"])
        if len(c) >= 2: best[lato] = c[1]
    g = sorted(gaps, key=lambda o: o["w"])
    gap = g[1] if len(g) >= 2 else None
    out.update(best); out["varco"] = gap; out["frac_libero"] = None if nt == 0 else round(nl / nt, 2)
    return out


def orizzonte_frame(dL):
    """riga dell'orizzonte (mezza ris.) del piano strada nel fotogramma: pendenza a del piano FISSA, si stima solo vh come moda di
    v - d/a sui pixel bassi (come depth_seg_001.ground_vh). Segue il beccheggio (frenate) meglio del piano fisso. None se poca strada."""
    sub = dL[240:, 60:580]; vs, us = np.nonzero(sub > 5)
    if len(vs) < 1500: return None
    vh = (vs + 240) - sub[vs, us] / A_PL
    h, e = np.histogram(vh, bins=np.arange(150, 320, 2))
    if h.max() < 0.08 * len(vs): return None
    c = 0.5 * (e[h.argmax()] + e[h.argmax() + 1])
    return float(np.median(vh[np.abs(vh - c) < 6]))


def bordi_guidabile(cam, stuff, Xp, Zp, vis):
    """distanza dal bordo del guidabile (strada/strisce/linee) a sx e dx del percorso, lungo il tratto visibile"""
    out = dict(sx=None, dx=None, su_guidabile=None)
    if vis.sum() == 0: return out
    u, v, Zc = cam.proietta(Xp[vis], Zp[vis])
    gd = np.isin(stuff, GUIDABILE)
    nsu = 0; ntot = 0; best = {"sx": None, "dx": None}
    for ui, vi, zc, xp, zp in zip(u, v, Zc, Xp[vis], Zp[vis]):
        r = int(vi // 8); c = int(ui // 8)
        if not (0 <= r < 100 and 0 <= c < 160): continue
        ntot += 1
        if not gd[r, c]: continue
        nsu += 1
        l = c
        while l > 0 and gd[r, l - 1]: l -= 1
        rr = c
        while rr < 159 and gd[r, rr + 1]: rr += 1
        for lato, col, nxt in (("sx", l * 8, l - 1), ("dx", (rr + 1) * 8, rr + 1)):
            if nxt < 0 or nxt > 159: continue               # il guidabile arriva al bordo immagine: bordo non visto
            Xe, Ze = cam.terra(col, vi)
            dd = abs(float(Xe) - xp)
            if best[lato] is None or dd < best[lato]["d"]:
                s = int(stuff[r, nxt]); best[lato] = dict(d=dd, z=float(zc), c=STUFF[s] if s < len(STUFF) else "")
    out.update(best); out["su_guidabile"] = None if ntot == 0 else round(nsu / ntot, 2)
    return out


def veicoli_fermi(js, js_prev, ds_ego):
    """veicoli SAM 3 che si avvicinano quanto la bici avanza (fermi): lista di (x, z) nel riferimento camera"""
    out = []
    for dt in js["dets"]:
        if categoria(dt["c"]) != "auto" or dt.get("x") is None: continue
        z = P.zeta(dt)
        if z is None or not (2.0 <= z <= 15.0): continue
        fermo = None
        if js_prev is not None:
            for dp in js_prev["dets"]:
                if categoria(dp["c"]) != "auto" or dp.get("x") is None: continue
                zp = P.zeta(dp)
                if zp is None or abs(dp["x"] - dt["x"]) > 1.0: continue
                avv = zp - z
                if abs(avv - ds_ego) < max(0.6, 0.3 * ds_ego): fermo = True; break
                fermo = False
        out.append(dict(x=dt["x"], z=z, box=dt["box"], fermo=fermo, c=dt["c"]))
    return out


# ============================== 5. casi dubbi (preparati, NON in coda) ==============================
def casi_dubbi_traiettoria(righe, scrivi_in=None):
    """passaggi stretti e scarti per auto ferma -> casi nel formato della coda (stage "traiettoria").
    Un caso per EPISODIO (fotogrammi segnati a meno di EPISODIO_GAP_S l'uno dall'altro). Ritorna la lista; scrive i file SOLO se
    scrivi_in e' una cartella (oggi non si usa: la coda la decide il capo)."""
    seg = [r for r in righe if r["flag_stretto"] or r["flag_scarto_auto"]]
    ep = []
    for r in seg:
        if ep and r["t_wall"] - ep[-1][-1]["t_wall"] <= EPISODIO_GAP_S: ep[-1].append(r)
        else: ep.append([r])
    casi = []
    for e in ep:
        tipo = "scarto_auto_ferma" if any(r["flag_scarto_auto"] for r in e) else "passaggio_stretto"
        km = min(e, key=lambda r: min(float(x) for x in (r["margine_sx_m"], r["margine_dx_m"], 9.0) if x != ""))
        cid = hashlib.sha1(f"traiettoria|{SESS}|{e[0]['frame']}|{e[-1]['frame']}".encode()).hexdigest()[:12]
        gg = f"{SESS[14:16]}/{SESS[12:14]}" if SESS.startswith("session_") else "?"
        ms, md = km["margine_sx_m"], km["margine_dx_m"]
        domanda = (f"Giro #001 del {gg}, a {km['t_video_s']:.1f} s dal'inizio (fotogramma {km['frame']}): "
                   + ("hai scartato un'auto ferma che era sulla linea dritta. " if tipo == "scarto_auto_ferma" else "passaggio stretto. ")
                   + f"Margine misurato dal bordo ruota: sx {ms if ms != '' else '-'} m ({km['ost_sx_cat'] or '-'}), dx {md if md != '' else '-'} m ({km['ost_dx_cat'] or '-'}). "
                   "La linea che hai tenuto e' quella che vuoi insegnare?")
        casi.append({
            "id": cid, "session": SESS, "frame_range": [str(e[0]["frame"]), str(e[-1]["frame"])], "stage": "traiettoria",
            "created": f"{SESS[8:12]}-{SESS[12:14]}-{SESS[14:16]}",
            "scene_summary": {"classes": sorted({r["ost_sx_cls"] for r in e if r["ost_sx_cls"]} | {r["ost_dx_cls"] for r in e if r["ost_dx_cls"]}),
                              "distances_m": {"margine_sx_min": ms, "margine_dx_min": md, "varco_min": km["varco_m"]},
                              "traiettoria": {"scarto_10m": km["x_10m"], "k_fut_3s": km["k_fut_3s"], "tipo": tipo},
                              "sensors": {"v_kmh": round(km["v_ms"] * 3.6, 1), "sterzo_gradi": km["sterzo_deg"]}},
            "frame_ref": None,
            "candidate_interpretations": [{"reading": f"regola: {tipo.replace('_', ' ')}", "confidence": 0.5}],
            "question": domanda,
            "options": ["si', linea giusta da insegnare", "troppo vicino: passa piu' largo", "avrei dovuto fermarmi",
                        "la misura e' sbagliata (ostacolo non c'e' / e' piu' lontano)", "Altro"],
            "is_general": False, "status": "open",
            "contesto": {"unita": "asmile-001", "video": f"asmile-loggers/asmile-001/{SESS}_left.h264",
                         "immagine": "camera destra fisica rettificata; verde = percorso futuro 5 s (asse anteriore), linee = bordi ruote 1.10 m"},
        })
    if scrivi_in:
        for c in casi: json.dump(c, open(os.path.join(scrivi_in, c["id"] + ".json"), "w"), ensure_ascii=False, indent=1)
    return casi


# ============================== disegno ==============================
def disegna(img_gray, cam, X, Z, ts, t0, vis, ris=None, bordi=None, titolo=""):
    img = cv2.cvtColor(img_gray, cv2.COLOR_GRAY2BGR)
    u, v, Zc = cam.proietta(X, Z)
    ok = (Zc > 2.5) & np.isfinite(u)
    for side in (-MEZZA_LARG, 0.0, MEZZA_LARG):
        # bordo ruota: spostamento perpendicolare al percorso
        tx = np.gradient(X); tz = np.gradient(Z); n = np.hypot(tx, tz) + 1e-9
        Xs, Zs = X + side * tz / n, Z - side * tx / n
        uu, vv, zz = cam.proietta(Xs, Zs)
        pts = [(int(a), int(b)) for a, b, z, o in zip(uu, vv, zz, ok) if o and z > 2.5 and -2000 < a < 3300 and b < 900]
        if len(pts) > 1:
            cv2.polylines(img, [np.array(pts, np.int32)], False, (0, 255, 0) if side == 0 else (0, 200, 0), 3 if side == 0 else 1, cv2.LINE_AA)
    for sec in (1, 2, 3, 4, 5):
        j = int(np.argmin(np.abs(ts - (t0 + sec))))
        if ok[j] and 0 <= u[j] < 1280 and v[j] < 800:
            cv2.circle(img, (int(u[j]), int(v[j])), 6, (0, 255, 255), -1)
            cv2.putText(img, f"{sec}s", (int(u[j]) + 8, int(v[j])), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 255, 255), 2)
    if ris:
        for lato, col in (("sx", (255, 120, 0)), ("dx", (0, 0, 255))):
            o = ris.get(lato)
            if not o or o["d"] > 3.0: continue
            ua, va, _ = cam.proietta(o["ox"], o["oz"]); ub, vb, _ = cam.proietta(o["x"], o["z"])
            if np.isfinite(ua) and np.isfinite(ub):
                cv2.line(img, (int(ua), int(va)), (int(ub), int(vb)), col, 2)
                cv2.putText(img, f"{o['c']} {o['d']:.2f}m (marg {o['d'] - MEZZA_LARG:+.2f})", (int(min(max(ua, 5), 1000)), int(va) - 8),
                            cv2.FONT_HERSHEY_SIMPLEX, 0.6, col, 2)
    if bordi:
        y = 60
        for lato in ("sx", "dx"):
            b = bordi.get(lato)
            if b: cv2.putText(img, f"bordo guidabile {lato}: {b['d']:.2f} m ({b['c']}) a {b['z']:.1f} m", (10, y), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 255, 255), 2); y += 24
    cv2.putText(img, titolo, (10, 30), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (255, 255, 255), 2)
    return img


# ============================== sottocomandi ==============================
def frame_times():
    fr = list(csv.DictReader(open(os.path.join(D.LOGS, SESS, "frames_left.csv"))))
    off = json.load(open(os.path.join(D.LOGS, SESS, "metadata.json")))["clock_map_start"]["wall_minus_boottime_s"]
    return np.array([int(r["t_ms"]) / 1000 + off for r in fr])


def video_paths():
    return os.path.join(D.LOGS, f"{SESS}_right.h264"), os.path.join(D.LOGS, f"{SESS}_left.h264")   # calib-left (sx fisica), calib-right (dx fisica)


def cmd_fuga(a):
    """punto di fuga del moto (FOE) sui rettilinei: flusso KLT fra i e i+3 sulla camera destra rettificata.
    imbardata camera = -atan((u_fuga - cx)/f); la riga del punto di fuga = orizzonte (controllo del piano fisso, 2*vh = 455)."""
    odo = Odo(); tf = frame_times(); rc = D.Rect(D.CALIB)
    cand = []
    from scipy.ndimage import uniform_filter1d
    gzs = uniform_filter1d(odo.gz, 10)
    for i in range(0, len(tf) - 3, 3):
        t = tf[i]; w = (odo.t > t - 0.3) & (odo.t < t + 0.5)
        if w.sum() < 20: continue
        if np.min(odo.v[w]) > 1.5 and np.max(np.abs(gzs[w])) < 3.0: cand.append(i)
    print("fotogrammi rettilineo candidati:", len(cand))
    want = set(cand) | {i + 3 for i in cand}
    vL, vR = video_paths(); buf = {}; fx_all = []
    for i, Rr in enumerate(D.gray_frames(vR)):
        if i > max(want): break
        if i not in want: continue
        R = cv2.remap(Rr, rc.r["m2x"], rc.r["m2y"], cv2.INTER_LINEAR); buf[i] = R
        j = i - 3
        if j in buf and j in cand:
            A = buf.pop(j)
            p0 = cv2.goodFeaturesToTrack(A, 600, 0.01, 12, mask=None)
            if p0 is None: continue
            p1, st, _ = cv2.calcOpticalFlowPyrLK(A, R, p0, None, winSize=(21, 21), maxLevel=3)
            p0 = p0.reshape(-1, 2)[st.ravel() == 1]; p1 = p1.reshape(-1, 2)[st.ravel() == 1]
            fl = p1 - p0; mag = np.hypot(*fl.T)
            m = (mag > 1.5) & (p0[:, 1] > 120) & (p0[:, 1] < 760)
            if m.sum() < 40: continue
            p, f = p0[m], fl[m]
            # f_y*fx - f_x*fy = f_y*u - f_x*v ; RANSAC
            Am = np.stack([f[:, 1], -f[:, 0]], 1); bm = f[:, 1] * p[:, 0] - f[:, 0] * p[:, 1]
            rng = np.random.default_rng(i); best = None
            for _ in range(300):
                s = rng.choice(len(p), 2, replace=False)
                try: sol = np.linalg.solve(Am[s], bm[s])
                except np.linalg.LinAlgError: continue
                dirv = p - sol; cosang = np.abs((dirv * f).sum(1)) / (np.hypot(*dirv.T) * mag[m] + 1e-9)
                inl = cosang > np.cos(np.radians(4))
                if best is None or inl.sum() > best[0]: best = (inl.sum(), inl)
            if best is None or best[0] < 30: continue
            sol = np.linalg.lstsq(Am[best[1]], bm[best[1]], rcond=None)[0]
            if 0 < sol[0] < 1280 and 100 < sol[1] < 800: fx_all.append((j, float(sol[0]), float(sol[1]), int(best[0])))
        for k in [k for k in buf if k < i - 6]: buf.pop(k)
    F = np.array(fx_all)
    print("stime riuscite:", len(F))
    ux, vy = np.median(F[:, 1]), np.median(F[:, 2])
    q = lambda x: np.percentile(x, [25, 75])
    yaw = -np.arctan((ux - rc.cx) / rc.f)
    print(f"punto di fuga mediano u={ux:.1f} (IQR {q(F[:, 1])}), v={vy:.1f} (IQR {q(F[:, 2])}); cx={rc.cx:.1f}, orizzonte piano fisso={2 * VH_PL:.1f}")
    print(f"imbardata camera = {np.degrees(yaw):+.2f} gradi (+ = camera guarda a destra)")
    g = dict(unita="asmile-001", sessione=SESS, yaw_cam_rad=float(yaw), yaw_cam_deg=float(np.degrees(yaw)), u_fuga=float(ux), v_fuga=float(vy),
             u_fuga_iqr=[float(x) for x in q(F[:, 1])], v_fuga_iqr=[float(x) for x in q(F[:, 2])], n_stime=int(len(F)), cx_rett=float(rc.cx),
             orizzonte_piano_fisso=2 * VH_PL, metodo="FOE da flusso KLT i->i+3 su rettilinei (v>1.5 m/s, |gz| media 0.2 s <3 dps), camera destra rettificata",
             valido_per="SOLO #001 con il montaggio camere del 09/11 (calib VALIDATA)")
    json.dump(g, open(GEO_JSON, "w"), indent=1)
    print("scritto", GEO_JSON)


def cmd_verifica(a):
    """punti a terra (guidabile + disparita' sul piano) al fotogramma j, seguiti con KLT fino a j+DT; previsti con odometria + piano + imbardata camera."""
    odo = Odo(); tf = frame_times(); rc = setup_stereo(); yaw, _ = carica_geo()
    cam = Cam(rc, yaw_cam=0.0 if a.senza_yaw else yaw)
    segs = {int(re.findall(r"f(\d+)\.json", f)[0]): f for f in glob.glob(os.path.join(SEG, "f*.json"))}
    DT = a.dt
    starts = [j for j in sorted(segs) if j % 5 == 0 and odo.stato(tf[j])[0] > 1.5 and j + DT < len(tf)]
    print("partenze:", len(starts))
    need = set(); [need.update(range(j, j + DT + 1)) for j in starts]
    if not need:   # 21/12: senza fotogrammi segmentati in SEG (formato f*.json) non c'e' niente da fare: dirlo, non crollare
        print(f"niente fotogrammi segmentati in {SEG}: traiettoria saltata"); return
    vL, vR = video_paths(); act = {}; errs = []; tracce = []
    lag = a.lag
    for i, (Lr, Rr) in enumerate(CS.zip_coppie(vL, vR)):
        if Rr is None:   # coppia oltre 5 ms o senza scatto (coppie_stereo, come a bordo)
            continue
        if i > max(need): break
        if i not in need: continue
        R = cv2.remap(Rr, rc.r["m2x"], rc.r["m2y"], cv2.INTER_LINEAR)
        if i in starts:
            L = cv2.remap(Lr, rc.r["m1x"], rc.r["m1y"], cv2.INTER_LINEAR)
            dL, dR = disparita(rc, L, R)
            stuff = np.load(os.path.join(SEG, f"stuff_f{i:06d}.npy"))
            gd = cv2.resize(np.isin(stuff, GUIDABILE).astype(np.uint8), (1280, 800), interpolation=cv2.INTER_NEAREST)
            vv = np.arange(400)[:, None] * np.ones((1, 640))
            onplane = (np.abs(dR - A_PL * (vv - VH_PL)) < 0.8) & (dR > 4)
            mk = gd & cv2.resize(onplane.astype(np.uint8), (1280, 800), interpolation=cv2.INTER_NEAREST)
            mk[:2 * int(VH_PL + rc.fh * 0.19656 / (A_PL * 14)), :] = 0       # solo entro 14 m
            p0 = cv2.goodFeaturesToTrack(R, 600, 0.003, 8, mask=mk.astype(np.uint8) * 255)
            if p0 is not None: act[i] = dict(p0=p0.reshape(-1, 2), p=p0.astype(np.float32), prev=R, ok=np.ones(len(p0), bool))
        for j in list(act):
            if j == i: continue
            s = act[j]
            p1, st, _ = cv2.calcOpticalFlowPyrLK(s["prev"], R, s["p"], None, winSize=(21, 21), maxLevel=3)
            pb, st2, _ = cv2.calcOpticalFlowPyrLK(R, s["prev"], p1, None, winSize=(21, 21), maxLevel=3)
            fb = np.hypot(*(pb - s["p"]).reshape(-1, 2).T)
            s["ok"] &= (st.ravel() == 1) & (st2.ravel() == 1) & (fb < 1.0); s["p"] = p1; s["prev"] = R
            if i == j + DT:
                q0 = s["p0"][s["ok"]]; q1 = s["p"].reshape(-1, 2)[s["ok"]]
                if len(q0):
                    X0, Z0 = cam.terra(q0[:, 0], q0[:, 1])
                    t0, t1 = tf[j] + lag, tf[i] + lag
                    F0, R0, p0_ = odo.pose(t0)
                    Fw = F0 + Z0 * np.cos(p0_) - X0 * np.sin(p0_); Rw = R0 + Z0 * np.sin(p0_) + X0 * np.cos(p0_)
                    X1, Z1 = odo.to_body(t1, Fw, Rw)
                    u1, v1, Zc1 = cam.proietta(X1, Z1)
                    Xo, Zo = cam.terra(q1[:, 0], q1[:, 1])         # posizione vista (a terra) al tempo t1
                    tracce.append((j, i, q0, q1))
                    for k in range(len(q0)):
                        if 3.2 <= Zc1[k] <= 12:
                            errs.append((j, Zc1[k], (q1[k, 0] - u1[k]) * Zc1[k] / rc.f, Zo[k] - Z1[k], q1[k, 0] - u1[k], q1[k, 1] - v1[k], odo.stato(t0)[1]))
                del act[j]
    E = np.array(errs)
    print(f"punti verificati: {len(E)} da {len(set(E[:, 0].astype(int)))} partenze (DT={DT} fotogrammi, lag={lag:+.3f} s, yaw={'0' if a.senza_yaw else f'{np.degrees(yaw):+.2f}'} gradi)")
    # mediana per partenza (un fotogramma = un voto) poi statistiche
    for lo, hi in ((3.2, 4.5), (4.5, 5.5), (5.5, 7), (7, 9), (9, 12)):
        m = (E[:, 1] >= lo) & (E[:, 1] < hi)
        if m.sum() < 5: continue
        per = [np.median(E[m & (E[:, 0] == j), 2]) for j in set(E[m, 0].astype(int))]
        per = np.array(per)
        print(f"  Z {lo:4.1f}-{hi:4.1f} m: n={m.sum():5d} partenze={len(per):3d} | errore laterale mediano {100 * np.median(per):+6.1f} cm, "
              f"|err| mediano {100 * np.median(np.abs(per)):5.1f} cm, p90 {100 * np.percentile(np.abs(per), 90):5.1f} cm | "
              f"errore in profondita' mediano {100 * np.median(E[m, 3]):+6.1f} cm, dv {np.median(E[m, 5]):+.1f} px")
    curv = np.abs(E[:, 6]) > 8
    for nome, m in (("rettilineo |gz|<8", ~curv), ("curva |gz|>8", curv)):
        mm = m & (E[:, 1] >= 4) & (E[:, 1] < 6.5)
        if mm.sum() > 5: print(f"  {nome} a 4-6.5 m: |err lat| mediano {100 * np.median(np.abs(E[mm, 2])):.1f} cm, p90 {100 * np.percentile(np.abs(E[mm, 2]), 90):.1f} cm (n={mm.sum()})")
    if a.salva:
        import pickle; pickle.dump(dict(E=E, tracce=tracce), open(a.salva, "wb"))


def cmd_run(a):
    odo = Odo(); tf = frame_times(); rc = setup_stereo(); yaw, geo = carica_geo()
    segs = sorted(int(re.findall(r"f(\d+)\.json", f)[0]) for f in glob.glob(os.path.join(SEG, "f*.json")))
    segs = [j for j in segs if j % 5 == 0]                     # griglia 3 Hz (i fotogrammi extra delle frenate fuori)
    ctrl = set(int(x) for x in a.controllo.split(",")) if a.controllo else set()
    need = set(segs) | {j + a.dopo for j in ctrl}
    if not need:   # 21/12: senza fotogrammi segmentati in SEG (formato f*.json) non c'e' niente da fare: dirlo, non crollare
        print(f"niente fotogrammi segmentati in {SEG}: traiettoria saltata"); return
    vL, vR = video_paths(); righe = []; js_prev = None; t_prev = None
    T0 = tf[0]; pend = {}; cams = {}
    os.makedirs(IMG_DIR, exist_ok=True)
    for i, (Lr, Rr) in enumerate(CS.zip_coppie(vL, vR)):
        if Rr is None:   # coppia oltre 5 ms o senza scatto (coppie_stereo, come a bordo)
            continue
        if i > max(need): break
        if i not in need: continue
        R = cv2.remap(Rr, rc.r["m2x"], rc.r["m2y"], cv2.INTER_LINEAR)
        L = cv2.remap(Lr, rc.r["m1x"], rc.r["m1y"], cv2.INTER_LINEAR)
        dL, dR = disparita(rc, L, R)
        vh_f = orizzonte_frame(dL)
        cam = Cam(rc, yaw_cam=yaw, vh=vh_f if vh_f is not None else VH_PL)
        if i - a.dopo in pend:                                  # fotogramma DOPO s secondi, per il controllo a occhio
            j = i - a.dopo; A, (Xj, Zj) = pend.pop(j)
            ts, X, Z = odo.futuro(tf[i]); vis = percorso_visibile(cam, X, Z)
            Bimg = disegna(R, cam, X, Z, ts, tf[i], vis, titolo=f"f{i} = +{a.dopo / 15:.0f} s (percorso da qui)")
            sbs = np.hstack([cv2.resize(A, (960, 600)), cv2.resize(Bimg, (960, 600))])
            cv2.imwrite(os.path.join(IMG_DIR, f"traiettoria_001_{SESS[8:16]}_f{j:05d}.jpg"), sbs, [cv2.IMWRITE_JPEG_QUALITY, 80])
        if i not in segs: continue
        js = json.load(open(os.path.join(SEG, f"f{i:06d}.json")))
        stuff = np.load(os.path.join(SEG, f"stuff_f{i:06d}.npy"))
        t = tf[i]
        v, gz, st = odo.stato(t)
        ts, X, Z = odo.futuro(t)
        vis = percorso_visibile(cam, X, Z)
        lib, nome = mappa_libero(js, stuff)
        sl = spazio_libero(cam, lib, nome, X, Z, vis) if v > 0.3 else dict(sx=None, dx=None, varco=None, frac_libero=None)
        obs = ostacoli(rc, cam, dL, dR, js, stuff) if v > 0.3 else None
        ris = distanze(obs, X, Z, vis) if obs is not None else dict(sx=None, dx=None, varco=None, sul_percorso=0)
        t3 = min(t + 3, odo.fine(t, 3.0))                              # 21/12: niente svolte fatte da fermo dopo la fermata
        psi3 = float(odo.at(t3, odo.psi) - odo.at(t, odo.psi)); s3 = float(odo.at(t3, odo.s) - odo.at(t, odo.s))
        k3 = psi3 / s3 if s3 > 1.0 else np.nan
        sacc = np.concatenate([[0], np.cumsum(np.hypot(np.diff(X), np.diff(Z)))])
        mono = lambda zmax: np.all(np.diff(Z[Z <= zmax + 0.5]) >= -1e-3)
        x10 = float(np.interp(10.0, Z, X)) if Z.max() >= 10 and mono(10) else np.nan
        x5 = float(np.interp(5.0, Z, X)) if Z.max() >= 5 and mono(5) else np.nan
        k_imu = np.radians(gz) / v if v > 1.0 else np.nan
        k_st = float(odo.at(t, odo.k_st))
        # auto ferma sulla linea dritta e scartata
        dsego = float(odo.at(t, odo.s) - odo.at(t_prev, odo.s)) if t_prev is not None else 0.0
        vf = veicoli_fermi(js, js_prev if (t_prev is not None and t - t_prev < 0.5) else None, dsego)
        scarto = False; auto_info = ""
        for ve in vf:
            if ve["fermo"] is False or not (3.0 <= ve["z"] <= 12.0): continue
            x1 = (ve["box"][0] - rc.cx) * ve["z"] / rc.f + XOFF_R; x2 = (ve["box"][2] - rc.cx) * ve["z"] / rc.f + XOFF_R
            xb = 0.0 if x1 <= 0 <= x2 else min(abs(x1), abs(x2))
            if xb < SCARTO_DRITTO_M and Z.max() >= ve["z"] and mono(ve["z"]):
                xp = float(np.interp(ve["z"], Z, X)); lato_auto = np.sign(0.5 * (x1 + x2))
                if abs(xp) >= SCARTO_LAT_M and np.sign(xp) == -lato_auto:
                    scarto = True; auto_info = f"{ve['c']} z={ve['z']:.1f} x=[{x1:.2f},{x2:.2f}] fermo={ve['fermo']} percorso x={xp:.2f}"
        f = lambda o, k, nd=2: "" if o is None else round(o[k], nd)
        mg = lambda o: "" if o is None else round(o["d"] - MEZZA_LARG, 2)
        margs = [m for m in (mg(sl["sx"]), mg(sl["dx"])) if m != ""]
        stretto = v > 0.8 and ((len(margs) > 0 and min(margs) < STRETTO_MARGINE_M) or (sl["varco"] is not None and sl["varco"]["w"] < STRETTO_VARCO_M))
        r = dict(frame=i, t_ms=js["t_ms"], t_wall=round(t, 3), t_video_s=round(t - T0, 2), v_ms=round(v, 2), sterzo_deg=round(st, 1),
                 gz_dps=round(gz, 1), k_sterzo=round(k_st, 4), k_imu=round(k_imu, 4) if np.isfinite(k_imu) else "",
                 k_fut_3s=round(k3, 4) if np.isfinite(k3) else "", dpsi_3s_deg=round(np.degrees(psi3), 1),
                 x_5m=round(x5, 2) if np.isfinite(x5) else "", x_10m=round(x10, 2) if np.isfinite(x10) else "",
                 percorso_vis_m=round(float(sacc[vis][-1] - sacc[vis][0]), 1) if vis.any() else 0,
                 orizzonte_px=round(2 * cam.vh, 1), orizzonte_stimato=int(vh_f is not None),
                 ost_sx_m=f(sl["sx"], "d"), margine_sx_m=mg(sl["sx"]), ost_sx_z=f(sl["sx"], "z", 1), ost_sx_cls=(sl["sx"] or {}).get("c", ""),
                 ost_sx_cat=categoria((sl["sx"] or {}).get("c", "")),
                 ost_dx_m=f(sl["dx"], "d"), margine_dx_m=mg(sl["dx"]), ost_dx_z=f(sl["dx"], "z", 1), ost_dx_cls=(sl["dx"] or {}).get("c", ""),
                 ost_dx_cat=categoria((sl["dx"] or {}).get("c", "")),
                 varco_m=f(sl["varco"], "w"), varco_z=f(sl["varco"], "z", 1),
                 frac_percorso_libero=sl["frac_libero"] if sl["frac_libero"] is not None else "",
                 stereo_sx_m=f(ris["sx"], "d"), stereo_sx_cls=(ris["sx"] or {}).get("c", ""), stereo_dx_m=f(ris["dx"], "d"),
                 stereo_dx_cls=(ris["dx"] or {}).get("c", ""), stereo_punti_sul_percorso=ris["sul_percorso"],
                 auto_ferma_scartata=auto_info, flag_stretto=int(stretto), flag_scarto_auto=int(scarto))
        righe.append(r)
        if i in ctrl:
            tit = f"f{i} t={t - T0:.1f}s v={v * 3.6:.1f} km/h sterzo {st:+.0f} | verde=percorso 5 s, linee=ruote 1.10 m"
            pend[i] = (disegna(R, cam, X, Z, ts, t, vis, sl, None, tit), (X, Z))
        js_prev, t_prev = js, t
        if len(righe) % 50 == 0: print(len(righe), "fotogrammi", flush=True)
    if a.solo_immagini: return
    cols = list(righe[0].keys())
    with open(OUT_CSV, "w", newline="") as fo:
        w = csv.DictWriter(fo, fieldnames=cols); w.writeheader(); w.writerows(righe)
    print("scritto", OUT_CSV, len(righe), "righe")
    casi = casi_dubbi_traiettoria(righe)
    print(f"casi dubbi che uscirebbero (NON messi in coda): {len(casi)} = "
          f"{sum(c['scene_summary']['traiettoria']['tipo'] == 'passaggio_stretto' for c in casi)} passaggi stretti + "
          f"{sum(c['scene_summary']['traiettoria']['tipo'] == 'scarto_auto_ferma' for c in casi)} scarti per auto ferma")
    for c in casi: print("  ", c["frame_range"], c["scene_summary"]["traiettoria"]["tipo"], c["scene_summary"]["distances_m"], c["scene_summary"]["classes"])


def main():
    ap = argparse.ArgumentParser(); sp = ap.add_subparsers(dest="cmd", required=True)
    sp.add_parser("fuga")
    v = sp.add_parser("verifica"); v.add_argument("--dt", type=int, default=10); v.add_argument("--lag", type=float, default=0.0)
    v.add_argument("--senza_yaw", action="store_true"); v.add_argument("--salva", default=None)
    r = sp.add_parser("run"); r.add_argument("--controllo", default=""); r.add_argument("--dopo", type=int, default=30)
    r.add_argument("--solo_immagini", action="store_true")
    for x in (v, r):        # maestro automatico: una sessione #001 qualsiasi (default = giro 25/11 09:50, invariato)
        x.add_argument("--sessione", default=None); x.add_argument("--seg", default=None, help="cartella f*.json + stuff_f*.npy")
        x.add_argument("--out", default=None, help="CSV di uscita")
    a = ap.parse_args()
    global SESS, SEG, OUT_CSV
    if getattr(a, "sessione", None):
        SESS = a.sessione
        SEG = a.seg or os.path.join(ROOT, "asmile-loggers", "_seg_sam3", "set_manovre_001", SESS)
        OUT_CSV = a.out or os.path.join(HERE, f"traiettoria_001_{SESS[8:]}.csv")
    {"fuga": cmd_fuga, "verifica": cmd_verifica, "run": cmd_run}[a.cmd](a)


if __name__ == "__main__":
    main()
