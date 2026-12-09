#!/usr/bin/env python3
"""banco_pi.py — asmile-bordo-snello, 09/12. Banco ms SUL Pi 5 in SOLA LETTURA (lanciato da banco_pi.sh).

Gira con il venv gia' presente /data/seg/venv (solo lettura, non installa niente), i modelli copiati in /tmp/bordo_snello,
a bassa priorita' (nice 19) sui core 2,3. Non tocca servizi, config, freno, sterzo ne' il modello in uso.
Per ogni modello e per ogni impostazione (thread 1/2, spinning on/off) misura p50/p95/p99 a regime a blocchi alterni,
temperatura e throttling a inizio/fine. GUARDIA a ogni blocco (v2, asmile-bordo-misura 09/12): se #001 comincia a registrare
([d]ual_cam_recorder), se la temperatura supera 75 C o se throttled != 0x0 si ferma subito e salva quello che ha.
Catena: stereo (2 thread) e segmentazione (1 thread) misurate SEPARATE sugli stessi fotogrammi (a bordo girano su core diversi:
non si sommano).
Uso (sul Pi): /data/seg/venv/bin/python banco_pi.py /tmp/bordo_snello [secondi_per_blocco=20]"""
import glob, json, os, subprocess, sys, time
import numpy as np, onnxruntime as ort

D = sys.argv[1]; SEC = float(sys.argv[2]) if len(sys.argv) > 2 else 20.0
X = np.load(os.path.join(D, "fotogrammi_32.npy"))
mods = sorted(glob.glob(os.path.join(D, "[0-9]*.onnx")))     # st_*.onnx = stereo, misurato a parte nella catena


def stato():
    def f(*a):
        try:
            return subprocess.run(["vcgencmd", *a], capture_output=True, text=True).stdout.strip().split("=")[-1]
        except Exception:
            return "?"
    if not os.path.exists("/proc/loadavg"):
        return dict(temp=f("measure_temp"), throttled="?", load=os.getloadavg())
    return dict(temp=f("measure_temp"), throttled=f("get_throttled"), load=open("/proc/loadavg").read().split()[:3])


def guardia(dove):
    st = stato(); motivo = None
    if subprocess.run(["pgrep", "-f", "[d]ual_cam_recorder"], capture_output=True).returncode == 0:
        motivo = "#001 registra (registratore camere)"
    try:
        if float(str(st["temp"]).replace("'C", "")) > 75:
            motivo = f"temperatura {st['temp']}"
    except ValueError:
        pass
    try:                                    # solo i bit CORRENTI (& 0xF); gli storici (16-19) sono solo un avviso
        th = int(str(st["throttled"]), 16)
        if th & 0xF:
            motivo = f"throttled ADESSO {st['throttled']}"
        elif th & 0xF0000:
            res.setdefault("avvisi", []).append(f"{dove}: throttling avvenuto dall'avvio {st['throttled']}")
    except ValueError:
        pass
    if motivo:
        res["fermato"] = dict(dove=dove, motivo=motivo, stato=st)
        json.dump(res, open(os.path.join(D, "risultati_banco_pi.json"), "w"), indent=1)
        print("FERMATO", dove, motivo, flush=True); sys.exit(4)
    return st


IMPOST = [dict(thr=2, spin=1), dict(thr=2, spin=0), dict(thr=1, spin=0)]   # core 2,3: 3 thread non ha senso
res = dict(data=time.strftime("%Y-%m-%d %H:%M"), ort=ort.__version__, providers=ort.get_available_providers(), inizio=stato(), misure={})
richiesta = [l.strip() for l in open(os.path.join(D, "requisiti_venv_seg.txt")) if l.startswith("onnxruntime==")] if os.path.exists(os.path.join(D, "requisiti_venv_seg.txt")) else []
res["ort_richiesta"] = richiesta[0] if richiesta else None
print(f"onnxruntime sul Pi: {ort.__version__}   richiesta dal repo: {res['ort_richiesta']}"
      + ("   (DIVERSA: non si cambia il venv da soli, decide Daniele)" if richiesta and richiesta[0].split("==")[1] != ort.__version__ else ""), flush=True)
print(json.dumps(res), flush=True)

