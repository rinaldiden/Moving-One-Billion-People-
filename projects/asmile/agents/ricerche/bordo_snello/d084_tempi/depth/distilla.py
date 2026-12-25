"""D084.2 A: distillazione della rete stereo di bordo (fine4_v3d, maestro) in uno studente piu' piccolo (studenti.py).
Perdita = (1) etichette stereo piene del set (dist_piena, dove manca dist_lontano), errore relativo come fine4_v3d (log disparita');
(2) disparita' del maestro su TUTTI i pixel (densa: insegna anche dove la stereo piena non ha etichetta), stesso errore relativo.
Stesso split (sessioni mai viste = prova), stessa valutazione (valuta di train_stereo.py) => confronto diretto col maestro.
Uso: ~/.asmile_depth_venv/bin/python distilla.py --studente S3 --epoche 30 --tag d084_S3"""
import argparse, json, math, os, random, sys, time
import numpy as np, cv2, torch, torch.nn.functional as F
from torch.utils.data import DataLoader
QUI = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, QUI)
from studenti import Studente, esporta                    # noqa: E402
import train_stereo as TS                                  # noqa: E402  (stesso modulo usato da studenti.py)
from train_stereo import AsmileStereoFine, Calib, SC, DS_DIR, RUNS  # noqa: E402

MAESTRO = os.path.expanduser("~/.asmile_seg_models/pi/runs/piccolino_stereo_fine4_v3d/migliore.pt")


class DSL(TS.DS):
    """etichetta = dist_piena, dove e' 0 si usa dist_lontano (come fine4_v3d: 'lontano': 'dist_lontano')."""
    def __getitem__(self, i):
        a, b, d = super().__getitem__(i)
        if (d == 0).any():
            p = os.path.join(DS_DIR, "dist_lontano", self.rows[i]["file"])
            if os.path.exists(p):
                z = cv2.imread(p, -1).astype(np.float32) / 1000.0
                if z.shape == tuple(d.shape):
                    dl = np.where(z > 0, self.fB * SC / np.maximum(z, 1e-3), 0).astype(np.float32)
                    d = torch.where(d > 0, d, torch.from_numpy(dl))
        return a, b, d


PESO_VICINO = 1.0; DISP_2M = None      # disparita' (px a 512) a 2 m: sopra = fascia vicina 0,5-2 m


def rel(p, d, m):
    e = F.smooth_l1_loss(torch.log(p[m].clamp(min=0.3)), torch.log(d[m].clamp(min=0.3)), beta=0.02, reduction="none") * 20
    if PESO_VICINO != 1.0:
        w = torch.where(d[m] > DISP_2M, PESO_VICINO, 1.0); return (e * w).sum() / w.sum()
    return e.mean()


