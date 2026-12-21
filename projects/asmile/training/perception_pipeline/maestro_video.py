#!/usr/bin/env python3
"""maestro_video.py — il MAESTRO GUARDA I VIDEO di fila (Daniele 04/12: "ti ho fatto guardare i video apposta, non i fotogrammi.
fai con i video della chiavetta visti dal maestro che capisce come e dove sto andando").

Per ogni sessione #001 con video + sensori sul Mac, lungo i tratti IN MOTO (filtro_fermi.py; se manca: ruota > 1 m/s per 10 s
di fila, +-6 s di contesto, soste < 60 s unite) e a 5 Hz (un fotogramma ogni 3 dei 15/s), scrive la LETTURA DEL MAESTRO nel tempo:
 a) DOVE va Daniele: percorso VERO futuro (UNICA funzione training/virtuale/percorso_vero.py dal 21/12: ruota + giroscopio con
    bias sull'intero giro, FINISCE quando la bici resta ferma 0,5 s; prima continuava dopo le fermate e la svolta fatta da fermo
    diventava una curva, Daniele 22:13 sul 596 s): x laterale a z = 0,5..15 m (null oltre dove arriva) e posizione (x, z) fra
    1/2/3/5 s (dopo una fermata: il punto della fermata), nel riferimento della bici in quell'istante;
 b) COME va: velocita' ruota, decelerazione (picco e media nei 3 s dopo), frenata di Daniele che comincia nei 2 s dopo
    (training/set_manovre/manovre_001.csv, chi=Daniele), frenata in corso; fuori dal freno le frenate di PROVA
    (casi_dubbi/decisioni_daniele.jsonl uso 'solo_freno_come') e quelle del limiter;
 c) COSA C'E' DAVANTI con la DISTANZA STEREO delle due camere (regola "due camere sempre", mai monocamera, mai il piede a terra):
    classi dalla segmentazione della base round4 c1 (stessa del Pi) a 5 Hz sul fotogramma rettificato + SGBM a mezza
    risoluzione (avoid_collision.percezione, calib dell'EPOCA della sessione #001, montaggio.epoca_sessione) -> oggetti per
    cella 36x64 (piccolino/oggetti.py con la stereo al posto della B4) rispetto al corridoio VERO largo 1,30 m
    (config/soglie_attuazione_001.json), seguiti nel tempo (oggetti.Moto: velocita' di avvicinamento) -> tempo al contatto;
    e a 1 Hz gli oggetti di SAM 3 gia' fatti (asmile-loggers/_seg_auto/<sess>/objects_left.csv, camera *_left.h264 grezza)
    portati sul rettificato e misurati con la stereo con riferimento DESTRA (trucco del ribaltamento di frenate_estrai_001.py);
 d) il PERCHE' di ogni frenata/sterzata di Daniele: risposta di Daniele se c'e' > VLM (training/set_manovre/vlm_*.csv) >
    oggetti del maestro nel corridoio vero nei 3 s prima > curva del percorso vero > nessuna causa visibile. Classi:
    nessuna (arrivo/rallentamento), persona_bici, veicolo, stop (linea/segnale/incrocio), stretto (passaggio stretto/ostacolo), curva.

Perche' il passo "distanze" del maestro automatico era FALLITO sui giri del 03/12 (coda_maestro/fatti/..._171330.json):
 1) alle 09:05 manovre_001.csv non aveva ancora i fotogrammi del 03/12 -> frenate_estrai_001.py lanciato con "--frames 0";
 2) alle 11:20, con 216 fotogrammi, SAM 3 + Mask2Former su MPS e' andato FUORI MEMORIA al ~30esimo fotogramma
    ("MPS backend out of memory, allocated 12.99 GiB, max 16.20 GiB" in /tmp/asmile-maestro-auto.log), 6 s/fotogramma.
 Qui la distanza NON usa SAM 3 per ogni fotogramma: segmentazione della base (millisecondi) + stereo, SAM 3 solo dove c'e' gia'.

Insieme (stessa decodifica) salva gli INGRESSI di Asmile: feature della base CONGELATA round4 c1 (segmentazione identica) sul
ritaglio centrato 1152x648 -> 512x288 (come a bordo, piccolino/oggetti.CROP), media fino a 128x9x16, anche specchiata.
Con --v5 anche la feature 128x18x32 sul ritaglio del dataset (segue il corridoio di bordo a 10 m) per rigiocare il v5 a fotogrammi.

Uscite (locali, mai su git):
  asmile-loggers/_maestro_video/<sessione>.jsonl   riga 'sessione', una riga 'fotogramma' ogni 0,2 s in moto, righe 'frenata'/'sterzata'
  ~/.asmile_seg_models/pi/tempo_v5/<sessione>.npz  feature (N,128,9,16) fp16 + specchiate + t_ms (+ v5_18x32 con --v5)
Uso: nice -n 10 ~/.asmile_depth_venv/bin/python training/perception_pipeline/maestro_video.py [--sessioni s1,s2] [--v5 s1,s2] [--rifai]
     senza --sessioni: tutte quelle #001 con video e sensori sul Mac (training/segmentation/dataset_corridoio/inventario_sessioni.csv)
"""
import argparse, csv, datetime, glob, json, math, os, re, subprocess, sys, time
import numpy as np, cv2

HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
for p in (os.path.join(ROOT, "training", "traiettoria"), os.path.join(ROOT, "pi", "autonomous"), os.path.join(ROOT, "logger", "depth"),
          os.path.join(ROOT, "training", "segmentation", "modello_pi"), HERE):
    sys.path.insert(0, p)
