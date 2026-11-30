#!/usr/bin/env python3
"""camere_dirette.py — le due OV9281 di #001 lette DIRETTAMENTE (Daniele 30/11: "le immagini devono arrivare immediate al
Raspi, MIPI le porta veloci e con qualita', lato software non possiamo essere cosi' lenti").

Prima: rpicam-vid -> h264 su disco -> avoid_collision rileggeva il file (tail + ffmpeg) = 0,47 s di ritardo.
Ora un solo processo apre le due camere con picamera2 e per OGNI fotogramma:
  1. copia il piano Y (grigio 1280x800) in memoria condivisa /dev/shm/asmile_cam_<left|right> appena il fotogramma esce
     dall'ISP: avoid_collision lo prende da li' (ritardo = esposizione + ISP, pochi ms, niente codifica/decodifica)
  2. lo passa all'encoder h264 per la registrazione: STESSI file del vecchio registratore (video_left/right.h264,
     pts_*.txt, frames_*.csv con t_ms = SensorTimestamp, lo stesso orologio del sensor_hub) -> pipeline del Mac invariata.
Sync delle due camere: rpi::SyncMode di libcamera (cam0 server, cam1 client), come rpicam-vid --sync.

Memoria condivisa (un file per camera, una sola casella con seqlock):
  [0:8] seq (int64, dispari = scrittura in corso)  [8:16] sensor_ts_ns  [16:24] indice fotogramma  [64:] Y 1280x800
Lettore: legge seq, copia, rilegge seq; se uguale e pari il fotogramma e' intero (LettoreDiretto qui sotto).

Uso:  python3 camere_dirette.py [--fps 15] [--sessione DIR]      (master_switch lo lancia al posto di dual_cam_recorder
      quando esiste /data/camere_dirette)"""
import argparse
import mmap
import os
import signal
import struct
import sys
import time
from datetime import datetime
from pathlib import Path

import numpy as np

W, H = 1280, 800
HDR = 64
SHM = "/dev/shm/asmile_cam_{}"
SESSIONS_DIR = Path.home() / "training_sessions"
BITRATE = 5_000_000


class CasellaCondivisa:
    """scrittore: una casella per camera in /dev/shm, seqlock (il lettore non vede mai un fotogramma a meta')."""
    def __init__(self, nome):
        self.path = SHM.format(nome)
        fd = os.open(self.path, os.O_CREAT | os.O_RDWR, 0o666)
        os.ftruncate(fd, HDR + W * H)
        self.mm = mmap.mmap(fd, HDR + W * H); os.close(fd)
        self.img = np.frombuffer(self.mm, np.uint8, W * H, HDR).reshape(H, W)
        self.seq = 0

    def scrivi(self, y, ts_ns, idx):
        self.seq += 1; self.mm[0:8] = struct.pack("<q", self.seq)              # dispari: scrittura in corso
        self.img[:] = y
        self.mm[8:24] = struct.pack("<qq", ts_ns, idx)
        self.seq += 1; self.mm[0:8] = struct.pack("<q", self.seq)              # pari: fotogramma intero


