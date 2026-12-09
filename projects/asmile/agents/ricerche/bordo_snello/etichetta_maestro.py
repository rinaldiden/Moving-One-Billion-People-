#!/usr/bin/env python3
"""etichetta_maestro.py — asmile-bordo-snello 10/12: il MAESTRO GRANDE etichetta i fotogrammi che SAM 3 non ha mai etichettato
(strada 3, ricetta Depth Anything V2 / NAVER 2402.11305: piu' fotogrammi etichettati dal maestro per lo studente).
Fotogrammi: asmile-loggers/_dataset_corridoio (img 512x288 + hr 1152x648) che NON sono nell'indice SAM 3, tolte le sessioni di
prova/val (split_round3.json), le escluse, quelle del test vero e TUTTI i giri del rigioco (le frenate si confrontano li': niente
fuga di dati). Etichetta = argmax dei logit del maestro a 512x288; dove il maestro e' incerto (probabilita' massima < SOGLIA) -> 255.
Uscita (radice propria, formato --extra di bordi_train.py): ~/.asmile_seg_models/pi/bordo_snello/maestro/pseudo_<tag>/
  img/<unita>/<sess>/f.png (link all'originale), lab/<unita>/<sess>/f.png, extra.jsonl (righe con _root, pixel, sorgente).
Lavoro pesante (MPS). Uso: etichetta_maestro.py --testa .../maestro/M3 --tag M3 [--soglia 0.5] [--max 0]"""
import argparse, glob, json, os, sys, time
import numpy as np, cv2, torch, torch.nn.functional as F

QUI = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, QUI)
_argv = sys.argv; sys.argv = sys.argv[:1]
import maestro_grande as MG  # noqa: E402
sys.argv = _argv
MP = MG.MP
ASM = os.path.normpath(os.path.join(MP, "..", "..", ".."))
DC = os.path.join(ASM, "asmile-loggers", "_dataset_corridoio")
RIGIOCO = {"session_20261203_114254", "session_20261203_171330", "session_20261203_173452", "session_20261201_151327",
           "session_20261207_165941", "session_20261207_171444", "session_20261202_154400"}


def candidati():
    sp = json.load(open(os.path.join(MP, "split_round3.json")))
    fuori = set(sp["prova"]) | set(sp["val"]) | set(sp.get("escluse", [])) | RIGIOCO
    esc = os.path.join(MP, "..", "dataset_corridoio", "esclusi.json")
    pref = tuple(json.load(open(esc))["sessioni_che_iniziano_con"]) if os.path.exists(esc) else ()
    gia = set()
    for f in ("sam3_index.jsonl", "sam3_index_extra.jsonl"):
        p = os.path.join(DC, f)
        if os.path.exists(p):
            gia |= {json.loads(l)["file"] for l in open(p)}
    out = []
    for p in sorted(glob.glob(os.path.join(DC, "img", "*", "*", "*.png"))):
        rel = os.path.relpath(p, DC)                      # img/<unita>/<sess>/f.png
        _, u, s, f = rel.split(os.sep)
        if rel in gia or s in fuori or s.startswith("session_20261130_155957") or (pref and s.startswith(pref)):
            continue
        hr = os.path.join(DC, "hr", u, s, f[:-4] + ".jpg")
        if os.path.exists(hr):
            out.append(dict(file=rel, unita=u, sessione=s, frame=int(f[1:-4]), hr=hr, img=p))
    return out


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--testa", required=True); ap.add_argument("--tag", required=True)
    ap.add_argument("--soglia", type=float, default=0.5); ap.add_argument("--max", type=int, default=0); ap.add_argument("--device", default="mps")
    a = ap.parse_args()
    dev = torch.device(a.device if (a.device != "mps" or torch.backends.mps.is_available()) else "cpu")
    net = MG.Maestro(); net.load_state_dict(torch.load(os.path.join(a.testa, "testa.pt"), map_location="cpu"), strict=False); net.to(dev).eval()
    R = os.path.expanduser(f"~/.asmile_seg_models/pi/bordo_snello/maestro/pseudo_{a.tag}")
    rows = candidati()
    if a.max:
        rows = rows[:a.max]
    print(f"{len(rows)} fotogrammi senza SAM 3 da etichettare ({len({r['sessione'] for r in rows})} sessioni)", flush=True)
    os.makedirs(R, exist_ok=True); ind = os.path.join(R, "extra.jsonl"); fatti = set()
    if os.path.exists(ind):
        fatti = {json.loads(l)["file"] for l in open(ind)}
    t0 = time.time(); incerti = []
    with open(ind, "a") as fo, torch.no_grad():
        for k, r in enumerate(rows, 1):
            if r["file"] in fatti:
                continue
            hr = cv2.imread(r["hr"], 0)
            g = cv2.resize(hr, (MG.WI, MG.HI), interpolation=cv2.INTER_AREA)
            o = F.interpolate(net(torch.from_numpy(g.astype(np.float32))[None, None].to(dev)), size=(288, 512), mode="bilinear", align_corners=False)
            p = torch.softmax(o, 1)[0]; pm, lab = p.max(0)
            lab = lab.cpu().numpy().astype(np.uint8); pm = pm.cpu().numpy()
            lab[pm < a.soglia] = 255; incerti.append(float((pm < a.soglia).mean()))
            sub = r["file"].split(os.sep, 1)[1]
            for c, src in (("lab", None), ("img", r["img"])):
                os.makedirs(os.path.dirname(os.path.join(R, c, sub)), exist_ok=True)
            cv2.imwrite(os.path.join(R, "lab", sub), lab)
            li = os.path.join(R, "img", sub)
            if not os.path.exists(li):
                os.symlink(r["img"], li)
            u, c = np.unique(lab[lab != 255], return_counts=True)
            fo.write(json.dumps(dict(file=r["file"], unita=r["unita"], sessione=r["sessione"], frame=r["frame"], _root=R,
                                     sorgente=f"maestro {a.tag} (soglia {a.soglia})", pixel={str(int(x)): int(n) for x, n in zip(u, c)})) + "\n")
            if k % 500 == 0:
                fo.flush(); print(f"{k}/{len(rows)} {(time.time() - t0) / 60:.1f} min, incerti medi {np.mean(incerti):.3f}", flush=True)
    print(f"FINE {len(rows)} in {(time.time() - t0) / 60:.1f} min, pixel incerti medi {np.mean(incerti) if incerti else 0:.3f}", flush=True)


if __name__ == "__main__":
    main()
