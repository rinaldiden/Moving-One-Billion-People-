#!/usr/bin/env python3
"""cancello_sam3.py — SAM 3 solo dove il modello piccolino e' incerto (piano del 02/12, Daniele: "fai tutto, un punto alla volta").

Il maestro (seg_teacher_student.py) segmenta a 3 Hz (regola di Daniele 30/11) e SAM 3 costa ~3,1 s a fotogramma: una sessione
di un'ora sono ~9 h di Mac. Il cancello fa guardare PRIMA ogni fotogramma a 3 Hz al piccolino in uso (~20 ms, CPU) e chiama
SAM 3 + sfondo solo se:
  - pericolo nel corridoio (ostacolo/veicolo/persona/bici/animale): i fotogrammi di sicurezza li etichetta sempre il maestro;
  - linea di stop vista (priorita' di Daniele);
  - piccolino incerto: troppi punti del corridoio con probabilita' massima bassa, o incertezza media alta sull'immagine;
  - pavimento: almeno una volta ogni OGNI_S secondi (tracking e copertura, anche dove il piccolino e' sicuro).
I fotogrammi saltati restano a 3 Hz nel registro cancello_<cam>.csv (incertezza, motivo), cosi' si vede cosa non ha visto SAM 3.
Vale solo per #001 (serve il ritaglio rettificato come nel dataset corridoio); altre unita' -> cancello spento, SAM 3 su tutto.

Taratura (--tara): sui fotogrammi di prova/val di #001 che hanno l'etichetta SAM 3 cerca le soglie che saltano piu' SAM 3
con DUE vincoli: zero pericoli mancati (SAM 3 vede un pericolo nel corridoio e il cancello lo salterebbe) e accordo
piccolino-SAM 3 sui saltati >= ACCORDO_MIN. Scrive cancello_sam3.json accanto a questo file (soglie usate dal maestro).
Uso: ~/.asmile_depth_venv/bin/python training/segmentation/modello_pi/cancello_sam3.py --tara
"""
import argparse, json, math, os, sys
import numpy as np, cv2, torch
import torch.nn.functional as F

HERE = os.path.dirname(os.path.abspath(__file__)); ASM = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
sys.path.insert(0, HERE)
from reti import RETI   # noqa: E402

CL = json.load(open(os.path.join(HERE, "classi_pi.json")))["classi"]; NC = len(CL)
MACRO = json.load(open(os.path.join(HERE, "macro_avoid.json")))
# pericolo per il cancello = cose (oggetti) delle macro di avoid; muri/edifici/alberi (sfondo:*) sono superfici grandi che il
# piccolino vede bene e in fondo alla strada stanno sempre nel corridoio a 8 m (taratura 02/12: 969/1000 "pericoli" erano muri)
SFONDO_IDS = {v["id"] for v in CL if v["chiave"].startswith("sfondo:")}
PERICOLO_IDS = sorted({c for k in ("ostacolo", "veicolo", "persona", "bici", "animale") for c in MACRO["mappa"][k]} - SFONDO_IDS)
STOP_IDS = [v["id"] for v in CL if v["chiave"] == "cose:stop line"]
SOGLIE = os.path.join(HERE, "cancello_sam3.json")
IN_USO = os.path.expanduser("~/.asmile_seg_models/pi/IN_USO")
CALIB_001 = os.path.join(ASM, "logger", "depth", "calib_asmile-001.json")
W_IN, H_IN = 512, 288
CROP = (1152, 648, 152)                    # come dataset_corridoio/costruisci.py CROP_001 e seg_ombra
MEZZA_M, Z_MIN, Z_MAX = 0.65, 1.5, 8.0
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "pi", "autonomous"))
from montaggio import montaggio   # noqa: E402  (02/12: era 0,828 / 7,4, pitch sbagliato)
H_CAM, PITCH_DEG, _ = montaggio("asmile-001")
P_BASSA = 0.5                              # probabilita' massima sotto = punto incerto
OGNI_S = 2.0
# 04/12 Daniele: "le classi gia' conosciute lasciale perdere, prendi segmenti e situazioni nuove". NOTE = classi che il modello
# in uso riconosce bene (IoU >= IOU_NOTA sulla prova di #001, dal json del suo round). Fotogramma tutto noto -> niente SAM 3.
IOU_NOTA = 0.6
NOTE_IDS = []
ACCORDO_MIN = 0.85


