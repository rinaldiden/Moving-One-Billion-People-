#!/usr/bin/env python3
"""quantizza.py — prove di quantizzazione INT8 del modello Pi (03/12): quanto perde l'int8 e come ridurre la perdita.

03/12 14:15: la prima versione (1000 ritagli, calibrazione onnxruntime che tiene in RAM le uscite di TUTTI i nodi) ha fatto
crescere lo swap di 15 GB in 3 minuti e portato il disco a 0 GB (stessa condizione del kernel panic del mattino): fermata.
Da qui LIMITI DURI:
  - pochi ritagli (--n, default 100, massimo 200) passati a lotti piccoli (CalibMaxIntermediateOutputs = 2);
  - niente calibrazione a Percentile/Entropia (istogrammi su tutti i nodi = troppa RAM);
  - GUARDIANO: un thread controlla ogni 0,5 s la memoria del processo (RSS, --max-gb, default 3) , la memoria libera del Mac
    (sotto 20% -> stop) e il disco libero (sotto 8 GB -> stop) e chiude il processo SUBITO (os._exit) se si sfora.
Da un ONNX fp32 (esporta.py) fa varianti int8 statiche (QDQ, pesi per canale come esporta.py) in <out>/<nome>_<var>_int8.onnx;
si misurano poi con valuta_onnx.py (accordo pixel col fp32, IoU e bordi per classe).
Varianti:
  base     come esporta.py: ritagli di train a caso (anche logger02), MinMax          (~ l'int8 di round2, che ne usava 300)
  r001     solo ritagli VERI di #001 (train), stratificati per luminosita', MinMax
  esclusi  come r001 + nodi sensibili in float: prima conv (ingresso grigio), testa finale (conv1, conv2), rifinitura rif_*
Uso (UNA variante per volta, e solo con MPS e RAM liberi):
  quantizza.py <fp32.onnx> <out_dir> <variante> [--n 100] [--max-gb 3]
"""
import argparse, json, os, random, shutil, sys, threading, time
import numpy as np, cv2

HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import train as T  # noqa: E402

VARIANTI = ["base", "r001", "esclusi"]


def guardiano(max_gb, min_libera=20, min_disco_gb=8):
    import psutil, subprocess
    pr = psutil.Process()

    def giro():
        k = 0
        while True:
            rss = pr.memory_info().rss / 1e9
            disco = shutil.disk_usage("/System/Volumes/Data").free / 1e9
            libera = 100.0
            if k % 10 == 0:                         # memory_pressure costa: ogni 5 s
                try:
                    o = subprocess.run(["memory_pressure"], capture_output=True, text=True, timeout=5).stdout
                    libera = float(o.rsplit("free percentage:", 1)[1].split("%")[0])
                except Exception:
                    pass
            if rss > max_gb or disco < min_disco_gb or libera < min_libera:
                print(f"GUARDIANO: stop (RSS {rss:.1f} GB, disco libero {disco:.1f} GB, memoria libera {libera:.0f}%)", flush=True)
                os._exit(3)
            k += 1; time.sleep(0.5)
    threading.Thread(target=giro, daemon=True).start()


def leggi(r, w=512, h=288):
    img = cv2.imread(os.path.join(T.D, r["file"]), 0)
    if img.shape[1] != w or img.shape[0] != h:
        img = cv2.resize(img, (w, h), interpolation=cv2.INTER_AREA)
    return img.astype(np.float32)[None, None]


def righe_train():
    _, rows = T.carica_indice(0.05)
    sp = json.load(open(T.SPLIT)); esc = set(sp.get("escluse", []))
    return [r for r in rows if r["sessione"] not in sp["prova"] and r["sessione"] not in sp["val"] and r["sessione"] not in esc]


def scelta(tr, variante, n):
    if variante == "base":
        tr = list(tr); random.Random(3).shuffle(tr); return tr[:n]
    r1 = sorted([r for r in tr if r["unita"] == "asmile-001"], key=lambda r: r["file"])
    lum = np.array([float(cv2.imread(os.path.join(T.D, r["file"]), 0).mean()) for r in r1])
    o = np.argsort(lum)
    return [r1[i] for i in o[np.linspace(0, len(o) - 1, min(n, len(o))).astype(int)]]


def sensibili(path):
    import onnx
    nodi = [nd.name for nd in onnx.load(path).graph.node if nd.op_type == "Conv"]
    return [nodi[0]] + [x for x in nodi if "/final_layer/" in x or "/rif_" in x]


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("fp32"); ap.add_argument("out"); ap.add_argument("variante", choices=VARIANTI)
    ap.add_argument("--n", type=int, default=100); ap.add_argument("--max-gb", type=float, default=3.0)
    a = ap.parse_args()
    n = min(a.n, 200)
    if n % 2 == 0:
        n -= 1                                     # ORT 1.21: errore se l'ultimo lotto di calibrazione resta vuoto
    guardiano(a.max_gb)
    from onnxruntime.quantization import quantize_static, CalibrationDataReader, QuantType, QuantFormat, CalibrationMethod
    from onnxruntime.quantization.shape_inference import quant_pre_process
    os.makedirs(a.out, exist_ok=True)
    nome = os.path.basename(a.fp32).replace("_fp32.onnx", "")
    pre = os.path.join(a.out, nome + "_pre.onnx")
    quant_pre_process(a.fp32, pre, skip_symbolic_shape=True)
    rows = scelta(righe_train(), a.variante, n)

    class R(CalibrationDataReader):
        def __init__(self):
            self.k = 0

        def get_next(self):
            if self.k >= len(rows):
                return None
            self.k += 1
            return {"gray": leggi(rows[self.k - 1])}
    esc = sensibili(pre) if a.variante == "esclusi" else []
    out = os.path.join(a.out, f"{nome}_{a.variante}_int8.onnx")
    try:
        quantize_static(pre, out, R(), quant_format=QuantFormat.QDQ, per_channel=True, activation_type=QuantType.QUInt8,
                        weight_type=QuantType.QInt8, calibrate_method=CalibrationMethod.MinMax, nodes_to_exclude=esc,
                        extra_options={"CalibMaxIntermediateOutputs": 2},
                        op_types_to_quantize=["Conv", "Add", "Mul", "AveragePool", "GlobalAveragePool", "Concat"])
    finally:
        if os.path.exists(pre):
            os.remove(pre)
    rep = dict(file=out, n_calib=len(rows), unita=sorted({r["unita"] for r in rows}), metodo="MinMax", esclusi=esc)
    json.dump(rep, open(out.replace(".onnx", ".json"), "w"), indent=1)
    print(a.variante, "->", out, len(rows), "ritagli", flush=True)


if __name__ == "__main__":
    main()