def notte_finta(xa, xb, quota):
    """D084.3 (esame ruota 25/12: S3 peggio di bordo di notte a 3-10 m): per una quota del batch l'immagine dello STUDENTE diventa
    'notte' (luce x0,20-0,75 (luma ~90 -> 18-68 come le notti dell esame, p50 32-67), gamma, rumore di lettura 1,5-5 livelli + rumore di fotoni, quantizzata); il MAESTRO e le etichette
    restano sul fotogramma pulito, cosi' lo studente impara a dare la distanza del pulito dal buio."""
    n = xa.shape[0]; sel = (torch.rand(n, 1, 1, 1, device=xa.device) < quota).float()
    k = torch.empty(n, 1, 1, 1, device=xa.device).uniform_(0.2, 0.75); g = torch.empty(n, 1, 1, 1, device=xa.device).uniform_(0.9, 1.3)
    s = torch.empty(n, 1, 1, 1, device=xa.device).uniform_(1.5, 5.0)
    def sc(x, kk):
        y = 255.0 * (x / 255.0).clamp(0, 1) ** g * kk
        y = y + torch.randn_like(y) * s + torch.randn_like(y) * torch.sqrt(y.clamp(min=0) * 0.25)
        return torch.round(y).clamp(0, 255)
    kb = k * torch.empty_like(k).uniform_(0.95, 1.05)
    return sel * sc(xa, k) + (1 - sel) * xa, sel * sc(xb, kb) + (1 - sel) * xb


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--studente", default="S3"); ap.add_argument("--epoche", type=int, default=30)
    ap.add_argument("--batch", type=int, default=8); ap.add_argument("--lr", type=float, default=2e-3); ap.add_argument("--tag", required=True)
    ap.add_argument("--peso_maestro", type=float, default=1.0); ap.add_argument("--peso_vicino", type=float, default=1.0)
    ap.add_argument("--notte", type=float, default=0.0, help="D084.3: quota del batch con NOTTE FINTA solo per lo studente (maestro sul pulito)")
    ap.add_argument("--da", default=None, help="riparte dai pesi di uno studente (migliore.pt)"); ap.add_argument("--workers", type=int, default=4)
    a = ap.parse_args()
    cal = Calib.load(os.path.join(TS.ASM, "logger", "depth", "calib_asmile-001.json")); R = cal.rectify()
    n = float(np.linalg.norm(cal.T)); fB = R["focal_px"] * n / (1000.0 if n > 10 else 1.0)
    sp = json.load(open(os.path.join(os.path.dirname(TS.__file__), "split_distanza.json")))
    rows = [json.loads(l) for l in open(os.path.join(DS_DIR, "indice.jsonl"))]
    rows = [r for r in rows if os.path.exists(os.path.join(DS_DIR, "imgB", r["file"])) and os.path.exists(os.path.join(DS_DIR, "dist_piena", r["file"]))]
    tr = [r for r in rows if r["sessione"] in sp["train"]]; va = [r for r in rows if r["sessione"] in sp["val"]]; te = [r for r in rows if r["sessione"] in sp["prova"]]
    TS.DIST = "dist_piena"; TS.EGO = None
    print(f"coppie train {len(tr)} val {len(va)} prova {len(te)}", flush=True)
    dev = "mps" if torch.backends.mps.is_available() else "cpu"
    mae = AsmileStereoFine(mezza=False); mae.load_state_dict(torch.load(MAESTRO, map_location="cpu", weights_only=False)["modello"]); mae = mae.to(dev).eval()
    global PESO_VICINO, DISP_2M
    PESO_VICINO = a.peso_vicino; DISP_2M = fB * SC / 2.0
    net = Studente(a.studente)
    if a.da:
        net.load_state_dict(torch.load(a.da, map_location="cpu", weights_only=False)["modello"]); print("riparto da", a.da, flush=True)
    net = net.to(dev)
    opt = torch.optim.AdamW(net.parameters(), lr=a.lr, weight_decay=1e-4)
    dl = DataLoader(DSL(tr, fB, True, None, "dist_piena"), batch_size=a.batch, shuffle=True, num_workers=a.workers, drop_last=True, persistent_workers=True)
    tot = a.epoche * len(dl); it = 0; best = None; od = os.path.join(RUNS, f"piccolino_{a.tag}"); os.makedirs(od, exist_ok=True)
    t0 = time.time(); storia = []
    if not os.path.exists(od + "/maestro_val.json"):
        json.dump(TS.valuta(mae, va, fB, dev), open(od + "/maestro_val.json", "w"))
    print("maestro val", open(od + "/maestro_val.json").read(), flush=True)
    for ep in range(1, a.epoche + 1):
        net.train(); ls = []
        for xa, xb, d in dl:
            for g in opt.param_groups:
                g["lr"] = a.lr * 0.5 * (1 + math.cos(math.pi * it / tot))
            xa, xb, d = xa.to(dev), xb.to(dev), d.to(dev)
            with torch.no_grad():
                dm = F.interpolate(mae(xa, xb), size=d.shape[-2:], mode="bilinear", align_corners=False)[:, 0]
            if a.notte > 0:
                xa, xb = notte_finta(xa, xb, a.notte)
            u = net(xa, xb, tutte=True); m = d > 0; mm = dm > 0.3; loss = 0
            for w_, uu in zip([0.3, 1.0], u):
                p = F.interpolate(uu, size=d.shape[-2:], mode="bilinear", align_corners=False)[:, 0]
                if m.any():
                    loss = loss + w_ * rel(p, d, m)
                loss = loss + w_ * a.peso_maestro * rel(p, dm, mm)
            opt.zero_grad(); loss.backward(); opt.step(); ls.append(float(loss)); it += 1
        net.eval(); v = TS.valuta(net, va, fB, dev)
        storia.append(dict(ep=ep, loss=round(float(np.mean(ls)), 4), val=v))
        print(f"ep {ep}/{a.epoche} loss {np.mean(ls):.4f} val {json.dumps(v)} {(time.time() - t0) / 60:.1f} min", flush=True)
        if best is None or (v["errore_rel_mediano"] or 9) < best:
            best = v["errore_rel_mediano"] or 9
            torch.save(dict(modello=net.state_dict(), ep=ep, fB=fB, studente=a.studente), os.path.join(od, "migliore.pt"))
    net.load_state_dict(torch.load(os.path.join(od, "migliore.pt"), map_location="cpu", weights_only=False)["modello"]); net.eval()
    prova = TS.valuta(net, te, fB, dev); prova_m = TS.valuta(mae, te, fB, dev)
    json.dump(dict(storia=storia, prova=prova, prova_maestro=prova_m, studente=a.studente, n_train=len(tr), minuti=round((time.time() - t0) / 60, 1)),
              open(os.path.join(od, "risultati.json"), "w"), indent=1)
    print("PROVA studente", json.dumps(prova), "\nPROVA maestro ", json.dumps(prova_m), flush=True)
    out = os.path.expanduser(f"~/.asmile_seg_models/pi/d084/stereo_new_{a.tag}.onnx"); esporta(net.cpu(), out); print("ONNX", out, flush=True)


if __name__ == "__main__":
    main()
