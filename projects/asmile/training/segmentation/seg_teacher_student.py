"""
seg_teacher_student.py — segmentazione nuova di Asmile: maestro offline + allievo per il Pi (2026-11-08).

Due tipi di classe, trattati diversamente:
  COSE    (contabili: persone, veicoli, cartelli, animali, coni…) → istanze + tracking nel tempo
  SFONDO  (superfici: strada, marciapiede, prato, alberi, muri, cielo…) → semantica per pixel

Maestro (Mac/GPU, offline, fa da etichettatore):
  cose   = SAM 3 con la lista di frasi (se c'è sam3.pt, accesso su huggingface.co/facebook/sam3),
           altrimenti YOLOE-26-L open-vocabulary con la stessa lista
  sfondo = Mask2Former Swin-L Mapillary Vistas (65 classi stradali), 3 volte al secondo
Allievo (quello che girerà sul Pi): YOLOE-26-N con le classi fissate, 320 px, NON ancora affinato
  sui nostri dati → il pannello di destra mostra da dove parte, il sinistro dove deve arrivare.

Uscite in <out>/<sessione>/:
  seg_<cam>.mp4        maestro | allievo affiancati
  objects_<cam>.csv    frame,t_ms,track_id,classe,conf,x1,y1,x2,y2,area_px (maestro)
  stuff_<cam>.csv      frame,t_ms,% strada,% marciapiede,…,linea_stop (maestro, sui frame dove gira)
  summary.json         tempi per frame di maestro e allievo, conteggi per classe

Uso:
  ~/.asmile_depth_venv/bin/python training/segmentation/seg_teacher_student.py \
      asmile-loggers/asmile-001/session_20261107_170056 [--cam left] [--max-frames N]
"""
import argparse
import csv
import json
import os
import subprocess
import sys
import time
from collections import Counter, defaultdict

import cv2
import numpy as np

MODELS = os.path.expanduser("~/.asmile_seg_models")

# 03/12 MEMORIA (Mac 48 GB, kernel panic con questo script a 31 GB): vedi ThingsTeacher.__call__.
SAM3_FRASI_INSIEME = 2                   # frasi fuse insieme da SAM 3: 16 (ultralytics) = 25 GB di picco, 4 = 8,4 GB, 2 = 7,3 GB
# Tetto di sicurezza: oltre questa frazione della memoria GPU consigliata dal Mac (~36 GB su 48) PyTorch da' errore
# invece di mandare il Mac in swap. 0,45 = ~16 GB: piu' del doppio del picco misurato. Va messo prima che torch parta.
os.environ.setdefault("PYTORCH_MPS_HIGH_WATERMARK_RATIO", "0.45")
os.environ.setdefault("PYTORCH_MPS_LOW_WATERMARK_RATIO", "0.4")


def libera_mps():
    """Rende al Mac la memoria MPS tenuta in cache dall'allocatore di PyTorch."""
    import gc
    import torch
    gc.collect()
    if torch.backends.mps.is_available():
        torch.mps.empty_cache()

# Classi: UN SOLO elenco in classi.json (lista di Daniele 25/11, si allunga in fondo; non riordinare).
# Cose = prompt testuali identici per SAM 3, YOLOE maestro e allievo; sfondo = Mapillary -> nostre superfici.
CLASSI_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "classi.json")
_CL = json.load(open(CLASSI_FILE))
THINGS = [c["prompt"] for c in _CL["cose"]]
THINGS_IT = {c["prompt"]: c.get("it", c["prompt"]) for c in _CL["cose"]}
THINGS_GRUPPO = {c["prompt"]: c.get("gruppo", "") for c in _CL["cose"]}
DEPTH_NON_AFFIDABILE = {c["prompt"] for c in _CL["cose"] if c.get("depth_affidabile") is False}
TRACK_EVERY = {"traffic sign": 5, "stop sign": 5, "traffic light": 5}   # cartelli: 3 Hz basta
STUFF = {c["nome"]: (c["mapillary"], tuple(c["colore"])) for c in _CL["sfondo"]}
STUFF_GUIDABILE = [i for i, c in enumerate(_CL["sfondo"]) if c.get("guidabile")]
CLASSI_VERSIONE = _CL.get("versione", "")


