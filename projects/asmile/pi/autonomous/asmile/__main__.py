"""Asmile a bordo: python -m asmile  (da pi/autonomous, col venv /data/seg/venv).

Un ciclo: coppia dalle camere -> ingresso (rettifica+ritaglio 512x288) -> depth stereo (ogni coppia che il ritmo concede)
+ segmentazione (al suo ritmo, in parallelo sul Pi) -> guida (oggetti, decisione, policy) -> registro e richiesta al limiter.
I video per il maestro li scrivono le camere stesse, sempre, anche se il calcolo si ferma (5V basso).
Manifesto (quali pacchetti, quali modelli, che ritmi): config/asmile_<unita>.json.

Uso sul Pi:  python -m asmile                          (lo lancia dual_cam_recorder.py quando esiste /data/asmile_bordo)
Verifica sul Mac:  python -m asmile --replay SESSIONE --sensori CSV --modelli ~/.asmile_seg_models/pi --registro /tmp/x
"""
import argparse
import json
import os
import signal
import sys
import threading
import time
from datetime import datetime
from pathlib import Path

AUT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
ROOT = os.path.abspath(os.path.join(AUT, "..", ".."))
sys.path.insert(0, AUT); sys.path.insert(0, os.path.join(ROOT, "logger", "depth"))

SESSIONI = Path.home() / "training_sessions"
REGISTRATORE = os.path.join(ROOT, "pi", "camera", "dual_cam_recorder.py")
COMANDA_OK = "/data/asmile_comanda_ok"           # C5: --comanda solo se Daniele ha creato questo file e il limiter non e' in ombra
LIMITER_OMBRA = "/data/limiter_ombra"
STATO = {"camere_aperte": False, "vero": False}


def carica_pacchetti():
    global np, VERSIONE, camere, ingresso, depth, segmentazione, guida, ritmo
    import numpy as np
    from asmile import VERSIONE
    from asmile import camere, ingresso, depth, segmentazione, guida, ritmo


class RegistroSicuro:
    """C2: il registro non puo' mai far cadere Asmile (disco pieno, permessi): un errore di scrittura si conta e basta."""
    def __init__(self, cartella, chi):
        self.persi = 0
        try:
            from avoid_collision.registro import Registro
            self.r = Registro(cartella, chi)
        except Exception as e:
            self.r = None; print(f"[asmile] registro non aperto: {e!r}", flush=True)

    def scrivi(self, cosa, **d):
        try:
            if self.r is not None:
                self.r.scrivi(cosa, **d)
        except Exception:
            self.persi += 1

    def chiudi(self):
        try:
            if self.r is not None:
                self.r.chiudi()
        except Exception:
            pass


def limita_thread(core, nice):
    """C4: la visione su core suoi e con priorita' piu' bassa: camere/encoder, sensor_hub e limiter hanno la precedenza.
    Solo Linux (il thread chiamante; i thread di onnxruntime creati dopo ereditano il core)."""
    try:
        os.sched_setaffinity(0, set(core))
        os.setpriority(os.PRIO_PROCESS, threading.get_native_id(), nice)
    except (AttributeError, OSError):
        pass


def manifesto(unita, path=None):
    return json.load(open(path or os.path.join(ROOT, "config", f"asmile_{unita.split('-')[-1]}.json")))