import prove_corridoio as PC                                            # noqa: E402
sys.path.insert(0, os.path.join(ROOT, "training", "virtuale"))
import percorso_vero as PV                                              # noqa: E402  UNICA funzione del percorso vero
PERCORSO = "v2_fermata"                                                 # 21/12: percorso_vero.py (riga 'sessione')
from stereo_common import Calib                                         # noqa: E402
from corridoio import Corridoio, VelRuota                               # noqa: E402
from piccolino.oggetti import Oggetti, Moto, CROP, W_IN, H_IN, Z_MAX    # noqa: E402
from avoid_collision.percezione import Percezione, carica_config        # noqa: E402

LOGS = os.path.join(ROOT, "asmile-loggers")
OUT = os.path.join(LOGS, "_maestro_video")
FEAT_DIR = os.path.expanduser("~/.asmile_seg_models/pi/tempo_v5")
INVENTARIO = os.path.join(ROOT, "training", "segmentation", "dataset_corridoio", "inventario_sessioni.csv")
MANOVRE = os.path.join(ROOT, "training", "set_manovre", "manovre_001.csv")
DECISIONI = os.path.join(HERE, "casi_dubbi", "decisioni_daniele.jsonl")
VLM_DIR = os.path.join(ROOT, "training", "set_manovre")
SOGLIE = json.load(open(os.path.join(ROOT, "config", "soglie_attuazione_001.json")))
HW = SOGLIE["parametri"]["larghezza_corridoio_m"] / 2.0 if "larghezza_corridoio_m" in SOGLIE["parametri"] else 0.65
BASE_PT = os.path.expanduser("~/.asmile_seg_models/pi/runs/ddrnet23slim_r4_512x288_c1_guaina/migliore.pt")
PASSO = 3                         # 15 fps / 3 = 5 Hz
H_FRENO, H_PREAVVISO = 3.0, 2.0
D_MIN_CAUSA = 1.5                 # m dal muso: piu' vicino la stereo vede pezzi della bici/strada (04/12, 154213: 'ostacoli' a 0,6 m mai toccati)
CAUSE = ["nessuna", "persona_bici", "veicolo", "stop", "stretto", "curva"]
MOBILI = {"persona", "bici", "veicolo", "animale"}
SAM3_CLASSE = {"person": "persona", "child": "persona", "pedestrian": "persona", "bicycle": "bici", "cyclist": "bici",
               "motorcycle": "bici", "scooter": "bici", "car": "veicolo", "van": "veicolo", "truck": "veicolo", "bus": "veicolo",
               "stop sign": "stop", "stop line": "stop", "bollard": "ostacolo", "traffic cone": "ostacolo", "barrier": "ostacolo",
               "gate": "ostacolo", "pole": "ostacolo", "planter": "ostacolo", "trash can": "ostacolo", "chain": "ostacolo"}
VLM2CAUSA = {"stop_linea_a_terra": "stop", "stop_segnale": "stop", "incrocio_immissione": "stop", "incrocio": "stop",
             "auto_ferma_laterale": "veicolo", "auto_in_arrivo": "veicolo", "auto_ferma_sulla_traiettoria": "veicolo",
             "veicolo_in_manovra": "veicolo", "auto_che_passa": "veicolo", "persona_bici": "persona_bici", "persone": "persona_bici",
             "passaggio_stretto": "stretto", "ostacolo_traiettoria": "stretto", "curva": "curva", "curva_cieca": "curva",
             "svolta": "curva", "nessun_motivo_visibile": "nessuna", "arrivo_destinazione": "nessuna", "arrivo a destinazione": "nessuna"}


# ------------------------------------------------------------------------------------------------ sessioni e sensori
def sessioni_disponibili():
    out = []
    for r in csv.DictReader(open(INVENTARIO)):
        if r["unita"] != "asmile-001" or r["esito"] != "ok":
            continue
        v = os.path.join(ROOT, r["video"]); s = os.path.join(ROOT, r["sensori"])
        if os.path.exists(v) and os.path.exists(s) and os.path.getsize(v) > 1_000_000:
            out.append(r)
    return out


def _primo_ultimo(f):
    """(t_ms primo, t_ms ultimo, wall primo, wall ultimo) del file sensori."""
    with open(f, "rb") as fh:
        fh.readline(); a = fh.readline().split(b",")
        fh.seek(0, 2); n = fh.tell(); fh.seek(max(0, n - 400)); b = fh.read().strip().splitlines()[-1].split(b",")
    return float(a[0]), float(b[0]), a[1].decode(), b[1].decode()


def carica_sensori(path):
    """il file abbinato + quelli che lo CONTINUANO nello stesso avvio (il sensor_hub ruota il file ogni ora)."""
    files = [path]
    cand = sorted(set(glob.glob(os.path.join(os.path.dirname(path), "sensors_*.csv"))))
    try:
        while True:
            _, last, _, wl = _primo_ultimo(files[-1]); nxt = None
            for f in cand:
                if f in files:
                    continue
                try:
                    a, _, wa, _ = _primo_ultimo(f)
                    dw = (datetime.datetime.fromisoformat(wa) - datetime.datetime.fromisoformat(wl)).total_seconds()
                except (ValueError, IndexError, OSError):
                    continue
                # stesso avvio: t_ms continua (CLOCK_BOOTTIME) E l'ora vera continua (04/12: senza il controllo dell'ora si
                # agganciava un file del 09/11 con t_ms per caso contiguo)
                if 0 < a - last < 2000 and abs(dw - (a - last) / 1000) < 5:
                    nxt = f; break
            if nxt is None:
                break
            files.append(nxt)
    except (ValueError, IndexError):
        pass
    parti = [PC.carica(f) for f in files]
    D = dict(f="+".join(os.path.basename(f) for f in files))
    D["cal"] = parti[0]["cal"]                    # calib sterzo dell'epoca del giro (stesso avvio = stessa epoca), 07/12
    for k in ("t", "cum", "gz", "st"):
        D[k] = np.concatenate([p[k] for p in parti])
    o = np.argsort(D["t"], kind="stable")
    for k in ("t", "cum", "gz", "st"):
        D[k] = D[k][o]
    D["s"] = np.abs(np.concatenate([[0], np.cumsum(np.abs(np.diff(D["cum"])))])) * PC.MPC
    D = PC.prepara(D)
    # 21/12: bias del giroscopio sull'INTERO giro (fermate lunghe e stabili, percorso_vero.bias_giro), non la mediana da fermo
    D["bias"], D["n_fermate_bias"] = PV.bias_giro(D["t"], D["v"], D["gz"]); D["yaw"] = -(D["gz"] - D["bias"])
    return D, files


