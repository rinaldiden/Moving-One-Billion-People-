"""D084 banco 2 (dopo il VETO di asmile-bordo-misura 24/12): la seg FUORI dal percorso critico del freno.
SOLA LETTURA su #001: niente camere, niente servizi, file solo in /tmp (tmpfs). Si ferma da solo (e uccide gli ffmpeg) se parte
Asmile/rpicam o compare /run/asmile_master_on (controllo ogni 0,2 s).

Struttura come Asmile di bordo (asmile/__main__.py v1.2.18):
- camere: un fotogramma nuovo ogni 66,7 ms (coppie VERE da coppie.npz, prime 10), si tiene solo l'ultimo;
- ciclo di decisione (thread principale, core 2-3, nice 5): prende l'ultimo fotogramma nuovo -> depth 2 thread -> "regole"
  (Python puro che tiene il GIL, ~REGOLE_MS a vuoto, come asmile_v1) -> decisione. Misura fotogramma->decisione e l'eta' della
  maschera usata (decisione - scatto del fotogramma della maschera);
- seg in un thread suo (config: thread, core, nice, tetto Hz, coda), prende l'ultimo fotogramma quando e' libera.
Carico: 2 ffmpeg libx264 ultrafast/zerolatency 1280x800 15 fps sui core 0-1 (encoder di picamera2), come banco_d084.py.
Uso: /data/seg/venv/bin/python banco_d084b.py --rip 1 --secondi 30 [--solo S0,S2]   -> /tmp/d084/b2_rip<N>.json"""
import argparse, json, os, subprocess, sys, threading, time
import numpy as np
import onnxruntime as ort

M = "/data/asmile/modelli/"
DEP = M + "asmile_piccolino_stereo_fine4_v3d_veloce.onnx"
SEG = M + "asmile_seg_ddrnet23slim_r4_512x288_61cl_s4m_s0_int8_nhwc_rs.onnx"
SEG144 = "/tmp/d084/asmile_seg_ddrnet23slim_r4_512x288_61cl_s4m_s0_int8_nhwc_rs_coda144.onnx"
MASTER_ON = "/run/asmile_master_on"
REGOLE_MS = 40.0
STOP = threading.Event(); CARICO = []


DEPLOY_LOG = "/home/asmile/deploy_v1221/vai.log"


def deploy_in_corso():
    """Vincolo del capo 24/12: il deploy v1.2.21 misura i ms delle regole sul Pi; un banco insieme falsa la misura."""
    if os.path.exists(DEPLOY_LOG) and time.time() - os.path.getmtime(DEPLOY_LOG) < 15 * 60:
        return True
    return subprocess.run("pgrep -f '[d]eploy_v1221'", shell=True, capture_output=True).returncode == 0


def occupato():
    if os.path.exists(MASTER_ON) or deploy_in_corso():
        return True
    return subprocess.run("pgrep -f '[a]utonomous/asmile|[-]m asmile|[r]picam|[d]ual_cam'", shell=True, capture_output=True).returncode == 0


def ferma_tutto(motivo):
    STOP.set()
    for p in CARICO:
        p.kill()
    subprocess.run(["pkill", "-f", "testsrc2=size"], capture_output=True)
    print(json.dumps({"FERMATO": motivo}), flush=True); os._exit(3)


def vigile():
    while not STOP.is_set():
        if occupato():
            ferma_tutto("Asmile, camere, master ON o deploy v1.2.21")
        time.sleep(0.2)


def sess(p, th):
    so = ort.SessionOptions(); so.intra_op_num_threads = th; so.inter_op_num_threads = 1
    so.add_session_config_entry("session.intra_op.allow_spinning", "0")
    dis = ["ConvAddActivationFusion"] if "stereo" in p else []
    return ort.InferenceSession(p, so, providers=["CPUExecutionProvider"], disabled_optimizers=dis)


