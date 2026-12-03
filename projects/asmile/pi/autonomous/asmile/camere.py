"""camere — le due OV9281 aperte DA ASMILE (Daniele 03/12: "Asmile deve prendere direttamente i frame delle fotocamere per
tutto"). Per ogni fotogramma: il piano Y (grigio 1280x800) resta in memoria per Asmile appena esce dall'ISP, e va
all'encoder per i video del maestro: STESSI file del vecchio registratore (video_left/right.h264, pts_*.txt, frames_*.csv con
t_ms = SensorTimestamp, l'orologio del sensor_hub) -> pipeline del Mac e TeraBox invariate.
Sync: rpi::SyncMode di libcamera (cam0 server, cam1 client), come rpicam-vid --sync (codice delle camere dirette del 30/11).
Nomi come il vecchio registratore: 'left' = cam0 (su #001 fisicamente la DESTRA, calib order=RL), 'right' = cam1 = riferimento.

Replay (verifica sul Mac): stessi fotogrammi dai video e dai frames_left.csv di una sessione registrata."""
import os
import subprocess
import sys
import threading
import time
from pathlib import Path

import numpy as np

VERSIONE = "0.1.0"
W, H = 1280, 800
SYNC_MAX_NS = 5_000_000            # coppia valida se i due scatti distano meno di 5 ms (misurato 0,02 ms col sync)


class Camere:
    def __init__(self, sessione, fps=15, bitrate=5_000_000, esposizione="corta", video=True):
        if "/usr/lib/python3/dist-packages" not in sys.path:      # picamera2/libcamera di sistema, dal venv di Asmile
            sys.path.append("/usr/lib/python3/dist-packages")
        from picamera2 import Picamera2, MappedArray
        from picamera2.encoders import LibavH264Encoder
        from picamera2.outputs import FileOutput
        from libcamera import controls
        self.sd = Path(sessione); self.sd.mkdir(parents=True, exist_ok=True)
        self.lock, self.nuova = threading.Lock(), threading.Condition(threading.Lock())
        self.ult = {}; self.cams, self.enc, self.csv = {}, {}, {}; self.preso = -1
        self.conta = {"right": [0, 0, 0.0], "left": [0, 0, 0.0]}     # fotogrammi, buchi > 100 ms, buco massimo (ms)
        self.ts_prec = {}
        for idx, nome, ruolo in ((1, "right", "Client"), (0, "left", "Server")):      # client prima, poi server
            c = Picamera2(idx)
            ctr = {"FrameRate": fps}
            if esposizione == "corta":                    # meno mosso in bici
                ctr["AeExposureMode"] = controls.AeExposureModeEnum.Short
            try:
                ctr["SyncMode"] = getattr(controls.rpi.SyncModeEnum, ruolo)
            except AttributeError:
                print(f"[camere] {nome}: libcamera senza SyncMode, camere NON sincronizzate", flush=True)
            c.configure(c.create_video_configuration(main={"size": (W, H), "format": "YUV420"}, buffer_count=6, controls=ctr))
            f = open(self.sd / f"frames_{nome}.csv", "w", buffering=1)
            f.write("frame,t_ms,sensor_ts_ns,exposure_us,rx_minus_sensor_ms\n")
            self.csv[nome] = f
            stato = {"n": 0}

            def cb(req, nome=nome, f=f, stato=stato):
                md = req.get_metadata(); ts = int(md.get("SensorTimestamp", 0))
                with MappedArray(req, "main") as m:
                    y = m.array[:H, :W].copy()
                with self.lock:
                    self.ult[nome] = (y, ts, stato["n"])
                    c = self.conta[nome]; c[0] += 1
                    if nome in self.ts_prec:
                        dt = (ts - self.ts_prec[nome]) / 1e6
                        if dt > 100:
                            c[1] += 1
                        c[2] = max(c[2], dt)
                    self.ts_prec[nome] = ts
                with self.nuova:
                    self.nuova.notify_all()
                f.write(f"{stato['n']},{ts // 1_000_000},{ts},{md.get('ExposureTime', '')},{time.monotonic_ns() / 1e6 - ts / 1e6:.1f}\n")
                stato["n"] += 1
            c.pre_callback = cb
            self.cams[nome] = c
            if video:
                self.enc[nome] = (LibavH264Encoder(bitrate=bitrate, repeat=True, iperiod=int(fps), framerate=int(round(fps))),
                                  FileOutput(str(self.sd / f"video_{nome}.h264"), pts=str(self.sd / f"pts_{nome}.txt")))
        for nome in ("right", "left"):
            if nome in self.enc:
                self.cams[nome].start_recording(*self.enc[nome])
            else:
                self.cams[nome].start()

    def coppia(self, attesa_s=1.0):
        """l'ultima coppia sincronizzata NUOVA: (rif 'right', altra 'left', t_ms dello scatto, indice) o None."""
        t0 = time.monotonic()
        while time.monotonic() - t0 < attesa_s:
            with self.lock:
                r, l = self.ult.get("right"), self.ult.get("left")
            if r and l and abs(r[1] - l[1]) <= SYNC_MAX_NS and r[2] != self.preso:
                self.preso = r[2]
                return r[0], l[0], r[1] // 1_000_000, r[2]
            with self.nuova:
                self.nuova.wait(0.05)
        return None

    def salute(self):
        """per il registro (C4 asmile-sicurezza): fotogrammi, buchi > 100 ms e buco massimo per camera dall'ultima chiamata."""
        with self.lock:
            out = {n: dict(fotogrammi=c[0], buchi_100ms=c[1], buco_max_ms=round(c[2], 1)) for n, c in self.conta.items()}
            self.conta = {n: [0, 0, 0.0] for n in self.conta}
        return out

    def chiudi(self):
        for nome, c in self.cams.items():
            try:
                c.stop_recording() if nome in self.enc else c.stop()
            except Exception:
                pass
            self.csv[nome].close()


