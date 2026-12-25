"""D084.3 (25/12): banco per la v1.2.22 — rete stereo piccola ALLENATA (S3 distillata) + catena a due stadi, contro OGGI, a pieno carico.
SOLA LETTURA su #001 col master OFF: niente camere, niente servizi toccati, file solo in /tmp/d084 (tmpfs). Si ferma da solo (vigile di
banco_depth_c: Asmile/camere/rpicam, /run/asmile_master_on, deploy v1.2.21 = vai.log toccato da < 15 min o pgrep deploy_v1221).
In piu' di banco_catena:
  - SONDE (processi a parte, niente GIL in comune, core 1-3 come hub/limiter, nice 0 = peggio di bordo che e' a -5): hub 20 ms,
    limiter 20 ms, sterzo 2,5 ms (loop 400 Hz). Misura: intervallo vero fra due giri (p50/p99/max) e quanti giri saltano > 30 ms.
  - HUB VERO: dal CSV del sensor_hub in corsa (/data/logging/sensors, sola lettura) gli intervalli di t_ms nella finestra di ogni prova.
  - V0 = solo carico (video + seg + servizi finti, niente depth/regole): la base delle sonde.
Uso: /data/seg/venv/bin/python banco_v1222.py --rip 1 --secondi 30 --s3 stereo_new_d084_S3.onnx  -> /tmp/d084/v1222_rip<N>.json"""
import argparse, csv, glob, json, os, subprocess, sys, threading, time
import numpy as np
sys.path.insert(0, "/tmp/d084")
import banco_depth_c as B
import banco_catena as K

SONDA = r'''
import os, sys, time, json, signal
P = float(sys.argv[1]); nome = sys.argv[2]; os.sched_setaffinity(0, {1, 2, 3})
T = []; fine = [False]
def stop(*a): fine[0] = True
signal.signal(signal.SIGTERM, stop)
t = time.perf_counter(); prossimo = t
while not fine[0]:
    prossimo += P; w = prossimo - time.perf_counter()
    if w > 0: time.sleep(w)
    else: prossimo = time.perf_counter()
    T.append(time.perf_counter())
json.dump(T, open("/tmp/d084/sonda_%s.json" % nome, "w"))
'''
SONDE = {"hub": 0.020, "limiter": 0.020, "sterzo": 0.0025}


def avvia_sonde():
    open("/tmp/d084/sonda.py", "w").write(SONDA)
    return [subprocess.Popen([sys.executable, "/tmp/d084/sonda.py", str(p), n]) for n, p in SONDE.items()]


def ferma_sonde(ps):
    for p in ps:
        p.terminate()
    for p in ps:
        try:
            p.wait(5)
        except Exception:
            p.kill()
    return {n: np.array(json.load(open("/tmp/d084/sonda_%s.json" % n))) for n in SONDE if os.path.exists("/tmp/d084/sonda_%s.json" % n)}


def intervalli(T, a, b, P):
    t = T[(T >= a) & (T <= b)]
    if len(t) < 3:
        return None
    d = np.diff(t) * 1000
    return dict(n=len(d), p50=round(float(np.percentile(d, 50)), 2), p99=round(float(np.percentile(d, 99)), 2), max=round(float(d.max()), 1),
                sopra_30ms=int((d > 30).sum()), sopra_2P=int((d > 2 * P * 1000).sum()))


def hub_vero(w0, w1):
    """intervalli di t_ms del sensor_hub vero fra due istanti di orologio (colonna wall), sola lettura dal CSV in corsa."""
    fs = sorted(glob.glob("/data/logging/sensors/sensors_*.csv"), key=os.path.getmtime)
    if not fs:
        return None
    f = fs[-1]; sz = os.path.getsize(f); T = []
    with open(f, errors="ignore") as fh:
        h = fh.readline().strip().split(","); it, iw = h.index("t_ms"), h.index("wall")
        fh.seek(max(0, sz - 6_000_000)); fh.readline()
        for x in csv.reader(fh):
            try:
                w = time.mktime(time.strptime(x[iw][:19], "%Y-%m-%dT%H:%M:%S")) + float("0" + x[iw][19:])
                if w0 <= w <= w1:
                    T.append(int(x[it]))
            except (ValueError, IndexError):
                continue
    if len(T) < 3:
        return None
    d = np.diff(np.array(T, float))
    return dict(file=os.path.basename(f), n=len(d), p50=float(np.percentile(d, 50)), p99=float(np.percentile(d, 99)), max=float(d.max()),
                sopra_30ms=int((d > 30).sum()))