C = np.load("/tmp/d084/coppie10.npz"); PA, PB = C["a"].astype(np.float32), C["b"].astype(np.float32)


class Camere(threading.Thread):
    def __init__(self):
        super().__init__(daemon=True); self.lock = threading.Lock(); self.ult = None; self.n = 0; self.nuova = threading.Condition(); self.ferma = threading.Event()

    def run(self):
        os.sched_setaffinity(0, {0, 1})
        t = time.perf_counter()
        while not STOP.is_set() and not self.ferma.is_set():
            t += 1 / 15.0
            dt = t - time.perf_counter()
            if dt > 0:
                time.sleep(dt)
            with self.lock:
                self.n += 1; self.ult = (self.n, time.perf_counter(), self.n % len(PA))
            with self.nuova:
                self.nuova.notify_all()

    def prendi(self, dopo):
        while not STOP.is_set() and not self.ferma.is_set():
            with self.lock:
                u = self.ult
            if u is not None and u[0] > dopo:
                return u
            with self.nuova:
                self.nuova.wait(0.05)


class Seg(threading.Thread):
    def __init__(self, cam, modello, th, core, nice, hz, idle=False):
        super().__init__(daemon=True); self.cam, self.mod, self.th, self.core, self.nice, self.hz = cam, modello, th, core, nice, hz
        self.idle = idle
        self.out = None; self.ms = []; self.fine = threading.Event()

    def run(self):
        os.sched_setaffinity(0, set(self.core)); os.setpriority(os.PRIO_PROCESS, threading.get_native_id(), self.nice)
        if self.idle:                                      # SCHED_IDLE: la seg gira solo quando i core sono liberi (depth e regole prima);
            os.sched_setscheduler(0, os.SCHED_IDLE, os.sched_param(0))   # i thread di onnxruntime nascono dopo e lo ereditano
        s = sess(self.mod, self.th); nome = s.get_inputs()[0].name
        for _ in range(3):
            s.run(None, {nome: PA[0][None, None]})
        ult, prossimo = 0, 0.0
        while not self.fine.is_set():
            u = self.cam.prendi(ult)
            if u is None:
                break
            ult = u[0]
            if self.hz and u[1] < prossimo:               # come ritmo.tocca: tetto di Hz sull'orologio dello scatto
                continue
            if self.hz:
                prossimo = max(prossimo, u[1] - 1.0 / self.hz) + 1.0 / self.hz
            t = time.perf_counter(); s.run(None, {nome: PA[u[2]][None, None]}); self.ms.append((time.perf_counter() - t) * 1000)
            self.out = u                                   # (n, t_scatto, idx)


def regole(ms):
    t = time.perf_counter(); x = 0
    while (time.perf_counter() - t) * 1000 < ms:          # Python puro: tiene il GIL come asmile_v1
        for i in range(2000):
            x += i * i
    return x


def q(a):
    a = np.array([v for v in a if v is not None], float)
    return dict(n=len(a), p50=round(float(np.percentile(a, 50)), 1), p90=round(float(np.percentile(a, 90)), 1),
                p99=round(float(np.percentile(a, 99)), 1), max=round(float(a.max()), 1)) if len(a) else None


