#!/usr/bin/env python3
"""cercatore.py — il cercatore di cose nuove di Asmile, versione 1 (Fonderia 21/12/2026: fonderia/cercatore_20261221/).

Daniele 21/12: «il cercatore deve trovare tutti i segmenti nuovi nei video e tralasciare quelli che riconosciamo gia' molto bene.
oppure trovare e segnare quelli che riconosciamo bene ma non benissimo». Sostituisce cose_nuove_1hz in maestro_auto.py.

Rilevatori (in ordine di priorita'):
  S   Asmile contraddice se stesso (registro di bordo): oggetto DENTRO il corridoio a < 2,5 m ma motivo 'libero'. Costo zero.
  S2  Asmile frena/si ferma su una cosa che per il maestro e' PIATTA (strisce, linee, strada): "fermata senza motivo".
  R/N accordo Asmile (rete di bordo s4m int8, dalla cache della testa cordoli) contro maestro (SAM 3 + Mask2Former) per
      CLASSE x ZONA con classi equivalenti: molto_bene (si tralascia) / bene_non_benissimo (si segna) / poco (nuovo per Asmile).
  NB  blocchi: cosa alta sopra il piano nel corridoio che NESSUNA classe del maestro copre (nuovo vero).
  NS  superfici diverse dentro una classe piatta (es. viale sterrato chiamato 'marciapiede'): aspetto lontano dal prototipo.

Ingressi (solo lettura): asmile-loggers/_seg_auto/<sess>/cn_left/f*.npz (maestro), cache ~/.asmile_seg_models/pi/bordo_snello/
set_cordoli/cache/<sess>/ (Asmile in uso + maestro portato nella camera di Asmile + disparita'; se manca la fa cordoli_estrai.py,
lavoro leggero), registro di bordo asmile-loggers/asmile-001/_asmile_bordo/asmile_*.jsonl (record 'sessione' = nome), sensori
(velocita' SOLO da training/virtuale/velocita_ruota.py), vocali (03_situations/vocali_giro.jsonl, se c'e'). Tempi dei fotogrammi
SOLO da tempi_video.py.
Uscite: asmile-loggers/_cercatore/<sess>/ (elenco.jsonl, immagini intere con maschera, RAPPORTO.md: MAI su git),
training/perception_pipeline/cercatore/catalogo_segmenti.jsonl (catalogo unico, su git: niente percorsi/GPS/t_wall) e
training/perception_pipeline/cercatore/rapporti/RAPPORTO_<sess>.md (numeri, su git).
Soglie: SOLO in soglie.json. Niente Pi, niente GPU, nice 10.

Uso: cercatore.py <sessione> [--unita asmile-001] [--no-immagini] [--no-catalogo]
"""
import argparse, bisect, csv, glob, hashlib, json, math, os, subprocess, sys, time
from collections import defaultdict
from datetime import datetime

import numpy as np, cv2

QUI = os.path.dirname(os.path.abspath(__file__))
ASM = os.path.abspath(os.path.join(QUI, "..", "..", ".."))
sys.path.insert(0, os.path.join(ASM, "training", "perception_pipeline"))
sys.path.insert(0, os.path.join(ASM, "training", "virtuale"))
sys.path.insert(0, os.path.join(ASM, "training", "segmentation", "testa_cordoli"))
import tempi_video                                     # noqa: E402
from velocita_ruota import velocita_ruota              # noqa: E402
import cordoli_geo as G                                # noqa: E402

LOGS = os.path.join(ASM, "asmile-loggers")
SEG = os.path.join(LOGS, "_seg_auto")
BORDO = os.path.join(LOGS, "asmile-001", "_asmile_bordo")
SENS = os.path.join(LOGS, "asmile-001", "_sensors", "sensors")
OUT = os.path.join(LOGS, "_cercatore")
CACHE = os.path.expanduser("~/.asmile_seg_models/pi/bordo_snello/set_cordoli/cache/")
SEG_IN_USO = os.path.expanduser("~/.asmile_seg_models/pi/bordo_snello/chirurgia/"
                                "asmile_seg_ddrnet23slim_r4_512x288_61cl_s4m_s0_int8_nhwc_rs.onnx")
CATALOGO = os.path.join(QUI, "catalogo_segmenti.jsonl")
RAPPORTI = os.path.join(QUI, "rapporti")
VOCALI = os.path.join(ASM, "training", "perception_pipeline", "03_situations", "vocali_giro.jsonl")
VENV = os.path.expanduser("~/.asmile_depth_venv/bin/python")
SOGLIE = json.load(open(os.path.join(QUI, "soglie.json")))
CLASSI = {c["id"]: c for c in json.load(open(os.path.join(ASM, "training", "segmentation", "modello_pi", "classi_pi.json")))["classi"]}
NOME = {i: c["it"] for i, c in CLASSI.items()}

# ---------------------------------------------------------------- classi equivalenti (aiengineer §2.2 + richiesta di Daniele)
# stessa classe "di sostanza": un disaccordo dentro il gruppo NON e' un errore di Asmile. Mai equivalenti: marciapiede/strada,
# cordolo/marciapiede, persona/altro, gradino/piano.
GRUPPI = {
    "strada": [43, 44, 32, 40, 54, 52],                 # strada = strisce = segnaletica = freccia = linee = tombino
    "edifici": [49, 50, 41, 26, 25, 39, 37],            # edifici = muri = facciata a vetri = vetrina = porte = arco
    "recinzione": [23, 24, 55, 22, 29],                 # recinzione = ringhiera = cancello = griglia
    "persona": [0, 1, 58, 20, 21],
    "veicolo": [4, 5, 6, 7, 8, 57],
    "bici": [2, 3],
    "palo": [16, 59, 12, 38],                            # palo = palo_cartello = cartello = lampione
    "bidone": [18, 60],
    "buca": [30, 53],
    "animale": [9, 10, 34, 35, 36, 56],
}
GR = {i: i for i in CLASSI}
for k, ids in GRUPPI.items():
    for i in ids:
        GR[i] = ids[0]
GR_LUT = np.full(256, 255, np.int16)
for i, g in GR.items():
    GR_LUT[i] = g
SICUREZZA = set(GRUPPI["persona"] + GRUPPI["veicolo"] + GRUPPI["bici"] + GRUPPI["buca"] + GRUPPI["animale"]
                + [11, 13, 14, 15, 17, 27, 28, 31, 33, 46])
PIATTE = set(GRUPPI["strada"] + [33, 45, 47])          # superfici su cui si va (o quasi)
SFONDO_LONTANO = {51} | set(GRUPPI["edifici"])          # cielo, edifici/muri: mai dubbi, mai lista del maestro fuori dal corridoio
SEGNALI = {11, 13, 33, 44, 32, 40}
ZONE = ("Z1", "Z2", "Z3", "Z4")


def gruppo_nome(i):
    for k, ids in GRUPPI.items():
        if i in ids:
            return k
    return NOME.get(i, str(i))


def wilson_basso(k, n, z=1.96):
    if n == 0:
        return 0.0
    p = k / n; d = 1 + z * z / n
    return max(0.0, (p + z * z / (2 * n) - z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n))) / d)


def stato_cella(n, k, p5, cls):
    s = SOGLIE; w = wilson_basso(k, n)
    if n >= s["molto_bene"]["n_min"] and w >= s["molto_bene"]["wilson_min"] and \
            (cls not in SICUREZZA or p5 >= s["molto_bene"]["p5_sicurezza_min"]):
        return "molto_bene", w
    if n < s["bene_non_benissimo"]["n_min"]:
        return ("poco" if n >= 3 and k / n < 0.5 else "pochi_dati"), w
    if w >= s["bene_non_benissimo"]["wilson_min"] or (n and k / n >= 0.7):
        return "bene_non_benissimo", w
    return "poco", w