class Replay:
    """verifica sul Mac: le coppie di una sessione registrata (video + frames_left/right.csv), una dopo l'altra.
    03/12: coppie per ORARIO DI SCATTO (sensor_ts_ns), mai per indice: nei file del giro 03/12 la destra e' partita 1
    fotogramma prima (il fotogramma N sinistro = N+1 destro), il sync degli scatti invece e' a posto (0,03 ms). Come
    training/virtuale/video_asmile_vede.py. Coppia scartata se i due scatti distano piu' di SYNC_MAX_NS."""
    def __init__(self, sessione, da=0):
        s = sessione.rstrip("/")
        vr, vl = ((s + "_right.h264", s + "_left.h264") if os.path.exists(s + "_right.h264")
                  else (os.path.join(s, "video_right.h264"), os.path.join(s, "video_left.h264")))
        cmd = lambda v: ["ffmpeg", "-nostdin", "-loglevel", "quiet", "-f", "h264", "-i", v, "-fps_mode", "passthrough",
                         "-pix_fmt", "gray", "-f", "rawvideo", "-"]
        self.p = [subprocess.Popen(cmd(v), stdout=subprocess.PIPE, stdin=subprocess.DEVNULL) for v in (vr, vl)]
        leggi = lambda n: [l.split(",") for l in open(os.path.join(s, f"frames_{n}.csv")).read().split("\n")[1:] if l.strip()]
        FL, FR = leggi("left"), leggi("right")
        self.t = [int(x[1]) for x in FL]                       # t_ms della sinistra (come prima)
        tsL = np.array([int(x[2]) for x in FL], np.int64)
        tsR = np.array([int(x[2]) for x in FR], np.int64)
        # per ogni fotogramma sinistro k: il destro con lo scatto piu' vicino (cerco in k-3..k+3) e lo scarto in ns
        self.jR, self.dts = [], []
        for k in range(len(tsL)):
            a = max(0, k - 3); w = tsR[a:k + 4]
            if len(w) == 0:
                self.jR.append(-1); self.dts.append(1 << 62); continue
            j = int(np.argmin(np.abs(w - tsL[k]))) + a
            self.jR.append(j); self.dts.append(int(abs(tsR[j] - tsL[k])))
        self.corretti = sum(1 for k, j in enumerate(self.jR) if j != k)
        self.scartati = 0
        self.i, self.da = -1, da
        self.jr, self.br = -1, None                            # ultimo destro letto (il flusso destro avanza soltanto)

    def _destra(self, j):
        while self.jr < j:
            b = self.p[0].stdout.read(W * H)
            if len(b) < W * H:
                return None
            self.jr += 1; self.br = b
        return self.br if self.jr == j else None               # j gia' passato: coppia persa (non si torna indietro)

    def coppia(self, attesa_s=None):
        while True:
            bl = self.p[1].stdout.read(W * H)
            self.i += 1
            if len(bl) < W * H or self.i >= len(self.t):
                return None
            j = self.jR[self.i]
            if j < 0 or self.dts[self.i] > SYNC_MAX_NS:
                self.scartati += 1; continue
            br = self._destra(j)
            if br is None:
                if self.jr < j:                                # video destro finito
                    return None
                self.scartati += 1; continue
            if self.i >= self.da:
                r, l = (np.frombuffer(x, np.uint8).reshape(H, W) for x in (br, bl))
                return r, l, self.t[self.i], self.i

    def salute(self):
        return {}

    def chiudi(self):
        for p in self.p:
            p.kill()


class Prova:
    """controllo della catena senza camere (Pi, prima di aprirle): N coppie finte a 15 fps (una stessa scena spostata)."""
    def __init__(self, n, fps=15):
        rng = np.random.default_rng(0)
        base = cv2_blur(rng.integers(0, 255, (H, W + 40), np.uint8))
        self.r, self.l = base[:, 20:20 + W].copy(), base[:, 8:8 + W].copy()
        self.n, self.i, self.dt = n, -1, 1000.0 / fps

    def coppia(self, attesa_s=None):
        self.i += 1
        return None if self.i >= self.n else (self.r, self.l, int(self.i * self.dt), self.i)

    def salute(self):
        return {}

    def chiudi(self):
        pass


def cv2_blur(x):
    import cv2
    return cv2.GaussianBlur(x, (5, 5), 0)
