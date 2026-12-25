"""D084.2 A+C: PERCHE' la depth ci mette tanto sul Pi e quali leve la abbassano. SOLA LETTURA su #001: niente camere, niente
servizi, file solo in /tmp/d084 (tmpfs). Si ferma da solo (e uccide gli ffmpeg) se parte Asmile/rpicam, compare
/run/asmile_master_on, o c'e' il deploy v1.2.21 (vai.log toccato negli ultimi 15 min o processo deploy_v1221): vincolo del capo.
Fasi:
  prof  : profilo per pezzo della rete di bordo (onnxruntime enable_profiling) in 4 condizioni: vuoto / solo video / solo seg / video+seg
  leve  : ms (p50/p99) di ogni variante coi pesi di bordo in quelle condizioni
  video : alternative di codifica video (ffmpeg = stesso libx264 di picamera2) con seg accesa: ms della depth e CPU dell'encoder
Depth come a bordo: 2 thread sui core 2-3, una inferenza per fotogramma (15 Hz); seg come a bordo: 1 thread, core 1, 3 Hz, nice 10.
Uso: /data/seg/venv/bin/python banco_depth_c.py --fase prof|leve|video --secondi 12 --rip 1   -> /tmp/d084/c_<fase>_rip<N>.json"""
import argparse, collections, json, os, subprocess, sys, threading, time
import numpy as np
import onnxruntime as ort

D = "/tmp/d084/"; M = D + "m/"
SEG = "/data/asmile/modelli/asmile_seg_ddrnet23slim_r4_512x288_61cl_s4m_s0_int8_nhwc_rs.onnx"
BORDO = "/data/asmile/modelli/asmile_piccolino_stereo_fine4_v3d_veloce.onnx"
MASTER_ON = "/run/asmile_master_on"; DEPLOY_LOG = "/home/asmile/deploy_v1221/vai.log"
STOP = threading.Event(); CARICO = []


def deploy_in_corso():
    if os.path.exists(DEPLOY_LOG) and time.time() - os.path.getmtime(DEPLOY_LOG) < 15 * 60:
        return True
    import glob as _g
    if _g.glob("/home/asmile/deploy_v1222*"):                  # capo 25/12 09:28: il deploy nuovo puo' avere un altro nome
        return True
    return subprocess.run("pgrep -f '[d]eploy_v122'", shell=True, capture_output=True).returncode == 0


def occupato():
    if os.path.exists(MASTER_ON) or deploy_in_corso():
        return True
    return subprocess.run("pgrep -f '[a]utonomous/asmile|[-]m asmile|[r]picam|[d]ual_cam'", shell=True, capture_output=True).returncode == 0


def ferma_carico():
    for p in CARICO:
        p.kill()
    CARICO.clear(); subprocess.run(["pkill", "-f", "moto_(left|right)"], capture_output=True)


def vigile():
    while not STOP.is_set():
        if occupato():
            STOP.set(); ferma_carico(); print(json.dumps({"FERMATO": "Asmile, camere, master ON o deploy v1.2.21"}), flush=True); os._exit(3)
        time.sleep(0.2)


C = np.load(D + "coppie10.npz"); PA, PB = C["a"].astype(np.float32), C["b"].astype(np.float32)


def sess(p, th, prof=False, tutte=False, opt=None, spin=False):
    so = ort.SessionOptions(); so.intra_op_num_threads = th; so.inter_op_num_threads = 1
    so.add_session_config_entry("session.intra_op.allow_spinning", "1" if spin else "0")
    if prof:
        so.enable_profiling = True; so.profile_file_prefix = D + "prof"
    if opt:
        so.graph_optimization_level = opt
    dis = [] if tutte or "seg" in p else ["ConvAddActivationFusion"]
    return ort.InferenceSession(p, so, providers=["CPUExecutionProvider"], disabled_optimizers=dis)


