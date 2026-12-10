#!/usr/bin/env python3
"""morbide_maestro.py — asmile-bordo-snello 10/12 (Daniele: "riporta tutto al maestro"): ETICHETTE MORBIDE del maestro M3 per lo
studente (distillazione dei logit, Hinton 1503.02531; per la segmentazione SKD 1903.04197 / CWD 2011.13256; Ali-Brox 2604.25530:
KD semplice + lungo). Non solo argmax: per ogni pixel le 4 classi piu' probabili del maestro e le loro probabilita' (uint8; con la temperatura T: p^(1/T) normalizzato = softmax(logit/T) sulle 4), a 256x144
(meta' dell'ingresso dello studente; il maestro esce a ~287x161). Lo studente le legge con la temperatura che vuole.
Fotogrammi (TRE gruppi, tutti senza fuga di dati):
  train  = i 5 012 del train di c1 (etichette SAM 3: restano, il maestro si AGGIUNGE);
  extra  = i 3 687 senza SAM 3 gia' etichettati da M3 (pseudo_M3/extra.jsonl);
  nuovi  = i fotogrammi in mezzo a quelli del dataset (estrai_fotogrammi.py) -> qui anche l'etichetta dura (argmax, incerti 255)
           in nuovi/lab, formato --extra di bordi_train.
Uscita: ~/.asmile_seg_models/pi/bordo_snello/maestro/morbide_<tag>/<file senza img/>.npz (i: uint8 4x144x256 classi, p: uint8 4x144x256 probabilita' x255)
e indice.jsonl. Lavoro PESANTE (MPS, un lavoro alla volta). Uso: morbide_maestro.py --testa .../maestro/M3 --tag M3"""
import argparse, json, os, sys, time
import numpy as np, cv2, torch, torch.nn.functional as F

QUI = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, QUI)
_argv = sys.argv; sys.argv = sys.argv[:1]
import maestro_grande as MG  # noqa: E402
sys.argv = _argv
PI = os.path.expanduser("~/.asmile_seg_models/pi"); MA = os.path.join(PI, "bordo_snello", "maestro")
D4 = os.path.join(PI, "dati_round4")
K, HS, WS = 4, 144, 256


def gruppi():
    import fuga
    rows = []
    for r in fuga.train_c1():
        rows.append(dict(file=r["file"], hr=os.path.join(D4, "hr", r["file"].split(os.sep, 1)[1])[:-4] + ".jpg", gruppo="train", sessione=r["sessione"]))
    for l in open(os.path.join(MA, "pseudo_M3", "extra.jsonl")):
        r = json.loads(l); sub = r["file"].split(os.sep, 1)[1]
        rows.append(dict(file=r["file"], hr=os.path.join(fuga.DC, "hr", sub)[:-4] + ".jpg", gruppo="extra", sessione=r["sessione"]))
    p = os.path.join(MA, "nuovi", "nuovi.jsonl")
    if os.path.exists(p):
        for l in open(p):
            r = json.loads(l); rows.append(dict(file=r["file"], hr=r["hr"], gruppo="nuovi", sessione=r["sessione"], frame=r["frame"], unita=r["unita"]))
    fuga.controlla([r["sessione"] for r in rows], "morbide_maestro")
    return rows


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--testa", required=True); ap.add_argument("--tag", required=True)
    ap.add_argument("--soglia", type=float, default=0.5); ap.add_argument("--device", default="mps"); ap.add_argument("--max", type=int, default=0)
    a = ap.parse_args()
    dev = torch.device(a.device if (a.device != "mps" or torch.backends.mps.is_available()) else "cpu")
    if dev.type == "mps":     # MPS e SAM 3 mai insieme: lucchetto di SAM 3 per tutto il lavoro
        import fcntl
        _lk = open(os.path.join(MG.MP, "..", "..", "perception_pipeline", "coda_maestro", ".lock"), "w"); fcntl.flock(_lk, fcntl.LOCK_EX)
    net = MG.Maestro(); net.load_state_dict(torch.load(os.path.join(a.testa, "testa.pt"), map_location="cpu"), strict=False); net.to(dev).eval()
    R = os.path.join(MA, f"morbide_{a.tag}"); NU = os.path.join(MA, "nuovi")
    rows = gruppi()
    if a.max:
        rows = rows[:a.max]
    ind = os.path.join(R, "indice.jsonl"); os.makedirs(R, exist_ok=True)
    fatti = {json.loads(l)["file"] for l in open(ind)} if os.path.exists(ind) else set()
    fx = open(os.path.join(NU, "extra.jsonl"), "a")
    print(f"{len(rows)} fotogrammi ({sum(r['gruppo'] == 'train' for r in rows)} train, {sum(r['gruppo'] == 'extra' for r in rows)} extra, "
          f"{sum(r['gruppo'] == 'nuovi' for r in rows)} nuovi), gia' fatti {len(fatti)}", flush=True)
    t0 = time.time(); n = 0
    with open(ind, "a") as fo, torch.no_grad():
        for r in rows:
            if r["file"] in fatti:
                continue
            hr = cv2.imread(r["hr"], 0)
            if hr is None:
                continue
            g = cv2.resize(hr, (MG.WI, MG.HI), interpolation=cv2.INTER_AREA)
            o = net(torch.from_numpy(g.astype(np.float32))[None, None].to(dev))
            s = F.interpolate(o, size=(HS, WS), mode="bilinear", align_corners=False)[0]
            v, i = torch.softmax(s, 0).topk(K, 0)      # probabilita' a T=1 in uint8: softmax(l/T) sulle 4 = p^(1/T) normalizzato
            sub = r["file"].split(os.sep, 1)[1][:-4]
            os.makedirs(os.path.dirname(os.path.join(R, sub)), exist_ok=True)
            np.savez_compressed(os.path.join(R, sub + ".npz"), i=i.cpu().numpy().astype(np.uint8), p=np.round(v.cpu().numpy() * 255).astype(np.uint8))
            if r["gruppo"] == "nuovi":       # etichetta dura a 512x288 come etichetta_maestro.py (incerti -> 255)
                p = torch.softmax(F.interpolate(o, size=(288, 512), mode="bilinear", align_corners=False), 1)[0]; pm, lab = p.max(0)
                lab = lab.cpu().numpy().astype(np.uint8); lab[pm.cpu().numpy() < a.soglia] = 255
                lp = os.path.join(NU, "lab", r["file"].split(os.sep, 1)[1]); os.makedirs(os.path.dirname(lp), exist_ok=True)
                cv2.imwrite(lp, lab)
                u, c = np.unique(lab[lab != 255], return_counts=True)
                fx.write(json.dumps(dict(file=r["file"], unita=r["unita"], sessione=r["sessione"], frame=r["frame"], _root=NU,
                                         sorgente=f"maestro {a.tag} (soglia {a.soglia}), fotogramma nuovo", pixel={str(int(x)): int(y) for x, y in zip(u, c)})) + "\n")
            fo.write(json.dumps(dict(file=r["file"], gruppo=r["gruppo"], sessione=r["sessione"])) + "\n")
            n += 1
            if n % 500 == 0:
                fo.flush(); fx.flush(); print(f"{n} {(time.time() - t0) / 60:.1f} min", flush=True)
                if dev.type == "mps":
                    torch.mps.empty_cache()
    fx.close()
    print(f"FINE {n} fotogrammi in {(time.time() - t0) / 60:.1f} min", flush=True)


if __name__ == "__main__":
    main()