# ---------------------------------------------------------------- tempi, registro, sensori, vocali
def tempi_sessione(sess):
    sd = os.path.join(LOGS, "asmile-001", sess)
    tL = tempi_video.tempi(os.path.join(sd, "frames_left.csv")); tR = tempi_video.tempi(os.path.join(sd, "frames_right.csv"))
    if not tL or not tR:
        raise SystemExit(f"{sess}: mancano frames_left/right.csv")
    return tL, tR, min(tL[0], tR[0])


def registro_di(sess):
    """il file asmile_*.jsonl il cui record 'sessione' dice <sess> (il nome del file puo' differire di qualche secondo)."""
    for p in sorted(glob.glob(os.path.join(BORDO, "asmile_*.jsonl"))):
        with open(p) as fh:
            for k, l in enumerate(fh):
                if '"sessione"' in l and '"cosa":"sessione"' in l.replace(" ", ""):
                    if json.loads(l).get("sessione") == sess:
                        return p
                if k > 200:
                    break
    return None


def leggi_registro(p):
    rec, sha = [], None
    scarto = None
    for l in open(p, errors="ignore"):
        if scarto is None and '"cosa":"sessione"' in l:
            r = json.loads(l); scarto = r["t_wall"] - r["t_ms_reg"] / 1000.0     # ora vera - orologio di avvio (solo per i sensori)
        if '"cosa":"seg_modello"' in l:
            sha = json.loads(l).get("sha256")
        if not any(f'"cosa":"{c}"' in l for c in ("campione", "stretto", "emergenza", "frenata", "pronto")):
            continue
        try:
            r = json.loads(l)
        except ValueError:
            continue
        rec.append(dict(cosa=r["cosa"], t_ms=r.get("t_ms"), motivo=r.get("motivo") or "", oggetti=r.get("oggetti") or [],
                        a_voluta=r.get("a_voluta")))
    return rec, sha, scarto


def scarto_sessione(sess, scarto_registro=None):
    """ora vera - orologio di avvio (s) della sessione: metadata.json (clock_map_start, come maestro_auto.sensori_sessione),
    altrimenti dal record 'sessione' del registro di bordo."""
    try:
        return float(json.load(open(os.path.join(LOGS, "asmile-001", sess, "metadata.json")))["clock_map_start"]["wall_minus_boottime_s"])
    except (OSError, ValueError, KeyError, TypeError):
        return scarto_registro


def file_sensori(t_a, t_b, scarto_s):
    """file sensor_hub della STESSA accensione che copre [t_a, t_b] (t_ms, stesso orologio di camere e registro).
    MAI per nome/data: dopo un avvio l'orologio di #001 parte finto (sensors_20261030_1800xx_*.csv sono giri del 21/12).
    Stessa accensione = scarto wall - t_ms dell'ULTIMA riga (gia' sincronizzata) entro 2 s da quello della sessione."""
    for p in sorted(glob.glob(os.path.join(SENS, "sensors_*.csv"))):
        try:
            with open(p, "rb") as fh:
                head = fh.readline().decode().strip().split(","); first = fh.readline().decode().strip().split(",")
                fh.seek(0, 2); n = fh.tell(); fh.seek(max(0, n - 4000))
                last = fh.read().decode(errors="ignore").strip().splitlines()[-1].split(",")
            it, iw = head.index("t_ms"), head.index("wall")
            a0, a1 = int(first[it]), int(last[it])
            o = datetime.fromisoformat(last[iw]).timestamp() - a1 / 1000.0
        except (OSError, ValueError, IndexError):
            continue
        if a0 <= t_a + 60000 and a1 >= t_b - 60000 and (scarto_s is None or abs(o - scarto_s) < 2.0):
            return p
    return None


def velocita_sessione(sess, t_a, t_b, scarto_s=None):
    """(t_ms[], v[]) SOLO dall'encoder ruota (velocita_ruota.py) del file sensori agganciato per t_ms + wall; ([], []) se non c'e'."""
    p = file_sensori(t_a, t_b, scarto_sessione(sess, scarto_s))
    if p is None:
        return [], []
    T, C = [], []
    for x in csv.DictReader(open(p, errors="replace")):
        try:
            t = int(x["t_ms"])
        except (ValueError, TypeError):
            continue
        if t < t_a - 5000:
            continue
        if t > t_b + 5000:
            break
        c = x.get("enc_wheel_cum")
        try:
            C.append(float(c)); T.append(t)
        except (TypeError, ValueError):
            T.append(t); C.append(None)
    if not T:
        return [], []
    return T, [v if v is not None else float("nan") for v in velocita_ruota(T, C)]


def v_a(T, V, t):
    if not T:
        return None
    j = min(max(bisect.bisect_left(T, t), 0), len(T) - 1)
    return None if abs(T[j] - t) > 1000 or V[j] != V[j] else float(V[j])


def v_max_prima(T, V, t, s=3.0):
    if not T:
        return None
    a, b = bisect.bisect_left(T, t - s * 1000), bisect.bisect_right(T, t)
    w = [x for x in V[a:b] if x == x]
    return max(w) if w else None


def vocali_di(sess):
    if not os.path.exists(VOCALI):
        return []
    out = []
    for l in open(VOCALI):
        try:
            r = json.loads(l)
        except ValueError:
            continue
        if r.get("sessione") == sess and r.get("t_video_s") is not None:
            out.append(dict(t=float(r["t_video_s"]), testo=(r.get("testo") or "")[:120]))
    return out


# ---------------------------------------------------------------- fotogrammi: Asmile + maestro nella camera di Asmile
class Maestro:
    """porta le maschere del maestro (camera left grezza 640x400) nella rif 288x512 come cordoli_estrai, quando la cache e'
    stata fatta prima che il maestro segmentasse il giro (m2f tutto 255)."""
    def __init__(self):
        self.U = None

    def _u(self):
        if self.U is None:
            sys.path.insert(0, os.path.join(ASM, "training", "perception_pipeline", "stop"))
            import stop_maestro as S
            self.U = S.Unita("asmile-001", os.path.join(ASM, "logger", "depth", "calib_asmile-001.json"))
        return self.U

    def fov(self, z):
        """pixel della rif che la camera del maestro (left) vede davvero: fuori, 255 vuol dire 'non visto', non 'cosa nuova'."""
        mp = self._u().ing.m["altra"]
        uno = np.ones((400, 640), np.uint8)
        a = cv2.remap(uno, mp[0], mp[1], cv2.INTER_NEAREST, borderValue=0)
        D = cv2.resize(z["disp"], (512, 288), interpolation=cv2.INTER_LINEAR)
        uu = (np.arange(512, dtype=np.float32)[None, :] - D).astype(np.float32)
        vv = np.repeat(np.arange(288, dtype=np.float32)[:, None], 512, 1)
        f = cv2.remap(a, uu, vv, cv2.INTER_NEAREST, borderValue=0) > 0
        return cv2.erode(f.astype(np.uint8), np.ones((9, 9), np.uint8)) > 0

    def porta(self, z, npz):
        if self.U is None:
            sys.path.insert(0, os.path.join(ASM, "training", "perception_pipeline", "stop"))
            import stop_maestro as S
            self.U = S.Unita("asmile-001", os.path.join(ASM, "logger", "depth", "calib_asmile-001.json"))
        m = np.load(npz, allow_pickle=True)
        lab = m["lab"]; cose = m["cose_cls"] if "cose_cls" in m.files else np.zeros_like(lab)
        if cose.shape != lab.shape:
            cose = cv2.resize(cose, lab.shape[::-1], interpolation=cv2.INTER_NEAREST)
        mp = self.U.ing.m["altra"]
        la = cv2.remap(lab, mp[0], mp[1], cv2.INTER_NEAREST, borderValue=255)
        ca = cv2.remap(cose, mp[0], mp[1], cv2.INTER_NEAREST, borderValue=0)
        D = cv2.resize(z["disp"], (512, 288), interpolation=cv2.INTER_LINEAR)
        uu = (np.arange(512, dtype=np.float32)[None, :] - D).astype(np.float32)
        vv = np.repeat(np.arange(288, dtype=np.float32)[:, None], 512, 1)
        return (cv2.remap(la, uu, vv, cv2.INTER_NEAREST, borderValue=255),
                cv2.remap(ca, uu, vv, cv2.INTER_NEAREST, borderValue=0))