def video_frames(path, max_frames=None):
    """Decodifica l'h264 grezzo con ffmpeg (i .h264 della bici non hanno contenitore)."""
    p = subprocess.Popen(["ffmpeg", "-v", "error", "-framerate", "15", "-i", path, "-fps_mode", "passthrough", "-f", "rawvideo", "-pix_fmt", "bgr24", "-"],
                         stdout=subprocess.PIPE)
    w, h = probe_size(path)
    n = 0
    while max_frames is None or n < max_frames:
        buf = p.stdout.read(w * h * 3)
        if len(buf) < w * h * 3:
            break
        yield np.frombuffer(buf, np.uint8).reshape(h, w, 3)
        n += 1
    p.kill()


def probe_size(path):
    out = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries",
                          "stream=width,height", "-of", "csv=p=0", path], capture_output=True, text=True)
    w, h = out.stdout.strip().split(",")[:2]
    return int(w), int(h)


def read_pts(path):
    """pts_<cam>.txt (timecode v2, ms dall'inizio). Con frames_<cam>.csv (metodo unico) usa t_ms vero."""
    d = os.path.dirname(path)
    cam = "left" if "_left" in path else "right"
    fcsv = os.path.join(d, f"frames_{cam}.csv")
    if os.path.exists(fcsv):
        # 21/12: t_ms del fotogramma DECODIFICATO (pts + scarto), non della riga del csv: l'h264 puo' perdere fotogrammi
        sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "perception_pipeline"))
        import tempi_video
        return tempi_video.tempi(fcsv)
    ptxt = os.path.join(d, f"pts_{cam}.txt")
    if os.path.exists(ptxt):
        return [int(round(float(x))) for x in open(ptxt) if x.strip() and not x.startswith("#")]
    return []


class ThingsTeacher:
    def __init__(self, device):
        sam3 = os.path.join(MODELS, "sam3.pt")
        self.kind = "sam3" if os.path.exists(sam3) else "yoloe-26l"
        if self.kind == "sam3":
            from ultralytics.models.sam import SAM3SemanticPredictor
            self.pred = SAM3SemanticPredictor(overrides=dict(conf=0.30, task="segment", mode="predict",
                                                             model=sam3, device=device, verbose=False))
        else:
            from ultralytics import YOLOE
            self.model = YOLOE(os.path.join(MODELS, "yoloe-26l-seg.pt"))
            self.model.set_classes(THINGS)
        self.device = device
        self.prev = []          # (classe, box) grezzi della passata prima, per la conferma su più frame
        self.ego = []           # contorni del pezzo di bici davanti alla camera (esclusi)

    def __call__(self, img):
        if self.kind == "sam3":
            self.pred.set_image(img)
            # 03/12 MEMORIA: SAM 3 fonde immagine e frasi a gruppi di frasi; ultralytics di serie ne fa 16 insieme e con le
            # nostre 44 frasi ogni fotogramma tocca 25 GB di memoria MPS (misurato), che l'allocatore poi tiene. Era quella la
            # "perdita" (31 GB in top). A gruppi di SAM3_FRASI_INSIEME (2) il picco scende a 7,3 GB, stessi oggetti al 4o
            # decimale (le frasi sono indipendenti: ultralytics concatena i gruppi), e va anche un po' piu' veloce (3,3 s contro 3,9).
            self.pred.model.max_text_batch = SAM3_FRASI_INSIEME
            r = self.pred(text=THINGS)[0]
            r = r.cpu() if r is not None else r
            self.pred.reset_image()      # 30/11: senza reset le feature restavano in memoria (40 GB dopo 14 h su 180042)
            libera_mps()                 # 03/12: restituisce subito la memoria del picco, non ogni 50 fotogrammi
        else:
            r = self.model.track(img, persist=True, conf=0.25, imgsz=960, device=self.device,
                                 tracker="bytetrack.yaml", verbose=False, retina_masks=False)[0]
        return self.clean(r, img)

    def clean(self, r, img):
        h, w = img.shape[:2]
        """Etichette pulite per l'allievo (2026-11-08, dopo la prima clip SAM 3):
        - EGO: il pezzo di bici sfocato davanti alla camera sinistra veniva chiamato «palo». Una
          maschera che tocca il bordo basso ed è alta più di metà immagine non è un oggetto della
          strada: va tolta (e disegnata a parte) finché il pezzo non viene spostato.
        - Soglia CONF_MIN e conferma: sotto CONF_SURE un oggetto vale solo se la passata prima del
          maestro aveva la stessa classe nello stesso punto (IoU > 0.3) → via i «gatti» sui muri.
        Solo classi da «palo» (EGO_LIKE) e strette: una persona vicinissima NON viene mai tolta."""
        self.ego = []
        self.copertura = []     # 03/12: TUTTE le maschere viste (anche scartate/ego), per il registro cose nuove: gia' "conosciute"
        if r is None or r.boxes is None or not len(r.boxes):
            self.prev = []
            return r
        boxes, cls, conf = r.boxes.xyxy.tolist(), r.boxes.cls.int().tolist(), r.boxes.conf.tolist()
        polys = r.masks.xy if r.masks is not None else [np.zeros((0, 2))] * len(boxes)
        lap = cv2.Laplacian(cv2.cvtColor(img, cv2.COLOR_BGR2GRAY), cv2.CV_32F)
        sharp_all = float(lap.var()) + 1e-6
        keep, raw = [], []
        for k, (b, c, cf, m) in enumerate(zip(boxes, cls, conf, polys)):
            self.copertura.append((m, b, c, cf))
            if THINGS[c] in EGO_LIKE and b[3] >= h - 4 and (b[3] - b[1]) > 0.55 * h \
                    and (b[2] - b[0]) < 0.35 * w and self.blurry(r, k, lap, sharp_all):
                self.ego.append(m)
                continue
            raw.append((c, b))
            seen = any(pc == c and iou(pb, b) > 0.3 for pc, pb in self.prev)
            if cf >= CONF_SURE or (cf >= CONF_MIN and seen):
                keep.append(k)
        self.prev = raw
        return r[keep] if keep else r[[]]

    @staticmethod
    def blurry(r, k, lap, sharp_all):
        """Il pezzo di bici è fuori fuoco (a pochi cm dalla lente): varianza del Laplaciano < 30% del frame.
        Sul frame 75 s della 14:50: dentro 2,2 contro 18 fuori (varianza Laplaciano)."""
        if r.masks is None:
            return False
        m = cv2.resize(r.masks.data[k].cpu().numpy().astype(np.uint8), (lap.shape[1], lap.shape[0])) > 0
        return m.any() and float(lap[m].var()) < 0.3 * sharp_all


