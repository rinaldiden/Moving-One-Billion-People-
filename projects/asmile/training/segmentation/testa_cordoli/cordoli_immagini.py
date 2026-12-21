#!/usr/bin/env python3
"""cordoli_immagini.py — immagini del PARCHETTO (21/12, banco fisso, mai in allenamento): per ogni fotogramma 4 riquadri
  1) cordolo VERO (rosso = confermato dalla stereo, giallino = incerto/ignorato)  2) maestro grezzo (sfondo 'cordolo')
  3) Asmile in uso (classe 46)  4) testa cordoli (p > soglia).
Le immagini sono piccole (512x288 ridotte) e senza persone riconoscibili: tenute in testa_cordoli/immagini/ per il rapporto.
Uso: cordoli_immagini.py <onnx con cordolo_p> <soglia> f1 f2 ... | sessione:f ..."""
import sys, os, numpy as np, cv2, onnxruntime as ort
QUI = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, QUI)
import cordoli_testa as T
s = ort.InferenceSession(sys.argv[1]); so = float(sys.argv[2])
for arg in sys.argv[3:]:
    sess, fr = arg.split(":") if ":" in arg else ("session_20261221_100308", arg)
    z = np.load(f"{T.CACHE}{sess}/f{int(fr):06d}.npz")
    lab = cv2.imread(f"{T.BASE}lab/{sess}/f{int(fr):06d}.png", 0)
    tv = float(z["t_video"]); parco = sess == T.PARCO[0] and T.PARCO[1] <= tv <= T.PARCO[2]
    o = s.run(None, {"gray": z["rif"].astype(np.float32)[None, None]}); p = o[1][0, 0]
    rif = cv2.cvtColor(z["rif"], cv2.COLOR_GRAY2BGR); out = []
    for nome, m in (("vero (stereo)", lab == 1), ("maestro", z["m2f"] == 3), ("Asmile in uso", o[0].reshape(288, 512) == 46), (f"testa p>{so}", p > so)):
        a = rif.copy()
        if nome.startswith("vero"):
            a[lab == 255] = (a[lab == 255] * 0.6 + np.array([0, 90, 90])).astype(np.uint8)
        a[m] = (0, 0, 255)
        cv2.putText(a, nome, (6, 20), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 255, 255), 2)
        out.append(a)
    img = np.vstack([np.hstack(out[:2]), np.hstack(out[2:])])
    nome = (f"parchetto 21/12 t={tv:.0f} s (esame)" if parco else f"{sess[8:]} t={tv:.0f} s (allenamento)")
    cv2.putText(img, nome, (6, 280), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 255, 0), 2)
    cv2.imwrite(os.path.join(QUI, "immagini", (f"g2_parco_t{tv:.0f}.jpg" if parco else f"g2_{sess[8:]}_t{tv:.0f}.jpg")), cv2.resize(img, None, fx=0.6, fy=0.6), [cv2.IMWRITE_JPEG_QUALITY, 70])
    print("scritta", fr)
