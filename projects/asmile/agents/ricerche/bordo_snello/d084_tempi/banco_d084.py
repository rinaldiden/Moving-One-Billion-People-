"""D084 banco sul Pi (asmile-bordo-snello 24/12): SOLA LETTURA. Nessun servizio toccato, niente camere, file solo in /tmp.
Modelli letti da /data/asmile/modelli (in uso) e /tmp/d084/ (varianti della coda). Si ferma da solo appena parte Asmile,
rpicam o una camera (Daniele mette su ON): controllo ogni 0,2 s.

Per ogni configurazione: N fotogrammi a 15 Hz (un fotogramma ogni 66,7 ms, come le camere); per ogni fotogramma depth e seg
sullo STESSO fotogramma (serie o in parallelo), si misura il tempo dal "fotogramma pronto" a "depth+seg pronte" (p50/p99).
--carico video|video_ultra|video_mezza|regole: due ffmpeg libx264 superfast o ultrafast/zerolatency 1280x800 15 fps 5 Mbit/s sui core 0-1 (= i due encoder video di
picamera2 dentro Asmile) e un thread Python che simula le regole (numpy, ~60 ms ogni decisione) sul core 3.
Uso: /data/seg/venv/bin/python banco_d084.py [--carico] [--n 150] > /tmp/d084/banco_*.json"""
import argparse, json, os, subprocess, sys, threading, time
import numpy as np
import onnxruntime as ort

M = "/data/asmile/modelli/"
DEP = M + "asmile_piccolino_stereo_fine4_v3d_veloce.onnx"
SEG = M + "asmile_seg_ddrnet23slim_r4_512x288_61cl_s4m_s0_int8_nhwc_rs.onnx"
SEG72 = "/tmp/d084/asmile_seg_ddrnet23slim_r4_512x288_61cl_s4m_s0_int8_nhwc_rs_coda72.onnx"
SEG144 = "/tmp/d084/asmile_seg_ddrnet23slim_r4_512x288_61cl_s4m_s0_int8_nhwc_rs_coda144.onnx"
STOP = threading.Event()


MASTER_ON = "/run/asmile_master_on"          # Daniele mette su ON: il banco si ferma subito (richiesta del capo 24/12)


DEPLOY_LOG = "/home/asmile/deploy_v1221/vai.log"


def deploy_in_corso():
    """Vincolo del capo 24/12: il deploy v1.2.21 misura i ms delle regole sul Pi; un banco insieme falsa la misura."""
    if os.path.exists(DEPLOY_LOG) and time.time() - os.path.getmtime(DEPLOY_LOG) < 15 * 60:
        return True
    return subprocess.run("pgrep -f '[d]eploy_v1221'", shell=True, capture_output=True).returncode == 0


def occupato():
    if os.path.exists(MASTER_ON) or deploy_in_corso():
        return True
    r = subprocess.run("pgrep -f '[a]utonomous/asmile|[-]m asmile|[r]picam|[d]ual_cam'", shell=True, capture_output=True)
    return r.returncode == 0


def vigile():
    while not STOP.is_set():
        if occupato():
            STOP.set(); print(json.dumps({"FERMATO": "Asmile o camere partiti"}), flush=True)
            for p in CARICO:
                p.kill()
            subprocess.run(["pkill", "-f", "testsrc2=size"], capture_output=True)   # anche gli ffmpeg di carico
            os._exit(3)
        time.sleep(0.2)


def sess(p, th, core):
    os.sched_setaffinity(0, set(core))
    so = ort.SessionOptions(); so.intra_op_num_threads = th; so.inter_op_num_threads = 1
    so.add_session_config_entry("session.intra_op.allow_spinning", "0")
    dis = ["ConvAddActivationFusion"] if "stereo" in p else []
    return ort.InferenceSession(p, so, providers=["CPUExecutionProvider"], disabled_optimizers=dis)


X = (np.random.RandomState(0).rand(1, 1, 288, 512) * 255).astype(np.float32)
X2 = (np.random.RandomState(1).rand(1, 1, 288, 512) * 255).astype(np.float32)


class Lavoro(threading.Thread):
    """un modello su core suoi: aspetta il fotogramma, gira, segna il tempo di fine."""
    def __init__(self, p, th, core):
        super().__init__(daemon=True); self.p, self.th, self.core = p, th, core
        self.ev, self.fatto = threading.Event(), threading.Event(); self.ms = []; self.pronto = threading.Event()

    def run(self):
        s = sess(self.p, self.th, self.core)
        ins = {i.name: (X if k == 0 else X2) for k, i in enumerate(s.get_inputs())}
        for _ in range(5):
            s.run(None, ins)
        self.pronto.set()
        while not STOP.is_set():
            if not self.ev.wait(0.5):
                continue
            self.ev.clear(); t = time.perf_counter(); s.run(None, ins); self.ms.append((time.perf_counter() - t) * 1000); self.fatto.set()


def q(a):
    a = np.array(a, float)
    return dict(n=len(a), p50=round(float(np.percentile(a, 50)), 1), p90=round(float(np.percentile(a, 90)), 1),
                p99=round(float(np.percentile(a, 99)), 1), max=round(float(a.max()), 1)) if len(a) else None


