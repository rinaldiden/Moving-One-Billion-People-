#!/usr/bin/env python3
"""prova_banco_mac.py — prova a banco del servizio di bordo avoid_collision sul Mac, con un giro VERO in tempo reale.
Rifa' quello che succede sul Pi: il registratore scrive i due h264 e frames_left.csv mentre crescono, il sensor_hub
pubblica lo stato live a 50 Hz; servizio.py (IDENTICO a quello di bordo) segue i file, decide e scrive la richiesta al
limiter + il registro. Alla fine: tempo di calcolo per campione, ritardo sull'orologio dei sensori, campioni saltati,
livelli decisi. Uso: prova_banco_mac.py <cartella_video> <sessione> <file_sensori.csv> [--secondi 60] [--da-frame 0]"""
import argparse, csv, json, os, shutil, subprocess, sys, threading, time
HERE = os.path.dirname(os.path.abspath(__file__)); AUT = os.path.abspath(os.path.join(HERE, ".."))
ROOT = os.path.abspath(os.path.join(AUT, "..", ".."))


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("cartella"); ap.add_argument("sessione"); ap.add_argument("sensori")
    ap.add_argument("--secondi", type=float, default=60.0); ap.add_argument("--da-frame", type=int, default=0)
    ap.add_argument("--py", default=sys.executable)
    a = ap.parse_args()
    tmp = os.path.join(os.environ.get("TMPDIR", "/tmp"), "banco_avoid"); shutil.rmtree(tmp, ignore_errors=True)
    sd = os.path.join(tmp, a.sessione); os.makedirs(sd)
    src = os.path.join(a.cartella, a.sessione)
    shutil.copy(os.path.join(src, "metadata.json"), sd)
    fr = list(csv.reader(open(os.path.join(src, "frames_left.csv"))))
    head, fr = fr[0], fr[1:]
    t0 = int(fr[a.da_frame][1]); dur = int(fr[-1][1]) - int(fr[0][1])
    # i due h264 dall'inizio (il decoder ha bisogno dell'intestazione): si saltano i fotogrammi prima di da_frame
    vids = {lato: open(os.path.join(a.cartella, f"{a.sessione}_{lato}.h264"), "rb").read() for lato in ("left", "right")}
    sens = []
    for r in csv.DictReader(open(a.sensori)):
        try:
            t = int(r["t_ms"])
        except ValueError:
            continue
        if t0 - 2000 <= t <= t0 + a.secondi * 3000 + 5000:
            sens.append({k: r[k] for k in ("t_ms", "enc_steer_raw", "enc_wheel_cum", "imu_gz_dps")})
    hub = os.path.join(tmp, "hub.json"); usc = os.path.join(tmp, "avoid.json"); reg = os.path.join(tmp, "registro")
    stop = threading.Event(); T0 = time.time()

    def registratore():
        fo = open(os.path.join(sd, "frames_left.csv"), "w"); fo.write(",".join(head) + "\n")
        outs = {l: open(os.path.join(tmp, f"{a.sessione}_{l}.h264"), "wb") for l in vids}
        i, scritti = 0, {l: 0 for l in vids}
        while not stop.is_set() and i < len(fr):
            e_ms = (time.time() - T0) * 1000 + (int(fr[a.da_frame][1]) - int(fr[0][1]))   # tempo "registrato"
            while i < len(fr) and int(fr[i][1]) - int(fr[0][1]) <= e_ms:
                fo.write(",".join(fr[i]) + "\n"); i += 1
            fo.flush()
            for l, b in vids.items():                    # byte proporzionali ai fotogrammi scritti
                n = int(len(b) * i / len(fr))
                if n > scritti[l]:
                    outs[l].write(b[scritti[l]:n]); outs[l].flush(); scritti[l] = n
            time.sleep(0.02)

    def sensor_hub():
        j = 0
        while not stop.is_set() and j < len(sens):
            now_ms = t0 + (time.time() - T0) * 1000
            while j < len(sens) and int(sens[j]["t_ms"]) <= now_ms:
                j += 1
            if j:
                with open(hub + ".tmp", "w") as f:
                    json.dump(sens[j - 1], f)
                os.replace(hub + ".tmp", hub)
            time.sleep(0.02)

    # il registratore parte con i fotogrammi PRIMA di da_frame gia' scritti (come se il giro fosse in corso)
    for th in (threading.Thread(target=registratore, daemon=True), threading.Thread(target=sensor_hub, daemon=True)):
        th.start()
    n_max = int(a.secondi * 5)
    # 07/12: la calib sterzo e' quella dell'EPOCA del giro rigiocato (verso dell'encoder invertito dal 04/12), non gli zeri di oggi
    sys.path.insert(0, os.path.join(AUT, "..", "steering")); import sterzo_calib as SC
    lim = os.path.join(tmp, "steering_limits_asmile-001.json"); json.dump(SC.calib_file(a.sensori), open(lim, "w"), indent=1)
    p = subprocess.run([a.py, "-u", "-m", "avoid_collision.servizio", "--sessione", sd, "--hub", hub, "--uscita", usc,
                        "--registro", reg, "--limiti", lim,
                        "--max-campioni", str(n_max)], cwd=AUT, capture_output=True, text=True, timeout=a.secondi * 6 + 120)
    stop.set()
    righe = [json.loads(l) for f in sorted(os.listdir(reg)) for l in open(os.path.join(reg, f))]
    dec = [r for r in righe if "calcolo_s" in r]; salti = [r for r in righe if r["cosa"] == "salto"]
    import statistics as st
    out = dict(campioni=len(dec), saltati=len(salti), durata_s=round(time.time() - T0, 1),
               calcolo_ms_mediana=round(1000 * st.median(r["calcolo_s"] for r in dec), 1) if dec else None,
               calcolo_ms_max=round(1000 * max(r["calcolo_s"] for r in dec), 1) if dec else None,
               ritardo_s_mediana=round(st.median(r["ritardo_s"] for r in dec), 3) if dec else None,
               ritardo_s_p90=round(sorted(r["ritardo_s"] for r in dec)[int(0.9 * (len(dec) - 1))], 3) if dec else None,
               primo_campione_s=round(dec[0]["t_mono"] - righe[0]["t_mono"], 2) if dec else None,
               salti_dopo_il_primo=sum(1 for r in salti if dec and r["t_mono"] > dec[0]["t_mono"]),
               ritardo_s_max=round(max(r["ritardo_s"] for r in dec), 3) if dec else None,
               livelli={k: sum(1 for r in dec if r["cosa"] == k) for k in ("campione", "stretto", "frenata", "emergenza")},
               errori=[r for r in righe if r["cosa"] == "errore"][:3], stderr=p.stderr[-800:])
    print(json.dumps(out, indent=1))


if __name__ == "__main__":
    main()