# ---- carico video: 2 ffmpeg (una per camera), ognuno sul suo core come le camere (0 e 1)
def video(spec):
    """spec: lista di (larghezza, altezza, fps, codec, preset[, grigio]) per camera; [] = niente video.
    Sorgente = 8 s VERI in moto del giro 24/12 17:26 (camera sinistra e destra, YUV grezzo in /tmp/d084, in loop): la codifica in
    moto costa piu' del quadro di prova testsrc2. Encoder = libx264 come LibavH264Encoder di picamera2 (5 Mbit/s, chiave ogni 15)."""
    ferma_carico()
    for i, x in enumerate(spec):
        w, h, fps, cod, pre = x[:5]; grigio = len(x) > 5 and x[5]
        src = D + ("moto_%s%s.yuv" % (("left", "right")[i % 2], "" if w == 1280 else "_640"))
        if cod == "h264":
            enc = ["-c:v", "libx264", "-preset", pre, "-tune", "zerolatency", "-b:v", "5M", "-g", str(int(fps)), "-pix_fmt", "gray" if grigio else "yuv420p"]
        else:
            enc = ["-c:v", "mjpeg", "-q:v", "5", "-pix_fmt", "yuvj420p"]
        CARICO.append(subprocess.Popen(["taskset", "-c", str(i % 2), "ffmpeg", "-loglevel", "error", "-re", "-stream_loop", "-1",
                                        "-f", "rawvideo", "-pix_fmt", "yuv420p", "-s", f"{w}x{h}", "-r", str(fps), "-i", src,
                                        *enc, "-f", "null", "-"], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL))
    time.sleep(2.5 if spec else 0.3)


def cpu_carico():
    """CPU (% di un core) degli ffmpeg in 3 s."""
    def t():
        s = 0
        for p in CARICO:
            try:
                f = open(f"/proc/{p.pid}/stat").read().split(); s += int(f[13]) + int(f[14])
            except Exception:
                pass
        return s
    a = t(); time.sleep(3); return round((t() - a) / os.sysconf("SC_CLK_TCK") / 3 * 100, 1)


class Seg(threading.Thread):
    def __init__(self):
        super().__init__(daemon=True); self.fine = threading.Event(); self.ms = []; self.in_corso = False; self.giri = 0

    def run(self):
        os.sched_setaffinity(0, {1}); os.setpriority(os.PRIO_PROCESS, threading.get_native_id(), 10)
        s = sess(SEG, 1); n = s.get_inputs()[0].name; i = 0
        while not self.fine.is_set():
            self.in_corso = True; t = time.perf_counter(); s.run(None, {n: PA[i % 10][None, None]}); dt = time.perf_counter() - t
            self.in_corso = False; self.giri += 1
            self.ms.append(dt * 1000); i += 1
            self.fine.wait(max(0.0, 1 / 3 - dt))           # 3 Hz come a bordo


def q(a):
    a = np.array(a, float)
    return dict(n=len(a), p50=round(float(np.percentile(a, 50)), 1), p90=round(float(np.percentile(a, 90)), 1),
                p99=round(float(np.percentile(a, 99)), 1), max=round(float(a.max()), 1)) if len(a) else None


def corri(s, secondi, batch=False):
    """una inferenza per fotogramma a 15 Hz (se la depth e' piu' lenta, subito la prossima: come il ciclo di bordo)."""
    nomi = [i.name for i in s.get_inputs()]; ms = []; t_fine = time.perf_counter() + secondi; k = 0; prossimo = time.perf_counter()
    while time.perf_counter() < t_fine and not STOP.is_set():
        x = {nomi[0]: PA[k % 10][None, None], nomi[1]: PB[k % 10][None, None]}
        t = time.perf_counter(); s.run(None, x); dt = time.perf_counter() - t; ms.append(dt * 1000); k += 1
        prossimo += 1 / 15.0; w = prossimo - time.perf_counter()
        if w > 0:
            time.sleep(w)
        else:
            prossimo = time.perf_counter()
    return ms


def condizione(nome):
    """ritorna (thread seg o None)."""
    v = [(1280, 800, 15, "h264", "ultrafast")] * 2
    video(v if "video" in nome else [])
    if "seg" in nome:
        sg = Seg(); sg.start(); time.sleep(1.0); return sg
    return None


COND = ["vuoto", "solo_video", "solo_seg", "video+seg"]
MAPPA = json.load(open(D + "mappa_veloce.json"))


