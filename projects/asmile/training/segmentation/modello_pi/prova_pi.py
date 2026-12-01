"""prova_pi.py — gira SUL Pi (lanciato da prova_pi.sh): velocita' del modello a regime su 200 fotogrammi veri di prova,
temperatura e throttling ogni 15 s, accordo pixel coi risultati del Mac (stesso ONNX). Non tocca freno, sterzo ne' servizi.
Uso (sul Pi): /data/seg/venv/bin/python prova_pi.py <modello.onnx> <thread> <secondi>"""
import os, sys, time, subprocess, json, numpy as np, onnxruntime as ort
mod, thr, durata = sys.argv[1], int(sys.argv[2]), float(sys.argv[3]); q = os.path.basename(mod)[:-5]
D = "/data/seg"
X = np.load(f"{D}/fotogrammi_200.npy"); M = np.load(f"{D}/mac_{q}.npy")   # uscite del Mac per QUESTO modello
so = ort.SessionOptions(); so.intra_op_num_threads = thr; so.inter_op_num_threads = 1
s = ort.InferenceSession(mod, so, providers=["CPUExecutionProvider"])
nm = s.get_inputs()[0].name
def temp():
    t = subprocess.run(["vcgencmd", "measure_temp"], capture_output=True, text=True).stdout.strip().split("=")[-1]
    th = subprocess.run(["vcgencmd", "get_throttled"], capture_output=True, text=True).stdout.strip().split("=")[-1]
    return t, th
acc = []
for i, x in enumerate(X):   # accordo coi risultati del Mac
    y = s.run(None, {nm: x[None, None].astype(np.float32)})[0][0]
    acc.append(float((y == M[i]).mean()))
t0 = time.time(); ms = []; i = 0; t_ult = t0; righe = []
while time.time() - t0 < durata:
    a = time.perf_counter(); s.run(None, {nm: X[i % 200][None, None].astype(np.float32)}); ms.append((time.perf_counter() - a) * 1000); i += 1
    if time.time() - t_ult > 15:
        t_ult = time.time(); tt, th = temp(); righe.append((round(time.time() - t0), tt, th, round(float(np.median(ms[-50:])), 1)))
        print("  %4ds  %s  throttled=%s  %.1f ms" % righe[-1], flush=True)
ms = np.array(ms); tt, th = temp()
print(json.dumps(dict(modello=q, thread=thr, secondi=durata, n=len(ms), ms_p50=round(float(np.percentile(ms, 50)), 1), ms_p95=round(float(np.percentile(ms, 95)), 1),
                      fps=round(1000 / float(np.percentile(ms, 50)), 1), accordo_mac=round(float(np.mean(acc)), 5), temp_fine=tt, throttled=th)))