# CONFRONTO DELLE USCITE SUL Pi (asmile-bordo-misura 09/12, prima del deploy): ogni variante 10_* contro il modello in uso
# (00_*) sugli STESSI fotogrammi, sullo stesso Pi; per nhwc_rs deve dare 0 pixel diversi. In piu': in uso sul Pi contro in uso
# sul Mac (mac_in_uso.npy), per vedere se la versione di ORT/i kernel ARM cambiano l'uscita.
XC = np.load(os.path.join(D, "fotogrammi_conf.npy")) if os.path.exists(os.path.join(D, "fotogrammi_conf.npy")) else X
iu = [m for m in mods if os.path.basename(m).startswith("00_")]
if iu:
    def uscite(p):
        so = ort.SessionOptions(); so.intra_op_num_threads = 2; s = ort.InferenceSession(p, so, providers=["CPUExecutionProvider"])
        nm = s.get_inputs()[0].name
        return np.stack([s.run(None, {nm: x[None, None].astype(np.float32)})[0][0] for x in XC])
    ref = uscite(iu[0]); res["confronto_uscite"] = {"fotogrammi": int(len(XC))}
    if os.path.exists(os.path.join(D, "mac_in_uso.npy")):
        mac = np.load(os.path.join(D, "mac_in_uso.npy"))
        res["confronto_uscite"]["in_uso_Pi_vs_Mac_pixel_diversi"] = int((mac != ref).sum())
    for m in [m for m in mods if os.path.basename(m).startswith("10_")]:
        y = uscite(m)
        if y.shape != ref.shape:
            res["confronto_uscite"][os.path.basename(m)] = f"forma diversa {y.shape}"; continue
        res["confronto_uscite"][os.path.basename(m)] = dict(pixel_diversi=int((y != ref).sum()), accordo=round(float((y == ref).mean()), 6))
    print("CONFRONTO USCITE", json.dumps(res["confronto_uscite"]), flush=True)
    nh = [v for k, v in res["confronto_uscite"].items() if "nhwc" in k]
    if nh and isinstance(nh[0], dict):
        print("nhwc_rs contro in uso SUL Pi:", "0 pixel diversi: OK" if nh[0]["pixel_diversi"] == 0 else f"{nh[0]['pixel_diversi']} pixel diversi: NON identico", flush=True)
for imp in IMPOST:
    S = {}
    for m in mods:
        so = ort.SessionOptions(); so.intra_op_num_threads = imp["thr"]; so.inter_op_num_threads = 1
        so.add_session_config_entry("session.intra_op.allow_spinning", str(imp["spin"]))
        S[os.path.basename(m)] = ort.InferenceSession(m, so, providers=["CPUExecutionProvider"])
    T = {k: [] for k in S}
    for k, s in S.items():                              # riscaldamento
        nm = s.get_inputs()[0].name
        for i in range(5):
            s.run(None, {nm: X[i][None, None].astype(np.float32)})
    ks = list(S)
    for giro in range(2):                               # due blocchi alterni per modello
        for k in (ks if giro == 0 else ks[::-1]):
            guardia(f"{imp} {k}")
            s = S[k]; nm = s.get_inputs()[0].name; t0 = time.time(); i = 0
            while time.time() - t0 < SEC / 2:
                inp = {nm: X[i % len(X)][None, None].astype(np.float32)}
                a = time.perf_counter(); s.run(None, inp); T[k].append((time.perf_counter() - a) * 1000); i += 1
    tag = f"thr{imp['thr']}_spin{imp['spin']}"
    res["misure"][tag] = {k: dict(n=len(t), p50=round(float(np.percentile(t, 50)), 1), p95=round(float(np.percentile(t, 95)), 1),
                                  p99=round(float(np.percentile(t, 99)), 1)) for k, t in T.items()}
    print(tag, json.dumps(res["misure"][tag]), stato(), flush=True)
# CATENA VISIONE (come a bordo, config/asmile_001.json: stereo 2 thread, segmentazione 1 thread): per ogni coppia stereo +
# segmentazione in sequenza, per la segmentazione in uso e per le varianti 1x (00_, 10_). Senza spinning, come depth.py.
st = sorted(glob.glob(os.path.join(D, "st_*.onnx")))
if st:
    def sess(p, thr):
        so = ort.SessionOptions(); so.intra_op_num_threads = thr; so.inter_op_num_threads = 1
        so.add_session_config_entry("session.intra_op.allow_spinning", "0")
        return ort.InferenceSession(p, so, providers=["CPUExecutionProvider"])
    sst = sess(st[0], 2); ni = [i.name for i in sst.get_inputs()]
    res["catena"] = {}
    for m in [m for m in mods if os.path.basename(m)[:2] in ("00", "10")]:
        guardia(f"catena {os.path.basename(m)}")
        sg = sess(m, 1); nm = sg.get_inputs()[0].name; Ts, Tg = [], []; t0 = time.time(); i = 0
        while time.time() - t0 < SEC:
            a = time.perf_counter(); sst.run(None, {ni[0]: X[i % len(X)][None, None].astype(np.float32), ni[1]: X[(i + 1) % len(X)][None, None].astype(np.float32)})
            b = time.perf_counter(); sg.run(None, {nm: X[i % len(X)][None, None].astype(np.float32)}); c = time.perf_counter()
            Ts.append((b - a) * 1000); Tg.append((c - b) * 1000); i += 1
        pc = lambda t: dict(p50=round(float(np.percentile(t, 50)), 1), p95=round(float(np.percentile(t, 95)), 1), p99=round(float(np.percentile(t, 99)), 1))
        res["catena"][os.path.basename(m)] = dict(stereo_2thread=pc(Ts), seg_1thread=pc(Tg), n=len(Tg))
        print("catena", os.path.basename(m), json.dumps(res["catena"][os.path.basename(m)]), flush=True)
res["fine"] = stato()
json.dump(res, open(os.path.join(D, "risultati_banco_pi.json"), "w"), indent=1)
print("FINE", json.dumps(res["fine"]))