def fase_prof(a):
    R = {}
    for c in COND:
        sg = condizione(c)
        s = sess(BORDO, 2, prof=True)
        corri(s, 1.0)                                       # riscaldamento (entra nel profilo, tolto sotto)
        ms = corri(s, a.secondi); f = s.end_profiling()
        E = json.load(open(f)); os.remove(f)
        per = collections.Counter(); per_nodo = collections.Counter(); nrun = 0
        for e in E:
            if e.get("cat") == "Session" and e["name"] == "model_run":
                nrun += 1
            if e.get("cat") == "Node" and e["name"].endswith("_kernel_time"):
                nn = e["name"][:-len("_kernel_time")]
                per[MAPPA.get(nn, "?" + nn.split("/")[1] if "/" in nn else "?")] += e["dur"]; per_nodo[nn] += e["dur"]
        tot = sum(per.values())
        R[c] = dict(ms=q(ms), run_nel_profilo=nrun,
                    pezzi_ms={k: round(v / nrun / 1000, 2) for k, v in sorted(per.items())},
                    pezzi_quota={k: round(v / tot, 3) for k, v in sorted(per.items())},
                    nodi_top=[(k, round(v / nrun / 1000, 2)) for k, v in per_nodo.most_common(15)],
                    seg=q(sg.ms) if sg else None, temp=int(open("/sys/class/thermal/thermal_zone0/temp").read()) / 1000)
        if sg:
            sg.fine.set(); sg.join(2)
        print(json.dumps({c: {k: R[c][k] for k in ("ms", "pezzi_ms")}}), flush=True)
    ferma_carico(); return R


def varianti():
    v = {"bordo": (BORDO, 2, {}), "bordo_tutte_fusioni": (BORDO, 2, dict(tutte=True)),
         "bordo_1t": (BORDO, 1, {}), "bordo_3t": (BORDO, 3, {})}
    for n in ("L", "BL", "M_fp16", "L_fp16", "BL_fp16"):
        p = M + f"stereo_v3d_{n}.onnx"
        if os.path.exists(p):
            v[n] = (p, 2, {})
    for p in sorted(os.listdir(M)):                      # reti nuove (distillate ecc.): stereo_new_*.onnx
        if p.startswith("stereo_new_") and (not FILTRO or any(x in p for x in FILTRO)):
            v[p[:-5]] = (M + p, 2, {})
            if TUTTI_THREAD:
                v[p[:-5] + "_1t"] = (M + p, 1, {}); v[p[:-5] + "_spin"] = (M + p, 2, dict(spin=True))
    if FILTRO:
        v = {k: x for k, x in v.items() if k == "bordo" or "stereo_new" in k}
    return v


FILTRO = [x for x in os.environ.get("FILTRO", "").split(",") if x]; TUTTI_THREAD = os.environ.get("THREAD") == "1"


def fase_leve(a):
    R = {}; V = varianti(); conds = a.cond.split(",") if a.cond else COND
    for c in conds:
        sg = condizione(c); R[c] = {}
        nomi = list(V); nomi = nomi[a.rip % len(nomi):] + nomi[:a.rip % len(nomi)]
        for k in nomi:
            p, th, kw = V[k]
            core = {1: {3}, 2: {2, 3}, 3: {1, 2, 3}}[th]; os.sched_setaffinity(0, core)
            s = sess(p, th, **kw); corri(s, 1.0); R[c][k] = q(corri(s, a.secondi)); del s
            os.sched_setaffinity(0, {2, 3})
            print(json.dumps({c: {k: R[c][k]}}), flush=True)
        if sg:
            sg.fine.set(); sg.join(2); R[c]["_seg"] = q(sg.ms)
    ferma_carico(); return R