def prova(nome, piano, n):
    """piano: lista di passi; ogni passo = lista di (modello, thread, core) che partono INSIEME; i passi vanno in serie."""
    lav = [[Lavoro(*j) for j in passo] for passo in piano]
    for passo in lav:
        for l in passo:
            l.start()
    for passo in lav:
        for l in passo:
            l.pronto.wait()
    tot = []; t_next = time.perf_counter()
    for _ in range(n):
        if STOP.is_set():
            break
        t_next += 1 / 15.0
        t0 = time.perf_counter()
        for passo in lav:
            for l in passo:
                l.fatto.clear(); l.ev.set()
            for l in passo:
                l.fatto.wait()
        tot.append((time.perf_counter() - t0) * 1000)
        dt = t_next - time.perf_counter()
        if dt > 0:
            time.sleep(dt)
        else:
            t_next = time.perf_counter()            # in ritardo: niente raffiche, come le camere (si prende l'ultimo)
    out = {"tot": q(tot)}
    for i, passo in enumerate(lav):
        for l in passo:
            out[f"{os.path.basename(l.p)[:22]}..{os.path.basename(l.p)[-12:]}|{l.th}t{l.core}"] = q(l.ms)
    out["temp"] = int(open("/sys/class/thermal/thermal_zone0/temp").read()) / 1000
    print(json.dumps({nome: out}), flush=True)
    STOP_L = lav
    return out


CARICO = []


def regole_finte():
    os.sched_setaffinity(0, {3})
    a = np.random.rand(288, 512).astype(np.float32)
    while not STOP.is_set():
        t = time.perf_counter()
        while time.perf_counter() - t < 0.06:
            np.sort(a[::4, ::4], axis=1)
        time.sleep(0.2)


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--carico", default="", help="video (superfast), video_ultra (ultrafast = picamera2 senza profilo), video_mezza (ultrafast 640x400), regole; separati da virgola"); ap.add_argument("--n", type=int, default=150)
    ap.add_argument("--solo", default=None)
    a = ap.parse_args()
    if occupato():
        print(json.dumps({"FERMATO": "Asmile o camere gia' attivi: niente banco"})); return
    threading.Thread(target=vigile, daemon=True).start()
    ca = set(a.carico.split(",")) - {""}
    vid = {"video": ("superfast", "1280x800"), "video_ultra": ("ultrafast", "1280x800"), "video_mezza": ("ultrafast", "640x400")}
    for k, (pre, sz) in vid.items():
        if k in ca:
            for c in ("0", "1"):
                CARICO.append(subprocess.Popen(["taskset", "-c", c, "ffmpeg", "-loglevel", "error", "-re", "-f", "lavfi", "-i",
                                                "testsrc2=size=%s:rate=15" % sz, "-pix_fmt", "yuv420p", "-c:v", "libx264", "-preset", pre,
                                                "-tune", "zerolatency", "-b:v", "5M", "-f", "null", "-"],
                                               stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL))
    if "regole" in ca:
        threading.Thread(target=regole_finte, daemon=True).start()
    if ca:
        time.sleep(2)
    P = {
        "A_come_bordo_seg_a_parte": [[(DEP, 2, [2, 3]), (SEG, 1, [1])]],
        "B_serie_c23_dep2t_poi_seg2t": [[(DEP, 2, [2, 3])], [(SEG, 2, [2, 3])]],
        "C_parallelo_dep2t_c23_seg2t_c01": [[(DEP, 2, [2, 3]), (SEG, 2, [0, 1])]],
        "D_serie_c123_dep3t_poi_seg3t": [[(DEP, 3, [1, 2, 3])], [(SEG, 3, [1, 2, 3])]],
        "E_serie_4core_dep4t_poi_seg4t": [[(DEP, 4, [0, 1, 2, 3])], [(SEG, 4, [0, 1, 2, 3])]],
        "F_parallelo_dep2t_c23_seg72_2t_c01": [[(DEP, 2, [2, 3]), (SEG72, 2, [0, 1])]],
        "G_serie_c123_dep3t_poi_seg72_3t": [[(DEP, 3, [1, 2, 3])], [(SEG72, 3, [1, 2, 3])]],
        "H_parallelo_dep1t_c3_seg72_2t_c12": [[(DEP, 1, [3]), (SEG72, 2, [1, 2])]],
        "M_serie_c123_dep3t_poi_seg144_3t": [[(DEP, 3, [1, 2, 3])], [(SEG144, 3, [1, 2, 3])]],
        "I_solo_dep2t_c23": [[(DEP, 2, [2, 3])]],
        "J_solo_seg1t_c1": [[(SEG, 1, [1])]],
        "K_solo_seg72_1t_c1": [[(SEG72, 1, [1])]],
        "L_solo_seg144_2t_c23": [[(SEG144, 2, [2, 3])]],
    }
    R = {"carico": a.carico}
    for k, piano in P.items():
        if a.solo and not any(k.startswith(s) for s in a.solo.split(",")):
            continue
        if STOP.is_set():
            break
        R[k] = prova(k, piano, a.n)
    STOP.set()
    for p in CARICO:
        p.kill()
    json.dump(R, open("/tmp/d084/banco_%s.json" % (a.carico.replace(",", "+") or "vuoto"), "w"), indent=1)


if __name__ == "__main__":
    main()
    sys.stdout.flush(); os._exit(0)                   # i thread dei modelli restano in attesa: uscita secca
