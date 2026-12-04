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
    def __init__(self, path, da_fine=False):
        # bassa latenza (30/11, prova a banco): senza, ffmpeg aspetta ~5 MB di dati prima di decodificare = 8 s di ritardo
        # -fps_mode passthrough: l'h264 delle camere non ha timestamp; senza, ffmpeg SCARTA fotogrammi (3 su 30 alla prova
        # a banco 30/11) e l'indice non corrisponde piu' a frames_left.csv (tempi sbagliati).
        # tail -s 0.02: su Linux/overlay tail -f controlla il file ogni 1 s (niente inotify) -> 1,7 s di ritardo (Pi 30/11)
        sl = " -s 0.02" if sys.platform.startswith("linux") else ""
        # da_fine (Pi, 30/11): si parte dalla FINE del file (serve --inline nel registratore): niente rincorsa della sessione,
        # che portava il Pi al massimo e il Pololu in sottotensione (2 cadute). -threads 1: il decoder a piu' thread
        # tratteneva 20 fotogrammi (1,33 s).
        da = "-c 0" if da_fine else "-c +1"
        cmd = (f"tail {da} -f{sl} '{path}' | ffmpeg -loglevel error -probesize 32 -analyzeduration 0 -fflags nobuffer "
               f"-flags low_delay -threads 1 -framerate 15 -f h264 -i - -fps_mode passthrough -pix_fmt gray -f rawvideo -")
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
    def __init__(self, path, da_fine=False):
        self.path, self.t, self.pos = path, [], 0

    def ultimo(self):
        """t_ms dell'ultimo fotogramma scritto (per la sorgente 'da_fine': il fotogramma appena decodificato e' l'ultimo)."""
        self.get(10 ** 9)
        return self.t[-1] if self.t else None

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


def per_limiter(msg):
    """il limiter esegue solo frenata/emergenza/stretto: il PRONTO di avoid gli arriva come 'frenata' con a_voluta 0, che
    attuazione.py (avoid) esegue come sola corsa a vuoto a 25 gradi. Nel registro di avoid resta 'pronto'."""
    if msg.get("livello") == "pronto":
        return dict(msg, livello="frenata", pronto=True)
    return msg


def compensa_ritardo(blobs, v, ritardo):
    """prova al muro 30/11: l'immagine ha 'ritardo' secondi; nel frattempo la bici ha fatto v*ritardo metri verso
    l'ostacolo. Si decide sulla distanza VERA di adesso (d e z calano), non su quella dello scatto."""
    s = max(0.0, v) * max(0.0, ritardo or 0.0)
    if s <= 0:
        return blobs
    out = []
    for b in blobs:
        b = dict(b); b["d_img"] = b["d"]; b["d"] = round(b["d"] - s, 2); b["z"] = round(b.get("z", b["d"]) - s, 2)
        out.append(b)
    return out