def x_vero(D, t0):
    """x (m, + destra) del percorso vero da t0 alle profondita' PC.ZG: percorso_vero.py (finisce alla fermata)."""
    P = PV.percorso_vero(D["t"], D["v"], D["yaw"], t0, smax=float(PC.ZG[-1]) * 1.3, tmax=120.0, s=D["s"])
    return PV.x_su_z(P, PC.ZG)


def xz_tempo(D, t0, orizzonti=(1, 2, 3, 5)):
    """posizione (x, z) dopo 1/2/3/5 s (percorso_vero.xz_dopo: dopo una fermata il punto della fermata) + dove/perche' finisce."""
    P = PV.percorso_vero(D["t"], D["v"], D["yaw"], t0, smax=1e9, tmax=max(orizzonti) + 0.1, s=D["s"])
    out = {}
    for h in orizzonti:
        q = PV.xz_dopo(P, h)
        if q is not None:
            out[f"{h}s"] = [round(q[0], 3), round(q[1], 3)]
    return out, P


def leggi_tms(fr):
    t = []
    for x in csv.DictReader(open(fr)):
        try:
            t.append(int(x["t_ms"]))
        except (TypeError, ValueError):
            break
    return np.array(t, np.int64)


def tratti_moto(sess, D):
    """tratti in moto [t0_ms, t1_ms]: filtro_fermi se c'e', altrimenti dalla ruota con le stesse regole."""
    f = os.path.join(LOGS, "_filtro_fermi", f"{sess}.json")
    if os.path.exists(f):
        r = json.load(open(f))
        if r.get("tratti"):
            return [tuple(x) for x in r["tratti"]], "filtro_fermi:" + str(r.get("fonte_moto"))
    t, v = D["t"], PC.vel(D["t"], D["s"], 1.0)
    m = v > 1.0; tr = []; i = 0
    while i < len(t):
        if m[i]:
            j = i
            while j + 1 < len(t) and m[j + 1]:
                j += 1
            if t[j] - t[i] >= 10:
                tr.append([t[i] - 6, t[j] + 6])
            i = j + 1
        else:
            i += 1
    uniti = []
    for a, b in tr:
        if uniti and a - uniti[-1][1] < 60:
            uniti[-1][1] = b
        else:
            uniti.append([a, b])
    return [(int(a * 1000), int(b * 1000)) for a, b in uniti], "ruota (filtro_fermi assente)"


def epoca(sess_dir, stereo):
    from montaggio import epoca_sessione, epoche
    if stereo:
        try:
            e = epoca_sessione(sess_dir)
            if e:
                return e
        except Exception as ex:                                        # noqa: BLE001
            print("  epoca_sessione fallita:", ex)
    nome = os.path.basename(sess_dir)
    ep = epoche()
    e = ep[0] if nome < "session_20261202" else ep[-1]                 # data nel nome (25/11: vera)
    return dict(nome=e["nome"] + " (dalla data, una camera)", dy=None, calib=os.path.join(ROOT, e["calib"]), montaggio=os.path.join(ROOT, e["montaggio"]))


# ------------------------------------------------------------------------------------------------ manovre e cause
def frenate_di_prova():
    out = []
    for l in open(DECISIONI):
        r = json.loads(l)
        if r.get("uso") != "solo_freno_come":
            continue
        a = re.search(r"alle ([0-9.]+) s", r["domanda"]); d = re.search(r"in ([0-9.]+) s", r["domanda"])
        if a:
            out.append((r["sessione"], float(a.group(1)), float(d.group(1)) if d else 3.0))
            continue
        m = re.fullmatch(r"(\d+):([0-9.]+)", str(r.get("frenata", "")))      # 06/12 (frenate_perse_v4): frenata = "mm:ss.d" del video
        if m:
            out.append((r["sessione"], int(m.group(1)) * 60 + float(m.group(2)), 3.0))
    return out


def risposte_daniele(sess):
    """[(t_video_s, causa, testo)] dalle risposte di Daniele sulle frenate (decisioni con 'alle X s' + perche_daniele 25/11)."""
    out = []
    for l in open(DECISIONI):
        r = json.loads(l)
        if r.get("sessione") != sess or r.get("uso") == "solo_freno_come":
            continue
        a = re.search(r"alle ([0-9.]+) s dall'inizio", r.get("domanda") or "")
        if not a:
            continue
        mot = (r.get("motivo") or "").split("+")[0].strip()
        c = VLM2CAUSA.get(mot)
        if c:
            out.append((float(a.group(1)), c, mot + " " + (r.get("nota") or "")))
    if sess == "session_20261125_095037":
        for r in csv.DictReader(open(os.path.join(VLM_DIR, "vlm_frenate_001_20261125.csv"))):
            mot = (r.get("motivo_daniele") or "").split("+")[0]
            if mot and mot != "frenata_di_prova" and VLM2CAUSA.get(mot):
                out.append((float(r["t_video_s"]), VLM2CAUSA[mot], "perche_daniele_frenate_001_20261125: " + r["motivo_daniele"]))
    return out