def zona_corridoio(f, cx, cy):
    """maschera 512x288 del corridoio 1,30 m fra 1,5 e 8 m sul piano strada, ritaglio centrato (come seg_ombra)."""
    cw, ch, y0 = CROP; x0 = (1280 - cw) // 2; sc = W_IN / cw; p = math.radians(PITCH_DEG)
    m = np.zeros((H_IN, W_IN), bool)
    for r in range(H_IN):
        ang = math.atan2(y0 + (r + 0.5) / sc - cy, f) + p
        if ang <= 1e-3:
            continue
        z = H_CAM / math.tan(ang)
        if Z_MIN <= z <= Z_MAX:
            du = f * MEZZA_M / z
            m[r, int(max(0, (cx - du - x0) * sc)):int(min(W_IN, (cx + du - x0) * sc) + 1)] = True
    return m


def carica_rete(run):
    """04/12: la rete giusta dal checkpoint (round4 = ddrnet23slim_r4 con la rifinitura); prima era fissa ddrnet23slim."""
    ck = torch.load(os.path.join(run, "migliore.pt"), map_location="cpu", weights_only=False)
    net = RETI[ck.get("rete", "ddrnet23slim")](NC); net.load_state_dict(ck["modello"])
    return net


def note_da(run):
    """classi note del modello: per_classe IoU della prova di #001 scritta da prova_giro (cerca <run>.json accanto ai round)."""
    nome = os.path.basename(run.rstrip("/"))
    for j in __import__("glob").glob(os.path.expanduser("~/.asmile_seg_models/pi/runs/round*/*.json")):
        try:
            mod = json.load(open(j)).get("modelli", {})
        except Exception:
            continue
        for k, v in mod.items():
            if nome.split("512x288_")[-1] in os.path.basename(k) and "fp32" in k:
                pc = v.get("prova_asmile-001", {}).get("per_classe", {})
                return sorted(c["id"] for c in CL if (pc.get(c["chiave"]) or 0) >= IOU_NOTA)
    return []


class Cancello:
    def __init__(self, cam="left", run=None, soglie=None):
        sys.path.insert(0, os.path.join(ASM, "logger", "depth"))
        from stereo_common import Calib
        R = Calib.load(CALIB_001).rectify()
        self.mx, self.my = (R["m1x"], R["m1y"]) if cam == "right" else (R["m2x"], R["m2y"])   # file right = 1a camera rettificata
        self.zona = zona_corridoio(R["focal_px"], float(R["P1"][0, 2]), float(R["P1"][1, 2]))
        run = run or open(IN_USO).read().strip()
        self.net = carica_rete(run)
        self.net.eval(); torch.set_num_threads(2)
        self.run = run
        self.s = soglie or json.load(open(SOGLIE))["soglie"]
        NOTE_IDS[:] = note_da(run) if "non_noto_px" in self.s else []
        self.t_ultimo = -1e18
        self.ogni_s = self.s.get("ogni_s", OGNI_S)

    def ritaglio(self, bgr):
        g = cv2.cvtColor(bgr, cv2.COLOR_BGR2GRAY) if bgr.ndim == 3 else bgr
        if g.shape != (800, 1280):
            g = cv2.resize(g, (1280, 800))
        r = cv2.remap(g, self.mx, self.my, cv2.INTER_LINEAR)
        cw, ch, y0 = CROP; x0 = (1280 - cw) // 2
        return cv2.resize(r[y0:y0 + ch, x0:x0 + cw], (W_IN, H_IN), interpolation=cv2.INTER_AREA)

    def misura(self, img288):
        return misura(self.net, img288, self.zona)

    def decidi(self, bgr, t_s):
        m = self.misura(self.ritaglio(bgr))
        motivo = vuole_maestro(m, self.s)
        if motivo is None and t_s - self.t_ultimo >= self.ogni_s:
            motivo = "pavimento"
        if motivo is not None:
            self.t_ultimo = t_s
        return motivo, m


@torch.no_grad()
def misura(net, img288, zona):
    x = torch.from_numpy(img288.astype(np.float32))[None, None]
    p = F.softmax(F.interpolate(net(x), size=(H_IN, W_IN), mode="bilinear", align_corners=False), 1)[0]
    pm, am = p.max(0); pm, am = pm.numpy(), am.numpy()
    pz, az = pm[zona], am[zona]
    return dict(incerto_corr=float((pz < P_BASSA).mean()), incerto_img=float(1 - pm.mean()),
                non_noto_px=int((~np.isin(am, NOTE_IDS)).sum()) if NOTE_IDS else 0,
                pericolo_px=int(np.isin(az, PERICOLO_IDS).sum()), stop_px=int(np.isin(am, STOP_IDS).sum()), classi=am)