CONF_MIN, CONF_SURE = 0.45, 0.70
EGO_LIKE = {"pole", "bollard", "barrier", "traffic sign", "traffic light", "traffic cone"}


def iou(a, b):
    ix = max(0, min(a[2], b[2]) - max(a[0], b[0]))
    iy = max(0, min(a[3], b[3]) - max(a[1], b[1]))
    inter = ix * iy
    return inter / ((a[2] - a[0]) * (a[3] - a[1]) + (b[2] - b[0]) * (b[3] - b[1]) - inter + 1e-9)


class StuffTeacher:
    NAME = "facebook/mask2former-swin-large-mapillary-vistas-semantic"

    def __init__(self, device):
        import torch
        from transformers import AutoImageProcessor, Mask2FormerForUniversalSegmentation
        self.torch = torch
        self.proc = AutoImageProcessor.from_pretrained(self.NAME)
        self.model = Mask2FormerForUniversalSegmentation.from_pretrained(self.NAME).to(device).eval()
        self.device = device
        self.lut = np.full(256, 255, np.uint8)            # mapillary id → indice in STUFF (255 = niente)
        for i, (ids, _) in enumerate(STUFF.values()):
            self.lut[ids] = i

    def __call__(self, img):
        h, w = img.shape[:2]
        with self.torch.no_grad():
            x = self.proc(images=np.ascontiguousarray(img[:, :, ::-1]), size={"height": 512, "width": 832},
                          return_tensors="pt").to(self.device)
            seg = self.proc.post_process_semantic_segmentation(self.model(**x), target_sizes=[(h, w)])[0]
        self.raw = seg.cpu().numpy().astype(np.uint8)     # id Mapillary grezzi: servono per la linea di stop
        return self.lut[self.raw]