def mappa_maestro(m2f, cose):
    """id di Asmile per pixel secondo il maestro: cose SAM 3 (cose_cls-1; 'shop sign' fuori dalle 61 -> edifici) sopra lo sfondo
    Mask2Former (43 + indice); 255 = nessuna classe."""
    M = np.full(m2f.shape, 255, np.uint8)
    s = m2f < 18
    M[s] = 43 + m2f[s]
    c = (cose >= 1) & (cose <= 43)
    M[c] = cose[c] - 1
    M[cose == 44] = 49
    return M


def zone(z):
    X, Y, Z, D = G.punti(z)
    s = SOGLIE; cy = float(z["cy"])
    vv = np.mgrid[0:288, 0:512][0]
    stereo = (D > 1.0) & (vv > cy - 40)
    cor = np.abs(X) <= s["corridoio_mezzo_m"]
    Zn = np.full((288, 512), 3, np.uint8)
    Zn[stereo & (np.abs(X) <= s["lato_m"]) & (Z <= s["zona_Z2_m"])] = 2
    Zn[stereo & cor & (Z > s["zona_Z1_m"]) & (Z <= s["zona_Z2_m"])] = 1
    Zn[stereo & cor & (Z > 0.8) & (Z <= s["zona_Z1_m"])] = 0
    n = np.asarray(z["n"], float); d = float(z["d"])
    H = (d - (n[0] * X + n[1] * Y + n[2] * Z)).astype(np.float32)
    return Zn, X, Z, H, stereo


def assicura_cache(sess, log):
    cn = sorted(glob.glob(os.path.join(SEG, sess, "cn_left", "f*.npz")))
    fatti = {os.path.basename(p) for p in glob.glob(os.path.join(CACHE, sess, "f*.npz"))}
    manca = [p for p in cn if os.path.basename(p) not in fatti]
    if manca:
        log(f"cache di Asmile: mancano {len(manca)} fotogrammi su {len(cn)} -> cordoli_estrai.py (leggero, 2 thread, nice 10)")
        subprocess.run([VENV if os.path.exists(VENV) else sys.executable,
                        os.path.join(ASM, "training", "segmentation", "testa_cordoli", "cordoli_estrai.py"), sess], check=False)
    return cn


# ---------------------------------------------------------------- analisi dei fotogrammi
def analizza_fotogrammi(sess, cn, log):
    s = SOGLIE
    MA = Maestro()
    segm = []                                   # un segmento = componente connessa di (classe del maestro x zona)
    fot = {}                                    # fotogramma -> info leggere per S/S2 (tenute in memoria piccole)
    nb_cand = []                                # N-blocco per fotogramma
    ns_feat = defaultdict(list)                 # N-superficie: classe piatta in Z1 -> [(i, t, feat, area)]
    t_inizio = time.time(); n_ok = 0
    for p in cn:
        i = int(os.path.basename(p)[1:7])
        cp = os.path.join(CACHE, sess, os.path.basename(p))
        if not os.path.exists(cp):
            continue
        z = np.load(cp, allow_pickle=True)
        m2f, cose = z["m2f"], z["cose"]
        if (m2f == 255).all() and not cose.any():
            m2f, cose = MA.porta(z, p)
        M = mappa_maestro(m2f, cose); A = z["classi"]
        if (M == 255).mean() > 0.9:
            continue
        n_ok += 1
        t = float(z["t_video"])
        Zn, X, Z, H, stereo = zone(z)
        gM = GR_LUT[M]; gA = GR_LUT[A]
        acc = (gM == gA)
        fot[i] = dict(t=t)
        for c in np.unique(M):
            if c == 255:
                continue
            mc = M == c
            amin = s["area_min_px_sicurezza"] if c in SICUREZZA else s["area_min_px"]
            for zi in range(4):
                m = mc & (Zn == zi)
                if m.sum() < amin:
                    continue
                k, lab, st, _ = cv2.connectedComponentsWithStats(m.astype(np.uint8), connectivity=8)
                for j in range(1, k):
                    if st[j, 4] < amin:
                        continue
                    mm = lab == j
                    aa = float(acc[mm].mean())
                    vals, cnt = np.unique(A[mm], return_counts=True)
                    ca = int(vals[np.argmax(cnt)])
                    zz = Z[mm & stereo]
                    segm.append(dict(i=i, t=round(t, 2), cls=int(c), zona=ZONE[zi], A=round(aa, 3), area=int(st[j, 4]),
                                     asmile=ca, d=round(float(np.median(zz)), 2) if zz.size > 20 and zi < 3 else None,
                                     box=[int(st[j, 0]), int(st[j, 1]), int(st[j, 2]), int(st[j, 3])]))
                    if c in PIATTE and zi == 0 and st[j, 4] >= s["N_superficie"]["area_min_px"]:
                        g = z["rif"][mm].astype(np.float32)
                        gx = cv2.Sobel(z["rif"], cv2.CV_32F, 1, 0, ksize=3); gy = cv2.Sobel(z["rif"], cv2.CV_32F, 0, 1, ksize=3)
                        gr = np.hypot(gx, gy)[mm]
                        ns_feat[int(c)].append((i, t, np.array([g.mean(), g.std(), gr.mean()], np.float32), int(st[j, 4])))
        # N-blocco: alto sopra il piano, nel corridoio largo, nessuna classe del maestro
        nb = s["N_blocco"]
        blk = stereo & (M == 255) & MA.fov(z) & (H > nb["altezza_min_m"]) & (H < 2.5) & (np.abs(X) <= nb["x_max_m"]) & \
            (Z >= nb["z_min_m"]) & (Z <= nb["z_max_m"])
        if blk.sum() >= nb["area_min_px"]:
            k, lab, st, _ = cv2.connectedComponentsWithStats(blk.astype(np.uint8), connectivity=8)
            for j in range(1, k):
                if st[j, 4] >= nb["area_min_px"]:
                    mm = lab == j
                    nb_cand.append(dict(i=i, t=round(t, 2), x=float(np.median(X[mm])), d=float(np.median(Z[mm])),
                                        h=float(np.percentile(H[mm], 90)), area=int(st[j, 4]),
                                        asmile=int(np.bincount(A[mm]).argmax()),
                                        box=[int(st[j, 0]), int(st[j, 1]), int(st[j, 2]), int(st[j, 3])]))
        if n_ok % 200 == 0:
            log(f"  {n_ok} fotogrammi del maestro, {len(segm)} segmenti, {round(time.time() - t_inizio)} s")
    log(f"  fotogrammi col maestro: {n_ok}, segmenti {len(segm)}, in {round(time.time() - t_inizio)} s")
    return segm, fot, nb_cand, ns_feat, n_ok