def vuole_maestro(m, s):
    if m["pericolo_px"] >= s["pericolo_px"]:
        return "pericolo"
    if "non_noto_px" in s and m.get("non_noto_px", 0) >= s["non_noto_px"]:
        return "non_noto"
    if m["stop_px"] >= s["stop_px"]:
        return "linea_stop"
    if m["incerto_corr"] > s["incerto_corr"]:
        return "incerto_corridoio"
    if m["incerto_img"] > s["incerto_img"]:
        return "incerto_immagine"
    return None


def tara(run=None):
    import train as T, metriche
    sp = json.load(open(T.SPLIT)); idx, _ = T.carica_indice(0.0)
    righe = [r for r in idx if r["unita"] == "asmile-001" and r["sessione"] in sp["prova"] + sp["val"]
             and os.path.exists(os.path.join(T.D, "lab", r["file"].split(os.sep, 1)[1]))]
    run = run or open(IN_USO).read().strip()        # 04/12: --run per tarare sul modello nuovo prima che sia IN_USO
    net = carica_rete(run)
    net.eval(); torch.set_num_threads(4)
    sys.path.insert(0, os.path.join(ASM, "logger", "depth"))
    from stereo_common import Calib
    R = Calib.load(CALIB_001).rectify(); zona = zona_corridoio(R["focal_px"], float(R["P1"][0, 2]), float(R["P1"][1, 2]))
    rec = []
    for k, r in enumerate(righe):
        img = cv2.imread(os.path.join(T.D, r["file"]), 0); lab = metriche.leggi_lab(T.D, r)
        if img.shape != (H_IN, W_IN):
            img = cv2.resize(img, (W_IN, H_IN), interpolation=cv2.INTER_AREA); lab = cv2.resize(lab, (W_IN, H_IN), interpolation=cv2.INTER_NEAREST)
        m = misura(net, img, zona); am = m.pop("classi"); v = lab != 255
        lz = lab[zona]
        rec.append(dict(m, file=r["file"], accordo=float((am[v] == lab[v]).mean()) if v.any() else 1.0,
                        accordo_corr=float((am[zona & v] == lab[zona & v]).mean()) if (zona & v).any() else 1.0,
                        pericolo_sam3=int(np.isin(lz, PERICOLO_IDS).sum()), stop_sam3=int(np.isin(lab, STOP_IDS).sum())))
        if k % 100 == 0:
            print(f"{k}/{len(righe)}", flush=True)
    PER_VERO = 200                      # px a 512x288 nel corridoio: SAM 3 vede davvero un pericolo
    ic = np.array([x["incerto_corr"] for x in rec]); ii = np.array([x["incerto_img"] for x in rec])
    migliore = None
    for pp in (20, 50, 100, 200):
        for qc in np.quantile(ic, np.linspace(0.3, 1.0, 15)):
            for qi in np.quantile(ii, np.linspace(0.3, 1.0, 15)):
                s = dict(pericolo_px=pp, stop_px=50, incerto_corr=float(qc), incerto_img=float(qi))
                salt = [x for x in rec if vuole_maestro(x, s) is None]
                manc = sum(1 for x in salt if x["pericolo_sam3"] >= PER_VERO)
                acc = float(np.mean([x["accordo"] for x in salt])) if salt else 1.0
                if manc == 0 and acc >= ACCORDO_MIN and (migliore is None or len(salt) > migliore[0]):
                    migliore = (len(salt), s, acc)
    out = dict(run=run, n_prova=len(rec), accordo_min=ACCORDO_MIN, pericolo_vero_px=PER_VERO, ogni_s=OGNI_S,
               accordo_medio_tutti=round(float(np.mean([x["accordo"] for x in rec])), 4))
    if migliore is None:
        out.update(soglie=dict(pericolo_px=1, stop_px=1, incerto_corr=0.0, incerto_img=0.0),
                   esito="nessuna soglia rispetta i vincoli: il cancello manda tutto a SAM 3")
    else:
        n, s, acc = migliore
        chiamati = [x for x in rec if vuole_maestro(x, s) is not None]
        out.update(soglie=s, saltati_frazione=round(n / len(rec), 3), accordo_saltati=round(acc, 4),
                   accordo_chiamati=round(float(np.mean([x["accordo"] for x in chiamati])), 4) if chiamati else None,
                   pericoli_sam3_nel_corridoio=sum(1 for x in rec if x["pericolo_sam3"] >= PER_VERO), pericoli_mancati=0,
                   esito=f"SAM 3 su {len(chiamati)}/{len(rec)} fotogrammi di prova prima del pavimento ogni {OGNI_S} s")
    json.dump(out, open(SOGLIE, "w"), indent=1)
    print(json.dumps(out, indent=1))