# Linea di stop dipinta a terra (Daniele 25/11, frenate 11, 21, 22). Mapillary v1.2 non ha la classe: la vernice
# finisce in Lane Marking (24) o Crosswalk (23). La riconosciamo dalla forma: banda TRASVERSALE, lunga e sottile,
# sulla strada vicina davanti alla bici. Prova su 30 frenate #001 25/11 (linea_stop.py): 3/3 stop veri, 0/27 falsi.
# Regole di Daniele 26/11: le frecce a terra non sono stop (obbligo di direzione); conta solo lo stop nel NOSTRO verso
# (f4170: stop contromano al centro); la linea resta davanti finché non ci passiamo sopra (#22 t-1 s: sotto la ruota).
# Le ultime due vanno fatte con la traiettoria (stop sul percorso futuro + metri dall'encoder), non qui.
STOP_MARK_IDS = (24, 23)
STOP_Y_MIN, STOP_ANG_MAX, STOP_LUNG_MIN, STOP_SNELL_MIN, STOP_X_CORR = 0.55, 18, 0.22, 4.0, (0.15, 0.85)


def linee_stop(raw):
    """Bande di vernice trasversali davanti alla bici: lista di dict(rect, lung (frazione larghezza), ang, y)."""
    h, w = raw.shape
    m = np.isin(raw, STOP_MARK_IDS).astype(np.uint8)
    m[: int(STOP_Y_MIN * h)] = 0
    m = cv2.morphologyEx(m, cv2.MORPH_CLOSE, np.ones((5, 15), np.uint8))   # ricuce la linea spezzata dal codec
    n, lab, st, _ = cv2.connectedComponentsWithStats(m)
    out = []
    for i in range(1, n):
        if st[i, cv2.CC_STAT_AREA] < 300:
            continue
        pts = np.column_stack(np.nonzero(lab == i)[::-1]).astype(np.float32)
        rect = cv2.minAreaRect(pts)
        (cx, cy), (a, b), ang = rect
        L, T = max(a, b), max(1.0, min(a, b))
        ang = (((ang + 90 if a < b else ang) + 90) % 180) - 90
        if abs(ang) <= STOP_ANG_MAX and L >= STOP_LUNG_MIN * w and L / T >= STOP_SNELL_MIN \
                and STOP_X_CORR[0] * w <= cx <= STOP_X_CORR[1] * w:
            out.append(dict(rect=rect, lung=L / w, ang=ang, y=cy / h))
    return out


def salva_cose_nuove(path, i, t_ms, lab, copertura, w, h, img=None):
    """03/12 (Daniele: i segmenti NON conosciuti su tutta la sessione a 1 Hz). Per ogni fotogramma etichettato salva, a mezza
    risoluzione e compresso (~qualche KB): mappa sfondo (indice in STUFF, 255 = nessuna classe) + maschera di tutte le cose
    viste da SAM 3 (anche sotto soglia o scartate: sono cose conosciute). training/set_manovre/cose_nuove.py --cn la legge
    senza rifare SAM 3."""
    hh, ww = h // 2, w // 2
    cose = np.zeros((hh, ww), np.uint8)
    # 17/12 Daniele («tutti i segmenti buoni li tieni per le etichette della prossima Asmile completa?»): oltre all'unione
    # delle cose si salva anche la CLASSE per pixel (cose_cls: 1 + indice in THINGS, 0 = niente; solo conf >= CONF_MIN, la
    # piu' sicura sopra) e il fotogramma stesso (f<n>.jpg accanto all'npz): cosi' l'etichetta resta usabile anche quando il
    # video e' gia' su TeraBox e tolto dal Mac.
    cose_cls = np.zeros((hh, ww), np.uint8)
    for m, b, c, cf in sorted(copertura, key=lambda x: x[3]):
        poly = m is not None and len(m) >= 3
        pts = [(np.asarray(m, np.float32) / 2).astype(np.int32)] if poly else None
        if poly:
            cv2.fillPoly(cose, pts, 1)
        else:
            cose[int(b[1] / 2):int(b[3] / 2) + 1, int(b[0] / 2):int(b[2] / 2) + 1] = 1
        if cf >= CONF_MIN:
            if poly:
                cv2.fillPoly(cose_cls, pts, int(c) + 1)
            else:
                cose_cls[int(b[1] / 2):int(b[3] / 2) + 1, int(b[0] / 2):int(b[2] / 2) + 1] = int(c) + 1
    np.savez_compressed(path, frame=i, t_ms=t_ms, shape=np.array([hh, ww]), lab=cv2.resize(lab, (ww, hh), interpolation=cv2.INTER_NEAREST),
                        cose=np.packbits(cose), cose_cls=cose_cls, things=json.dumps(THINGS),
                        stuff=json.dumps(list(STUFF)), classi_versione=CLASSI_VERSIONE)
    if img is not None:
        cv2.imwrite(path[:-4] + ".jpg", img, [cv2.IMWRITE_JPEG_QUALITY, 90])


