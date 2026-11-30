#!/usr/bin/env python3
"""servizio.py — avoid_collision a bordo di asmile #001 (LIVELLO 1). Daniele 30/11.

CATENA (un solo padrone del servo, GPIO12 = speed_limiter_v3):
  LIVELLO 1  avoid_collision (questo): camere -> profondita' -> ostacoli nel corridoio -> FRENATA / EMERGENZA / stretto.
             Scrive /run/asmile/avoid_collision.json (atomico) a ogni campione: e' anche il suo battito.
  LIVELLO 2  speed_limiter_v3: esegue la richiesta con la PRECEDENZA sul suo comando (avoid prende sempre il comando).
             Ridondanza 1: se avoid_collision COMANDAVA e tace (morto, camera ferma, troppo in ritardo) con la bici in moto,
             il limiter frena da solo fino a passo d'uomo.
  LIVELLO 3  master_switch: se muore il limiter mentre avoid chiede di frenare, frena il master (riserva.py) invece di
             rilasciare. Ridondanza 2.
  Tutti scrivono nel REGISTRO UNICO con timestamp (/data/logging/avoid_collision/*.jsonl, registro.py).

SORGENTE: segue gli h264 della sessione del registratore mentre crescono (non tocca le camere ne' il registratore),
t_ms del fotogramma da frames_left.csv (stesso orologio del sensor_hub). Corridoio dal sensor_hub live
(/dev/shm/asmile_hub.json, 50 Hz: sterzo, ruota, imbardata). Se l'elaborazione resta indietro piu' di ritardo_max_s, salta
fotogrammi (mai decidere su immagini vecchie) e lo scrive nel registro.

Uso:  python3 -m avoid_collision.servizio                 # OMBRA: calcola e registra, comanda=false
      python3 -m avoid_collision.servizio --comanda       # SOLO col vai di Daniele (deploy via asmile-sicurezza)
"""
import argparse
import csv
import glob
import json
import os
import subprocess
import sys
import threading
import time

import numpy as np
import cv2

HERE = os.path.dirname(os.path.abspath(__file__))
AUT = os.path.abspath(os.path.join(HERE, ".."))
ROOT = os.path.abspath(os.path.join(AUT, "..", ".."))
sys.path.insert(0, AUT); sys.path.insert(0, os.path.join(ROOT, "logger", "depth"))
from corridoio import Corridoio, VelRuota          # noqa: E402
from avoid_collision.percezione import Percezione, carica_config   # noqa: E402
from avoid_collision.decisione import Decisore, profili            # noqa: E402
from avoid_collision.registro import Registro                      # noqa: E402

W, H = 1280, 800
SESSIONI = ["/home/asmile/training_sessions", "/data/training_sessions"]
RITARDO_MAX_S = 0.4


def scrivi_atomico(path, d):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    tmp = path + ".tmp"
    with open(tmp, "w") as f:
        json.dump(d, f, separators=(",", ":"))
    os.replace(tmp, path)


class CodaH264:
    """decodifica in grigio un .h264 che cresce (tail -f | ffmpeg); un fotogramma alla volta."""
    def __init__(self, path):
        # bassa latenza (30/11, prova a banco): senza, ffmpeg aspetta ~5 MB di dati prima di decodificare = 8 s di ritardo
        # -fps_mode passthrough: l'h264 delle camere non ha timestamp; senza, ffmpeg SCARTA fotogrammi (3 su 30 alla prova
        # a banco 30/11) e l'indice non corrisponde piu' a frames_left.csv (tempi sbagliati).
        cmd = (f"tail -c +1 -f '{path}' | ffmpeg -loglevel error -probesize 32 -analyzeduration 0 -fflags nobuffer "
               f"-flags low_delay -framerate 15 -f h264 -i - -fps_mode passthrough -pix_fmt gray -f rawvideo -")
        self.p = subprocess.Popen(["bash", "-c", cmd], stdout=subprocess.PIPE, bufsize=W * H * 2, start_new_session=True)

    def leggi(self):
        buf = self.p.stdout.read(W * H)
        return None if len(buf) < W * H else np.frombuffer(buf, np.uint8).reshape(H, W)

    def chiudi(self):
        try:
            os.killpg(self.p.pid, 9)                    # bash + tail -f + ffmpeg (tail -f non finirebbe mai da solo)
        except Exception:
            pass


class TempiFotogrammi:
    """t_ms del fotogramma i da frames_left.csv che cresce (riletto in coda quando serve)."""
    def __init__(self, path):
        self.path, self.t, self.pos = path, [], 0

    def get(self, i):
        while i >= len(self.t):
            with open(self.path) as f:
                f.seek(self.pos)
                nuovo = f.read()
            if not nuovo.endswith("\n"):
                nuovo = nuovo[:nuovo.rfind("\n") + 1]
            if not nuovo:
                return None
            self.pos += len(nuovo.encode())
            for riga in nuovo.splitlines():
                p = riga.split(",")
                if p and p[0].isdigit():
                    self.t.append(int(p[1]))
        return self.t[i]


class Hub(threading.Thread):
    """sensor_hub live a 50 Hz -> corridoio aggiornato in modo causale (stesso orologio t_ms delle camere)."""
    def __init__(self, path, cor, vr):
        super().__init__(daemon=True)
        self.path, self.cor, self.vr = path, cor, vr
        self.lock, self.t_ult, self.v, self.vivo = threading.Lock(), None, 0.0, False

    def run(self):
        m_prec = None
        while True:
            try:
                m = os.stat(self.path).st_mtime_ns
                if m != m_prec:
                    m_prec = m
                    d = json.load(open(self.path))
                    t = int(d["t_ms"]) / 1000.0
                    if d.get("enc_steer_raw") not in ("", None) and d.get("enc_wheel_cum") not in ("", None) and d.get("imu_gz_dps") not in ("", None):
                        with self.lock:
                            v = self.vr.update(t, int(float(d["enc_wheel_cum"])))
                            self.cor.update(t, int(float(d["enc_steer_raw"])), v, float(d["imu_gz_dps"]))
                            self.t_ult, self.v, self.vivo = t, self.cor.v_f, True
            except (OSError, ValueError, KeyError):
                pass
            time.sleep(0.01)