class RettificaVeloce:
    """camere dirette 30/11: invece di rettificare a 1280x800 (16 ms su un core) e poi ridurre, dimezza l'immagine grezza
    (INTER_AREA), rettifica a 640x400 con le mappe dimezzate e riduce alla scala di lavoro. Stesso risultato (verificato
    su coppie vere di #001), ~5 ms."""
    def __init__(self, R, fatt):
        self.fatt = fatt
        h = lambda m: cv2.resize(m, (W // 2, H // 2), interpolation=cv2.INTER_LINEAR) * 0.5
        self.m1 = cv2.convertMaps(h(R["m1x"]), h(R["m1y"]), cv2.CV_16SC2)
        self.m2 = cv2.convertMaps(h(R["m2x"]), h(R["m2y"]), cv2.CV_16SC2)

    def __call__(self, Lraw, Rraw):
        out = []
        for img, (a, b) in ((Lraw, self.m1), (Rraw, self.m2)):
            m = cv2.resize(img, (W // 2, H // 2), interpolation=cv2.INTER_AREA)
            m = cv2.remap(m, a, b, cv2.INTER_LINEAR)
            out.append(cv2.resize(m, None, fx=self.fatt * 2, fy=self.fatt * 2, interpolation=cv2.INTER_AREA))
        return out


def coppie_dirette(max_diff_ms=5.0):
    """camere lette DIRETTAMENTE (pi/camera/camere_dirette.py, memoria condivisa): l'ultima coppia sincronizzata appena
    esce dall'ISP, niente h264. Riferimento = cam1 ('right', come i file), l'altra = cam0 ('left'). Coppia valida se i due
    SensorTimestamp distano meno di max_diff_ms; altrimenti si aspetta il fotogramma gemello."""
    sys.path.insert(0, os.path.join(ROOT, "pi", "camera"))
    from camere_dirette import LettoreDiretto
    lR, lL = LettoreDiretto("right"), LettoreDiretto("left")
    ultR = ultL = None
    while True:
        a, b = lR.ultimo(), lL.ultimo()
        ultR, ultL = a or ultR, b or ultL
        if (a or b) and ultR and ultL and abs(ultR[1] - ultL[1]) / 1e6 <= max_diff_ms:
            yield ultR[0], ultL[0], ultR[1] // 1_000_000, ultR[2]
            ultR = ultL = None
        else:
            time.sleep(0.002)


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
    ap.add_argument("--fattore", type=float, default=0.25, help="scala di lavoro della stereo (Pi: 0.25 = 320x200)")
    ap.add_argument("--da-fine", action="store_true", help="parti dalla fine del video (Pi, registratore con --inline)")
    ap.add_argument("--diretta", action="store_true", help="camere lette direttamente (pi/camera/camere_dirette.py), niente h264")
    ap.add_argument("--thread", type=int, default=2, help="thread OpenCV (camere dirette)")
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
    per = Percezione(cfg, R["focal_px"], R["P1"][0, 2], B, fattore=a.fattore, cy_full=R["P1"][1, 2])
    lim = json.load(open(a.limiti or f"/data/steering_limits_{a.unita}.json"))
    cor = Corridoio(a.unita, calib=lim); vr = VelRuota(cor.par["m_per_count_ruota"])
    dec = Decisore(cfg, profili(a.unita), cor.hw + cfg["decisione"].get("margine_laterale_m", 0.0))   # 04/12: cor.hw = 0,65 (corridoio 1,30), margine 0
    reg.scrivi("corridoio", larghezza_m=round(2 * dec.hw, 2))
    # REGOLA Daniele 02/12: anche le decisioni della policy (in ombra, non comanda) sempre registrate, stesso orologio
    try:
        from policy.ombra import PolicyOmbra
        pol = PolicyOmbra(reg, a.unita)
    except Exception as e:                       # policy assente o rotta: avoid lavora come prima, e lo scrive
        reg.scrivi("policy_spenta", motivo=f"import: {e!r}"[:300])

        class _Niente:
            def passo(self, *a_, **k_):
                return None
        pol = _Niente()
    hub = Hub(S["hub"], cor, vr); hub.start()
    seq = 0
    if a.diretta:
        cv2.setNumThreads(a.thread)
        rv = RettificaVeloce(R, per.fatt)
        reg.scrivi("sessione", sessione="camere dirette (memoria condivisa)", thread=a.thread)
        for Lr, Rr, t_ms, i in coppie_dirette():
            with hub.lock:
                t_hub, v = hub.t_ult, hub.v
            ritardo = (t_hub - t_ms / 1000.0) if t_hub is not None else None
            if ritardo is None or ritardo > S.get("ritardo_max_s", RITARDO_MAX_S):
                reg.scrivi("salto", f=i, ritardo_s=ritardo); continue
            t0 = time.monotonic()
            Lh, Rh = rv(Lr, Rr)
            with hub.lock:
                piano, blobs = per.misura(per.disparita_ridotta(Lh, Rh), cor)
            blobs = compensa_ritardo(blobs, v, ritardo)
            x = dec.passo(t_ms / 1000.0, v, blobs, piano is None)
            seq += 1
            # eta' vera dell'immagine al momento della decisione (orologio dello scatto = CLOCK_BOOTTIME del Pi)
            eta = time.clock_gettime(time.CLOCK_BOOTTIME) - t_ms / 1000.0
            msg = dict(t_mono=round(time.monotonic(), 4), seq=seq, t_ms=t_ms, f=i, comanda=a.comanda, v=round(v, 3), piano=per.piano_usato,
                       ritardo_s=round(ritardo, 3), eta_img_s=round(eta, 3), calcolo_s=round(time.monotonic() - t0, 3), **x)
            scrivi_atomico(S["uscita"], per_limiter(msg))
            if a.max_campioni and seq >= a.max_campioni:
                return
            reg.scrivi(x["livello"] or "campione", **{k: msg[k] for k in ("seq", "t_ms", "f", "v", "d", "motivo", "cieco",
                                                                            "ritardo_s", "eta_img_s", "calcolo_s", "a_voluta", "comanda")},
                       blob=[(b["d"], b["xr0"], b["xr1"], b["h"]) for b in blobs[:4]])
            try:                                   # asmile-sicurezza 02/12: la policy in ombra non puo' fermare avoid
                pol.passo(seq, t_ms, v, blobs, piano is None)
            except Exception:
                pass
        return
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
        qL, qR = CodaH264(vr_, da_fine=a.da_fine), CodaH264(vl_, da_fine=a.da_fine)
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
                t_ms = tf.ultimo() if a.da_fine else tf.get(i)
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
                blobs = compensa_ritardo(blobs, v, ritardo)
                x = dec.passo(t_ms / 1000.0, v, blobs, piano is None)
                seq += 1
                msg = dict(t_mono=round(time.monotonic(), 4), seq=seq, t_ms=t_ms, f=i, comanda=a.comanda, v=round(v, 3), piano=per.piano_usato,
                           ritardo_s=round(ritardo, 3), calcolo_s=round(time.monotonic() - t0, 3), **x)
                scrivi_atomico(S["uscita"], per_limiter(msg))
                if a.max_campioni and seq >= a.max_campioni:
                    return
                reg.scrivi(x["livello"] or "campione", **{k: msg[k] for k in ("seq", "t_ms", "f", "v", "d", "motivo", "cieco",
                                                                                "ritardo_s", "calcolo_s", "a_voluta", "comanda")},
                           blob=[(b["d"], b["xr0"], b["xr1"], b["h"]) for b in blobs[:4]])
                try:                                   # asmile-sicurezza 02/12: la policy in ombra non puo' fermare avoid
                    pol.passo(seq, t_ms, v, blobs, piano is None)
                except Exception:
                    pass
        finally:
            qL.chiudi(); qR.chiudi()
        if a.sessione:
            break
        time.sleep(1.0)


if __name__ == "__main__":
    main()