def guarda_in_3d(sess, fot_idx, t_obj, d, xr0, xr1, v):
    """cosa vede il maestro (e Asmile) nel punto 3D di un oggetto del registro: fotogramma del maestro piu' vicino (entro 1,5 s),
    distanza corretta col moto della bici. -> dict o None."""
    if not fot_idx:
        return None
    ts = [f[0] for f in fot_idx]
    j = bisect.bisect_left(ts, t_obj)
    cand = [k for k in (j - 1, j) if 0 <= k < len(ts) and abs(ts[k] - t_obj) <= 1.5]
    if not cand:
        return None
    k = min(cand, key=lambda q: abs(ts[q] - t_obj)); tf, i = fot_idx[k]
    z = np.load(os.path.join(CACHE, sess, f"f{i:06d}.npz"), allow_pickle=True)
    m2f, cose = z["m2f"], z["cose"]
    if (m2f == 255).all() and not cose.any():
        return None
    M = mappa_maestro(m2f, cose); A = z["classi"]
    Zn, X, Z, H, stereo = zone(z)
    dz = d + (v or 0.0) * (t_obj - tf)
    tol = max(0.6, 0.2 * dz + abs((v or 0) * (t_obj - tf)) * 0.3)
    m = stereo & (Z > dz - tol) & (Z < dz + tol) & (X > min(xr0, xr1) - 0.25) & (X < max(xr0, xr1) + 0.25)
    if m.sum() < 15:
        return dict(i=i, tf=tf, pixel=int(m.sum()))
    alto = m & (H > SOGLIE["S2_altezza_piatta_m"])
    def magg(a, mk):
        a = a[mk & (a != 255)] if mk.any() else np.array([], np.uint8)
        if a.size == 0:
            return None, 0.0
        b = np.bincount(a); c = int(b.argmax()); return c, float(b[c] / a.size)
    cm, fm = magg(M, m); ca, fa = magg(A, m); cmh, fmh = magg(M, alto)
    basso = np.zeros_like(m); basso[int(float(z["cy"])) + 10:, :] = True
    vern = ((M == 32) & basso).astype(np.uint8)          # solo le bande SAM 3: lo sfondo 'strisce' le unisce in un pezzo
    k, _, st, _ = cv2.connectedComponentsWithStats(vern, connectivity=8)
    # bande delle strisce pedonali: pezzi larghi e bassi (w >= 3 h, w >= 60 px); una canalina o una freccia non lo sono
    pezzi = int(sum(1 for j in range(1, k) if st[j, 4] >= 40 and st[j, 2] >= 3 * st[j, 3] and st[j, 2] >= 60))
    return dict(i=i, tf=round(tf, 2), pixel=int(m.sum()), pezzi_vernice=pezzi, quota_alta=round(float(alto.sum() / m.sum()), 2),
                maestro=cm, maestro_quota=round(fm, 2), maestro_alto=cmh, asmile=ca, asmile_quota=round(fa, 2),
                h90=round(float(np.percentile(H[m], 90)), 2))


# ---------------------------------------------------------------- rilevatori S e S2 (registro di bordo)
def episodi(eventi, buco):
    out = []
    for e in sorted(eventi, key=lambda x: x["t"]):
        if out and e["t"] - out[-1][-1]["t"] <= buco:
            out[-1].append(e)
        else:
            out.append([e])
    return out


def rileva_S(sess, rec, t0, T, V, fot_idx):
    s = SOGLIE; ev1, ev2 = [], []
    for r in rec:
        if r["t_ms"] is None:
            continue
        t = (r["t_ms"] - t0) / 1000.0
        dentro = [o for o in r["oggetti"] if o.get("zona") == "dentro" and o.get("d") is not None]
        if not dentro:
            continue
        o = min(dentro, key=lambda q: q["d"])
        e = dict(t=round(t, 2), t_ms=r["t_ms"], d=o["d"], classe=o.get("classe"), fonte=o.get("fonte"), h=o.get("h"),
                 xr0=o.get("xr0", -0.3), xr1=o.get("xr1", 0.3), cosa=r["cosa"], motivo=r["motivo"])
        if r["motivo"] == "libero" and o["d"] < s["S_dentro_d_max_m"]:
            ev1.append(e)
        elif r["cosa"] in ("frenata", "emergenza"):
            ev2.append(e)
    cand = []
    for tipo, ev in (("S", ev1), ("S2", ev2)):
        for ep in episodi(ev, s["S_episodio_buco_s"]):
            e = min(ep, key=lambda q: q["d"])
            vmax = v_max_prima(T, V, e["t_ms"]); v = v_a(T, V, e["t_ms"])
            # dove guardare: per S il primo istante dell'episodio (oggetto piu' lontano e piu' visibile), per S2 il piu' vicino
            g = None
            for q in sorted(ep, key=lambda q: q["t"]):
                g = guarda_in_3d(sess, fot_idx, q["t"], q["d"], q["xr0"], q["xr1"], v_a(T, V, q["t_ms"]))
                if g and g.get("maestro") is not None:
                    break
            c = dict(tipo=tipo, t_s=e["t"], t_inizio_s=ep[0]["t"], t_fine_s=ep[-1]["t"], campioni=len(ep), d_min_m=e["d"],
                     classe_bordo=e["classe"], fonte_bordo=e["fonte"], h_m=e["h"], v_ms=None if v is None else round(v, 2),
                     v_max_3s_ms=None if vmax is None else round(vmax, 2), motivo_bordo=e["motivo"], cosa_bordo=e["cosa"], guarda=g)
            gm = (g or {}).get("maestro_alto") if tipo == "S" else (g or {}).get("maestro")
            c["classe_maestro"] = gm
            if tipo == "S":
                # albero/palo/persona davanti e nessuna regola: grave se la bici si muoveva
                # senza sensori (non scaricati) la velocita' non si sa: per prudenza P1 (sicurezza prima)
                c["livello"] = "P1" if (vmax is None and not T) or (vmax or 0) >= s["S_v_P1_ms"] else "P2"
                if c["livello"] == "P1" and g is not None and gm is None and e["classe"] != "persona":
                    c["livello"] = "P2"             # il maestro guarda li' e non vede niente di alto: dubbio, non priorita' massima
                    # (senza fotogramma del maestro vicino, g None, resta P1 per prudenza)
                c["perche"] = (f"Asmile aveva un '{e['classe']}' DENTRO il corridoio a {e['d']} m e la regola ha detto 'libero'"
                               f" (maestro: {NOME.get(gm, 'nessuna classe') if gm is not None else 'non visto'})")
            else:
                piatto = g is not None and g.get("maestro") in PIATTE and (g.get("quota_alta") or 0) < 0.25
                if not piatto:
                    continue                    # frenata su qualcosa di alto: non e' "senza motivo", la guarda il maestro_video
                c["livello"] = "P1" if g.get("maestro") in (44, 33, 32, 40, 54) else ("P3" if g.get("maestro") == 43 else "P2")
                if g.get("maestro") == 43:      # strada libera: e' una frenata fantasma (oggetti/regole), non un segmento nuovo
                    c["segmento_nuovo"] = False
                c["strisce"] = g.get("maestro") in (32, 44) and (g.get("pezzi_vernice") or 0) >= 2   # zebra: >= 2 bande larghe
                if c["strisce"]:
                    c["classe_maestro"] = 44
                elif c["livello"] == "P1":
                    c["livello"] = "P2"             # vernice/canalina che non e' una zebra: da guardare, non priorita' massima
                c["perche"] = (f"Asmile ha frenato ('{e['motivo']}') per un '{e['classe']}' a {e['d']} m, ma li' il maestro vede "
                               + ("STRISCE PEDONALI" if c["strisce"] else f"'{NOME.get(g['maestro'])}'")
                               + f" piatte (alto solo il {int(100 * g['quota_alta'])}%)")
            cand.append(c)
    return cand