CFG = {
    "V0_solo_carico": dict(modo="nessuno"),
    "P0_oggi_serie_bordo2t_reg40": K.CFG["P0_oggi_serie_bordo2t_reg40"],
    "P1_serie_S3_2t_reg40": K.CFG["P1_serie_S3_2t_reg40"],
    "P7_catena_S3_2t_c23_reg40_c3_nice0": K.CFG["P7_catena_S3_2t_c23_reg40_c3_nice0"],
    "P9_catena_S3_2t_c23_reg40_c3_nice5": dict(K.CFG["P3_catena_S3_2t_c23_reg40_c3"]),
}


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--rip", type=int, default=1); ap.add_argument("--secondi", type=float, default=30)
    ap.add_argument("--s3", default="stereo_new_d084_S3.onnx"); ap.add_argument("--solo", default=None); a = ap.parse_args()
    if B.occupato():
        print(json.dumps({"FERMATO": "Asmile, camere, master ON o deploy v1.2.21 gia' attivi"})); return
    threading.Thread(target=B.vigile, daemon=True).start()
    B.video([(1280, 800, 15, "h264", "ultrafast")] * 2); K.servizi_finti(); sonde = avvia_sonde()
    mod = {"bordo": B.BORDO, "S3": K.M + a.s3}
    nomi = list(CFG); nomi = nomi[a.rip % len(nomi):] + nomi[:a.rip % len(nomi)]
    R = {"rip": a.rip, "s3": a.s3, "ordine": nomi, "inizio": time.strftime("%H:%M:%S"), "finestre": {}}
    for k in nomi:
        if a.solo and not any(k.startswith(x) for x in a.solo.split(",")):
            continue
        c = CFG[k]; nice = c.get("nice", 5) if c["modo"] != "nessuno" else None
        if nice is None:
            pass
        elif nice > 0 and K.nice_ora() > 0 and K.nice_ora() != nice:
            print(json.dumps({k: "saltata: nice diverso gia' alzato"})); continue
        elif nice == 0 and K.nice_ora() > 0:
            print(json.dumps({k: "saltata: nice gia' alzato (lanciala da sola con --solo)"})); continue
        if nice:
            os.setpriority(os.PRIO_PROCESS, threading.get_native_id(), nice)
        cam = K.Camere(); cam.start(); sg = B.Seg(); sg.start(); time.sleep(1.0)
        w0, p0 = time.time(), time.perf_counter()
        if c["modo"] == "nessuno":
            time.sleep(a.secondi); att = lat = msd = []; presi = 0; arrivati = 0
        else:
            os.sched_setaffinity(0, set(c["core_dep"]))
            s = B.sess(mod[c["mod"]], c["th"]); K.depth_run(s, [i.name for i in s.get_inputs()], 0)
            w0, p0 = time.time(), time.perf_counter()
            att, lat, msd, presi, arrivati = (K.serie if c["modo"] == "serie" else K.catena)(c, a.secondi, cam, s)
            del s
        w1, p1 = time.time(), time.perf_counter()
        cam.ferma.set(); sg.fine.set(); sg.join(2)
        R["finestre"][k] = (p0, p1)
        R[k] = dict(attesa=B.q(att), decisione=B.q(lat), depth=B.q(msd), seg=B.q(sg.ms), decisioni=presi, fotogrammi=arrivati,
                    hub_vero=hub_vero(w0, w1), temp=int(open("/sys/class/thermal/thermal_zone0/temp").read()) / 1000)
        print(json.dumps({k: {x: R[k][x] for x in ("attesa", "decisione", "depth", "seg")}}), flush=True)
    T = ferma_sonde(sonde); B.ferma_carico(); K.ferma_servizi()
    for k, (p0, p1) in R["finestre"].items():
        R[k]["sonde"] = {n: intervalli(T[n], p0, p1, SONDE[n]) for n in T}
        print(json.dumps({k: {"sonde": R[k]["sonde"], "hub_vero": R[k]["hub_vero"]}}), flush=True)
    json.dump(R, open("/tmp/d084/v1222_rip%d.json" % a.rip, "w"), indent=1)


if __name__ == "__main__":
    try:
        main()
    finally:
        B.ferma_carico(); K.ferma_servizi()
        subprocess.run(["pkill", "-f", "/tmp/d084/sonda.py"], capture_output=True)
    sys.stdout.flush(); os._exit(0)
