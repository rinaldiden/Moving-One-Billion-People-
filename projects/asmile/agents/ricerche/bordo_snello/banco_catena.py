# banco_catena.py (asmile-bordo-snello 14/12): sola lettura sul Pi, modelli letti da /data/asmile/modelli, niente camere/servizi.
import os, sys, time, threading, subprocess, json
import numpy as np, onnxruntime as ort
M = "/data/asmile/modelli/"
D = M + "asmile_piccolino_stereo_fine4_v3d.onnx"; S = M + "asmile_seg_ddrnet23slim_r4_512x288_61cl_s4m_s0_int8_nhwc_rs.onnx"
x = (np.random.RandomState(0).rand(1, 1, 288, 512) * 255).astype(np.float32)
def occupato():
    r = subprocess.run("pgrep -f '[-]m asmile|[d]ual_cam|[r]picam'", shell=True, capture_output=True)
    return r.returncode == 0
def mk(p, th):
    so = ort.SessionOptions(); so.intra_op_num_threads = th; so.inter_op_num_threads = 1
    so.add_session_config_entry("session.intra_op.allow_spinning", "0")
    s = ort.InferenceSession(p, so, providers=["CPUExecutionProvider"]); return s, {i.name: x for i in s.get_inputs()}
def giro(nome, p, th, core, n, out, stop):
    os.sched_setaffinity(0, set(core)); s, ins = mk(p, th)
    for _ in range(3): s.run(None, ins)
    t = []
    while len(t) < n and not stop.is_set():
        a = time.perf_counter(); s.run(None, ins); t.append((time.perf_counter() - a) * 1000)
    out[nome] = t
def q(t):
    t = np.array(t); return dict(n=len(t), p50=round(float(np.percentile(t, 50)), 1), p99=round(float(np.percentile(t, 99)), 1),
                                 p999=round(float(np.percentile(t, 99.9)), 1), max=round(float(t.max()), 1))
R = {}
prove = [("depth_2t_c23_sola", [("depth", D, 2, [2, 3])]), ("seg_1t_c1_sola", [("seg", S, 1, [1])]),
         ("come_bordo_depth2t_c23+seg1t_c1", [("depth", D, 2, [2, 3]), ("seg", S, 1, [1])]),
         ("depth_3t_c123_sola", [("depth", D, 3, [1, 2, 3])]), ("seg_2t_c23_sola", [("seg", S, 2, [2, 3])]),
         ("depth2t_c23+seg1t_c0", [("depth", D, 2, [2, 3]), ("seg", S, 1, [0])])]
for nome, job in prove:
    if occupato():
        R["FERMATO"] = "Asmile/camere partiti: banco interrotto"; break
    out = {}; stop = threading.Event()
    th = [threading.Thread(target=giro, args=(j[0], j[1], j[2], j[3], 150, out, stop)) for j in job]
    [t.start() for t in th]; [t.join() for t in th]
    R[nome] = {k: q(v) for k, v in out.items()}
    R[nome]["temp"] = open("/sys/class/thermal/thermal_zone0/temp").read().strip()
    print(nome, json.dumps(R[nome]), flush=True)
json.dump(R, open("/tmp/bordo_snello_banco_catena.json", "w"), indent=1)