def prova(nome, cfg, secondi, dep):
    cam = Camere(); cam.start()
    seg = Seg(cam, cfg["mod"], cfg["th"], cfg["core"], 10, cfg["hz"], cfg.get("idle", False)); seg.start()
    time.sleep(1.0)
    lat, eta, ms_dep, ms_reg = [], [], [], []
    ult, t_fine = 0, time.perf_counter() + secondi
    nd = dep.get_inputs()[0].name, dep.get_inputs()[1].name
    while time.perf_counter() < t_fine and not STOP.is_set():
        u = cam.prendi(ult)
        if u is None:
            break
        ult = u[0]
        t = time.perf_counter(); dep.run(None, {nd[0]: PA[u[2]][None, None], nd[1]: PB[u[2]][None, None]})
        t1 = time.perf_counter(); ms_dep.append((t1 - t) * 1000)
        m = seg.out
        if m is None:
            continue
        regole(REGOLE_MS); t2 = time.perf_counter(); ms_reg.append((t2 - t1) * 1000)
        lat.append((t2 - u[1]) * 1000); eta.append((t2 - m[1]) * 1000)
    seg.fine.set(); cam.ferma.set()
    r = dict(decisione=q(lat), eta_maschera=q(eta), depth=q(ms_dep), regole=q(ms_reg), seg=q(seg.ms),
             decisioni_s=round(len(lat) / secondi, 2), seg_s=round(len(seg.ms) / secondi, 2),
             temp=int(open("/sys/class/thermal/thermal_zone0/temp").read()) / 1000)
    print(json.dumps({nome: r}), flush=True)
    seg.join(2)
    return r


CFG = {
    "S0_oggi_seg1t_c1_3Hz": dict(mod=SEG, th=1, core=[1], hz=3),
    "S1_seg1t_c1_senza_tetto": dict(mod=SEG, th=1, core=[1], hz=0),
    "S2_seg144_1t_c1_senza_tetto": dict(mod=SEG144, th=1, core=[1], hz=0),
    "S3_seg144_2t_c01_senza_tetto": dict(mod=SEG144, th=2, core=[0, 1], hz=0),
    "S4_seg144_1t_c1_3Hz": dict(mod=SEG144, th=1, core=[1], hz=3),
    "S5_seg144_3t_c123_IDLE": dict(mod=SEG144, th=3, core=[1, 2, 3], hz=0, idle=True),
    "S6_seg144_2t_c12_IDLE": dict(mod=SEG144, th=2, core=[1, 2], hz=0, idle=True),
    "S7_seg_3t_c123_IDLE": dict(mod=SEG, th=3, core=[1, 2, 3], hz=0, idle=True),
}


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--rip", type=int, default=1); ap.add_argument("--secondi", type=float, default=30)
    ap.add_argument("--solo", default=None); ap.add_argument("--senza_carico", action="store_true"); a = ap.parse_args()
    if occupato():
        print(json.dumps({"FERMATO": "Asmile, camere o master ON gia' attivi"})); return
    threading.Thread(target=vigile, daemon=True).start()
    if not a.senza_carico:
        for c in ("0", "1"):
            CARICO.append(subprocess.Popen(["taskset", "-c", c, "ffmpeg", "-loglevel", "error", "-re", "-f", "lavfi", "-i",
                                            "testsrc2=size=1280x800:rate=15", "-pix_fmt", "yuv420p", "-c:v", "libx264", "-preset", "ultrafast",
                                            "-tune", "zerolatency", "-b:v", "5M", "-f", "null", "-"],
                                           stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL))
        time.sleep(2)
    os.sched_setaffinity(0, {2, 3}); os.setpriority(os.PRIO_PROCESS, threading.get_native_id(), 5)
    dep = sess(DEP, 2)
    for _ in range(3):
        dep.run(None, {dep.get_inputs()[0].name: PA[0][None, None], dep.get_inputs()[1].name: PB[0][None, None]})
    nomi = list(CFG)
    nomi = nomi[a.rip % len(nomi):] + nomi[:a.rip % len(nomi)]       # ordine che ruota fra le ripetizioni
    R = {"rip": a.rip, "carico": not a.senza_carico, "ordine": nomi}
    for k in nomi:
        if a.solo and not any(k.startswith(s) for s in a.solo.split(",")):
            continue
        R[k] = prova(k, CFG[k], a.secondi, dep)
    for p in CARICO:
        p.kill()
    json.dump(R, open("/tmp/d084/b2_rip%d%s.json" % (a.rip, "_vuoto" if a.senza_carico else ""), "w"), indent=1)


if __name__ == "__main__":
    main()
    sys.stdout.flush(); os._exit(0)