class SegParallela(threading.Thread):
    """sul Pi la segmentazione gira su core suoi mentre la depth prende le coppie: ultima immagine -> classi."""
    def __init__(self, seg, rit, core=None, nice=10):
        super().__init__(daemon=True)
        self.seg, self.rit, self.core, self.nice = seg, rit, core, nice
        self.c = threading.Condition(); self.img = None; self.out = None; self.ms = None

    def dai(self, img, t_s):
        with self.c:
            self.img = (img, t_s); self.c.notify()

    def run(self):
        if self.core:
            limita_thread(self.core, self.nice)
        while True:
            with self.c:
                while self.img is None:
                    self.c.wait()
                img, t_s = self.img; self.img = None
            if not self.rit.tocca("seg", t_s):
                continue
            t0 = time.monotonic(); cls = self.seg.classi(img); self.ms = round((time.monotonic() - t0) * 1000, 1)
            self.out = (cls, t_s)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--unita", default="asmile-001"); ap.add_argument("--manifesto", default=None)
    ap.add_argument("--modelli", default=None, help="cartella dei modelli (default: quella del manifesto)")
    ap.add_argument("--registro", default=None); ap.add_argument("--sessione", default=None)
    ap.add_argument("--replay", default=None, help="(Mac) sessione registrata al posto delle camere")
    ap.add_argument("--sensori", default=None, help="(Mac) CSV del sensor_hub della sessione di replay")
    ap.add_argument("--da", type=int, default=0); ap.add_argument("--max", type=int, default=None)
    ap.add_argument("--comanda", action="store_true", help="la richiesta al limiter comanda (SOLO col vai di Daniele)")
    ap.add_argument("--prova", type=int, default=0, help="N coppie finte senza camere (controllo della catena e dei ms sul Pi)")
    a = ap.parse_args()
    vero = not (a.replay or a.prova); STATO["vero"] = vero      # True = sul Pi con le camere vere
    fine = {"ora": False}
    signal.signal(signal.SIGTERM, lambda *_: fine.update(ora=True)); signal.signal(signal.SIGINT, lambda *_: fine.update(ora=True))
    padre = os.getppid()
    if vero:
        try:                                             # 30/11: all'OFF il master fa 'killall -9 rpicam-vid': con questo nome
            import ctypes                                # Asmile si chiude come il vecchio registratore
            ctypes.CDLL(None).prctl(15, b"rpicam-vid", 0, 0, 0)
        except Exception:
            pass
    carica_pacchetti()
    M = manifesto(a.unita, a.manifesto); P = M["pacchetti"]; mod_dir = os.path.expanduser(a.modelli or M["cartella_modelli"])
    # 1) PRIMA le camere: la registrazione per il maestro non deve mai dipendere dalla visione
    if vero:
        # 03/12 sul Pi: depth a 128 ms invece di 76 perche' gli encoder video finivano sui core della depth. I thread delle camere
        # (callback ed encoder di picamera2) nascono adesso ed ereditano i core 0-1; poi la visione si sposta su 2-3 (e 1)
        limita_thread(P["camere"].get("core", [0, 1]), 0)
        sd = a.sessione or str(SESSIONI / f"session_{datetime.now():%Y%m%d_%H%M%S}")
        Pc = P["camere"]
        sorg = camere.Camere(sd, fps=Pc["fps"], bitrate=Pc["bitrate"], esposizione=Pc["esposizione"])
        STATO["camere_aperte"] = True
    elif a.replay:
        sorg = camere.Replay(a.replay, da=a.da)
    else:
        sorg = camere.Prova(a.prova)
    reg = RegistroSicuro(a.registro or M["registro"], "asmile")
    if vero:
        reg.scrivi("sessione", sessione=os.path.basename(sd))
    if a.comanda and (not os.path.exists(COMANDA_OK) or os.path.exists(LIMITER_OMBRA)):     # C5
        reg.scrivi("comanda_rifiutata", motivo=f"serve {COMANDA_OK} (lo crea Daniele) e niente {LIMITER_OMBRA}")
        a.comanda = False
    # 2) la visione: se un pacchetto o un modello non parte, Asmile lo scrive e continua a REGISTRARE
    try:
        if vero:
            limita_thread(P["depth"].get("core", [2, 3]), P["depth"].get("nice", 5))
        vis = Visione(a, M, P, mod_dir, reg, vero)
    except Exception as e:
        vis = None; reg.scrivi("errore", motivo=f"visione non partita: {e!r}"[:500])
        print(f"[asmile] visione non partita: {e!r}", flush=True)
    nd = 0; t_avvio = time.monotonic(); err = 0; t_stat = time.monotonic()
    try:
        while not fine["ora"]:
            try:
                if vero and os.getppid() != padre:      # il master l'ha chiuso all'OFF: niente camere lasciate aperte
                    reg.scrivi("fine", motivo="padre morto"); break
                if vero and time.monotonic() - t_stat >= 10:          # C4: salute delle camere nel registro ogni 10 s
                    t_stat = time.monotonic(); reg.scrivi("camere", **sorg.salute())
                if vis is None:                          # solo registrazione
                    if not vero:
                        break
                    time.sleep(0.2); continue
                c = sorg.coppia(1.0)
                if c is None:
                    if not vero:
                        break
                    reg.scrivi("errore", motivo="camere: nessuna coppia sincronizzata in 1 s"); continue
                nd += vis.passo(*c)
                if a.max and nd >= a.max:
                    break
            except Exception as e:                       # C2: niente esce dal ciclo: ne' Asmile ne' i video si fermano
                err += 1
                if err <= 20 or err % 100 == 0:
                    reg.scrivi("errore", motivo=f"passo: {e!r}"[:500], n=err)
                time.sleep(0.01)
    finally:
        sorg.chiudi()
        reg.scrivi("fine", decisioni=nd, errori=err, righe_registro_perse=reg.persi,
                   minuti=round((time.monotonic() - t_avvio) / 60, 2), ms_mediani=vis.riassunto() if vis else None)
        reg.chiudi()
        if vis is not None and not vero:
            print(json.dumps(dict(decisioni=nd, errori=err, ms_mediani=vis.riassunto())), flush=True)