def tara_noti(run, non_noto=1000, q_incerto=0.9, ogni_s=5.0, pericolo_px=20):
    """04/12: cancello "tutto noto". SAM 3 solo se Asmile vede >= non_noto px di classi non note, un pericolo, una linea di
    stop, o e' incerto (oltre il quantile q_incerto). Misura sulla prova/val di #001 quanti fotogrammi va a SAM 3 e quanti dei
    fotogrammi con qualcosa di non noto (per SAM 3: >= 500 px o pericolo nel corridoio) prende."""
    import train as T, metriche
    NOTE_IDS[:] = note_da(run)
    sp = json.load(open(T.SPLIT)); idx, _ = T.carica_indice(0.0)
    righe = [r for r in idx if r["unita"] == "asmile-001" and r["sessione"] in sp["prova"] + sp["val"]
             and os.path.exists(os.path.join(T.D, "lab", r["file"].split(os.sep, 1)[1]))]
    net = carica_rete(run).eval(); torch.set_num_threads(4)
    sys.path.insert(0, os.path.join(ASM, "logger", "depth"))
    from stereo_common import Calib
    R = Calib.load(CALIB_001).rectify(); zona = zona_corridoio(R["focal_px"], float(R["P1"][0, 2]), float(R["P1"][1, 2]))
    rec = []
    for r in righe:
        img = cv2.imread(os.path.join(T.D, r["file"]), 0); lab = metriche.leggi_lab(T.D, r)
        if img.shape != (H_IN, W_IN):
            img = cv2.resize(img, (W_IN, H_IN), interpolation=cv2.INTER_AREA); lab = cv2.resize(lab, (W_IN, H_IN), interpolation=cv2.INTER_NEAREST)
        m = misura(net, img, zona); m.pop("classi"); v = lab != 255
        m["vero"] = bool((v & ~np.isin(lab, NOTE_IDS)).sum() >= 500 or np.isin(lab[zona], PERICOLO_IDS).sum() >= 200)
        m["pericolo_sam3"] = int(np.isin(lab[zona], PERICOLO_IDS).sum()); rec.append(m)
    ii = np.array([x["incerto_img"] for x in rec])
    s = dict(pericolo_px=pericolo_px, stop_px=50, incerto_corr=1.01, incerto_img=float(np.quantile(ii, q_incerto)),
             non_noto_px=non_noto, ogni_s=ogni_s)
    ch = np.array([vuole_maestro(x, s) is not None for x in rec]); vero = np.array([x["vero"] for x in rec])
    out = dict(run=run, tipo="tutto_noto", n_prova=len(rec), iou_nota=IOU_NOTA, classi_note=[CL[i]["chiave"] for i in NOTE_IDS],
               soglie=s, saltati_frazione=round(float(1 - ch.mean()), 3),
               non_noti_presi=round(float((ch & vero).sum() / max(1, vero.sum())), 3),
               pericoli_mancati=int(sum(1 for x, c in zip(rec, ch) if not c and x["pericolo_sam3"] >= 200)),
               esito=f"SAM 3 su {ch.sum()}/{len(rec)} fotogrammi di prova (piu' il pavimento ogni {ogni_s} s)")
    json.dump(out, open(SOGLIE, "w"), indent=1)
    print(json.dumps(out, indent=1))


if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("--tara", action="store_true"); ap.add_argument("--run")
    ap.add_argument("--tara-noti", action="store_true", help="cancello 'tutto noto' (Daniele 04/12)")
    ap.add_argument("--pericolo-px", type=int, default=20); ap.add_argument("--q-incerto", type=float, default=0.9)
    a = ap.parse_args()
    if a.tara_noti:
        tara_noti(a.run or open(IN_USO).read().strip(), pericolo_px=a.pericolo_px, q_incerto=a.q_incerto)
    elif a.tara:
        tara(a.run)