def vlm_sessione(sess, t0_ms):
    """[(t_ms, causa, conf, testo)] dal VLM (passo vlm del maestro)."""
    out = []
    f = os.path.join(VLM_DIR, f"vlm_{sess}.csv")
    if os.path.exists(f):
        for r in csv.DictReader(open(f)):
            c = VLM2CAUSA.get(r.get("motivo_vlm_v2") or "")
            if c:
                out.append((int(r["t_ms"]), c, r.get("conf_vlm_v2") or "", (r.get("perche_vlm_v2") or "")[:160]))
    if sess == "session_20261125_095037":
        for r in csv.DictReader(open(os.path.join(VLM_DIR, "vlm_frenate_001_20261125.csv"))):
            c = VLM2CAUSA.get(r.get("motivo_vlm_v2") or "")
            if c:
                out.append((int(t0_ms + float(r["t_video_s"]) * 1000), c, r.get("conf_vlm_v2") or "", (r.get("perche_vlm_v2") or "")[:160]))
    return out


def causa_frenata(t_s, fot, D, dan, vlm, t0_ms):
    """il perche' di una frenata/sterzata che comincia a t_s (s, orologio sensori)."""
    fonti = {}
    tv = t_s - t0_ms / 1000
    d = [x for x in dan if abs(x[0] - tv) <= 1.5]
    if d:
        fonti["daniele"] = d[0][1]
    v = [x for x in vlm if abs(x[0] / 1000 - t_s) <= 1.5]
    if v:
        fonti["vlm"] = v[0][1]; fonti["vlm_conf"] = v[0][2]; fonti["vlm_perche"] = v[0][3]
    # oggetti del maestro nel corridoio VERO nei 3 s prima (stereo): mobili vicini o qualsiasi cosa con tempo al contatto breve
    finestra = [f for f in fot if t_s - 3.0 <= f["t_ms"] / 1000 <= t_s + 0.5]
    best = None
    for f in finestra:
        for o in f.get("oggetti", []) + f.get("sam3", []):
            if o.get("zona") != "dentro" or o.get("d") is None or o["d"] < D_MIN_CAUSA:
                continue
            cl = o["classe"]
            if cl in ("persona", "bici"):
                c = "persona_bici"
            elif cl == "veicolo":
                c = "veicolo"
            elif cl == "stop":
                c = "stop"
            elif o.get("fonte") == "sfondo":
                continue
            else:
                c = "stretto"
            ttc = o.get("ttc") or 99
            score = min(ttc, o["d"] / max(f["v"], 1.0))
            if (c in ("persona_bici", "veicolo", "stop") and o["d"] <= 12) or score <= 3.0:
                if best is None or score < best[0]:
                    best = (score, c, cl, o["d"])
    if best:
        fonti["maestro_oggetti"] = best[1]; fonti["maestro_oggetto"] = f"{best[2]} {best[3]:.1f} m (stereo)"
    i = int(np.searchsorted(D["t"], t_s)); i = min(max(i, 0), len(D["t"]) - 1)
    xv = x_vero(D, D["t"][i])                    # 21/12: la "curva" non puo' essere la svolta fatta da fermo dopo la fermata
    ok = np.isfinite(xv)
    curva = False
    if ok.sum() >= 8:
        z = PC.ZG[ok]; x = xv[ok]; j = min(len(z) - 1, int(np.searchsorted(z, 8.0)))
        ang = abs(math.degrees(math.atan2(x[j], z[j])))
        curva = ang >= 20.0
        fonti["angolo_percorso_8m_deg"] = round(ang, 1)
    if curva:
        fonti["maestro_curva"] = "curva"
    if "daniele" in fonti:
        c, chi = fonti["daniele"], "daniele"
    elif "vlm" in fonti and fonti["vlm"] != "nessuna" and fonti.get("vlm_conf") != "bassa":
        c, chi = fonti["vlm"], "vlm"
    elif "maestro_oggetti" in fonti:
        c, chi = fonti["maestro_oggetti"], "maestro_oggetti_stereo"
    elif curva:
        c, chi = "curva", "maestro_percorso_vero"
    elif "vlm" in fonti:
        c, chi = fonti["vlm"], "vlm_bassa"
    else:
        c, chi = "nessuna", "nessuna_causa_visibile"
    return c, chi, fonti


# ------------------------------------------------------------------------------------------------ base congelata
def base_congelata(dev):
    import torch
    from reti import RETI
    sd = torch.load(BASE_PT, map_location="cpu", weights_only=False)
    net = RETI[sd.get("rete", "ddrnet23slim_r4")](sd.get("nc", 61)); net.load_state_dict(sd["modello"]); net.eval().to(dev)
    for p in net.parameters():
        p.requires_grad = False
    return net


def base_avanti(b, x, con_classi=True):
    """una passata della base: feature fusa 1/8 (x + x_, come teste_v5.feature_base) e classi (uscita r4 a 1/4)."""
    import torch
    import torch.nn.functional as F
    from reti import up
    with torch.no_grad():
        x = b.inp(x); x = b.conv1(x)
        l1 = b.layer1(x); l2 = b.layer2(b.relu(l1)); l3 = b.layer3(b.relu(l2))
        x_ = b.layer3_(b.relu(l2)); x = l3 + b.down3(b.relu(x_)); x_ = x_ + up(b.compression3(b.relu(l3)), x_)
        l4 = b.layer4(b.relu(x)); x_ = b.layer4_(b.relu(x_)); x = l4 + b.down4(b.relu(x_))
        x_ = x_ + up(b.compression4(b.relu(l4)), x_); x_ = b.layer5_(b.relu(x_))
        x = up(b.spp(b.layer5(b.relu(x))), x_)
        fus = x + x_
        f18 = F.avg_pool2d(fus, 2); f9 = F.avg_pool2d(f18, 2)
        cls = None
        if con_classi:
            out8 = b.final_layer(fus); o4 = up(out8, l1)
            out = o4 + b.rif_out(torch.cat([o4, b.rif_feat(b.relu(l1))], 1))
            cls = out.argmax(1)
        return f9, f18, cls


