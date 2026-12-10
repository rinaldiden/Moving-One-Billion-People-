#!/usr/bin/env python3
"""valuta_vero.py — asmile-bordo-snello 10/12: IoU per macro di uno o piu' studenti (stessa rete di c1) sul test FISSO e sul test
VERO con le etichette SAM 3 allineate alle correzioni di Daniele (lab_allineate, le stesse del confronto maestro/c1 di P16), a
fianco di c1. Opzione --onnx: valuta anche l'int8 finale (con coda nhwc_rs l'uscita e' gia' l'argmax 512x288).
Uso: valuta_vero.py <run_dir>[,...] [--onnx f1.onnx,f2.onnx] [--out file.json]"""
import argparse, json, os, sys
import numpy as np, cv2, torch, torch.nn.functional as F

QUI = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, QUI)
_argv = sys.argv; sys.argv = sys.argv[:1]
import maestro_grande as MG  # noqa: E402
sys.argv = _argv
import reti  # noqa: E402


def iou(I, U):
    ok = U > 0; v = I / np.maximum(U, 1)
    return dict(media=round(float(v[ok].mean()), 3), macro={MG.MACRO[m]: round(float(v[m]), 3) for m in range(len(MG.MACRO)) if ok[m]})


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("runs"); ap.add_argument("--onnx", default=""); ap.add_argument("--out", default="")
    ap.add_argument("--device", default="mps"); a = ap.parse_args()
    dev = torch.device(a.device if (a.device != "mps" or torch.backends.mps.is_available()) else "cpu")
    modelli = {"c1": MG.C1}
    for r in a.runs.split(","):
        modelli[os.path.basename(r.rstrip("/"))] = os.path.join(r, "migliore.pt")
    nets = {}
    for k, p in modelli.items():
        ck = torch.load(p, map_location="cpu", weights_only=False); n = reti.RETI[ck["rete"]](61); n.load_state_dict(ck["modello"]); nets[k] = n.to(dev).eval()
    sess = {}
    if a.onnx:
        import onnxruntime as ort
        for p in a.onnx.split(","):
            sess[os.path.basename(p)] = ort.InferenceSession(p, providers=["CPUExecutionProvider"])
    rows = MG.indice(); out = {}
    for ins in ("fisso", "vero"):
        rr = [r for r in rows if r["insieme"] == ins]
        I = {k: np.zeros(len(MG.MACRO)) for k in list(nets) + list(sess)}; U = {k: np.zeros(len(MG.MACRO)) for k in I}
        for r in rr:
            gl = cv2.resize(MG.etichetta(r), (512, 288), interpolation=cv2.INTER_NEAREST); v = gl != 255
            g = cv2.resize(cv2.imread(r["hr"], 0), (512, 288), interpolation=cv2.INTER_AREA).astype(np.float32)
            pred = {}
            with torch.no_grad():
                x = torch.from_numpy(g)[None, None].to(dev)
                for k, n in nets.items():
                    o = n(x); o = o[0] if isinstance(o, (list, tuple)) else o
                    pred[k] = F.interpolate(o, size=(288, 512), mode="bilinear", align_corners=False).argmax(1)[0].cpu().numpy()
            for k, s in sess.items():
                i0 = s.get_inputs()[0]
                y = s.run(None, {i0.name: g[None, None].astype(np.float32)})[0]
                y = np.asarray(y); y = y.reshape(y.shape[-2:]) if y.ndim > 2 and y.shape[1] != 61 else (y[0].argmax(0) if y.ndim == 4 else y)
                pred[k] = y.astype(np.int64)
            gt = MG.MID[gl[v]]
            for k, y in pred.items():
                pm = MG.MID[y[v]]
                for m in range(len(MG.MACRO)):
                    I[k][m] += np.sum((pm == m) & (gt == m)); U[k][m] += np.sum((pm == m) | (gt == m))
        out[ins] = {k: iou(I[k], U[k]) for k in I}; out[ins]["n"] = len(rr)
    print(json.dumps(out, indent=1))
    if a.out:
        json.dump(out, open(a.out, "w"), indent=1)


if __name__ == "__main__":
    main()
