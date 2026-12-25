#!/usr/bin/env python3
"""esame_ruota.py — ESAME FISSO DELLE DISTANZE (D084, Daniele 24/12: «da ora un esame fisso delle distanze su ogni giro di #001 con la
verita' della ruota: una versione che sbaglia piu' della precedente non si firma»).

Verita' (nessuna stereo di terzi, nessuna etichetta a mano): un oggetto FERMO a cui la bici arriva. Dove la bici si ferma davanti a un
oggetto nel corridoio (arresto) la sua distanza da fermi e' misurata da vicino (0,3-3,5 m, la stereo e' al meglio e l'eta' della maschera
non conta: la bici e' ferma); P = metri di ruota all'arresto + distanza all'arresto. Per ogni fotogramma in moto prima dell'arresto la
verita' e' d_vera = P - metri di ruota ora (velocita_ruota.py / metri_ruota: UNICA fonte). Si tengono solo i tratti dritti
(percorso_vero.py: |x| <= 1 m sul percorso fatto) e senza altre fermate in mezzo.

Cosa si rigioca (stessa rete di segmentazione e stessa rete stereo del Pi, albero della versione in prova, sul VIDEO del giro, con gli
STESSI istanti e le STESSE eta' della maschera che il Pi ha scritto nel suo registro, campo eta_classi_s):
  PRIMA   = la 1.2.18: disparita' del fotogramma, maschera di eta_classi_s secondi prima, nessuna correzione.
  ACCOPPIA, PIEDE, RUOTA, CELLA = ogni pezzo di D084 da solo; TUTTO = i tre insieme; DOPO = il default della proposta (pi/autonomous/proposte/distanze_d084): solo il pezzo fine-strada (cordolo/aiuola nel corridoio).
  BORDO = DOPO col piede anche per cordolo/prato/marciapiede/gradino (strada che finisce: serve a D082.11).
La misura e' quella della catena: celle 36x64 con la classe, distanza della griglia, corridoio dritto 1,30 m, 0,10-2 m da terra, 20mo
percentile del pezzo, meno 0,30 m del muso. Due definizioni: `cat` (solo le classi che la catena chiama ostacolo) e `ampio` (anche
cordolo, prato, marciapiede, gradino: tutto cio' contro cui la bici arriva).
Uscita: asmile-loggers/_esame_ruota/<sessione>.npz + <sessione>.json (tabelle per fascia e giorno/notte) e una riga MD.
Uso:  ~/.asmile_depth_venv/bin/python training/depth/esame_ruota.py <sessione|tutte> [--rifai] [--fresca] [--modelli DIR]
"""
import argparse, bisect, csv, glob, json, math, os, sys, time
import numpy as np
import cv2

QUI = '/Users/danielerinaldi/progetti/Moving-One-Billion-People-/projects/asmile/training/depth'
ASM = os.path.abspath(os.path.join(QUI, "..", ".."))
LOGS = os.path.join(ASM, "asmile-loggers", "asmile-001")
OUT = os.environ['OUT_RUOTA']
PROPOSTA = os.path.join(ASM, "pi", "autonomous", "proposte", "distanze_d084", "pi", "autonomous")
sys.path[:0] = [os.path.join(ASM, "logger", "depth"), os.path.join(ASM, "pi", "autonomous"), os.path.join(ASM, "training", "virtuale"),
                os.path.join(ASM, "training", "perception_pipeline"), os.path.join(ASM, "training", "perception_pipeline", "stop")]
from velocita_ruota import velocita_ruota, metri_ruota, M_PER_COUNT      # noqa: E402  UNICA fonte della velocita'
import percorso_vero as PV                                                 # noqa: E402  UNICA funzione del percorso vero
import tempi_video                                                         # noqa: E402

MODELLI = os.path.expanduser("~/asmile_rilasci/_albero_v1_2_18/modelli")
SEG = "asmile_seg_ddrnet23slim_r4_512x288_61cl_s4m_s0_int8_nhwc_rs.onnx"
DEP = "asmile_piccolino_stereo_fine4_v3d_veloce.onnx"
MUSO, HW, Z_MAX, H_MIN, H_MAX = 0.30, 0.65, 15.0, 0.10, 2.0
FASCE = [(0, 3), (3, 6), (6, 10), (10, 15)]
CROP_W, CROP_H, CROP_Y0 = 1152, 648, 152
VARIANTI = ["PRIMA", "ACCOPPIA", "PIEDE", "RUOTA", "CELLA", "TUTTO", "DOPO", "BORDO", "PIEDE_BORDO", "FINE"]
CLASSI_STRADA = ("strada", "tombino", "strisce", "segnaletica orizzontale", "linee_stradali", "freccia a terra", "linea di stop a terra")
CLASSI_BORDO = ("marciapiede", "cordolo", "prato", "gradino")
NOTTE_LUMA = 70.0         # luma media dell'immagine di riferimento sotto cui il fotogramma e' «notte»