class Visione:
    """ingresso -> depth (+ segmentazione) -> guida, col ritmo. passo(coppia) rende 1 se ha preso una decisione."""
    def __init__(self, a, M, P, mod_dir, reg, vero):
        from avoid_collision.percezione import carica_config
        from corridoio import Corridoio, VelRuota
        from stereo_common import Calib
        self.a, self.reg, self.vero = a, reg, vero
        self.S = carica_config(a.unita)["servizio"]
        cal = Calib.load(os.path.join(ROOT, M["calib"])); R = cal.rectify()
        n = float(np.linalg.norm(cal.T)); fB = R["focal_px"] * n / (1000.0 if n > 10 else 1.0)
        f, cx, cy = R["focal_px"], R["P1"][0, 2], R["P1"][1, 2]
        self.ing = ingresso.Ingresso(R)
        self.dep = depth.Depth(os.path.join(mod_dir, P["depth"]["modello"]), fB, P["depth"]["thread"])
        self.seg = segmentazione.Segmentazione(os.path.join(mod_dir, P["segmentazione"]["modello"]), P["segmentazione"]["thread"])
        self.rit = ritmo.Ritmo(P["depth"]["hz"], P["segmentazione"]["hz"])
        lim_p = f"/data/steering_limits_{a.unita}.json"
        lim = json.load(open(lim_p if os.path.exists(lim_p) else os.path.join(ROOT, M["limiti_sterzo"])))
        cor = Corridoio(a.unita, calib=lim); self.veic = guida.Veicolo(self.S["hub"], cor, VelRuota(cor.par["m_per_count_ruota"]))
        self.gui = guida.Guida(a.unita, f, cx, cy, cor, reg, uscita=self.S["uscita"] if vero else None, comanda=a.comanda,
                               montaggio_path=os.path.join(ROOT, M["montaggio"]))
        reg.scrivi("avvio", versione=VERSIONE, unita=a.unita, comanda=a.comanda, replay=a.replay, prova=a.prova,
                   pacchetti={k: {"versione": getattr(m, "VERSIONE", None), **P.get(k, {})}
                              for k, m in (("camere", camere), ("ingresso", ingresso), ("depth", depth),
                                           ("segmentazione", segmentazione), ("guida", guida), ("ritmo", ritmo))})
        self.sens, self.si = None, 0
        if a.replay:
            sys.path.insert(0, os.path.join(ROOT, "training", "segmentation", "dataset_corridoio"))
            from costruisci import _leggi_uno
            self.sens = _leggi_uno(a.sensori)
        self.par = None
        if vero:
            self.veic.start(); self.par = SegParallela(self.seg, self.rit, P["segmentazione"].get("core"), P["segmentazione"].get("nice", 10)); self.par.start()
        self.cls = self.t_cls = self.ms_seg = None
        self.storia = {"depth": [], "seg": [], "totale": []}

    def riassunto(self):
        return {k: (round(float(np.median(v)), 1) if v else None) for k, v in self.storia.items()}

    def passo(self, gR, gL, t_ms, fi):
        t_s = t_ms / 1000.0
        if self.sens is not None:                        # replay: sensori fino allo scatto (causale, come dal hub)
            while self.si < len(self.sens) and self.sens[self.si][0] <= t_s:
                self.veic.aggiorna(*self.sens[self.si]); self.si += 1
        t0 = time.monotonic()
        rif = self.ing(gR, "rif")
        if self.par is not None:
            self.par.dai(rif, t_s)
            if self.par.out is not None:
                self.cls, self.t_cls = self.par.out; self.ms_seg = self.par.ms
        elif self.rit.tocca("seg", t_s):
            t1 = time.monotonic(); self.cls = self.seg.classi(rif); self.t_cls = t_s
            self.ms_seg = round((time.monotonic() - t1) * 1000, 1)
        if not self.rit.tocca("depth", t_s):
            return 0
        t1 = time.monotonic()
        disp = self.dep.disparita(rif, self.ing(gL, "altra")); ms_dep = round((time.monotonic() - t1) * 1000, 1)
        if self.cls is None:
            return 0
        with self.veic.lock:
            v, t_hub = self.veic.v, self.veic.t_ult
        ritardo = (t_hub - t_s) if (self.vero and t_hub is not None) else 0.0
        if self.vero and (t_hub is None or ritardo > self.S.get("ritardo_max_s", 0.5)):
            self.reg.scrivi("salto", f=fi, ritardo_s=ritardo); return 0
        ms = dict(depth=ms_dep, seg=self.ms_seg, totale=round((time.monotonic() - t0) * 1000, 1), stato=self.rit.stato,
                  v5=self.rit.v5, temp=self.rit.temp)
        self.gui.passo(t_ms, fi, v, self.cls, self.dep.griglia(disp, self.gui.wc, self.gui.hc), ritardo, t_s - self.t_cls, ms)
        for k in self.storia:
            if ms.get(k) is not None:
                self.storia[k].append(ms[k])
        return 1

def ripiego(e):
    """C1: Asmile non e' riuscito ad aprire le camere (import rotto, manifesto, picamera2...): si torna al registratore vecchio
    (stesso PID, ASMILE_SKIP=1 = non rilancia Asmile) cosi' i video del giro ci sono comunque."""
    print(f"[asmile] non parto ({e!r}): ripiego sul registratore vecchio", flush=True)
    os.environ["ASMILE_SKIP"] = "1"
    os.execv(sys.executable, [sys.executable, "-u", REGISTRATORE])


if __name__ == "__main__":
    try:
        main()
    except Exception as e:
        if STATO["vero"] and not STATO["camere_aperte"]:
            ripiego(e)
        raise