def sessione_attiva():
    c = [s for b in SESSIONI for s in glob.glob(os.path.join(b, "session_*")) if os.path.isdir(s)]
    return max(c, key=os.path.getmtime) if c else None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--comanda", action="store_true", help="il limiter esegue le richieste (solo col vai di Daniele)")
    ap.add_argument("--unita", default="asmile-001")
    ap.add_argument("--sessione", default=None)
    ap.add_argument("--hub", default=None, help="(prova a banco) stato live del hub")
    ap.add_argument("--uscita", default=None, help="(prova a banco) file della richiesta al limiter")
    ap.add_argument("--registro", default=None, help="(prova a banco) cartella del registro")
    ap.add_argument("--limiti", default=None, help="(prova a banco) calib sterzo dell'unita'")
    ap.add_argument("--max-campioni", type=int, default=None)
    a = ap.parse_args()
    cfg = carica_config(a.unita); S = dict(cfg["servizio"])
    for k in ("hub", "uscita"):
        if getattr(a, k):
            S[k] = getattr(a, k)
    if a.registro:
        S["registro_dir"] = a.registro
    reg = Registro(S["registro_dir"], "avoid_collision")
    reg.scrivi("avvio", comanda=a.comanda, unita=a.unita)
    from stereo_common import Calib
    cal = Calib.load(os.path.join(ROOT, cfg["camera"]["calib"])); R = cal.rectify()
    B = float(np.linalg.norm(cal.T)) / (1000.0 if np.linalg.norm(cal.T) > 10 else 1.0)
    per = Percezione(cfg, R["focal_px"], R["P1"][0, 2], B)
    lim = json.load(open(a.limiti or f"/data/steering_limits_{a.unita}.json"))
    cor = Corridoio(a.unita, calib=lim); vr = VelRuota(cor.par["m_per_count_ruota"])
    dec = Decisore(cfg, profili(a.unita), cor.hw)
    hub = Hub(S["hub"], cor, vr); hub.start()
    seq = 0
    while True:
        sd = a.sessione or sessione_attiva()
        if sd is None:
            reg.scrivi("errore", motivo="nessuna sessione del registratore"); time.sleep(2); continue
        reg.scrivi("sessione", sessione=os.path.basename(sd))
        # cam0 = DESTRA su #001: la vista di riferimento (sinistra in rettifica) e' il file 'right' (come nel Mac).
        # Sul Pi i video stanno DENTRO la cartella (video_right.h264), sul Mac accanto (session_X_right.h264).
        dentro = os.path.exists(os.path.join(sd, "video_right.h264"))
        vr_, vl_ = ((os.path.join(sd, "video_right.h264"), os.path.join(sd, "video_left.h264")) if dentro
                    else (sd + "_right.h264", sd + "_left.h264"))
        qL, qR = CodaH264(vr_), CodaH264(vl_)
        tf = TempiFotogrammi(os.path.join(sd, "frames_left.csv"))
        i = -1
        try:
            while True:
                Lr, Rr = qL.leggi(), qR.leggi()
                if Lr is None or Rr is None:
                    reg.scrivi("errore", motivo="video finito o decoder fermo"); break
                i += 1
                if i % S["ogni_n_fotogrammi"]:
                    continue
                t_ms = tf.get(i)
                if t_ms is None:
                    continue
                with hub.lock:
                    t_hub, v = hub.t_ult, hub.v
                ritardo = (t_hub - t_ms / 1000.0) if t_hub is not None else None
                if ritardo is None or ritardo > S.get("ritardo_max_s", RITARDO_MAX_S):
                    reg.scrivi("salto", f=i, ritardo_s=ritardo)       # immagine vecchia: niente decisione, niente battito
                    continue
                t0 = time.monotonic()
                L = cv2.remap(Lr, R["m1x"], R["m1y"], cv2.INTER_LINEAR); Rx = cv2.remap(Rr, R["m2x"], R["m2y"], cv2.INTER_LINEAR)
                with hub.lock:
                    piano, blobs = per.misura(per.disparita(L, Rx), cor)
                x = dec.passo(t_ms / 1000.0, v, blobs, piano is None)
                seq += 1
                msg = dict(t_mono=round(time.monotonic(), 4), seq=seq, t_ms=t_ms, f=i, comanda=a.comanda, v=round(v, 3),
                           ritardo_s=round(ritardo, 3), calcolo_s=round(time.monotonic() - t0, 3), **x)
                scrivi_atomico(S["uscita"], msg)
                if a.max_campioni and seq >= a.max_campioni:
                    return
                reg.scrivi(x["livello"] or "campione", **{k: msg[k] for k in ("seq", "t_ms", "f", "v", "d", "motivo", "cieco",
                                                                                "ritardo_s", "calcolo_s", "a_voluta", "comanda")},
                           blob=[(b["d"], b["xr0"], b["xr1"], b["h"]) for b in blobs[:4]])
        finally:
            qL.chiudi(); qR.chiudi()
        if a.sessione:
            break
        time.sleep(1.0)


if __name__ == "__main__":
    main()
