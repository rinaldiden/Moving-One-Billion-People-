#!/usr/bin/env python3
"""rigioca_maestro.py — asmile-bordo-snello 09/12: le classi del MAESTRO GRANDE (maestro_grande.py) sugli stessi fotogrammi della
catena di bordo di un giro, per i test A (persona sulle strisce) e B (fari non persona) e il rigioco con le regole come sono.
Come rigioca_copia_seg.py (stessi fotogrammi in moto, stessa stereo Z/Zlr di ricca_<sess>.npz, stesso ritaglio centrato
piccolino.oggetti.CROP sul destro rettificato), ma il maestro riceve il ritaglio a risoluzione PIENA (1148x644) e le sue classi
tornano a 512x288 (logit bilineari -> argmax), cosi' la catena le legge come quelle di Asmile.
Solo Mac (il maestro e' 88 M di parametri: non e' per il Pi). Lavoro pesante (MPS). Uscita ricca_<sess>_<tag>.npz.
Uso: rigioca_maestro.py <sessione> --testa ~/.asmile_seg_models/pi/bordo_snello/maestro/M2 --tag snM2"""
import argparse, os, sys, time
import numpy as np, torch, torch.nn.functional as F

QUI = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, QUI)
VIRT = os.path.normpath(os.path.join(QUI, "../../../training/virtuale")); sys.path.insert(0, VIRT)
_argv = sys.argv; sys.argv = sys.argv[:1]
import rigioca_corridoio_v5 as V5  # noqa: E402
import maestro_grande as MG  # noqa: E402
sys.argv = _argv


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("sessione"); ap.add_argument("--testa", required=True); ap.add_argument("--tag", required=True)
    ap.add_argument("--device", default="mps")
    a = ap.parse_args()
    import cv2
    import maestro_video as M
    from stereo_common import Calib
    from piccolino.oggetti import CROP
    dev = torch.device(a.device if (a.device != "mps" or torch.backends.mps.is_available()) else "cpu")
    net = MG.Maestro(); net.load_state_dict(torch.load(os.path.join(a.testa, "testa.pt"), map_location="cpu"), strict=False); net.to(dev).eval()
    sess = a.sessione; t0 = time.time()
    testa, fot, *_ = V5.leggi(sess)
    R0 = dict(np.load(os.path.join(V5.RUN, f"ricca_{sess}.npz")))
    sd = os.path.join(V5.ASM, "asmile-loggers", "asmile-001", sess)
    voglio = {r["frame"]: n for n, r in enumerate(fot)}
    CL = np.zeros_like(R0["classi"])
    cal = Calib.load(os.path.join(V5.ASM, testa["calib"])); R = cal.rectify()
    cw, ch, y0 = CROP; x0 = (1280 - cw) // 2
    gR = M.gray_frames(sd + "_right.h264")
    with torch.no_grad():
        for i, g in enumerate(gR):
            if i > max(voglio):
                break
            if i not in voglio:
                continue
            rect = cv2.remap(g, R["m1x"], R["m1y"], cv2.INTER_LINEAR)
            hr = cv2.resize(rect[y0:y0 + ch, x0:x0 + cw], (MG.WI, MG.HI), interpolation=cv2.INTER_AREA)
            o = net(torch.from_numpy(hr.astype(np.float32))[None, None].to(dev))
            CL[voglio[i]] = F.interpolate(o, size=(288, 512), mode="bilinear", align_corners=False).argmax(1)[0].cpu().numpy().astype(np.uint8)
    gR.close()
    acc = float((CL == R0["classi"]).mean()); R0["classi"] = CL
    out = os.path.join(V5.RUN, f"ricca_{sess}_{a.tag}.npz"); np.savez_compressed(out, **R0)
    print(f"{sess}: {out}  accordo pixel con la catena di bordo (c1) {acc:.4f}  in {(time.time() - t0) / 60:.1f} min", flush=True)


if __name__ == "__main__":
    main()