VIDEO = {
    "oggi_2x1280x800_15_ultrafast": [(1280, 800, 15, "h264", "ultrafast")] * 2,
    "2x1280x800_15_grigio": [(1280, 800, 15, "h264", "ultrafast", True)] * 2,
    "2x640x400_15": [(640, 400, 15, "h264", "ultrafast")] * 2,
    "1280+640_15": [(1280, 800, 15, "h264", "ultrafast"), (640, 400, 15, "h264", "ultrafast")],
    "2x1280x800_10": [(1280, 800, 10, "h264", "ultrafast")] * 2,
    "2x1280x800_7.5": [(1280, 800, 7.5, "h264", "ultrafast")] * 2,
    "1280+640_7.5": [(1280, 800, 15, "h264", "ultrafast"), (640, 400, 7.5, "h264", "ultrafast")],
    "1x1280x800_15_solo_una": [(1280, 800, 15, "h264", "ultrafast")],
    "2x1280x800_15_mjpeg": [(1280, 800, 15, "mjpeg", "")] * 2,
    "nessun_video": [],
}


def fase_sovrapp(a):
    """quanto della coda (p99) della depth viene dalla seg che gira NELLO STESSO momento (memoria condivisa, L3 da 2 MB)."""
    R = {}
    for c in a.cond.split(",") if a.cond else ["video+seg", "solo_seg"]:
        sg = condizione(c); R[c] = {}
        for nome, p in [("bordo", BORDO)] + ([("S3", M + a.migliore)] if a.migliore else []):
            s = sess(p, 2); nomi = [i.name for i in s.get_inputs()]; si, no = [], []
            t_fine = time.perf_counter() + a.secondi; k = 0; prossimo = time.perf_counter()
            while time.perf_counter() < t_fine and not STOP.is_set():
                x = {nomi[0]: PA[k % 10][None, None], nomi[1]: PB[k % 10][None, None]}
                g0, f0 = sg.giri, sg.in_corso; t = time.perf_counter(); s.run(None, x); dt = (time.perf_counter() - t) * 1000
                (si if (f0 or sg.in_corso or sg.giri != g0) else no).append(dt); k += 1
                prossimo += 1 / 15.0; w = prossimo - time.perf_counter()
                if w > 0:
                    time.sleep(w)
                else:
                    prossimo = time.perf_counter()
            R[c][nome] = dict(con_seg_insieme=q(si), senza_seg=q(no), tutte=q(si + no)); del s
            print(json.dumps({c: {nome: R[c][nome]}}), flush=True)
        sg.fine.set(); sg.join(2)
    ferma_carico(); return R


def fase_video(a):
    R = {}; nomi = list(VIDEO); nomi = nomi[a.rip % len(nomi):] + nomi[:a.rip % len(nomi)]
    mod = [("bordo", BORDO)] + ([("migliore", M + a.migliore)] if a.migliore else [])
    for k in nomi:
        video(VIDEO[k]); cpu = cpu_carico(); sg = Seg(); sg.start(); time.sleep(1.0); R[k] = dict(cpu_video_pct=cpu)
        os.sched_setaffinity(0, {2, 3})
        for n, p in mod:
            s = sess(p, 2); corri(s, 1.0); R[k][n] = q(corri(s, a.secondi)); del s
        sg.fine.set(); sg.join(2); R[k]["seg"] = q(sg.ms)
        print(json.dumps({k: R[k]}), flush=True)
    ferma_carico(); return R


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--fase", required=True); ap.add_argument("--secondi", type=float, default=12)
    ap.add_argument("--rip", type=int, default=1); ap.add_argument("--cond", default=None); ap.add_argument("--migliore", default=None)
    a = ap.parse_args()
    if occupato():
        print(json.dumps({"FERMATO": "Asmile, camere, master ON o deploy v1.2.21 gia' attivi"})); return
    threading.Thread(target=vigile, daemon=True).start()
    os.sched_setaffinity(0, {2, 3}); os.setpriority(os.PRIO_PROCESS, 0, 5)
    R = {"fase": a.fase, "rip": a.rip, "ort": ort.__version__, "inizio": time.strftime("%H:%M:%S")}
    R.update({"prof": fase_prof, "leve": fase_leve, "video": fase_video, "sovrapp": fase_sovrapp}[a.fase](a))
    ferma_carico(); json.dump(R, open(D + f"c_{a.fase}_rip{a.rip}.json", "w"), indent=1)


if __name__ == "__main__":
    try:
        main()
    finally:
        ferma_carico()
    sys.stdout.flush(); os._exit(0)
