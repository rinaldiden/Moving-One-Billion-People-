#!/usr/bin/env python3
"""cose_nuove.py — REGISTRO DELLE COSE NUOVE (regola di Daniele 25/11: "ogni cosa nuova la segniamo").
Cerca le regioni che la depth stereo vede sporgere dal piano strada (oggetto con volume vicino al percorso) e che NON
sono coperte da nessuna classe: ne' una maschera SAM 3 (cose), ne' una superficie nota dello sfondo (edifici, muri,
alberi, cielo, ringhiera). Quelle regioni non finiscono in "altro": vanno nel registro unico
training/segmentation/classi_nuove.jsonl, raggruppate (la stessa cosa vista 50 volte = UN gruppo con qualche esempio),
con ritaglio, video, fotogramma, posizione, distanza, quante volte compare e un nome PROPOSTO (CLIP ViT-B/32 su un
vocabolario di nomi, solo proposta: il nome lo conferma Daniele dalla coda casi dubbi).
Solo #001 (calib VALIDATA logger/depth/calib_asmile-001.json, camera destra fisica; zone dietro la barra = non misurabili).
Soglie: giro 1 (dichiarato prima) sporge se disparita' >= strada_alla_riga + max(1.5 px, 15%), >=2 fotogrammi, CLIP 0.86 -> 952 regioni
quasi tutte asfalto/muri e 1 gruppo unico: SCARTATO. Giro 2: max(3 px, 30%), solo dove lo sfondo non ha classe, >=3 fotogrammi, CLIP 0.93; 1.5<=Z<=12 m; |X|<=3 m; area >=300 px
a mezza risoluzione e altezza >=15 px; copertura classi nota <20% della regione; persistenza >=2 fotogrammi consecutivi
(stessa zona: |dX|<=0.8 m, Z coerente +-30% col moto); gruppi = coseno CLIP >=0.86 fra le medie delle tracce.
Uso: ~/.asmile_depth_venv/bin/python training/set_manovre/cose_nuove.py --sess session_20261125_095037 --seg DIR_JSON --out DIR
03/12 (Daniele: i segmenti NON conosciuti si cercano su TUTTA la sessione a 1 Hz, per #001 e per i logger): modo --cn DIR, dove DIR e'
asmile-loggers/_seg_auto/<sess>/cn_left/ con f*.npz scritti da seg_teacher_student.py (maschere cose + mappa sfondo, nessun SAM 3
rifatto). A 1 Hz i fotogrammi sono ~15 apart: tracce con salto fino a 2 passi, Z coerente largo (la bici fa ~4 m fra due fotogrammi),
persistenza >= 2 fotogrammi (sono ~2 s; a 3 Hz erano 3). Con --registra i gruppi vanno (idempotente, per id) in classi_nuove.jsonl.
UNITA': solo con calib per unita' VALIDATA (logger/depth/calib_<unita>.json) E rettificatore/piano nel codice: oggi solo asmile-001.
Le altre unita' vengono SALTATE e il motivo e' scritto in <out>/cose_nuove_saltato.json (niente fallback su calib di altre unita').
"""
import argparse, glob, hashlib, json, os, sys
import numpy as np, cv2
ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
sys.path.insert(0, os.path.join(ROOT, "training", "depth")); sys.path.insert(0, os.path.join(ROOT, "training", "perception_pipeline"))
import depth_seg_001 as D
import frenate_estrai_001 as FE
sys.path.insert(0, os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")))
import coppie_stereo as CS   # noqa: E402  09/12: sinistra/destra per orario di scatto, mai per indice

NOTE_SFONDO_OLD = {"edifici", "muri", "alberi", "cielo"}          # mappa sfondo salvata con le classi pre-25/11 (indici 0-10)
STUFF_OLD = ["strada", "strisce", "marciapiede", "cordolo", "prato", "alberi", "edifici", "muri", "cielo", "tombino", "buca"]
VOCAB = ["flower pot", "planter", "wooden pallet", "cardboard box", "door", "stairs", "column", "pillar", "scaffolding", "ladder",
         "electrical box", "fire hydrant", "mailbox", "sign stand", "sandwich board", "parked scooter", "shopping cart", "crate",
         "pipe", "hose", "rock", "pile of leaves", "dumpster", "construction barrier", "table", "chair", "fountain", "statue",
         "railing", "fence", "wall corner", "car", "person", "bicycle", "pole", "bollard", "trash can", "bench", "gate", "shadow", "puddle", "nothing"]
REGISTRO = os.path.join(ROOT, "training", "segmentation", "classi_nuove.jsonl")


def unita_ok(unita):
    """(ok, motivo). Mai fallback: calib per unita', e il passo stereo di questo file e' tarato su #001.
    18/12: la calib di un'unita' si cerca nel REGISTRO (logger/depth/registro_calib.json, file con la data, es.
    calib_logger02.20261206.json), non con il nome fisso calib_<unita>.json: logger02 ha la calib VERDE ma quel nome non esiste."""
    DD = os.path.join(ROOT, "logger", "depth")
    cal = os.path.join(DD, f"calib_{unita}.json")
    if not os.path.exists(cal):
        try:
            sys.path.insert(0, DD)
            import registro_calib
            voci = registro_calib._carica()["calibrazioni"].get(unita) or []
            ultima = sorted(voci, key=lambda v: v["da"])[-1] if voci else None
        except Exception:
            ultima = None
        if ultima is None or "CANDIDATO" in ultima["file"]:
            return False, f"nessuna calib validata per {unita} (ne' calib_{unita}.json ne' una voce non-CANDIDATO nel registro_calib)"
        return False, (f"{unita} ha la calib {ultima['file']} (registro_calib), ma questo passo ha rettificatore e piano strada "
                       f"solo di asmile-001 (nessun codice stereo validato per {unita}): saltata")
    if unita != "asmile-001":
        return False, f"calib_{unita}.json esiste ma questo passo ha rettificatore e piano strada solo di asmile-001 (nessun codice stereo validato per {unita})"
    return True, ""


class FonteCN:
    """fotogrammi da cn_<cam>/f*.npz (seg_teacher_student.py): niente SAM 3 da rifare"""
    NOTE = {"edifici", "muri", "alberi", "cielo", "ringhiera"}
    def __init__(self, d):
        self.f = {int(os.path.basename(x)[1:7]): x for x in glob.glob(os.path.join(d, "f*.npz"))}
    def frames(self): return sorted(self.f)
    def carica(self, i, ww, hh):
        z = np.load(self.f[i]); h0, w0 = [int(v) for v in z["shape"]]
        cose = np.unpackbits(z["cose"])[:h0 * w0].reshape(h0, w0)
        lab = z["lab"]; nomi = json.loads(str(z["stuff"]))
        cose = cv2.resize(cose, (ww, hh), interpolation=cv2.INTER_NEAREST) > 0
        lab = cv2.resize(lab, (ww, hh), interpolation=cv2.INTER_NEAREST)
        nota = np.zeros((hh, ww), bool)
        for j, nm in enumerate(nomi):
            if nm in self.NOTE: nota |= lab == j
        return dict(t_ms=int(z["t_ms"])), cose, nota, lab == 255


class FonteJson:
    """fotogrammi attorno alle manovre: f*.json + stuff_f*.npy (come prima del 03/12)"""
    def __init__(self, d):
        self.d = d; self.r = {json.load(open(f))["frame"]: f for f in glob.glob(os.path.join(d, "f*.json"))}
    def frames(self): return sorted(self.r)
    def carica(self, i, ww, hh):
        rec = json.load(open(self.r[i]))
        cose = cv2.resize(maschera_cose(rec, 2 * ww, 2 * hh), (ww, hh), interpolation=cv2.INTER_NEAREST) > 0
        sf = os.path.join(self.d, f"stuff_f{i:06d}.npy")
        nota = np.zeros((hh, ww), bool); ignoto = np.zeros((hh, ww), bool)
        if os.path.exists(sf):
            lab = cv2.resize(np.load(sf), (ww, hh), interpolation=cv2.INTER_NEAREST)
            for j, nm in enumerate(STUFF_OLD):
                if nm in NOTE_SFONDO_OLD: nota |= lab == j
            # giro 2 (visto il giro 1: 952 regioni quasi tutte asfalto e muri, il piano fisso non regge col beccheggio):
            # candidata SOLO dove lo sfondo non ha nessuna classe nostra (lab==255: oggetti Mapillary non mappati o niente)
            ignoto = lab == 255
        return dict(t_wall=rec["t_wall"]), cose, nota, ignoto


def registra(righe, path):
    """aggiunge al registro unico i gruppi nuovi (per id), da_confermare; non tocca le righe gia' presenti (nomi di Daniele inclusi)"""
    ids = set()
    if os.path.exists(path):
        for l in open(path):
            try: ids.add(json.loads(l).get("id"))
            except Exception: pass
    nuovi = [r for r in righe if r["id"] not in ids]
    if nuovi:
        with open(path, "a") as fo:
            for r in nuovi: fo.write(json.dumps(r, ensure_ascii=False) + "\n")
    return len(nuovi)


def maschera_cose(rec, w, h):
    m = np.zeros((h, w), np.uint8)
    for d in rec["dets"]:
        if d["cf"] < 0.30: continue
        if len(d["poly"]) >= 3: cv2.fillPoly(m, [np.array(d["poly"], np.int32)], 1)
        else:
            x1, y1, x2, y2 = d["box"]; m[y1:y2, x1:x2] = 1
    return m


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--sess", required=True); ap.add_argument("--seg"); ap.add_argument("--cn"); ap.add_argument("--out", required=True)
    ap.add_argument("--unita", default="asmile-001"); ap.add_argument("--registra", action="store_true")
    ap.add_argument("--registro", default=REGISTRO); ap.add_argument("--max-frames", type=int, help="(solo prove) primi N fotogrammi della lista")
    a = ap.parse_args(); os.makedirs(a.out, exist_ok=True)
    if bool(a.seg) == bool(a.cn): sys.exit("serve uno solo fra --seg (finestre manovre) e --cn (tutta la sessione a 1 Hz)")
    ok, motivo = unita_ok(a.unita)
    if not ok:
        json.dump(dict(unita=a.unita, sessione=a.sess, saltato=True, motivo=motivo), open(os.path.join(a.out, "cose_nuove_saltato.json"), "w"), ensure_ascii=False, indent=1)
        print("SALTATA:", motivo, flush=True); return
    fonte = FonteCN(a.cn) if a.cn else FonteJson(a.seg)
    want = fonte.frames()
    if a.max_frames: want = want[:a.max_frames]
    if not want:
        print("nessun fotogramma salvato (cn vuota): niente da fare", flush=True); return
    passo = int(np.median(np.diff(want))) if len(want) > 2 else 5
    rado = passo >= 10                                     # 1 Hz (15 fotogrammi) invece del 3 Hz (5) delle finestre
    salto_max = 2 * passo if rado else 10; min_tr = 2 if rado else 3
    print(f"fotogrammi {len(want)} passo {passo} modo {'1 Hz' if rado else 'finestre'}", flush=True)
    rc = FE.setup()
    vL = os.path.join(D.LOGS, f"{a.sess}_right.h264"); vR = os.path.join(D.LOGS, f"{a.sess}_left.h264")
    a_pl, vh = FE.PLANE_FISSO[0], FE.PLANE_FISSO[1]
    regioni = []
    k = 0
    for i, (Lr, Rr) in enumerate(CS.zip_coppie(vL, vR)):
        if Rr is None:   # coppia oltre 5 ms o senza scatto (coppie_stereo, come a bordo)
            continue
        if k >= len(want): break
        if i != want[k]: continue
        k += 1
        L, R = rc(Lr, Rr)
        d = FE.disp_right(rc, L, R)                                  # mezza risoluzione, riferimento destra
        hh, ww = d.shape
        v = np.arange(hh, dtype=np.float32)[:, None]
        droad = a_pl * (v - vh)
        valid = d > 2
        Z = np.where(valid, rc.fh * rc.B / np.maximum(d, 1e-3), 0)
        X = (np.arange(ww, dtype=np.float32)[None, :] - rc.cxh) * Z / rc.fh + FE.XOFF_R
        sporge = valid & (d >= droad + np.maximum(3.0, 0.30 * np.maximum(droad, 0))) & (Z >= 1.5) & (Z <= 12) & (np.abs(X) <= 3.0)
        tempo, cose, nota, ignoto = fonte.carica(i, ww, hh)
        cand = sporge & ~cose & ~nota & ignoto
        cand = cv2.morphologyEx(cand.astype(np.uint8), cv2.MORPH_OPEN, np.ones((3, 3), np.uint8))
        n, cc, st, _ = cv2.connectedComponentsWithStats(cand, 8)
        for c in range(1, n):
            x, y, bw, bh, area = st[c]
            if area < 300 or bh < 15: continue
            comp = cc == c
            reg = sporge[y:y + bh, x:x + bw]
            cov = float(((cose | nota)[y:y + bh, x:x + bw] & reg).sum()) / max(1, reg.sum())
            if cov >= 0.20: continue
            zc = float(np.median(Z[comp])); xc = float(np.median(X[comp]))
            box = [int(2 * x), int(2 * y), int(2 * (x + bw)), int(2 * (y + bh))]
            regioni.append(dict(frame=i, box=box, **tempo, Z=round(zc, 2), X=round(xc, 2), area_px=int(area)))
            crop = R[max(0, box[1] - 10):box[3] + 10, max(0, box[0] - 10):box[2] + 10]
            cv2.imwrite(os.path.join(a.out, f"r_f{i:06d}_{c}.jpg"), crop)
            regioni[-1]["crop"] = os.path.join(a.out, f"r_f{i:06d}_{c}.jpg")
    print("regioni candidate", len(regioni), flush=True)
    # tracce: stessa zona in fotogrammi consecutivi della griglia (passo <= 10 fotogrammi)
    regioni.sort(key=lambda r: r["frame"])
    tracce = []
    for r in regioni:
        best = None
        for tr in tracce:
            q = tr[-1]
            if 0 < r["frame"] - q["frame"] <= salto_max and (
                    (abs(r["X"] - q["X"]) <= 0.8 and abs(r["Z"] - q["Z"]) <= 0.3 * q["Z"] + 0.5) if not rado else
                    (abs(r["X"] - q["X"]) <= 1.2 and 0.35 * q["Z"] <= r["Z"] <= 1.15 * q["Z"] + 0.5)):
                best = tr; break
        if best is not None: best.append(r)
        else: tracce.append([r])
    tracce = [t for t in tracce if len(t) >= min_tr]
    print("tracce persistenti", len(tracce), flush=True)
    if not tracce:
        return
    import torch, clip
    from PIL import Image
    model, prep = clip.load("ViT-B/32", device="cpu")
    with torch.no_grad():
        te = model.encode_text(clip.tokenize([f"a photo of a {w}" for w in VOCAB])); te = te / te.norm(dim=-1, keepdim=True)
        for tr in tracce:
            ims = torch.stack([prep(Image.open(r["crop"]).convert("RGB")) for r in tr])
            ie = model.encode_image(ims); ie = ie / ie.norm(dim=-1, keepdim=True)
            m = ie.mean(0); m = m / m.norm()
            tr_emb = m.numpy(); p = (100 * m @ te.T).softmax(-1).numpy()
            j = int(np.argmax(p))
            for r in tr: r["traccia_emb"] = tr_emb
            tr[0]["nome_clip"] = VOCAB[j]; tr[0]["p_clip"] = float(p[j])
    # gruppi per somiglianza CLIP
    gruppi = []
    for tr in tracce:
        e = tr[0]["traccia_emb"]
        g = next((g for g in gruppi if float(e @ g["emb"]) >= 0.93), None)
        if g is None:
            gruppi.append(dict(emb=e, tracce=[tr]))
        else:
            g["tracce"].append(tr); g["emb"] = g["emb"] + e; g["emb"] /= np.linalg.norm(g["emb"])
    righe = []
    for g in gruppi:
        es = []
        for tr in g["tracce"]:
            r = max(tr, key=lambda r: r["area_px"])
            es.append(dict(unita=a.unita, sessione=a.sess, video=f"asmile-loggers/asmile-001/{a.sess}_left.h264 (camera destra fisica, rettificata)",
                           frame=r["frame"], box=r["box"], **{k: r[k] for k in ("t_wall", "t_ms") if k in r}, Z_m=r["Z"], X_m=r["X"], ritaglio=os.path.relpath(r["crop"], ROOT),
                           fotogrammi_traccia=[q["frame"] for q in tr]))
        nomi = [tr[0]["nome_clip"] for tr in g["tracce"]]
        nome = max(set(nomi), key=nomi.count)
        gid = hashlib.sha1(("|".join(f"{a.sess}:{e['frame']}" for e in es)).encode()).hexdigest()[:12]
        righe.append(dict(id=gid, origine="auto_1hz" if rado else "auto_finestre", stato="da_confermare", nome_proposto=nome, fonte_nome="CLIP ViT-B/32 su vocabolario fisso (proposta, NON verificata)",
                          volte_viste=sum(len(t) for t in g["tracce"]), tracce=len(g["tracce"]), esempi=es[:6], esempi_totali=len(es)))
    righe.sort(key=lambda r: -r["volte_viste"])
    with open(os.path.join(a.out, "gruppi.jsonl"), "w") as fo:
        for r in righe: fo.write(json.dumps(r, ensure_ascii=False) + "\n")
    if a.registra:
        print("registro", a.registro, "gruppi nuovi aggiunti:", registra(righe, a.registro), flush=True)
    print("gruppi", len(righe), [(r["nome_proposto"], r["volte_viste"]) for r in righe[:15]])


if __name__ == "__main__":
    main()