# ---------------------------------------------------------------- gruppi: un rappresentante per luogo x aspetto
def odometro(T, V):
    """metri percorsi (dall'encoder ruota: integrale di velocita_ruota) a ogni t_ms di T."""
    if not T:
        return None
    v = np.nan_to_num(np.asarray(V, float), nan=0.0); v[v < 0] = 0
    dt = np.diff(np.asarray(T, float), prepend=T[0]) / 1000.0
    return np.cumsum(v * dt)


def raggruppa(cand, T, V, t0_ms):
    """stesso ASPETTO (tipo, gruppo di classe, zona) e stesso LUOGO (metri di ruota entro soglie.gruppo_metri; senza ruota:
    secondi entro gruppo_secondi) -> UN rappresentante, gli altri in 'altri_t_s'. Il rappresentante e' il piu' grave
    (S: piu' veloce/vicino; segmenti: piu' fotogrammi, accordo piu' basso). La sicurezza non si perde: livello = il piu' alto."""
    s = SOGLIE
    od = odometro(T, V)
    def pos(c):
        tm = t0_ms + c["t_s"] * 1000.0
        if od is not None and T[0] - 2000 <= tm <= T[-1] + 2000:
            j = min(max(bisect.bisect_left(T, tm), 0), len(T) - 1)
            return float(od[j]), "m"
        return float(c["t_s"]), "s"
    fam = {"S": "S", "S2": "S2", "NB": "NB", "NS": "NS", "N-asmile": "seg", "R": "seg"}
    per = defaultdict(list)
    for c in cand:
        k = (fam[c["tipo"]], GR.get(c.get("cls"), c.get("cls")), c.get("zona"), c.get("strisce", False),
             c.get("segmento_nuovo", True))
        per[k].append(c)
    ordine = {"P1": 0, "P2": 1, "P3": 2, "P4": 3}
    out = []
    for k, L in per.items():
        L = sorted(L, key=lambda c: pos(c)[0])
        gruppi = []
        for c in L:
            p, u = pos(c)
            lim = s["gruppo_metri"] if u == "m" else s["gruppo_secondi"]
            if gruppi and p - gruppi[-1][-1][0] <= lim:
                gruppi[-1].append((p, c))
            else:
                gruppi.append([(p, c)])
        for g in gruppi:
            cs = [c for _, c in g]
            b = max(cs, key=lambda c: ((c.get("v_max_3s_ms") or 0) / max(c.get("d_min_m") or 9.0, 0.3),
                                       c.get("fotogrammi") or 1, -(c.get("A") or 0)))
            b = dict(b)
            b["livello"] = min((c["livello"] for c in cs), key=lambda x: ordine[x])
            b["gruppo_n"] = len(cs)
            b["altri_t_s"] = sorted(round(c["t_s"], 1) for c in cs)[:30] if len(cs) > 1 else []
            b["luogo_m"] = round(g[0][0], 1) if pos(cs[0])[1] == "m" else None
            out.append(b)
    # per ASPETTO (classe x zona) resta in P1 solo il gruppo piu' grave e persistente; gli altri luoghi scendono a P2 (restano
    # nell'elenco del maestro, non spariscono). Il registro di bordo (S, S2) e i blocchi senza classe restano come sono.
    per_asp = defaultdict(list)
    for b in out:
        if b["tipo"] in ("N-asmile", "R") and b["livello"] == "P1":
            per_asp[(GR.get(b.get("cls"), b.get("cls")), b.get("zona"))].append(b)
    for L in per_asp.values():
        tot = lambda b: sum(1 for _ in b.get("altri_t_s") or [0]) * (b.get("fotogrammi") or 1)
        L.sort(key=lambda b: (-tot(b), b.get("A") or 0))
        for k, b in enumerate(L):
            if k > 0 or tot(b) < s["P1_fotogrammi_min"]:
                b["livello"] = "P2"
            else:
                b["luoghi_stesso_aspetto"] = len(L)
    # al massimo P1_segmenti_max aspetti in P1 (persone e cose di sicurezza prima, poi i piu' persistenti)
    p1 = [b for b in out if b["tipo"] in ("N-asmile", "R") and b["livello"] == "P1"]
    rango = {0: 0, 46: 1, 31: 2, 15: 3, 17: 4, 28: 4, 27: 4, 30: 6}
    p1.sort(key=lambda b: (rango.get(GR.get(b.get("cls"), b.get("cls")), 5), -(b.get("fotogrammi") or 1)))
    for b in p1[s["P1_segmenti_max"]:]:
        b["livello"] = "P2"
    return out


# ---------------------------------------------------------------- N-blocco e N-superficie
def rileva_NB(nb_cand):
    s = SOGLIE["N_blocco"]; tracce = []
    for c in sorted(nb_cand, key=lambda q: q["t"]):
        for tr in tracce:
            u = tr[-1]
            if 0 < c["t"] - u["t"] <= 2.5 and abs(c["x"] - u["x"]) <= s["salto_x_m"] and c["d"] <= u["d"] + 1.0:
                tr.append(c); break
        else:
            tracce.append([c])
    out = []
    for tr in tracce:
        if len({c["i"] for c in tr}) < s["fotogrammi_min"]:
            continue
        b = max(tr, key=lambda q: q["area"])
        out.append(dict(tipo="NB", t_s=b["t"], t_inizio_s=tr[0]["t"], t_fine_s=tr[-1]["t"], fotogrammi=len(tr), i=b["i"],
                        d_min_m=round(min(c["d"] for c in tr), 2), x_m=round(b["x"], 2), h_m=round(b["h"], 2), box=b["box"],
                        asmile=b["asmile"], livello="P1" if min(c["d"] for c in tr) < 6 else "P2",
                        perche=f"cosa alta {round(b['h'], 2)} m nel corridoio che nessuna classe del maestro copre"
                               f" (Asmile: {NOME.get(b['asmile'])})"))
    return out


def rileva_NS(ns_feat):
    s = SOGLIE["N_superficie"]; out = []
    for c, L in ns_feat.items():
        if c == 43 or len(L) < 20:              # strada: le differenze sono ombre e luce, Asmile la vede molto bene
            continue
        F = np.stack([q[2] for q in L]); med = np.median(F, 0); mad = np.median(np.abs(F - med), 0) * 1.4826 + 1e-3
        zr = np.max(np.abs(F - med) / mad, 1)
        anom = [(L[k][0], L[k][1], float(zr[k])) for k in range(len(L)) if zr[k] > s["z_robusto"]]
        for ep in episodi([dict(t=a[1], i=a[0], z=a[2]) for a in anom], 3.0):
            if len(ep) < s["fotogrammi_min"]:
                continue
            b = max(ep, key=lambda q: q["z"])
            out.append(dict(tipo="NS", cls=c, t_s=b["t"], t_inizio_s=ep[0]["t"], t_fine_s=ep[-1]["t"], fotogrammi=len(ep), i=b["i"],
                            z_robusto=round(b["z"], 1), livello="P2",
                            perche=f"'{NOME[c]}' nel corridoio con un aspetto diverso dal solito per {round(ep[-1]['t'] - ep[0]['t'])} s"))
    return out