# ------------------------------------------------------------------------------------------------ oggetti stereo
class OggettiStereo(Oggetti):
    """oggetti.py con la DISTANZA STEREO per cella al posto della B4 e SENZA il piede a terra (monocamera: regola di Daniele)."""
    def basi(self, classi):
        return np.full(self.wc, np.nan)


class CorVero:
    """corridoio = percorso VERO poi fatto da Daniele (x(z) da prove_corridoio.vero), per oggetti.misura."""
    def __init__(self, xv, muso):
        ok = np.isfinite(xv); self.muso = muso
        self.z = PC.ZG[ok] if ok.sum() >= 2 else np.array([0.5, 15.0])
        self.x = xv[ok] if ok.sum() >= 2 else np.zeros(2)

    def x_percorso(self, Z):
        return np.interp(Z, self.z, self.x)


def distanza_celle(disp, valida, fh, B, x0h, y0h, cwh, chh, dmin):
    """mediana della disparita' valida per cella 36x64 del ritaglio (mezza risoluzione) -> Z (m), nan se < 20% valida."""
    hc, wc = H_IN // 8, W_IN // 8
    d = disp[y0h:y0h + chh, x0h:x0h + cwh].copy(); v = valida[y0h:y0h + chh, x0h:x0h + cwh] & (d > dmin)
    d = cv2.resize(d, (wc * 9, hc * 9), interpolation=cv2.INTER_NEAREST); v = cv2.resize(v.astype(np.uint8), (wc * 9, hc * 9), interpolation=cv2.INTER_NEAREST) > 0
    d = np.where(v, d, np.nan).reshape(hc, 9, wc, 9).transpose(0, 2, 1, 3).reshape(hc, wc, 81)
    with np.errstate(all="ignore"):
        q = np.isfinite(d).mean(2); md = np.nanmedian(d, 2)
    Z = fh * B / np.maximum(md, 1e-3)
    Z[(q < 0.2) | ~np.isfinite(md)] = np.nan
    return Z.astype(np.float32)


def sam3_righe(sess):
    f = os.path.join(LOGS, "_seg_auto", sess, "objects_left.csv")
    out = {}
    if os.path.exists(f):
        for r in csv.DictReader(open(f)):
            c = SAM3_CLASSE.get(r["classe"])
            if c and float(r["conf"] or 0) >= 0.4:
                out.setdefault(int(r["frame"]), []).append((c, r["classe"], float(r["conf"]), [float(r[k]) for k in ("x1", "y1", "x2", "y2")]))
    return out