class LettoreDiretto:
    """lettore (avoid_collision): l'ultimo fotogramma intero di una camera, o None se non ce n'e' uno nuovo."""
    def __init__(self, nome):
        self.path = SHM.format(nome); self.mm = None; self.ult = -1

    def apri(self):
        if self.mm is None and os.path.exists(self.path):
            fd = os.open(self.path, os.O_RDONLY)
            self.mm = mmap.mmap(fd, HDR + W * H, prot=mmap.PROT_READ); os.close(fd)
        return self.mm is not None

    def ultimo(self):
        if not self.apri():
            return None
        for _ in range(5):
            s1 = struct.unpack("<q", self.mm[0:8])[0]
            if s1 % 2:
                time.sleep(0.0005); continue
            img = np.frombuffer(self.mm, np.uint8, W * H, HDR).reshape(H, W).copy()
            ts, idx = struct.unpack("<qq", self.mm[8:24])
            if struct.unpack("<q", self.mm[0:8])[0] == s1:
                if s1 == self.ult:
                    return None
                self.ult = s1
                return img, ts, idx
        return None


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--fps", type=float, default=15); ap.add_argument("--sessione", default=None)
    ap.add_argument("--senza-video", action="store_true", help="solo memoria condivisa (prove di latenza)")
    ap.add_argument("--esposizione", default="corta", choices=["corta", "normale"]); a = ap.parse_args()
    # 30/11: all'OFF il master chiude le camere con 'killall -9 rpicam-vid' (_kill_camera_zombies), non chiude il registratore:
    # col nome del processo 'rpicam-vid' veniamo chiusi come le camere del vecchio registratore (master invariato).
    try:
        import ctypes
        ctypes.CDLL(None).prctl(15, b"rpicam-vid", 0, 0, 0)          # PR_SET_NAME
    except Exception:
        pass
    from picamera2 import Picamera2, MappedArray
    from picamera2.encoders import LibavH264Encoder
    from picamera2.outputs import FileOutput
    from libcamera import controls

    sd = Path(a.sessione) if a.sessione else SESSIONS_DIR / f"session_{datetime.now():%Y%m%d_%H%M%S}"
    sd.mkdir(parents=True, exist_ok=True)
    # nomi come il vecchio registratore: 'left' = cam0 (su #001 fisicamente la DESTRA, calib order=RL), 'right' = cam1
    cams, enc, csvs = {}, {}, {}
    t_avvio = time.monotonic()
    for idx, nome, ruolo in ((1, "right", "Client"), (0, "left", "Server")):      # client prima, poi server (come rpicam)
        c = Picamera2(idx)
        ctr = {"FrameRate": a.fps}
        if a.esposizione == "corta":                       # meno mosso in bici (AE con tempi brevi, guadagno piu' alto)
            ctr["AeExposureMode"] = controls.AeExposureModeEnum.Short
        try:
            ctr["SyncMode"] = getattr(controls.rpi.SyncModeEnum, ruolo)
        except AttributeError:
            print(f"[camere] {nome}: libcamera senza SyncMode, camere NON sincronizzate", flush=True)
        cfg = c.create_video_configuration(main={"size": (W, H), "format": "YUV420"}, buffer_count=6, controls=ctr)
        c.configure(cfg)
        cas = CasellaCondivisa(nome)
        f = open(sd / f"frames_{nome}.csv", "w", buffering=1)
        f.write("frame,t_ms,sensor_ts_ns,exposure_us,rx_minus_sensor_ms\n")
        csvs[nome] = f
        stato = {"n": 0}

        def cb(req, cas=cas, f=f, stato=stato):
            md = req.get_metadata(); ts = int(md.get("SensorTimestamp", 0))
            with MappedArray(req, "main") as m:
                cas.scrivi(m.array[:H, :W], ts, stato["n"])
            rx = time.monotonic_ns() / 1e6 - ts / 1e6
            f.write(f"{stato['n']},{ts // 1_000_000},{ts},{md.get('ExposureTime', '')},{rx:.1f}\n")
            stato["n"] += 1
        c.pre_callback = cb
        cams[nome] = c
        if not a.senza_video:
            e = LibavH264Encoder(bitrate=BITRATE, repeat=True, iperiod=int(a.fps), framerate=int(round(a.fps)))   # PyAV: fps intero
            enc[nome] = (e, FileOutput(str(sd / f"video_{nome}.h264"), pts=str(sd / f"pts_{nome}.txt")))
    for nome in ("right", "left"):
        if nome in enc:
            cams[nome].start_recording(enc[nome][0], enc[nome][1])
        else:
            cams[nome].start()
    print(f"[camere] sessione {sd} fps {a.fps} avviate in {time.monotonic() - t_avvio:.1f} s", flush=True)

    fine = {"ora": False}
    signal.signal(signal.SIGTERM, lambda *_: fine.update(ora=True)); signal.signal(signal.SIGINT, lambda *_: fine.update(ora=True))
    padre = os.getppid()
    while not fine["ora"]:
        time.sleep(0.2)
        if os.getppid() != padre:          # 30/11: il master (via sudo) l'ha chiuso all'OFF ma noi restavamo vivi con le camere
            print("[camere] padre morto: chiudo", flush=True)      # aperte -> all'ON 'recorder failed 5 times'
            break
    for nome, c in cams.items():
        try:
            c.stop_recording() if nome in enc else c.stop()
        except Exception:
            pass
        csvs[nome].close()


if __name__ == "__main__":
    sys.exit(main())