def draw_stuff(img, lab):
    over = img.copy()
    for i, (_, col) in enumerate(STUFF.values()):
        over[lab == i] = col[::-1]
    return cv2.addWeighted(img, 0.55, over, 0.45, 0)


def draw_things(img, r, names, tag):
    out = img
    if r is not None and r.masks is not None and len(r.boxes):
        ids = r.boxes.id.int().tolist() if r.boxes.id is not None else [None] * len(r.boxes)
        for m, b, c, cf, tid in zip(r.masks.xy, r.boxes.xyxy.tolist(), r.boxes.cls.int().tolist(),
                                    r.boxes.conf.tolist(), ids):
            col = tuple(int(v) for v in np.random.default_rng(c + 7).integers(60, 255, 3))
            if len(m):
                cv2.polylines(out, [m.astype(np.int32)], True, col, 2)
            x1, y1 = int(b[0]), int(b[1])
            lbl = f"{names[c]}{'' if tid is None else ' #%d' % tid} {cf:.2f}"
            cv2.putText(out, lbl, (x1, max(14, y1 - 4)), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0, 0, 0), 3)
            cv2.putText(out, lbl, (x1, max(14, y1 - 4)), cv2.FONT_HERSHEY_SIMPLEX, 0.5, col, 1)
    cv2.putText(out, tag, (10, 26), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 0, 0), 4)
    cv2.putText(out, tag, (10, 26), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (255, 255, 255), 2)
    return out