# ---------------------------------------------------------------- celle classe x zona
def celle(segm):
    C = defaultdict(list)
    for g in segm:
        C[(g["cls"], g["zona"])].append(g)
    out = {}
    for (c, zz), L in C.items():
        A = np.array([g["A"] for g in L]); k = int((A >= SOGLIE["accordo_ok"]).sum())
        st, w = stato_cella(len(L), k, float(np.percentile(A, 5)), c)
        out[(c, zz)] = dict(cls=c, zona=zz, n=len(L), k=k, A_media=round(float(A.mean()), 3), wilson=round(w, 3),
                            p5=round(float(np.percentile(A, 5)), 3), stato=st)
    return out


def livello_cella(c, zz):
    if zz == "Z1" and (c in SICUREZZA or c in SEGNALI or c not in SFONDO_LONTANO):
        return "P1" if c in SICUREZZA or c in SEGNALI else "P2"
    if zz in ("Z2", "Z3") and c in SICUREZZA:
        return "P2"
    if c in SEGNALI:
        return "P3"
    return "P4"


# ---------------------------------------------------------------- immagini (fotogramma intero, mai ritagli)
_PAL = np.random.RandomState(7).randint(40, 255, (256, 3)).astype(np.uint8); _PAL[255] = 0


def immagine(sess, i, path, box=None, titolo="", maschera_cls=None):
    cp = os.path.join(CACHE, sess, f"f{i:06d}.npz")
    if not os.path.exists(cp):
        return False
    z = np.load(cp, allow_pickle=True)
    m2f, cose = z["m2f"], z["cose"]
    if (m2f == 255).all() and not cose.any():
        npz = os.path.join(SEG, sess, "cn_left", f"f{i:06d}.npz")
        if os.path.exists(npz):
            m2f, cose = Maestro().porta(z, npz)
    M = mappa_maestro(m2f, cose); A = z["classi"]
    g = cv2.cvtColor(z["rif"], cv2.COLOR_GRAY2BGR)
    def sopra(L):
        o = g.copy(); col = _PAL[L]; m = L != 255
        o[m] = (0.55 * g[m] + 0.45 * col[m]).astype(np.uint8)
        if maschera_cls is not None:
            mk = (M == maschera_cls).astype(np.uint8)
            cs, _ = cv2.findContours(mk, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
            cv2.drawContours(o, cs, -1, (0, 255, 255), 1)
        if box is not None:
            x, y, w, h = box; cv2.rectangle(o, (x, y), (x + w, y + h), (0, 0, 255), 2)
        return o
    a, b = sopra(M), sopra(A)
    out = np.concatenate([np.concatenate([g, g * 0], 1), np.concatenate([a, b], 1)], 0)
    out = cv2.resize(out, (out.shape[1] * 2, out.shape[0] * 2), interpolation=cv2.INTER_NEAREST)
    cv2.rectangle(out, (0, 0), (2048, 26), (0, 0, 0), -1)
    cv2.putText(out, titolo[:150], (6, 19), cv2.FONT_HERSHEY_SIMPLEX, 0.55, (255, 255, 255), 1, cv2.LINE_AA)
    for k, s_ in enumerate(("maestro", "Asmile in uso")):
        cv2.putText(out, s_, (8 + 1024 * k, 576 + 24), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 255, 255), 2, cv2.LINE_AA)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    return cv2.imwrite(path, out, [cv2.IMWRITE_JPEG_QUALITY, 85])


# ---------------------------------------------------------------- catalogo unico
def sha_modello():
    try:
        h = hashlib.sha256()
        with open(SEG_IN_USO, "rb") as fh:
            for b in iter(lambda: fh.read(1 << 20), b""):
                h.update(b)
        return h.hexdigest()[:16]
    except OSError:
        return "sconosciuto"


def carica_catalogo():
    if not os.path.exists(CATALOGO):
        return {}
    return {r["id"]: r for r in (json.loads(l) for l in open(CATALOGO) if l.strip())}


def id_cls(c):
    return "seg_" + CLASSI[c]["chiave"].split(":")[1].replace(" ", "_")


def aggiorna_catalogo(sess, cel, cand, sha, oggi):
    cat = carica_catalogo()
    s = SOGLIE
    for (c, zz), x in cel.items():
        rid = id_cls(c)
        r = cat.setdefault(rid, dict(id=rid, nome_it=NOME[c], classe_idx=c, gruppo=gruppo_nome(c),
                                     natura="cosa" if c < 43 else "sfondo", stato="da_misurare", stati_zona={},
                                     misura=None, misura_per_sessione={}, prove=[], conferme=[], testa=None, storia=[]))
        mps = r["misura_per_sessione"].setdefault(sess, {})
        mps[zz] = [x["n"], x["k"], x["p5"]]
        mps["versione_asmile"] = sha
    for rid, r in cat.items():
        if r.get("classe_idx") is None:
            continue
        tot = defaultdict(lambda: [0, 0, 1.0])
        sess_usate = []
        for ss, m in r["misura_per_sessione"].items():
            if m.get("versione_asmile") != sha:
                continue                        # la storia e' del modello in uso: versione nuova -> si riparte (aiengineer §7)
            sess_usate.append(ss)
            for zz in ZONE:
                if zz in m:
                    tot[zz][0] += m[zz][0]; tot[zz][1] += m[zz][1]; tot[zz][2] = min(tot[zz][2], m[zz][2])
        sz = {}
        for zz, (n, k, p5) in tot.items():
            st, w = stato_cella(n, k, p5, r["classe_idx"])
            sz[zz] = dict(stato=st, n=n, ok=k, wilson=round(w, 3))
        r["stati_zona"] = sz
        # stato della riga = la zona piu' importante con dati sufficienti (Z1 > Z2 > Z3 > Z4)
        nuovo = r["stato"]
        for zz in ZONE:
            if zz in sz and sz[zz]["n"] >= s["bene_non_benissimo"]["n_min"]:
                nuovo = sz[zz]["stato"]
                nz = sz[zz]; break
        else:
            nz = None
        if nz:
            r["misura"] = dict(chi="asmile_in_uso contro maestro", soglia_accordo=s["accordo_ok"], zona=zz, n=nz["n"], ok=nz["ok"],
                               wilson_basso=nz["wilson"], versione_asmile=sha, sessioni=sorted(sess_usate), data=oggi)
        if nuovo != r["stato"]:
            r["storia"].append(dict(quando=oggi, da_stato=r["stato"], a_stato=nuovo, chi="cercatore", perche=f"misura dopo {sess}"))
            r["stato"] = nuovo
    # prove dal giro: segmenti segnati (non molto_bene) e rilevatori S/S2/NB/NS. Un giro rifatto SOSTITUISCE le sue prove e le
    # sue righe 'nuovo' (mai doppioni da una corsa precedente); le righe confermate da Daniele non si toccano.
    for rid in [k for k, r in cat.items() if r.get("natura") == "nuovo" and r.get("stato") == "nuovo" and f"_{sess[8:]}_" in k
                and not r.get("conferme")]:
        del cat[rid]
    for r in cat.values():
        r["prove"] = [q for q in r.get("prove") or [] if q.get("sessione") != sess]
    for c in [c for c in cand if c["livello"] in ("P1", "P2", "P3")]:
        cls = c.get("cls")
        if c["tipo"] in ("NB",):
            rid = f"seg_nuovo_{sess[8:]}_{int(c['t_s'])}"
            r = cat.setdefault(rid, dict(id=rid, nome_it=None, classe_idx=None, gruppo=None, natura="nuovo", stato="nuovo",
                                         stati_zona={}, misura=None, misura_per_sessione={}, prove=[], conferme=[], testa=None,
                                         storia=[dict(quando=oggi, da_stato=None, a_stato="nuovo", chi="cercatore",
                                                      perche=c["perche"])]))
        elif cls is not None and cls in CLASSI:
            rid = id_cls(cls); r = cat.get(rid)
            if r is None:
                continue
        else:
            continue
        p = dict(sessione=sess, fotogramma=c.get("i"), t_video_s=c["t_s"], ruolo="peggiore" if c["tipo"] != "R" else "esempio",
                 rilevatore=c["tipo"])
        r["prove"] = [q for q in r["prove"] if not (q["sessione"] == sess and q.get("rilevatore") == c["tipo"]
                                                    and abs(q["t_video_s"] - c["t_s"]) < 1)] + [p]
        r["prove"] = r["prove"][-40:]
    os.makedirs(QUI, exist_ok=True)
    tmp = CATALOGO + ".tmp"
    with open(tmp, "w") as fh:
        for rid in sorted(cat):
            fh.write(json.dumps(cat[rid], ensure_ascii=False, sort_keys=True) + "\n")
    os.replace(tmp, CATALOGO)
    return cat


