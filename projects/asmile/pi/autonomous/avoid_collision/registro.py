"""registro.py — REGISTRO UNICO con timestamp di avoid_collision e delle sue ridondanze (Daniele 30/11: "tutto loggato in un
registro in timestamp"). Una riga JSON per evento/decisione: t_mono (CLOCK_MONOTONIC, = t_ms delle camere e del hub / 1000),
t_wall, chi (avoid_collision | speed_limiter | master), cosa, e i dati. Righe piccole, flush a ogni scrittura degli eventi
importanti (frenata, emergenza, visione persa, morte di un livello) e ogni 50 righe; flush a ogni riga.
Ricostruibile: dal registro si sa perche' ha frenato e perche' NO (cieco, non confermato, fuori sagoma)."""
import json
import os
import time

_BOOT = getattr(time, "CLOCK_BOOTTIME", time.CLOCK_MONOTONIC)     # sul Mac (prove) non c'e' BOOTTIME
IMPORTANTI = {"frenata", "emergenza", "stretto", "visione_persa", "livello_morto", "avvio", "stop", "errore"}


class Registro:
    def __init__(self, cartella, chi):
        os.makedirs(cartella, exist_ok=True)
        self.chi = chi
        self.f = open(os.path.join(cartella, time.strftime(f"{chi}_%Y%m%d_%H%M%S.jsonl")), "a", buffering=1 << 16)
        self.n = 0

    def scrivi(self, cosa, **dati):
        # 03/12 (Daniele: "tutti allo stesso livello di logging in timestamp"): t_ms_reg = CLOCK_BOOTTIME in ms, lo STESSO orologio
        # di t_ms del sensor_hub e dei frames_*.csv delle camere (l'ora del Pi senza rete riparte dal 30/10: non fa fede)
        r = dict(t_ms_reg=int(time.clock_gettime(_BOOT) * 1000), t_mono=round(time.monotonic(), 4), t_wall=round(time.time(), 3),
                 chi=self.chi, cosa=cosa, **dati)
        self.f.write(json.dumps(r, separators=(",", ":"), default=str) + "\n")
        self.n += 1
        self.f.flush()                                   # ogni riga nel file (se il processo muore non si perde nulla)
        if cosa in IMPORTANTI or self.n % 50 == 0:
            os.fsync(self.f.fileno())

    def chiudi(self):
        try:
            self.f.flush(); os.fsync(self.f.fileno()); self.f.close()
        except OSError:
            pass