def legend(h):
    lg = np.zeros((h, 150, 3), np.uint8)
    for i, (name, (_, col)) in enumerate(STUFF.items()):
        cv2.rectangle(lg, (8, 12 + i * 24), (26, 28 + i * 24), col[::-1], -1)
        cv2.putText(lg, name, (32, 26 + i * 24), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (255, 255, 255), 1)
    return lg


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("session")
    ap.add_argument("--cam", default="left")
    ap.add_argument("--out", default="asmile-loggers/_seg")
    ap.add_argument("--max-frames", type=int)
    ap.add_argument("--start", type=float, default=0, help="secondo da cui partire")
    ap.add_argument("--tratti", help="json di filtro_fermi.py (04/12): si lavorano SOLO i fotogrammi dentro i tratti buoni "
                    "(t_ms del video); fuori niente SAM 3, niente allievo, niente righe")
    ap.add_argument("--video-pieno", action="store_true",
                    help="allievo e video di controllo su tutti i fotogrammi (prima del 04/12); default solo al fotogramma etichettato")
    ap.add_argument("--hz", type=float, default=1.0,
                    help="Daniele 03/12: 1 fotogramma al secondo (i segmenti in 1 s non cambiano; era 3 Hz dal 30/11). "
                         "Vale per #001 e per tutti i logger")
    ap.add_argument("--fps", type=float, default=15.0, help="fps del video (#001 15, logger02 16.8)")
    ap.add_argument("--teacher-every", type=int, help="(solo prove) maestro ogni N frame; default da --hz e --fps")
    ap.add_argument("--stuff-every", type=int, help="(solo prove) sfondo ogni N frame; default da --hz e --fps")
    ap.add_argument("--device", default="mps")
    ap.add_argument("--senza-cn", action="store_true",
                    help="non salvare cn_<cam>/f*.npz (maschere cose + mappa sfondo compresse per il registro cose nuove)")
    ap.add_argument("--senza-cancello", action="store_true",
                    help="SAM 3 su tutti i fotogrammi a 3 Hz (default: cancello, vedi modello_pi/cancello_sam3.py)")
    a = ap.parse_args()

    sess = os.path.basename(a.session.rstrip("/"))
    video = a.session.rstrip("/") + f"_{a.cam}.h264"
    if not os.path.exists(video):
        video = os.path.join(a.session, f"{sess}_{a.cam}.h264")
    pts_src = os.path.join(a.session, f"pts_{a.cam}.txt")
    pts = read_pts(pts_src) if os.path.isdir(a.session) else []
    out_dir = os.path.join(a.out, sess)
    os.makedirs(out_dir, exist_ok=True)

    from ultralytics import YOLOE
    teacher, stuff = ThingsTeacher(a.device), StuffTeacher(a.device)
    student = YOLOE(os.path.join(MODELS, "yoloe-26n-seg.pt"))
    student.set_classes(THINGS)
    names = THINGS

    w, h = probe_size(video)
    vw = cv2.VideoWriter(os.path.join(out_dir, f"seg_{a.cam}.mp4"), cv2.VideoWriter_fourcc(*"mp4v"), 15 if a.video_pieno else max(1, round(a.hz)),
                         (w + w // 2 + 150, h))
    fo = csv.writer(open(os.path.join(out_dir, f"objects_{a.cam}.csv"), "w", newline=""))
    fo.writerow(["frame", "t_ms", "track_id", "classe", "conf", "x1", "y1", "x2", "y2", "area_px"])
    fs = csv.writer(open(os.path.join(out_dir, f"stuff_{a.cam}.csv"), "w", newline=""))
    fs.writerow(["frame", "t_ms"] + [f"pct_{k}" for k in STUFF] + ["linea_stop"])

    t_teach, t_stuff, t_stud = [], [], []
    counts, tracks = Counter(), defaultdict(set)
    lab, stop, lg, n_ego = None, [], legend(h), 0
    start = int(a.start * 15)
    passo_hz = max(1, round(a.fps / a.hz))                              # 1 Hz: 1 su 15 a 15 fps, 1 su 17 a 16.8 fps
    every = a.teacher_every or passo_hz
    a.stuff_every = a.stuff_every or passo_hz
    import gc, torch
    r = None
    # CANCELLO (02/12): SAM 3 + sfondo saltati solo a scena FERMA (camera immobile e nessun pezzo d'immagine che cambia
    # rispetto all'ultimo fotogramma etichettato), comunque almeno 1 volta al secondo; sui saltati si ricopiano oggetti e
    # sfondo dell'ultimo etichettato (scena uguale per costruzione), cosi' chi legge i CSV vede sempre 3 Hz.
    # Misurato: bici ferma -66..81% di SAM 3; in moto 3-7% (in moto SAM 3 serve tutto). Il cancello sull'incertezza del
    # piccolino (cancello_sam3.Cancello) si accende solo se cancello_sam3.json ha soglie valide (round2: no, 02/12).
    sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "modello_pi"))
    canc_inc = None
    if not a.senza_cancello and "asmile-001" in os.path.abspath(a.session):
        try:
            import cancello_sam3
            sj = json.load(open(cancello_sam3.SOGLIE))
            if "saltati_frazione" in sj:
                canc_inc = cancello_sam3.Cancello(cam=a.cam, soglie=sj["soglie"], run=sj["run"])   # il modello su cui e' tarato
        except Exception as e:
            print("cancello incertezza spento:", e, flush=True)
    cn_dir = os.path.join(out_dir, f"cn_{a.cam}")
    if not a.senza_cn:
        os.makedirs(cn_dir, exist_ok=True)
    fc = csv.writer(open(os.path.join(out_dir, f"cancello_{a.cam}.csv"), "w", newline=""))
    fc.writerow(["frame", "t_ms", "maestro", "motivo", "diff_globale", "diff_blocco", "incerto_corr", "incerto_img", "pericolo_px"])
    tratti = json.load(open(a.tratti))["tratti"] if a.tratti else None
    if tratti is not None:
        print(f"tratti buoni (filtro_fermi): {len(tratti)}, {sum(b - a for a, b in tratti) / 1000:.0f} s", flush=True)
    rif, t_rif, righe_obj, riga_stuff, n_salt, n_noto = None, -1e18, [], None, 0, 0
    # 04/12: SAM 3 ha visto persona/veicolo/animale/ostacolo -> per PERICOLO_DOPO_MS niente salti "tutto noto" (sulla prova
    # 1/1765 pericoli che Asmile non vedeva affatto: la situazione non deve sparire perche' il piccolino non la vede)
    t_pericolo, PERICOLO_DOPO_MS = -1e18, 5000
    GRUPPI_PERICOLO = {"persone", "veicoli", "animali", "ostacoli"}
    # 04/12: il pavimento di 1 s era per i 3 Hz; a 1 Hz scattava SEMPRE e la scena ferma andava tutta a SAM 3 (108 min di bici
    # parcheggiata = ~6 h di Mac). Scena ferma: SAM 3 al massimo ogni 10 s (Daniele: 'i segmenti in 1 s non cambiano').
    FERMA_GLOB, FERMA_BLOCCO, PAVIMENTO_S = 1.5, 4.0, 10.0
    for i, img in enumerate(video_frames(video, None if a.max_frames is None else start + a.max_frames)):
        if i < start:
            continue
        t_ms = pts[i] if i < len(pts) else round(i * 1000 / 15)
        if tratti is not None and not any(a0 <= t_ms <= a1 for a0, a1 in tratti):
            continue                     # 04/12 Daniele: i pezzi fermi non si segmentano (filtro_fermi.py)
        if i % 50 == 0:                  # 30/11: memoria MPS e oggetti liberati a intervalli (perdita di 40 GB in 14 h)
            gc.collect()
            if torch.backends.mps.is_available():
                torch.mps.empty_cache()
        fresh = (i - start) % every == 0
        saltato = False
        stuff_nuovo = False
        if fresh and not a.senza_cancello:
            g = cv2.resize(cv2.cvtColor(img, cv2.COLOR_BGR2GRAY), (160, 100), interpolation=cv2.INTER_AREA).astype(np.int16)
            dg = db = None; motivo, mi, noto = "primo", {}, False
            if rif is not None:
                d = np.abs(g - rif); dg = float(d.mean()); db = float(d.reshape(10, 10, 16, 10).mean((1, 3)).max())
                motivo = "scena_cambiata" if (dg >= FERMA_GLOB or db >= FERMA_BLOCCO) else None
                if motivo is None and t_ms / 1000 - t_rif >= PAVIMENTO_S:
                    motivo = "pavimento"
                if motivo == "scena_cambiata" and canc_inc is not None:
                    m_inc, mi = canc_inc.decidi(img, t_ms / 1000)
                    motivo = m_inc
                    if motivo is None and t_ms - t_pericolo <= PERICOLO_DOPO_MS:
                        motivo = "pericolo_recente"   # Daniele 04/12: le situazioni non si perdono, SAM 3 resta su
                    noto = motivo is None
            saltato = motivo is None
            fc.writerow([i, t_ms, int(not saltato), motivo or "", "" if dg is None else round(dg, 2), "" if db is None else round(db, 2),
                         round(mi.get("incerto_corr", -1), 3), round(mi.get("incerto_img", -1), 3), mi.get("pericolo_px", "")])
            if saltato and noto:
                n_noto += 1      # 04/12 Daniele: "le classi gia' conosciute lasciale perdere": scena che cambia ma tutta nota
            elif saltato:        # al piccolino -> niente SAM 3 e niente righe ricopiate (la scena non e' quella di prima)
                n_salt += 1
                for row in righe_obj:
                    fo.writerow([i, t_ms] + row[2:])
                if riga_stuff is not None:
                    fs.writerow([i, t_ms] + riga_stuff[2:])
            else:
                rif, t_rif, righe_obj = g, t_ms / 1000, []
        if fresh and not saltato:
            t0 = time.time()
            r = teacher(img)
            t_teach.append(time.time() - t0)
        if (i % a.stuff_every == 0 and not saltato) or lab is None:
            t0 = time.time()
            stuff_nuovo = True
            lab = stuff(img)
            stop = linee_stop(stuff.raw)
            t_stuff.append(time.time() - t0)
            tot = lab.size
            riga_stuff = [i, t_ms] + [round(100 * np.count_nonzero(lab == k) / tot, 1) for k in range(len(STUFF))] + [int(bool(stop))]
            fs.writerow(riga_stuff)
            counts["linea_stop"] += bool(stop)
        if fresh and not saltato and stuff_nuovo and not a.senza_cn:
            salva_cose_nuove(os.path.join(cn_dir, f"f{i:06d}.npz"), i, t_ms, lab, teacher.copertura, w, h, img)
        if not fresh and not a.video_pieno:
            continue                     # 04/12: fuori dal fotogramma al secondo niente allievo ne' video (30% del tempo)
        small = cv2.resize(img, (w // 2, h // 2))
        t0 = time.time()
        rs = student.predict(small, imgsz=320, conf=0.25, device="cpu", verbose=False)[0]
        t_stud.append(time.time() - t0)

        if fresh and not saltato and r is not None and r.boxes is not None and len(r.boxes):
            ids = r.boxes.id.int().tolist() if r.boxes.id is not None else [None] * len(r.boxes)
            areas = [int(cv2.contourArea(m.astype(np.float32))) if len(m) else 0 for m in r.masks.xy] \
                if r.masks is not None else [0] * len(r.boxes)
            for b, c, cf, tid, ar in zip(r.boxes.xyxy.tolist(), r.boxes.cls.int().tolist(),
                                         r.boxes.conf.tolist(), ids, areas):
                riga = [i, t_ms, "" if tid is None else tid, names[c], round(cf, 3)] + [int(v) for v in b] + [ar]
                fo.writerow(riga); righe_obj.append(riga)
                counts[names[c]] += 1
                if THINGS_GRUPPO.get(names[c]) in GRUPPI_PERICOLO:
                    t_pericolo = t_ms
                if tid is not None:
                    tracks[names[c]].add(tid)

        base = draw_stuff(img, lab)
        for b in stop:
            cv2.drawContours(base, [cv2.boxPoints(b["rect"]).astype(np.int32)], 0, (0, 0, 255), 3)
            cv2.putText(base, "linea di stop", (int(b["rect"][0][0]) - 60, int(b["rect"][0][1]) - 12),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 0, 255), 2)
        for m in (teacher.ego if fresh else []):    # pezzo di bici: grigio, escluso (solo sul frame visto)
            if len(m):
                pts_e = m.astype(np.int32)
                ov = base.copy()
                cv2.fillPoly(ov, [pts_e], (90, 90, 90))
                base = cv2.addWeighted(base, 0.4, ov, 0.6, 0)
                x, y = pts_e[:, 0].min(), int(np.median(pts_e[:, 1]))
                cv2.putText(base, "BICI (esclusa)", (int(x) + 5, y), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 255, 255), 2)
        if fresh:
            n_ego += bool(teacher.ego)
        left = draw_things(base, r, names,
                           f"MAESTRO {teacher.kind} + mask2former  {t_ms / 1000:6.1f}s")
        right = draw_things(small.copy(), rs, names, "ALLIEVO Pi yoloe-26n 320px")
        right = np.vstack([right, np.zeros((h - h // 2, w // 2, 3), np.uint8)])
        cv2.putText(right, f"allievo {1000 * np.mean(t_stud[-30:]):.0f} ms/frame (CPU Mac)",
                    (10, h // 2 + 30), cv2.FONT_HERSHEY_SIMPLEX, 0.55, (255, 255, 255), 1)
        cv2.putText(right, "non ancora affinato sui nostri video", (10, h // 2 + 55),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.55, (180, 180, 180), 1)
        vw.write(np.hstack([left, right, lg]))
        if i % 100 == 0:
            print(f"{sess} {a.cam} frame {i}  maestro {1000 * np.mean(t_teach[-100:]):.0f} ms", flush=True)
    vw.release()

    ms = lambda v: round(1000 * float(np.median(v)), 1) if v else None
    summary = dict(session=sess, cam=a.cam, frames=len(t_teach), teacher_things=teacher.kind,
                   teacher_stuff=StuffTeacher.NAME, student="yoloe-26n-seg @320 (non affinato)",
                   ms_teacher_things=ms(t_teach), ms_teacher_stuff=ms(t_stuff), ms_student_cpu_mac=ms(t_stud),
                   frames_with_bike_part=n_ego, sam3_saltati_scena_ferma=n_salt, sam3_saltati_tutto_noto=n_noto,
                   cancello="spento" if a.senza_cancello else ("scena ferma + incertezza piccolino" if canc_inc else "scena ferma"), conf_min=CONF_MIN, conf_sure=CONF_SURE,
                   detections=dict(counts.most_common()), tracks={k: len(v) for k, v in tracks.items()},
                   things=THINGS, stuff=list(STUFF))
    json.dump(summary, open(os.path.join(out_dir, f"summary_{a.cam}.json"), "w"), indent=1)
    # mp4v non si apre ovunque: copia h264 per vederlo sul Mac/telefono
    src = os.path.join(out_dir, f"seg_{a.cam}.mp4")
    dst = os.path.join(out_dir, f"seg_{a.cam}_h264.mp4")
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", src, "-c:v", "libx264", "-crf", "24",
                    "-pix_fmt", "yuv420p", dst])
    if os.path.exists(dst):
        os.replace(dst, src)
    print(json.dumps(summary, indent=1))


if __name__ == "__main__":
    sys.exit(main())