# ---------------------------------------------------------------- principale
def cerca(sess, immagini=True, catalogo=True, log=print):
    os.nice(10) if hasattr(os, "nice") else None
    t_in = time.time()
    tL, tR, t0 = tempi_sessione(sess)
    out = os.path.join(OUT, sess); os.makedirs(out, exist_ok=True)
    tempi_passi = {}
    reg = registro_di(sess); rec, sha_bordo, scarto = leggi_registro(reg) if reg else ([], None, None)
    log(f"{sess}: registro di bordo {os.path.basename(reg) if reg else 'ASSENTE'} ({len(rec)} record)")
    T, V = velocita_sessione(sess, tL[0], tL[-1], scarto); log(f"  velocita' dall'encoder ruota: {len(T)} righe")
    cn = assicura_cache(sess, log)
    if not cn:
        log("  niente maschere del maestro (cn_left): solo il registro di bordo")
    t1 = time.time()
    segm, fot, nb_cand, ns_feat, n_fot = analizza_fotogrammi(sess, cn, log) if cn else ([], {}, [], {}, 0)
    tempi_passi["fotogrammi_s"] = round(time.time() - t1, 1)
    fot_idx = sorted((v["t"], i) for i, v in fot.items())
    t1 = time.time()
    candS = rileva_S(sess, rec, t0, T, V, fot_idx); tempi_passi["S_s"] = round(time.time() - t1, 1)
    candNB = rileva_NB(nb_cand); candNS = rileva_NS(ns_feat)
    cel = celle(segm)
    # R/N: segmenti delle celle non molto_bene, raggruppati in episodi per classe x zona (una riga ogni episodio)
    candR = []
    per = defaultdict(list)
    for g in segm:
        x = cel[(g["cls"], g["zona"])]
        if x["stato"] == "molto_bene" or g["A"] >= SOGLIE["accordo_ok"]:
            continue
        if g["area"] < SOGLIE["lista_area_min_px"] and not (g["zona"] == "Z1" and g["cls"] in SICUREZZA):
            continue                            # frammenti piccoli: contano nella cella, non vanno in lista
        if x["stato"] == "bene_non_benissimo" and g["zona"] != "Z1" and g["A"] >= SOGLIE["R_fuori_Z1_A_max"]:
            continue                            # cella quasi buona fuori dal corridoio: si segna solo l'errore netto
        per[(g["cls"], g["zona"])].append(g)
    for (c, zz), L in per.items():
        liv = livello_cella(c, zz)
        if liv == "P4":
            continue
        for ep in episodi([dict(g, t=g["t"]) for g in L], 3.0):
            if len(ep) < 2:
                continue
            b = max(ep, key=lambda q: q["area"] * (1 - q["A"]))
            st = cel[(c, zz)]["stato"]
            candR.append(dict(tipo="R" if st in ("bene_non_benissimo", "pochi_dati") else "N-asmile", cls=c, zona=zz, livello=liv,
                              t_s=b["t"], t_inizio_s=ep[0]["t"], t_fine_s=ep[-1]["t"], fotogrammi=len(ep), i=b["i"], box=b["box"],
                              A=b["A"], asmile=b["asmile"], d_m=b["d"], cella=st,
                              perche=f"il maestro vede '{NOME[c]}' in {zz}, Asmile dice '{NOME.get(b['asmile'])}' "
                                     f"(accordo {int(100 * b['A'])}%, cella {st})"))
    for c in candS:
        c["cls"] = c.get("classe_maestro")
        c["i"] = (c.get("guarda") or {}).get("i")
    voc = vocali_di(sess)
    tutti = candS + candNB + candNS + candR
    for c in tutti:
        c["vocale"] = any(v["t"] - 20 <= c["t_s"] <= v["t"] + 5 for v in voc)
        if c["vocale"] and c["livello"] in ("P3", "P4"):
            c["livello"] = "P2"
        c["sessione"] = sess
    ordine = {"P1": 0, "P2": 1, "P3": 2, "P4": 3}
    pr_tipo = {"S": 0, "S2": 1, "NB": 2, "N-asmile": 3, "NS": 4, "R": 5}
    n_prima = len(tutti)
    tutti = raggruppa(tutti, T, V, t0)
    log(f"  gruppi per luogo x aspetto: {n_prima} -> {len(tutti)} righe")
    tutti.sort(key=lambda c: (ordine[c["livello"]], not c["vocale"], pr_tipo[c["tipo"]], not c.get("strisce", False),
                              -((c.get("v_max_3s_ms") or 0) / max(c.get("d_min_m") or 9.0, 0.3)),   # S: piu' veloce e piu' vicino prima
                              -(c.get("t_fine_s", c["t_s"]) - c.get("t_inizio_s", c["t_s"]))))
    for k, c in enumerate(tutti):
        c["id"] = f"{sess[8:]}_{k:03d}"
    # dubbi per Daniele: max 5, solo P1/P2, uno per tipo+classe
    # a giro: prima il migliore di ogni tipo (S, S2, N-asmile, NB, NS, R), poi i secondi; mai due volte la stessa classe
    dubbi, visti = [], set()
    per_tipo = defaultdict(list)
    for c in tutti:
        if c["livello"] in ("P1", "P2") and c.get("segmento_nuovo", True):
            per_tipo[c["tipo"]].append(c)
    giro = 0
    while len(dubbi) < SOGLIE["dubbi_max"] and any(len(v) > giro for v in per_tipo.values()):
        for t in sorted(per_tipo, key=lambda t: pr_tipo[t]):
            for c in per_tipo[t][giro:]:
                chiave = GR.get(c.get("cls"), c.get("cls")) if c.get("cls") is not None else ("senza", c["tipo"])
                if chiave in visti or c in dubbi:
                    continue
                visti.add(chiave); dubbi.append(c); break
            if len(dubbi) >= SOGLIE["dubbi_max"]:
                break
        giro += 1
    for c in dubbi:
        nm = NOME.get(c.get("cls")) if c.get("cls") is not None else None
        c["domanda"] = (f"Che cos'e' questa cosa al secondo {round(c['t_s'])}? " +
                        (f"Il maestro dice '{nm}'" if nm else "Il maestro non ha un nome") +
                        (f", Asmile dice '{NOME.get(c.get('asmile'), c.get('classe_bordo'))}'. " if (c.get('asmile') is not None or c.get('classe_bordo')) else ". ") +
                        "E' nuova, e' gia' buona, o non e' una cosa?")
    if immagini:
        for vecchia in glob.glob(os.path.join(out, "immagini", "*.jpg")):
            os.remove(vecchia)                  # solo immagini del giro rifatto: niente resti di una corsa precedente
        prime = [c for c in tutti if c["livello"] in ("P1", "P2")][:200]
        da_fare, chiavi = prime + [d for d in dubbi if d not in prime], set()
        for c in sorted(tutti, key=lambda q: -(q.get("fotogrammi") or 1)):   # + l'episodio piu' lungo di ogni tipo x classe x zona
            k = (c["tipo"], c.get("cls"), c.get("zona"))
            if k not in chiavi and c["livello"] != "P4":
                chiavi.add(k)
                if c not in da_fare:
                    da_fare.append(c)
        for c in da_fare:
            if c.get("i") is None:
                continue
            p = os.path.join(out, "immagini", f"{c['id']}_{c['tipo']}_{int(c['t_s'])}s.jpg")
            if immagine(sess, c["i"], p, c.get("box"), f"{c['tipo']} {c['livello']} {round(c['t_s'], 1)} s: {c['perche']}",
                        c.get("cls")):
                c["immagine"] = p
    with open(os.path.join(out, "elenco.jsonl"), "w") as fh:
        for c in tutti:
            fh.write(json.dumps(c, ensure_ascii=False, default=float) + "\n")
    json.dump([{"cls": NOME[k[0]], "classe_idx": k[0], **{kk: vv for kk, vv in v.items() if kk != "cls"}} for k, v in sorted(cel.items())],
              open(os.path.join(out, "celle.json"), "w"), ensure_ascii=False, indent=1)
    sha = sha_modello()
    oggi = datetime.now().strftime("%Y-%m-%d")
    if catalogo and segm:
        aggiorna_catalogo(sess, cel, tutti, sha, oggi)
    rapporto(sess, out, tutti, dubbi, cel, n_fot, len(segm), rec, tempi_passi, round(time.time() - t_in, 1), sha, sha_bordo, len(T), voc)
    log(f"  fatto in {round(time.time() - t_in)} s: {len(tutti)} candidati "
        f"(P1 {sum(c['livello'] == 'P1' for c in tutti)}), dubbi {len(dubbi)} -> {out}")
    return dict(candidati=tutti, dubbi=dubbi, celle=cel, n_fot=n_fot)