# ------------------------------------------------------------------------------------------------ dati del giro
def _carica(nome):
    sd = os.path.join(LOGS, nome)
    ora_sessione = nome[len("session_"):len("session_") + 15]
    bordo = sorted(glob.glob(os.path.join(LOGS, "_asmile_bordo", "asmile_*.jsonl")))
    d0 = ora_sessione[:8]; h0 = int(ora_sessione[9:11]) * 3600 + int(ora_sessione[11:13]) * 60 + int(ora_sessione[13:15])
    cand = []
    for b in bordo:
        bn = os.path.basename(b)                         # asmile_YYYYMMDD_HHMMSS.jsonl
        if bn[7:15] != d0:
            continue
        hb = int(bn[16:18]) * 3600 + int(bn[18:20]) * 60 + int(bn[20:22])
        if 0 <= hb - h0 <= 120:
            cand.append((hb - h0, b))
    if not cand:
        raise SystemExit(f"nessun registro di bordo per {nome}")
    bordo = min(cand)[1]
    rec = []
    with open(bordo) as fh:
        for r in fh:
            if '"eta_classi_s"' not in r:
                continue
            try:
                d = json.loads(r)
            except ValueError:
                continue
            if d.get("t_ms") is None or d.get("eta_classi_s") is None or d.get("f") is None:
                continue
            rec.append(dict(t_ms=int(d["t_ms"]), f=int(d["f"]), v=d.get("v"), eta=float(d["eta_classi_s"]), cosa=d.get("cosa"),
                            ogg=[(o.get("classe"), o.get("d"), o.get("zona")) for o in d.get("oggetti", [])[:6]]))
    rec.sort(key=lambda x: x["t_ms"])
    return sd, bordo, rec