def gray_frames(path, w=1280, h=800):
    p = subprocess.Popen(["nice", "-n", "10", "ffmpeg", "-nostdin", "-v", "error", "-f", "h264", "-i", path, "-fps_mode", "passthrough",
                          "-f", "rawvideo", "-pix_fmt", "gray", "-"], stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
    try:
        while True:
            b = p.stdout.read(w * h)
            if len(b) < w * h:
                return
            yield np.frombuffer(b, np.uint8).reshape(h, w)
    finally:
        p.kill()


# ------------------------------------------------------------------------------------------------ una sessione
def fai_sessione(r, base, dev, con_v5, prova):
    import torch
    sess = r["sessione"]; sd = os.path.join(ROOT, r["dir"])
    vR = os.path.join(ROOT, r["video"])                               # *_right.h264 = camera m1 (riferimento, come il dataset)
    vL = vR[:-len("_right.h264")] + "_left.h264" if vR.endswith("_right.h264") else os.path.join(sd, "video_left.h264")
    stereo = os.path.exists(vL) and os.path.getsize(vL) > 1_000_000 and os.path.exists(os.path.join(sd, "frames_left.csv"))
    t0w = time.time()
    D, files = carica_sensori(os.path.join(ROOT, r["sensori"]))
    K = PC.k_attuale(D)
    t = D["t"]; vf = PC.vel(t, D["s"], 0.5)
    j0 = np.searchsorted(t, t - 0.25).clip(0, len(t) - 1); j1 = np.searchsorted(t, t + 0.25).clip(0, len(t) - 1)
    acc = np.where(t[j1] > t[j0], (vf[j1] - vf[j0]) / np.maximum(t[j1] - t[j0], 1e-3), 0.0); dec = np.clip(-acc, 0, None)
    tr, fonte_tr = tratti_moto(sess, D)
    tR = leggi_tms(os.path.join(sd, "frames_right.csv"))
    tL = leggi_tms(os.path.join(sd, "frames_left.csv")) if stereo else None
    t0_ms = int(r["t0_ms"]) if r.get("t0_ms") else int(tR[0])
    griglia = [i for i in range(0, len(tR), PASSO) if any(a <= tR[i] <= b for a, b in tr)
               and t[0] + 1 <= tR[i] / 1000 <= t[-1] - 0.5]
    ep = epoca(sd, stereo)
    cal = Calib.load(ep["calib"]); R = cal.rectify()
    f, cx, cy = R["focal_px"], R["P1"][0, 2], R["P1"][1, 2]; nT = float(np.linalg.norm(cal.T)); B = nT / (1000.0 if nT > 10 else 1.0)
    cw, ch, y0 = CROP; x0 = (1280 - cw) // 2
    print(f"{sess}: {len(griglia)} fotogrammi a 5 Hz in moto ({fonte_tr}), stereo {stereo}, epoca {ep['nome']}, sensori {D['f']}", flush=True)
    if not griglia:
        return None
    # manovre di Daniele dentro la sessione
    man = [m for m in csv.DictReader(open(MANOVRE)) if os.path.basename(m["file_sensori"]) in {os.path.basename(x) for x in files}
           and tR[0] / 1000 - 1 <= int(m["t_ms"]) / 1000 <= tR[-1] / 1000 + 1]
    prova_s = [(t0_ms / 1000 + a, d) for s, a, d in frenate_di_prova() if s == sess]
    fd, fl, st_ = [], [], []
    for m in man:
        ts = int(m["t_ms"]) / 1000
        if m["tipo"] == "frenata" and m["chi"] == "Daniele":
            p_ = any(a - 1.5 <= ts <= a + d + 1.0 for a, d in prova_s)
            fd.append(dict(t=ts, fine=ts + float(m["durata_s"] or 2), v0=float(m["v0_kmh"] or 0), dec_picco=float(m["dec_picco"] or 0),
                           classe=m["classe"], prova=p_))
        elif m["tipo"] == "frenata":
            fl.append((ts, float(m["durata_s"] or 3)))
        elif m["tipo"] == "sterzata" and m["chi"] == "Daniele":
            st_.append(dict(t=ts, fine=ts + float(m["durata_s"] or 2), v0=float(m["v0_kmh"] or 0), curv=m["curvatura_1_m"]))
    # stereo
    per = None
    if stereo:
        per = Percezione(carica_config(), f, cx, B, fattore=0.5, cy_full=cy)
        ogg = OggettiStereo(f, cx, cy, montaggio_path=ep["montaggio"])
        moto = Moto(); dmin = per.c["disp_min_px"]
        sam3 = sam3_righe(sess)
        sgbm_r = cv2.StereoSGBM_create(minDisparity=0, numDisparities=80, blockSize=5, P1=8 * 25, P2=24 * 25, disp12MaxDiff=2,
                                       uniquenessRatio=5, speckleWindowSize=100, speckleRange=1, preFilterCap=31, mode=cv2.STEREO_SGBM_MODE_SGBM_3WAY)
    cor_b = Corridoio("asmile-001", calib=D["cal"]); vr = VelRuota(cor_b.par["m_per_count_ruota"]); muso = cor_b.muso
    # decodifica
    gR = gray_frames(vR); gL = gray_frames(vL) if stereo else None
    jL, Lf = -1, None
    feat9 = np.zeros((len(griglia), 128, 9, 16), np.float16); feat9s = np.zeros_like(feat9)
    f18 = np.zeros((len(griglia), 128, 18, 32), np.float16) if con_v5 else None
    fot = []; buf = []; si = 0; gset = {g: n for n, g in enumerate(griglia)}
    raw = np.array([[[x0, y0]]], np.float32)  # noqa: F841

    def svuota():
        if not buf:
            return
        x = torch.from_numpy(np.stack([b_[1] for b_ in buf]).astype(np.float32)[:, None]).to(dev)
        a9, _, cl = base_avanti(base, x, con_classi=stereo)
        s9, _, _ = base_avanti(base, torch.flip(x, dims=[3]), con_classi=False)
        a9 = a9.cpu().numpy().astype(np.float16); s9 = s9.cpu().numpy().astype(np.float16)
        cl = cl.cpu().numpy().astype(np.uint8) if cl is not None else None
        if con_v5:
            x5 = torch.from_numpy(np.stack([b_[2] for b_ in buf]).astype(np.float32)[:, None]).to(dev)
            _, a18, _ = base_avanti(base, x5, con_classi=False); a18 = a18.cpu().numpy().astype(np.float16)
        for k, (n, _, _, extra) in enumerate(buf):
            feat9[n] = a9[k]; feat9s[n] = s9[k]
            if con_v5:
                f18[n] = a18[k]
            rec = extra
            if stereo and extra.get("_Z") is not None:
                classi = cv2.resize(cl[k], (W_IN, H_IN), interpolation=cv2.INTER_NEAREST)
                xv = np.array(rec["x_vero"], dtype=float)
                cv_ = CorVero(np.where(np.array([v is not None for v in rec["x_vero"]]), np.nan_to_num(xv), np.nan), muso)
                bl = ogg.misura(classi, extra["_Z"], cv_)
                bl = moto.aggiorna(rec["t_ms"] / 1000, rec["v"], bl)
                oo = []
                for o in bl[:10]:
                    vc = o.get("vc_fissa", rec["v"])
                    ttc = o["d"] / vc if vc > 0.3 and o["d"] > 0 else None
                    oo.append(dict(classe=o["classe"], zona=o["zona"], fonte=o["fonte"], d=o["d"], xs0=o["xs0"], xs1=o["xs1"], h=o["h"],
                                   vc=round(float(vc), 2), ttc=None if ttc is None else round(float(ttc), 2), traccia=o.get("traccia_moto")))
                rec["oggetti"] = oo
                den = [o for o in oo if o["zona"] == "dentro" and o["fonte"] != "sfondo" and o["ttc"] is not None and o["d"] >= D_MIN_CAUSA]
                rec["ttc_min"] = min((o["ttc"] for o in den), default=None)
                rec["minaccia"] = min(den, key=lambda o: o["ttc"])["classe"] if den else None
            rec.pop("_Z", None)
            fot.append(rec)
        buf.clear()

    nfr = 0
    for i, g in enumerate(gR):
        if i >= len(tR) or i > griglia[-1]:
            break
        ti = tR[i] / 1000
        while si < len(t) and t[si] <= ti:
            vr_v = vr.update(t[si], D["cum"][si]); cor_b.update(t[si], D["st"][si], vr_v, D["gz"][si]); si += 1
        if i not in gset:
            continue
        n = gset[i]
        rect = cv2.remap(g, R["m1x"], R["m1y"], cv2.INTER_LINEAR)
        img = cv2.resize(rect[y0:y0 + ch, x0:x0 + cw], (W_IN, H_IN), interpolation=cv2.INTER_AREA)
        img5 = None
        if con_v5:                                                       # ritaglio del dataset: segue il corridoio di bordo a 10 m
            xc = float(cor_b.x_percorso(np.array([10.0]))[0])
            x05 = int(np.clip(round(cx + f * xc / 10.0 - cw / 2), 0, 1280 - cw))
            img5 = cv2.resize(rect[y0:y0 + ch, x05:x05 + cw], (W_IN, H_IN), interpolation=cv2.INTER_AREA)
        k = int(np.searchsorted(t, ti)); k = min(max(k, 1), len(t) - 1)
        xv = x_vero(D, t[k])
        kk = int(np.searchsorted(t, ti + H_FRENO)); okf = kk < len(t)
        rec = dict(tipo="fotogramma", frame=i, t_ms=int(tR[i]), v=round(float(D["v"][k]), 3), v05=round(float(vf[k]), 3),
                   acc=round(float(acc[k]), 3), sterzo_deg=round(float(D["deg"][k]), 2), imbardata_dps=round(float(D["yaw"][k]), 2),
                   k_bordo=round(float(K[k]), 5),
                   x_vero=[None if not np.isfinite(v) else round(float(v), 3) for v in xv])
        tempo, Pt = xz_tempo(D, t[k])
        rec["fine_percorso"] = Pt.fine; rec["fine_dopo_s"] = round(Pt.t_fine - float(Pt.t[0]), 2)
        rec["tempo"] = tempo
        rec["dec_picco3"] = round(float(dec[k:kk + 1].max()), 3) if okf else None
        rec["dec_media3"] = round(float(max(0.0, vf[k] - vf[min(kk, len(t) - 1)]) / H_FRENO), 3) if okf else None
        rec["frena_entro2"] = any(ti < e["t"] <= ti + H_PREAVVISO and not e["prova"] for e in fd)
        rec["in_frenata"] = any(e["t"] <= ti <= e["fine"] and not e["prova"] for e in fd)
        rec["escludi_freno"] = any(e["prova"] and e["t"] - 3.0 <= ti <= e["fine"] + 1.0 for e in fd) or \
            any(a - 3.0 <= ti <= a + d + 1.0 for a, d in fl)
        rec["sterza_entro2"] = any(ti < e["t"] <= ti + H_PREAVVISO for e in st_)
        if stereo:
            while jL < len(tL) - 1 and (jL < 0 or abs(tL[jL + 1] - tR[i]) <= abs(tL[jL] - tR[i])):
                try:
                    Lf = next(gL); jL += 1
                except StopIteration:
                    break
            rec["dt_camere_ms"] = int(tL[jL] - tR[i]) if jL >= 0 else None
            rectR = cv2.remap(Lf, R["m2x"], R["m2y"], cv2.INTER_LINEAR)
            Lh = cv2.resize(rect, (640, 400), interpolation=cv2.INTER_AREA); Rh = cv2.resize(rectR, (640, 400), interpolation=cv2.INTER_AREA)
            disp = per.disparita_ridotta(Lh, Rh)
            rec["_Z"] = distanza_celle(disp, per.valida, per.fh, B, x0 // 2, y0 // 2, cw // 2, ch // 2, dmin)
            # SAM 3 (1 Hz, gia' fatto) sul *_left.h264 grezzo -> rettificato m2 -> disparita' con riferimento destro
            s3 = sam3.get(i) or sam3.get(i + 1) or sam3.get(i - 1)
            if s3:
                dR = sgbm_r.compute(np.ascontiguousarray(Rh[:, ::-1]), np.ascontiguousarray(Lh[:, ::-1])).astype(np.float32)[:, ::-1] / 16.0
                lst = []
                cvv = CorVero(np.array([np.nan if v is None else v for v in rec["x_vero"]], float), muso)
                for c, nome, conf, bx in s3:
                    pts = cv2.undistortPoints(np.array([[[bx[0], bx[1]]], [[bx[2], bx[3]]]], np.float32), cal.K2, cal.d2, R=R["R2"], P=R["P2"])[:, 0]
                    u0, v0_, u1, v1_ = [int(round(q / 2)) for q in (pts[0, 0], pts[0, 1], pts[1, 0], pts[1, 1])]
                    u0, u1 = sorted((max(0, u0), min(639, u1))); v0_, v1_ = sorted((max(0, v0_), min(399, v1_)))
                    if u1 - u0 < 2 or v1_ - v0_ < 2:
                        continue
                    hgt = v1_ - v0_; w_ = dR[v0_ + hgt // 4: v1_ - hgt // 8 + 1, u0 + (u1 - u0) // 4: u1 - (u1 - u0) // 4 + 1]
                    w_ = w_[w_ > dmin]
                    if w_.size < 10:
                        continue
                    Z = per.fh * B / float(np.median(w_)); Xr = ((u0 + u1) / 2 - R["P2"][0, 2] / 2) * Z / per.fh
                    X = Xr + B                                                    # nel riferimento della camera m1 (asse bici, x_cam 0)
                    if not (0.5 <= Z <= 25):
                        continue
                    hw_ = (u1 - u0) / 2 * Z / per.fh
                    xp = float(cvv.x_percorso(np.array([min(Z, Z_MAX)]))[0])
                    dentro = abs(X - xp) <= HW + hw_ and Z - muso <= Z_MAX
                    lst.append(dict(classe=c, nome=nome, conf=round(conf, 2), d=round(Z - muso, 2), x=round(X, 2), largo=round(2 * hw_, 2),
                                    zona="dentro" if dentro else "fuori", fonte="sam3_stereo"))
                rec["sam3"] = lst
        else:
            rec["_Z"] = None
        buf.append((n, img, img5, rec))
        nfr += 1
        if len(buf) >= 16:
            svuota()
        if nfr % 1000 == 0:
            print(f"  {nfr}/{len(griglia)} {(time.time() - t0w) / 60:.1f} min", flush=True)
    svuota()
    for gen in (gR, gL):
        if gen is not None:
            gen.close()
    fot.sort(key=lambda x: x["t_ms"])
    tt = np.array([x["t_ms"] for x in fot], np.int64)
    if len(fot) < len(griglia):                                          # video piu' corto del frames csv
        n_ok = len(fot); feat9, feat9s = feat9[:n_ok], feat9s[:n_ok]
        if con_v5:
            f18 = f18[:n_ok]
    # perche' delle manovre
    dan = risposte_daniele(sess); vlm = vlm_sessione(sess, t0_ms)
    ev = []
    for e in fd:
        c, chi, fonti = causa_frenata(e["t"], fot, D, dan, vlm, t0_ms)
        ev.append(dict(tipo="frenata", t_ms=int(e["t"] * 1000), t_video_s=round(e["t"] - t0_ms / 1000, 2), durata_s=round(e["fine"] - e["t"], 2),
                       v0_kmh=e["v0"], dec_picco=e["dec_picco"], classe_regola=e["classe"], prova=e["prova"],
                       in_moto_coperta=bool(len(tt) and np.any(np.abs(tt / 1000 - e["t"]) < 1.0)), causa=c, causa_da=chi, fonti=fonti))
    for e in st_:
        c, chi, fonti = causa_frenata(e["t"], fot, D, dan, vlm, t0_ms)
        ev.append(dict(tipo="sterzata", t_ms=int(e["t"] * 1000), t_video_s=round(e["t"] - t0_ms / 1000, 2), durata_s=round(e["fine"] - e["t"], 2),
                       v0_kmh=e["v0"], curvatura=e["curv"], causa=c, causa_da=chi, fonti=fonti))
    testa = dict(tipo="sessione", sessione=sess, unita="asmile-001", percorso=PERCORSO, bias_gz=round(D["bias"], 2), stereo=stereo, epoca=ep["nome"], calib=os.path.relpath(ep["calib"], ROOT),
                 montaggio=os.path.relpath(ep["montaggio"], ROOT), sensori=D["f"], tratti_ms=tr, fonte_moto=fonte_tr, passo_hz=15 / PASSO,
                 t0_ms=t0_ms, fotogrammi=len(fot), secondi_moto=round(len(fot) * PASSO / 15, 1), corridoio_m=2 * HW,
                 frenate_daniele=sum(1 for e in fd if not e["prova"]), frenate_prova=sum(1 for e in fd if e["prova"]), frenate_limiter=len(fl),
                 sterzate=len(st_), minuti_mac=round((time.time() - t0w) / 60, 1))
    if not prova:
        os.makedirs(OUT, exist_ok=True); os.makedirs(FEAT_DIR, exist_ok=True)
        with open(os.path.join(OUT, f"{sess}.jsonl"), "w") as o:
            for x in [testa] + fot + ev:
                o.write(json.dumps(x, ensure_ascii=False) + "\n")
        kw = dict(feat9=feat9, feat9_specchio=feat9s, t_ms=tt)
        if con_v5:
            kw["feat18_v5"] = f18
        np.savez(os.path.join(FEAT_DIR, f"{sess}.npz"), **kw)
    print(f"  FATTO {sess}: {len(fot)} fotogrammi, frenate {testa['frenate_daniele']} (+{testa['frenate_prova']} di prova), "
          f"sterzate {len(st_)}, cause {[e['causa'] for e in ev if e['tipo'] == 'frenata' and not e['prova']]} in {testa['minuti_mac']} min", flush=True)
    return testa


def main():
    import torch
    ap = argparse.ArgumentParser()
    ap.add_argument("--sessioni", default=""); ap.add_argument("--v5", default="session_20261203_171330,session_20261203_173452")
    ap.add_argument("--rifai", action="store_true"); ap.add_argument("--prova", action="store_true")
    a = ap.parse_args()
    torch.mps.set_per_process_memory_fraction(0.35) if torch.backends.mps.is_available() else None
    dev = torch.device("mps" if torch.backends.mps.is_available() else "cpu")
    base = base_congelata(dev)
    voglio = set(filter(None, a.sessioni.split(",")))
    v5 = set(filter(None, a.v5.split(",")))
    rr = [r for r in sessioni_disponibili() if not voglio or r["sessione"] in voglio]
    print(f"sessioni: {len(rr)}", flush=True)
    for r in rr:
        if not a.rifai and os.path.exists(os.path.join(OUT, f"{r['sessione']}.jsonl")) and os.path.exists(os.path.join(FEAT_DIR, f"{r['sessione']}.npz")):
            print(f"{r['sessione']}: gia' fatta"); continue
        fai_sessione(r, base, dev, r["sessione"] in v5, a.prova)


if __name__ == "__main__":
    main()