def rapporto(sess, out, tutti, dubbi, cel, n_fot, n_seg, rec, tp, durata, sha, sha_bordo, n_v, voc):
    def riga(c, img=False):
        s = f"| {c['id']} | {c['tipo']} | {c['livello']} | {round(c['t_s'], 1)} | {c['perche']} |"
        if img and c.get("immagine"):
            s += f" ![]({os.path.relpath(c['immagine'], out)}) |"
        return s
    tot = defaultdict(int)
    for c in tutti:
        tot[(c["tipo"], c["livello"])] += 1
    stati = defaultdict(list)
    for (c, zz), x in sorted(cel.items(), key=lambda kv: -kv[1]["n"]):
        stati[x["stato"]].append(f"{NOME[c]} {zz} (n {x['n']}, ok {x['k']}, Wilson {x['wilson']})")
    L = [f"# Cercatore di cose nuove — {sess}", "",
         f"Versione 1 (Fonderia 21/12/2026). Modello di Asmile in uso: sha {sha} (bordo: {(sha_bordo or '?')[:16]}). "
         f"Fotogrammi col maestro: {n_fot}, segmenti {n_seg}, record del registro di bordo {len(rec)}, righe di velocita' "
         f"dall'encoder {n_v}, vocali {len(voc)}. Durata {durata} s ({tp}).", "",
         "## Primi dubbi per Daniele (max 5: fotogramma intero, il nome e' una domanda)", "",
         "| id | tipo | livello | secondo | perche' |", "|---|---|---|---|---|"]
    L += [riga(c, False) for c in dubbi]
    L += [""] + [f"- **{c['id']}**: {c['domanda']}" for c in dubbi]
    L += ["", "## Conteggi per tipo e livello", "", "| tipo | P1 | P2 | P3 |", "|---|---|---|---|"]
    for t in ("S", "S2", "NB", "NS", "N-asmile", "R"):
        L.append(f"| {t} | {tot[(t, 'P1')]} | {tot[(t, 'P2')]} | {tot[(t, 'P3')]} |")
    L += ["", "## Celle classe x zona (Z1 corridoio 0-6 m, Z2 corridoio 6-15 m, Z3 lati, Z4 resto)", ""]
    for st in ("molto_bene", "bene_non_benissimo", "poco", "pochi_dati"):
        L.append(f"- **{st}** ({len(stati[st])}): " + "; ".join(stati[st][:25]))
    L += ["", "## Elenco per il maestro (P1-P3, primi 40)", "", "| id | tipo | livello | secondo | perche' |", "|---|---|---|---|---|"]
    L += [riga(c) for c in tutti if c["livello"] != "P4"][:40]
    txt = "\n".join(L) + "\n"
    open(os.path.join(out, "RAPPORTO.md"), "w").write(txt + "\n## Immagini dei dubbi\n\n" +
                                                      "\n".join(f"- {c['id']}: ![]({os.path.relpath(c['immagine'], out)})"
                                                                for c in dubbi if c.get("immagine")) + "\n")
    os.makedirs(RAPPORTI, exist_ok=True)
    open(os.path.join(RAPPORTI, f"RAPPORTO_{sess}.md"), "w").write(
        txt + "\nImmagini intere con maschera: solo sul Mac, in asmile-loggers/_cercatore/<sessione>/immagini/ (mai su git).\n")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("sessione"); ap.add_argument("--unita", default="asmile-001")
    ap.add_argument("--no-immagini", action="store_true"); ap.add_argument("--no-catalogo", action="store_true")
    ap.add_argument("--arretrati", type=int, default=3, help="dopo la sessione, anche le sessioni #001 segmentate negli ultimi N "
                    "giorni che il cercatore non ha ancora visto (es. una sessione finita col codice vecchio); 0 = no")
    a = ap.parse_args()
    if a.unita != "asmile-001":
        print(f"{a.unita}: il cercatore v1 lavora solo #001 (stereo validata e registro di bordo solo li'; i logger = situazioni)")
        return
    cerca(a.sessione, not a.no_immagini, not a.no_catalogo)
    for sx in arretrati(a.arretrati, a.sessione):
        try:
            cerca(sx, not a.no_immagini, not a.no_catalogo)
        except (Exception, SystemExit) as e:                  # un arretrato non deve far fallire il passo della sessione
            print(f"{sx}: arretrato non riuscito: {e}")


def arretrati(giorni, tranne):
    """sessioni #001 gia' segmentate dal maestro (summary_left.json) da <giorni> giorni a oggi, senza elenco del cercatore o con
    un elenco piu' vecchio delle maschere; servono i fotogrammi (video ancora sul Mac) solo se manca la cache."""
    if giorni <= 0:
        return []
    from datetime import timedelta
    da = (datetime.now() - timedelta(days=giorni)).strftime("%Y%m%d")
    out = []
    for sm in sorted(glob.glob(os.path.join(SEG, "session_*", "summary_left.json"))):
        sx = os.path.basename(os.path.dirname(sm))
        if sx == tranne or sx.split("_")[1] < da or not os.path.isdir(os.path.join(LOGS, "asmile-001", sx)):
            continue
        el = os.path.join(OUT, sx, "elenco.jsonl")
        if not os.path.exists(el) or os.path.getmtime(el) < os.path.getmtime(sm):
            out.append(sx)
    return out[:2]                                            # al massimo 2 per volta: il Mac fa un lavoro pesante alla volta


if __name__ == "__main__":
    main()