def _hub(nome, rec, bordo):
    """riga per riga del sensor_hub del giro: il file la cui velocita' ruota combacia con quella scritta da Asmile nel registro."""
    t0, t1 = rec[0]["t_ms"], rec[-1]["t_ms"]
    mt = os.path.getmtime(bordo)
    files = [f for f in glob.glob(os.path.join(LOGS, "_sensors", "sensors", "sensors_*.csv"))
             if abs(os.path.getmtime(f) - mt) < 8 * 3600 or True]
    migliori = None
    campione = [r for r in rec if r["v"] and r["v"] > 1.0][::max(1, len(rec) // 60)][:60]
    for f in sorted(files, key=lambda f: abs(os.path.getmtime(f) - mt)):
        if abs(os.path.getmtime(f) - mt) > 12 * 3600:
            break
        try:
            with open(f, errors="ignore") as fh:
                rd = csv.reader(fh); h = next(rd); it, ic, ig, ie = h.index("t_ms"), h.index("enc_wheel_cum"), h.index("imu_gz_dps"), h.index("enc_steer_raw")
                T, C, G = [], [], []
                for x in rd:
                    try:
                        t = int(x[it])
                    except (ValueError, IndexError):
                        continue
                    if t0 - 5000 <= t <= t1 + 5000:
                        try:
                            T.append(t); C.append(int(float(x[ic]))); G.append(float(x[ig]) if x[ig] not in ("", None) else float("nan"))
                        except (ValueError, IndexError):     # riga troncata nel csv del hub
                            T.pop()
        except (OSError, ValueError, StopIteration):
            continue
        if len(T) < 200:
            continue
        o = np.argsort(T, kind="stable"); T = np.array(T)[o]; C = np.array(C)[o]; G = np.array(G)[o]
        v = np.array([np.nan if q is None else q for q in velocita_ruota(list(T), list(C))])
        ok = 0
        for r in campione:
            i = int(np.searchsorted(T, r["t_ms"]))
            if 0 < i < len(T) and np.isfinite(v[i]) and abs(v[i] - r["v"]) < 0.25:
                ok += 1
        if campione and ok >= 0.7 * len(campione):
            return T, C, G, v, os.path.basename(f)
        if migliori is None or ok > migliori[0]:
            migliori = (ok, os.path.basename(f))
    raise SystemExit(f"{nome}: nessun sensor_hub combacia (migliore {migliori})")


# ------------------------------------------------------------------------------------------------ misura (catena)
class Misura:
    """la misura della catena sulla griglia 36x64: primo oggetto nel corridoio dritto, d = z20 - muso."""
    def __init__(self, ogg):
        self.o = ogg
        import json as _j
        cl = _j.load(open(os.path.join(ASM, "training", "segmentation", "modello_pi", "classi_pi.json")))["classi"]
        self.id = {}
        for c in cl:
            self.id.setdefault(c["it"], c["id"])
        self.ids = lambda nomi: [c["id"] for c in cl if c["it"] in nomi]
        self.ampi = np.zeros(256, bool)
        for i in self.ids(CLASSI_BORDO):
            self.ampi[i] = True
        for i in (22, 25, 26, 37, 39, 41):                       # cancello, porta a vetri, vetrina, arco, porta, facciata a vetri
            self.ampi[i] = True
        self.X = (ogg.u[None, :] - ogg.cx) / ogg.f
        self.tan = np.tan(ogg.ang)[:, None]

    def celle_ampie(self, classi, cel):
        q = cv2.resize(self.ampi[classi].astype(np.float32), (self.o.wc, self.o.hc), interpolation=cv2.INTER_AREA) >= 0.3
        c = cel.copy(); c[(c == 255) & q] = 250
        return c

    def blobs(self, Z, cel, hw=HW):
        """i pezzi (componenti di celle della stessa classe, >= 2 celle) nel corridoio dritto, come blob: classe, d (z20 delle celle
        interne meno il muso), z, xr0/xr1 (laterale)."""
        o = self.o
        X = self.X * Z
        h = o.h_cam - Z * self.tan
        ok = (cel != 255) & np.isfinite(Z) & (Z >= MUSO) & (Z <= Z_MAX) & (h >= H_MIN) & (h <= H_MAX) & (np.abs(X) <= hw)
        out = []
        croce = np.array([[0, 1, 0], [1, 1, 1], [0, 1, 0]], np.uint8)
        for k in np.unique(cel[ok]):
            m = (ok & (cel == k)).astype(np.uint8)
            if m.sum() < 2:
                continue
            n, lab = cv2.connectedComponents(m, connectivity=8)
            for j in range(1, n):
                mk = lab == j
                if mk.sum() < 2:
                    continue
                mi = (cv2.erode(mk.astype(np.uint8), croce) > 0) & mk
                zz = Z[mi] if mi.sum() >= 3 else Z[mk]
                z20 = float(np.percentile(zz, 20))
                nome = o.nomi[k] if k < len(o.nomi) else "bordo"
                out.append(dict(classe=nome, d=z20 - MUSO, z=z20, xr0=float(X[mk].min()), xr1=float(X[mk].max()), x0=float(X[mk].min()), x1=float(X[mk].max())))
        return out

    @staticmethod
    def primo(blobs):
        return min((b["d"] for b in blobs), default=None)


def _reti(sd, rec, t_mask, ing, seg, dep, coppie_001):
    """le reti sul video: -> dict(masks {t_ms: classi 288x512}, disps {t_ms: disparita' 72x128}, rif {t_ms: 144x256})."""
    t_rec_ms = [r["t_ms"] for r in rec]
    ms_mask = np.array(sorted(set(int(round(t * 1000)) for t in t_mask)))
    t_rec_arr = np.array(t_rec_ms)
    masks, disps, rif144 = {}, {}, {}
    finestre = [(t_rec_ms[0] / 1000.0 - 3.0, t_rec_ms[-1] / 1000.0 + 0.5)]
    for t, g, h in coppie_001(sd, hz=15.0, finestre=finestre):
        tm = int(round(t * 1000))
        k = int(np.argmin(np.abs(ms_mask - tm)))
        j = int(np.argmin(np.abs(t_rec_arr - tm)))
        serve_mask = abs(ms_mask[k] - tm) <= 35
        serve_rec = abs(t_rec_arr[j] - tm) <= 35
        if not (serve_mask or serve_rec):
            continue
        rif = ing(g, "rif")
        masks[tm] = seg.run(None, {"gray": rif[None, None].astype(np.float32)})[0][0].astype(np.uint8)     # anche per FRESCA
        if serve_rec:
            alt = ing(h, "altra")
            disps[tm] = dep.run(None, {"rif": rif[None, None].astype(np.float32), "altra": alt[None, None].astype(np.float32)})[0][0, 0].astype(np.float32)
            rif144[tm] = cv2.resize(rif, (256, 144), interpolation=cv2.INTER_AREA)
    return dict(masks=masks, disps=disps, rif=rif144)


# ------------------------------------------------------------------------------------------------ replay della sessione
def rigioca(nome, modelli=MODELLI, fresca=False, max_rec=None, finestra_video=None):
    import onnxruntime as ort
    from stereo_common import Calib
    from asmile.ingresso import Ingresso
    from piccolino.oggetti import Oggetti
    from stop_maestro import coppie_001
    sys.path.insert(0, PROPOSTA)
    import importlib.util as iu
    sp = iu.spec_from_file_location("distanze_d084", os.path.join(PROPOSTA, "asmile", "distanze_d084.py"))
    DD = iu.module_from_spec(sp); sp.loader.exec_module(DD)

    sd, bordo, rec = _carica(nome)
    T, C, G, V, hubf = _hub(nome, rec, bordo)
    if max_rec:
        rec = rec[-max_rec:] if max_rec < 0 else rec[:max_rec]
    if finestra_video:                                   # (a, b) secondi dall'inizio del video, +3 s di avvio per buffer e memoria
        t_v0 = tempi_video.tempi(os.path.join(sd, "frames_right.csv"))[0]
        rec = [r for r in rec if t_v0 + (finestra_video[0] - 3.0) * 1000 <= r["t_ms"] <= t_v0 + finestra_video[1] * 1000]
    print(f"[{nome}] {len(rec)} decisioni, hub {hubf}", flush=True)
    cal = Calib.load(os.path.join(ASM, "logger", "depth", "calib_asmile-001.json")); R = cal.rectify()
    n = float(np.linalg.norm(cal.T)); fB = R["focal_px"] * n / (1000.0 if n > 10 else 1.0)
    ing = Ingresso(R)
    so = ort.SessionOptions(); so.intra_op_num_threads = 2; so.inter_op_num_threads = 1
    seg = ort.InferenceSession(os.path.join(modelli, SEG), so, providers=["CPUExecutionProvider"])
    try:
        dep = ort.InferenceSession(os.path.join(modelli, DEP), so, providers=["CPUExecutionProvider"], disabled_optimizers=["ConvAddActivationFusion"])
    except TypeError:
        dep = ort.InferenceSession(os.path.join(modelli, DEP), so, providers=["CPUExecutionProvider"])
    ogg = Oggetti(R["focal_px"], R["P1"][0, 2], R["P1"][1, 2], unita="asmile-001",
                  montaggio_path=os.path.join(ASM, "config", "montaggio_camera_001.json"))
    mis = Misura(ogg)
    cl = json.load(open(os.path.join(ASM, "training", "segmentation", "modello_pi", "classi_pi.json")))["classi"]
    strada = [c["id"] for c in cl if c["it"] in CLASSI_STRADA]; bordoi = [c["id"] for c in cl if c["it"] in CLASSI_BORDO]
    nf = dict(fine_strada=False)                                 # le varianti «da sole» NON hanno il pezzo fine-strada (D082.11): si vede a parte
    cfg = dict(PRIMA=None,
               ACCOPPIA=DD.Config(accoppia=True, piede=False, ruota=False, **nf),
               PIEDE=DD.Config(accoppia=False, piede=True, ruota=False, **nf),
               RUOTA=DD.Config(accoppia=False, piede=False, ruota=True, **nf),
               CELLA=DD.Config(accoppia=True, piede=False, ruota=False, cella="vicina", **nf),
               TUTTO=DD.Config(accoppia=True, piede=True, ruota=True, **nf),
               DOPO=DD.Config(),                                    # il default della proposta: solo fine strada (il piede e' spento)
               BORDO=DD.Config(bordo=True),
               PIEDE_BORDO=DD.Config(accoppia=False, piede=True, ruota=False, bordo=True, **nf),
               FINE=DD.Config(accoppia=False, piede=False, ruota=False))      # solo il pezzo fine-strada
    ruote = {k: DD.Ruota(M_PER_COUNT) for k in VARIANTI if k != "PRIMA"}
    dist = {k: DD.Distanze(ogg, fB, ruote[k], cfg[k], strada_ids=strada, bordo_ids=bordoi) for k in VARIANTI if k != "PRIMA"}
    wc, hc = ogg.wc, ogg.hc
    fBsc = fB * (512 / 1152)
    tR = tempi_video.tempi(os.path.join(sd, "frames_right.csv"))
    t_rec = np.array([r["t_ms"] for r in rec]) / 1000.0
    t_mask = t_rec - np.array([r["eta"] for r in rec])
    # --- fase 1: le reti sul video, una volta sola per giro (cache): disparita' dei fotogrammi delle decisioni, maschere di quelli
    # che il Pi aveva (eta scritta nel registro) e di quelli delle decisioni (per la variante FRESCA), immagine di riferimento 144x256
    pk_reti = os.path.join(OUT, nome + "_reti.pkl")
    if finestra_video is None and os.path.exists(pk_reti):
        import pickle
        cache = pickle.load(open(pk_reti, "rb"))
    else:
        cache = _reti(sd, rec, t_mask, ing, seg, dep, coppie_001)
        if finestra_video is None and not os.environ.get("NO_RETI_CACHE"):   # budget disco 8 GB (Daniele 25/12)
            import pickle
            os.makedirs(OUT, exist_ok=True); pickle.dump(cache, open(pk_reti, "wb"))
    masks, disps, rifs = cache["masks"], cache["disps"], cache["rif"]
    mk_t = np.array(sorted(masks)); dp_t = np.array(sorted(disps))
    def piu_vicina(tm_ms, dct_t):
        j = int(np.searchsorted(dct_t, tm_ms)); c = [x for x in (j - 1, j) if 0 <= x < len(dct_t)]
        return int(dct_t[min(c, key=lambda x: abs(dct_t[x] - tm_ms))]) if c else None
    # --- fase 2: la catena di misura, varianti a confronto
    hub_i = 0
    out = {k: dict(d_cat=np.full(len(rec), np.nan), d_ampio=np.full(len(rec), np.nan)) for k in VARIANTI}
    for k_ in ("FRESCA", "PIX_PRIMA", "PIX_FRESCA", "FINE_FRESCA"):
        out[k_] = dict(d_cat=np.full(len(rec), np.nan), d_ampio=np.full(len(rec), np.nan))
    info = [dict() for _ in rec]
    blob_salvati = {k: [None] * len(rec) for k in ("PRIMA", "FRESCA", "ACCOPPIA", "DOPO", "BORDO")} if finestra_video else None
    blob_larghi = {k: [None] * len(rec) for k in ("PRIMA", "FRESCA", "DOPO")} if finestra_video else None
    luma = np.full(len(rec), np.nan); ms_costo = np.zeros((len(rec), 2))
    t_prima = time.time()
    for i, r in enumerate(rec):
        ts = r["t_ms"] / 1000.0; tm = r["t_ms"]
        while hub_i < len(T) and T[hub_i] <= r["t_ms"]:
            for kk in ruote:
                ruote[kk].aggiorna(T[hub_i] / 1000.0, int(C[hub_i]))
            hub_i += 1
        kd = piu_vicina(tm, dp_t)
        km = piu_vicina(int(round(t_mask[i] * 1000)), mk_t)
        if kd is None or km is None or abs(kd - tm) > 40 or abs(km - t_mask[i] * 1000) > 40:
            continue
        cls = masks[km]; t_cls = km / 1000.0
        rif = rifs[kd]
        luma[i] = float(rif.mean())
        disp = disps[kd]
        Zg = (fBsc / np.maximum(cv2.resize(disp, (wc, hc), interpolation=cv2.INTER_AREA), 0.05)).astype(np.float32)
        yaw = None
        cel = ogg.celle(cls); cela = mis.celle_ampie(cls, cel)
        bl0 = mis.blobs(Zg, cela)
        if blob_salvati is not None:
            blob_salvati["PRIMA"][i] = [dict(b) for b in bl0]
            blob_larghi["PRIMA"][i] = mis.blobs(Zg, cela, hw=2.5)
        out["PRIMA"]["d_cat"][i] = _n(mis.primo([b for b in bl0 if not b["classe"].startswith("bordo")])); out["PRIMA"]["d_ampio"][i] = _n(mis.primo(bl0))
        for kk, Dd in dist.items():
            t0 = time.perf_counter()
            Zk, ds_k, inf = Dd.griglia(ts, t_cls, disp, cls, rif)
            bl_a = mis.blobs(Zk, cela)
            bl_a, i1 = Dd.blob(ts, bl_a, yaw, ds_k)        # porta all'adesso + controllo ruota, sui pezzi (cat + bordo)
            if kk == "DOPO":
                ms_costo[i, 0] = (time.perf_counter() - t0) * 1000
            out[kk]["d_cat"][i] = _n(mis.primo([b for b in bl_a if not b["classe"].startswith("bordo")]))
            out[kk]["d_ampio"][i] = _n(mis.primo(bl_a))
            if blob_salvati is not None and kk in blob_salvati:
                blob_salvati[kk][i] = [dict(b) for b in bl_a]
                if kk == "DOPO":
                    blob_larghi["DOPO"][i] = [dict(b, z=b["z"] - ds_k) for b in mis.blobs(Zk, cela, hw=2.5)]
            if kk in ("DOPO", "BORDO") and (inf or i1):
                info[i][kk] = dict(inf, ruota=i1) if i1 else inf
        kf = piu_vicina(tm, mk_t)
        if kf is not None and abs(kf - tm) <= 40:
            cf = masks[kf]; celf = ogg.celle(cf); cfa = mis.celle_ampie(cf, celf)
            blf = mis.blobs(Zg, cfa)
            out["FRESCA"]["d_cat"][i] = _n(mis.primo([b for b in blf if not b["classe"].startswith("bordo")])); out["FRESCA"]["d_ampio"][i] = _n(mis.primo(blf))
            fsf = dist["FINE"].fine_strada(Zg, cf)                # il pezzo fine-strada sulla coppia FRESCA (stesso fotogramma): cosa si guadagnerebbe con la maschera giusta
            out["FINE_FRESCA"]["d_ampio"][i] = _n(min([b["d"] for b in blf] + ([fsf["d"]] if fsf else []), default=None))
            if blob_salvati is not None:
                blob_salvati["FRESCA"][i] = [dict(b) for b in blf]
                blob_larghi["FRESCA"][i] = mis.blobs(Zg, cfa, hw=2.5)
        # variante del maestro: pixel di classi ostacolo/bordo nel corridoio dritto, SENZA filtro d'altezza, 5° percentile, a 512x288
        pix = lambda cl: _pixel_maestro(disp, cl, mis, fBsc)
        out["PIX_PRIMA"]["d_ampio"][i] = pix(cls)
        if kf is not None and abs(kf - tm) <= 40:
            out["PIX_FRESCA"]["d_ampio"][i] = pix(masks[kf])
        if i % 500 == 0:
            print(f"  {i}/{len(rec)}  {time.time() - t_prima:.0f} s", flush=True)
    # sensori ai tempi dei record
    t_h = T / 1000.0
    s_h = np.array([metri_ruota(int(c)) for c in C])
    Gi = np.where(np.isfinite(G), G, np.interp(t_h, t_h[np.isfinite(G)], G[np.isfinite(G)]) if np.isfinite(G).any() else 0.0)
    bias, _ = PV.bias_giro(t_h, V, Gi)
    yaw_h = PV.imbardata_dps(Gi, V, bias=bias)
    return dict(nome=nome, t0_video=tR[0] / 1000.0, rec=rec, t=t_rec, t_mask=t_mask, out=out, info=info, luma=luma, hub=dict(t=t_h, v=V, s=s_h, yaw=yaw_h), hubf=hubf, blob=blob_salvati, blob_larghi=blob_larghi, ms_costo=ms_costo)


OST_PIX = None


def _pixel_maestro(disp, cls, mis, fBsc):
    """la misura del maestro (sfasamento.py): pixel di cordolo/prato/marciapiede/gradino/muri/edifici/alberi/porte... nel corridoio dritto
    1,30 m, righe > 110, Z < 15 m, SENZA filtro d'altezza (H_MIN): 5° percentile della Z, meno il muso. Z per pixel dalla disparita' a 512."""
    global OST_PIX
    if OST_PIX is None:
        OST_PIX = np.zeros(256, bool)
        for i in (31, 45, 46, 47, 48, 49, 50, 39, 22, 25, 26, 41, 37):
            OST_PIX[i] = True
        OST_PIX |= mis.ampi
    o = mis.o
    d512 = cv2.resize(disp, (512, 288), interpolation=cv2.INTER_LINEAR)
    Z = fBsc / np.maximum(d512, 0.05)
    f512 = o.f * o.sc; cx512 = (o.cx - o.x0) * o.sc
    X = (np.arange(512)[None, :] - cx512) * Z / f512
    banda = (np.abs(X) <= HW) & (np.arange(288)[:, None] > 110) & (Z < Z_MAX) & OST_PIX[cls]
    z = Z[banda]
    return float(np.percentile(z, 5)) - MUSO if z.size > 30 else np.nan


def _n(x):
    return np.nan if x is None else float(x)


# ------------------------------------------------------------------------------------------------ verita' dalla ruota
def _tratto_dritto(hub, t, s, q0, i):
    """primo indice q in [q0, i) da cui il percorso fatto (ruota + giroscopio, percorso_vero.py) fino all'ancora e' dritto: |x| <= 1 m, <= 10 gradi."""
    for q in range(q0, i):
        if s[i] - s[q] < 1.0:
            break
        Pv = PV.percorso_vero(hub["t"], np.nan_to_num(hub["v"], nan=0.0), hub["yaw"], float(t[q]), smax=15.0, tmax=30.0)
        x = float(np.interp(s[i] - s[q], Pv.s, Pv.x)); psi = math.degrees(float(np.interp(s[i] - s[q], Pv.s, Pv.psi)))
        if abs(x) <= 1.0 and abs(psi) <= 10.0:
            return q
    return None


def verita(R, d_ancora_max=3.5, v_moto=0.3, con_passaggi=False):
    """ancore = (a) ARRESTO davanti a un oggetto, (b) PASSAGGIO a meno di 3 m a velocita' (>= 1 m/s) con la distanza da vicino stabile.
    Per ogni ancora P = metri di ruota + distanza da vicino; per i fotogrammi in moto prima (fino a 15 m, tratto dritto) d_vera = P - metri.
    Distanza da vicino = quella FRESCA (maschera e disparita' dello stesso fotogramma) e, da fermi, il piu' vicino fra stereo e stereo+piede;
    mai una variante di D084 che corregge (ruota/accoppia). -> (d_vera, id_evento, eventi) con eventi = (i_ancora, j, d_ancora, t, t_inizio, tipo)."""
    t, hub = R["t"], R["hub"]
    v = np.interp(t, hub["t"], np.nan_to_num(hub["v"], nan=0.0)); s = np.interp(t, hub["t"], hub["s"])
    n = len(t); dv = np.full(n, np.nan); ev_id = np.full(n, -1); eventi = []
    O = R["out"]
    fresca = O["FRESCA"]["d_ampio"] if "FRESCA" in O and np.isfinite(O["FRESCA"]["d_ampio"]).any() else O["PRIMA"]["d_ampio"]
    fermo_ref = np.fmin(np.fmin(O["PRIMA"]["d_ampio"], O["PIEDE"]["d_ampio"]), O["PIEDE_BORDO"]["d_ampio"] if "PIEDE_BORDO" in O else np.inf)
    ancore = []                                                           # (i_ancora, j, d_a, tipo)
    fermo = v < 0.3
    i = 0
    while i < n:
        if fermo[i]:
            j = i
            while j + 1 < n and fermo[j + 1] and t[j + 1] - t[j] < 1.0:
                j += 1
            if t[j] - t[i] >= 1.0 and i > 5:
                fin_t = int(np.searchsorted(t, t[i] + 2.0))
                za = fermo_ref[i:min(j + 1, fin_t)]; za = za[np.isfinite(za)]
                if len(za) >= 3:
                    d_a = float(np.median(za)); mad = 1.4826 * float(np.median(np.abs(za - d_a)))
                    if 0.0 <= d_a <= d_ancora_max and mad <= 0.35:
                        ancore.append((i, j, d_a, "arresto"))
            i = j + 1
        else:
            i += 1
    # passaggi: gruppi di >= 4 record in moto (v >= 1 m/s, gap <= 0,6 s) con d fresca in [1, 3] m e P = d + metri costante (+-0,35 m)
    cand = np.where((v >= 1.0) & np.isfinite(fresca) & (fresca >= 1.0) & (fresca <= 3.0))[0] if con_passaggi else np.array([], int)   # D084 VETO occhio: i passaggi sono definiti dalla stessa stereo = circolari, fuori
    gruppi = []
    for q in cand:
        if gruppi and t[q] - t[gruppi[-1][-1]] <= 0.6:
            gruppi[-1].append(q)
        else:
            gruppi.append([q])
    for g in gruppi:
        if len(g) < 4:
            continue
        Pk = fresca[g] + s[g]
        P = float(np.median(Pk))
        ok = np.abs(Pk - P) <= 0.35
        if ok.sum() < 4 or fresca[g][0] <= fresca[g][-1]:               # deve avvicinarsi
            continue
        gg = [q for q, o_ in zip(g, ok) if o_]
        ancore.append((gg[0], gg[-1], float(np.median(fresca[gg])), "passaggio"))
    # ancore verificate a mano (esame_ruota_ancore.json): arresti contro oggetti che la stereo da vicino non misura
    try:
        man = json.load(open(os.path.join(QUI, "esame_ruota_ancore.json"))).get(R.get("nome"), [])
        T0v = R.get("t0_video")
        for m in man:
            iq = int(np.searchsorted(t, T0v + m["t_video_s"]))
            while iq > 0 and v[iq - 1] < 0.3:          # l'inizio della sosta
                iq -= 1
            if 5 < iq < n:
                ancore.append((iq, iq, float(m["d_m"]), "arresto_verificato"))
    except (OSError, ValueError):
        pass
    ancore.sort()
    ultimo = -10
    for (i, j, d_a, tipo) in ancore:
        if t[i] - ultimo < 1.5 and tipo == "passaggio":
            continue
        ultimo = t[j]
        P = s[i] + d_a
        k = i - 1
        while k >= 0 and v[k] >= v_moto and (P - s[k]) <= Z_MAX:
            k -= 1
        q0 = k + 1
        if q0 >= i:
            continue
        sc = _tratto_dritto(hub, t, s, q0, i)
        if sc is None:
            continue
        e = len(eventi)
        for q in range(sc, i):
            if v[q] >= 0.5 and np.isnan(dv[q]):
                dv[q] = P - s[q]; ev_id[q] = e
        eventi.append((i, j, d_a, float(t[i]), float(t[sc]), tipo))
    return dv, ev_id, eventi


def visibile_a_qualcuno(R, dv, tol_m=1.5, tol_rel=0.25):
    """True dove ALMENO UNA variante (qualunque) vede l'oggetto della verita' entro max(1,5 m, 25%): l'oggetto c'e' nell'immagine e un
    modo di misurarlo giusto esiste. Fuori da qui la verita' della ruota e' dubbia (un altro oggetto davanti, una curva): non si giudica."""
    ok = np.zeros(len(dv), bool)
    for k, v in R["out"].items():
        d = v["d_ampio"]
        ok |= np.isfinite(d) & (np.abs(d - dv) <= np.maximum(tol_m, tol_rel * np.abs(dv)))
    return ok


def tabelle(R, dv, definizione="d_ampio", varianti=None, maschera=None):
    t = R["t"]; notte = R["luma"] < NOTTE_LUMA
    if maschera is not None:
        dv = np.where(maschera, dv, np.nan)
    res = {}
    for k in (varianti or (VARIANTI + [x for x in ("FRESCA", "FINE_FRESCA", "PIX_PRIMA", "PIX_FRESCA") if x in R["out"] and np.isfinite(R["out"][x]["d_ampio"]).any()])):
        d = R["out"][k][definizione]
        riga = {}
        for etich, sel_gn in (("tutto", np.ones(len(t), bool)), ("giorno", ~notte), ("notte", notte)):
            for (a, b) in FASCE:
                sel = sel_gn & np.isfinite(dv) & (dv >= a) & (dv < b)
                n = int(sel.sum())
                if n == 0:
                    riga[f"{etich}_{a}-{b}"] = None; continue
                e = d[sel] - dv[sel]
                visto = np.isfinite(e)
                ee = np.where(visto, e, 99.0)                      # non visto = errore enorme (troppo lontano)
                riga[f"{etich}_{a}-{b}"] = dict(n=n, non_visto=round(float((~visto).mean()), 3), mediana_abs=round(float(np.median(np.abs(ee))), 2),
                                                 p90_abs=round(float(np.percentile(np.abs(ee), 90)), 2),
                                                 sopra1m=round(float((np.abs(ee) > 1.0).mean()), 3), troppo_lontano_2m=round(float((ee > 2.0).mean()), 3),
                                                 troppo_vicino_2m=round(float((ee < -2.0).mean()), 3))
        res[k] = riga
    return res


def riassunto_md(nome, tab, eventi, n_val):
    righe = [f"### {nome} — {len(eventi)} arresti, {n_val} fotogrammi con verita'"]
    righe.append("| variante | 0-3 m | 3-6 m | 6-10 m | 10-15 m |  (mediana |err| m / % > 1 m / % troppo lontano > 2 m)")
    for k, riga in tab.items():
        c = []
        for (a, b) in FASCE:
            x = riga.get(f"tutto_{a}-{b}")
            c.append("-" if x is None else f"{x['mediana_abs']}/{100 * x['sopra1m']:.0f}%/{100 * x['troppo_lontano_2m']:.0f}% (n {x['n']})")
        righe.append(f"| {k} | " + " | ".join(c) + " |")
    return "\n".join(righe)


def _frenate_proxy(M, Rs):
    """PROXY delle frenate a vuoto (non e' il rigioco delle regole): episodi in cui la distanza del primo ostacolo nel corridoio dritto scende
    sotto lo SPAZIO DI FRENATA alla velocita' (soglie_attuazione_001.json, profilo «frenata») per >= 2 decisioni di fila, con la bici in moto
    (>= 1 m/s), per MINUTO di marcia. Per variante, su TUTTI i fotogrammi in moto dei giri (non solo quelli con verita')."""
    prof = json.load(open(os.path.join(ASM, "config", "soglie_attuazione_001.json")))["profili_frenata"]["frenata"]
    out = {}
    v_all = np.concatenate([np.interp(r["t"], r["hub"]["t"], np.nan_to_num(r["hub"]["v"])) for _, r, _ in Rs])
    moto = v_all >= 1.0
    sp = v_all * prof["t_latenza_s"] + v_all ** 2 / (2 * prof["decel_ms2"]) + prof["cuscinetto_m"]
    # minuti di marcia = somma dei dt fra decisioni consecutive (<= 1 s) in moto
    minuti = 0.0; off = 0
    for _, r, _ in Rs:
        t = r["t"]; m = moto[off:off + len(t)]
        dt = np.diff(t); minuti += float(dt[(dt < 1.0) & m[1:]].sum()) / 60.0; off += len(t)
    for k in ("PRIMA", "ACCOPPIA", "PIEDE", "FINE", "DOPO", "BORDO", "FRESCA"):
        if k not in M["out"]:
            continue
        d = M["out"][k]["d_ampio"]
        sotto = moto & np.isfinite(d) & (d < sp)
        n = 0; off = 0
        for _, r, _ in Rs:
            m = sotto[off:off + len(r["t"])]
            run = 0
            for x in m:
                run = run + 1 if x else 0
                if run == 2:
                    n += 1
            off += len(r["t"])
        out[k] = dict(episodi=n, per_minuto=round(n / max(minuti, 1e-9), 3))
    out["minuti_in_moto"] = round(minuti, 1)
    return out


def aggrega(nomi):
    """unisce i giri gia' rigiocati (<sessione>.pkl) in un'unica tabella per fascia e giorno/notte."""
    import pickle
    Rs, dvs = [], []
    for nome in nomi:
        pk = os.path.join(OUT, nome + ".pkl")
        if not os.path.exists(pk):
            continue
        R = pickle.load(open(pk, "rb"))
        R.setdefault("nome", nome); R.setdefault("t0_video", tempi_video.tempi(os.path.join(LOGS, nome, "frames_right.csv"))[0] / 1000.0)
        dv, ev, evs = verita(R)
        Rs.append((nome, R, evs)); dvs.append(dv)
    if not Rs:
        raise SystemExit("nessun giro rigiocato")
    M = dict(t=np.concatenate([r["t"] for _, r, _ in Rs]), luma=np.concatenate([r["luma"] for _, r, _ in Rs]),
             out={k: {d: np.concatenate([r["out"][k][d] for _, r, _ in Rs]) for d in ("d_cat", "d_ampio")} for k in Rs[0][1]["out"]})
    dv = np.concatenate(dvs)
    tipo = np.concatenate([np.array([("" if q < 0 else evs[q][5]) for q in verita(r)[1]]) for _, r, evs in Rs])
    # VERITA' = solo ARRESTI (arresto davanti all'oggetto) + ancore verificate a mano. Niente gate «visibile da qualcuno» (circolare).
    arr = np.char.startswith(tipo, "arresto")
    dv = np.where(arr, dv, np.nan)
    tab = {d: tabelle(M, dv, d) for d in ("d_ampio", "d_cat")}
    n_ev = sum(1 for _, _, e in Rs for x in e if str(x[5]).startswith("arresto"))
    # pendenza stereo/ruota e errore con segno per fascia (PRIMA), e «frenate in piu» per minuto (proxy)
    sel = np.isfinite(dv) & np.isfinite(M["out"]["PRIMA"]["d_ampio"])
    rap = (M["out"]["PRIMA"]["d_ampio"][sel] + MUSO) / np.maximum(dv[sel] + MUSO, 0.3)
    segn = {}
    for (a_, b_) in FASCE:
        q = sel & (dv >= a_) & (dv < b_)
        e = (M["out"]["PRIMA"]["d_ampio"] - dv)[q]
        segn[f"{a_}-{b_}"] = dict(n=int(q.sum()), mediana_con_segno_m=round(float(np.median(e)), 2) if q.any() else None,
                                  rel_pct=round(float(np.median(e / np.maximum(dv[q], 0.5))) * 100, 1) if q.any() else None)
    pend = dict(mediana=round(float(np.median(rap)), 3), iqr=[round(float(x), 3) for x in np.percentile(rap, [25, 75])], n=int(sel.sum()), per_fascia=segn)
    M["extra"] = dict(n_gate=int(np.isfinite(dv).sum()), n_arresti=int(np.isfinite(dv).sum()), pendenza=pend, frenate=_frenate_proxy(M, Rs),
                      notte=dict(n_notte_6_10=int(((M["luma"] < NOTTE_LUMA) & np.isfinite(dv) & (dv >= 6) & (dv < 10)).sum()),
                                 n_notte_totale=int(((M["luma"] < NOTTE_LUMA) & np.isfinite(dv)).sum())))
    return M, dv, tab, Rs, n_ev


def main():
    ap0 = argparse.ArgumentParser(add_help=False)
    if len(sys.argv) > 1 and sys.argv[1] == "aggrega":
        nomi = sys.argv[2].split(",")
        M, dv, tab, Rs, n_ev = aggrega(nomi)
        for d in ("d_ampio", "d_cat"):
            print(f"## definizione {d}")
            print(riassunto_md("SOLO ARRESTI + ancore verificate", tab[d], [None] * n_ev, M["extra"]["n_gate"]))
        ex = M["extra"]
        # elenco delle COPPIE per riallenare/ricalibrare la stereo con la verita' della ruota: fotogrammi dove la distanza di bordo
        # (PRIMA) sbaglia di piu' di 1 m o non vede, con la distanza vera dalla ruota (D084: «riallenare la stereo di notte»)
        import csv as _csv
        vis = visibile_a_qualcuno(M, dv); off = 0
        with open(os.path.join(OUT, "coppie_riallenamento.csv"), "w", newline="") as fh:
            w = _csv.writer(fh); w.writerow(["sessione", "t_ms", "luma", "notte", "d_vera_m", "d_bordo_m", "errore_m", "visibile_a_qualcuno"])
            for nome, R, _ in Rs:
                n_ = len(R["t"])
                for i in range(n_):
                    q = dv[off + i]
                    if not np.isfinite(q):
                        continue
                    d0 = M["out"]["PRIMA"]["d_ampio"][off + i]
                    err = d0 - q if np.isfinite(d0) else float("nan")
                    if (not np.isfinite(err)) or abs(err) > 1.0:
                        w.writerow([nome, R["rec"][i]["t_ms"], round(float(R["luma"][i]), 1), int(R["luma"][i] < NOTTE_LUMA), round(float(q), 2),
                                    "" if not np.isfinite(d0) else round(float(d0), 2), "" if not np.isfinite(err) else round(float(err), 2), int(vis[off + i])])
                off += n_
        print("## pendenza stereo/ruota (PRIMA, solo arresti):", json.dumps(ex["pendenza"]))
        print("## frenate a vuoto (proxy, per minuto in moto):", json.dumps(ex["frenate"]))
        print("## notte:", json.dumps(ex["notte"]))
        json.dump(dict(giri=[n for n, _, _ in Rs], eventi=n_ev, n_verita=int(np.isfinite(dv).sum()), n_con_gate=ex["n_gate"], tabelle=tab, pendenza=ex["pendenza"], frenate=ex["frenate"], notte=ex["notte"]),
                  open(os.path.join(OUT, "aggregato.json"), "w"), indent=1)
        return
    ap = argparse.ArgumentParser()
    ap.add_argument("sessione"); ap.add_argument("--rifai", action="store_true"); ap.add_argument("--fresca", action="store_true")
    ap.add_argument("--modelli", default=MODELLI); ap.add_argument("--max", type=int, default=None)
    a = ap.parse_args()
    os.makedirs(OUT, exist_ok=True)
    sess = [a.sessione] if a.sessione != "tutte" else sorted(os.path.basename(p) for p in glob.glob(os.path.join(LOGS, "session_2026122[34]_*")) if os.path.isdir(p))
    for nome in sess:
        pk = os.path.join(OUT, nome + ".pkl")
        import pickle
        if os.path.exists(pk) and not a.rifai:
            R = pickle.load(open(pk, "rb"))
        else:
            R = rigioca(nome, a.modelli, a.fresca, a.max)
            pickle.dump(R, open(pk, "wb"))
        R.setdefault("nome", nome); R.setdefault("t0_video", tempi_video.tempi(os.path.join(LOGS, nome, "frames_right.csv"))[0] / 1000.0)
        dv, ev, eventi = verita(R)
        tab = {d: tabelle(R, dv, d) for d in ("d_ampio", "d_cat")}
        eventi = [[float(x) if not isinstance(x, str) else x for x in e] for e in eventi]
        json.dump(dict(sessione=nome, eventi=eventi, n_verita=int(np.isfinite(dv).sum()), tabelle=tab,
                       costo_dopo_ms_mediana=float(np.median(R["ms_costo"][:, 0][R["ms_costo"][:, 0] > 0])) if (R["ms_costo"][:, 0] > 0).any() else None),
                  open(os.path.join(OUT, nome + ".json"), "w"), indent=1)
        print(riassunto_md(nome, tab["d_ampio"], eventi, int(np.isfinite(dv).sum())))


if __name__ == "__main__":
    main()
