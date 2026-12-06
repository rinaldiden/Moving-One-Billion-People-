#!/usr/bin/env python3
"""ferma_asmile.py — BICI FERMA = nessun azionamento (correzione 26 di Daniele, 06/12).

Daniele: "quando la bici e' ferma nessun azionamento chiaramente"; "lo vedi dalle cam, IMU e GPS, sensore ruota anche".
Regola Z0 (regole_asmile.py): se la bici e' FERMA, niente freno, niente emergenza, niente sterzo (si registra cosa avrebbe fatto).

FERMA = TUTTE le fonti disponibili dicono "ferma" (almeno 2 fonti), da almeno T_CONF_S:
  ruota : velocita' della ruota (encoder) nell'ultimo secondo sempre < V_RUOTA (0,15 m/s)
  imu   : giroscopio (deviazione std per asse, 1 s) < G_STD e modulo dell'accelerazione (std, 1 s) < A_STD  -> "a riposo"
  gps   : velocita' GPS (con fix, dato fresco < 1,5 s) nell'ultimo secondo < V_GPS
  scena : quota di pixel della segmentazione che cambiano fra due fotogrammi < SCENA_MAX (flusso ~0)
Se una sola fonte dice "in moto" -> IN MOTO (la piu' prudente: regole normali). Una fonte senza dati non vota.
Uscita da "ferma" immediata (la finestra contiene il campione corrente: appena la ruota gira o l'IMU si muove si torna in moto).

Soglie misurate il 06/12 sui 5 giri (114254, 171330, 173452, 151327, 155957), fotogrammi con ruota ferma (max 1 s < 0,05 m/s) contro
in moto (> 1 m/s): giroscopio ferma p99 0,7-1,7 dps / moto p1 0,9-2,5; acc ferma p99 0,03-0,06 g / moto p1 0,04-0,09; GPS ferma p99
0,1-1,3 m/s (155957 in centro: multipath) / moto p1 0,4-1,3; scena ferma p99 0,12-0,45 / moto p1 0,0-0,14 (la scena e' la fonte
piu' debole: decide solo insieme alle altre). Sbagliare verso "in moto" e' sicuro (regole normali), verso "ferma" no: per questo
servono tutte d'accordo.

Funzione PURA a stato minimo (finestre di 1 s), niente numpy: gira uguale sul Mac (rigioco) e sul Pi.
"""
import math
from collections import deque

P = dict(
    W_S=1.0,          # finestra (s)
    V_RUOTA=0.15,     # m/s
    G_STD=1.2,        # dps, deviazione std del giroscopio per asse
    A_STD=0.045,      # g, deviazione std del modulo dell'accelerazione
    V_GPS=0.7,        # m/s
    GPS_FRESCO_S=1.5,
    SCENA_MAX=0.15,   # quota di pixel della segmentazione cambiati fra due fotogrammi
    MIN_FONTI=2,
    T_CONF_S=0.4,     # tutte d'accordo da almeno 0,4 s (2 fotogrammi a 5 Hz)
    MIN_CAMPIONI_IMU=10,
)


def _std(xs):
    n = len(xs)
    if n < 2:
        return 0.0
    m = sum(xs) / n
    return math.sqrt(sum((x - m) ** 2 for x in xs) / n)


class BiciFerma:
    """aggiorna_* con i campioni man mano che arrivano (tempo t in secondi, stesso orologio), poi stato(t) a ogni fotogramma."""

    def __init__(self, p=None):
        self.p = dict(P, **(p or {}))
        self.ruota = deque()      # (t, v)
        self.imu = deque()        # (t, gx, gy, gz, |a|)
        self.gps = deque()        # (t, v)
        self.scena = deque()      # (t, frazione cambiata)
        self.t_tutte_ferma = None

    def _taglia(self, q, t):
        while q and q[0][0] < t - self.p["W_S"]:
            q.popleft()

    def aggiorna_ruota(self, t, v):
        if v is not None and math.isfinite(v):
            self.ruota.append((t, abs(v)))

    def aggiorna_imu(self, t, ax, ay, az, gx, gy, gz):
        vals = (ax, ay, az, gx, gy, gz)
        if all(x is not None and math.isfinite(x) for x in vals):
            self.imu.append((t, gx, gy, gz, math.sqrt(ax * ax + ay * ay + az * az)))

    def aggiorna_gps(self, t, v, fix=1):
        if v is not None and math.isfinite(v) and fix and fix >= 1:
            self.gps.append((t, v))

    def aggiorna_scena(self, t, frazione_cambiata):
        if frazione_cambiata is not None and math.isfinite(frazione_cambiata):
            self.scena.append((t, frazione_cambiata))

    def voti(self, t):
        """-> dict fonte -> 'ferma' | 'moto' | None (nessun dato)."""
        p = self.p
        for q in (self.ruota, self.imu, self.scena):
            self._taglia(q, t)
        while self.gps and self.gps[0][0] < t - max(p["W_S"], p["GPS_FRESCO_S"]):
            self.gps.popleft()
        out = {}
        out["ruota"] = None if not self.ruota else ("ferma" if max(v for _, v in self.ruota) < p["V_RUOTA"] else "moto")
        if len(self.imu) >= p["MIN_CAMPIONI_IMU"]:
            g = max(_std([x[k] for x in self.imu]) for k in (1, 2, 3)); a = _std([x[4] for x in self.imu])
            out["imu"] = "ferma" if (g < p["G_STD"] and a < p["A_STD"]) else "moto"
        else:
            out["imu"] = None
        gw = [v for tt, v in self.gps if tt >= t - p["W_S"]] or ([self.gps[-1][1]] if self.gps and t - self.gps[-1][0] <= p["GPS_FRESCO_S"] else [])
        out["gps"] = None if not gw else ("ferma" if max(gw) < p["V_GPS"] else "moto")
        out["scena"] = None if not self.scena else ("ferma" if max(v for _, v in self.scena) < p["SCENA_MAX"] else "moto")
        return out

    def stato(self, t):
        """-> dict(ferma: bool, voti, motivo). Ferma solo se >= MIN_FONTI fonti hanno dati, TUTTE dicono 'ferma', da >= T_CONF_S."""
        vt = self.voti(t)
        con = {k: v for k, v in vt.items() if v is not None}
        tutte = len(con) >= self.p["MIN_FONTI"] and all(v == "ferma" for v in con.values())
        if not tutte:
            self.t_tutte_ferma = None
            moto = [k for k, v in con.items() if v == "moto"]
            mot = ("in moto per: " + ", ".join(moto)) if moto else f"fonti con dati {len(con)} < {self.p['MIN_FONTI']}: in moto (prudente)"
            return dict(ferma=False, voti=vt, motivo=mot)
        if self.t_tutte_ferma is None:
            self.t_tutte_ferma = t
        ok = t - self.t_tutte_ferma >= self.p["T_CONF_S"] - 1e-6
        return dict(ferma=ok, voti=vt, motivo=("ferma: " + "+".join(sorted(con))) if ok else "ferma da poco: attendo conferma")


MOBILI = ("persona", "bici", "veicolo", "animale")     # macro-classi che si muovono da sole: non dicono se la BICI si muove


def ids_mobili(classi_json):
    """id delle classi della segmentazione con macro-classe mobile (persona, bici, veicolo, animale), da classi_pi.json."""
    import json
    return sorted(c["id"] for c in json.load(open(classi_json))["classi"] if c.get("macro") in MOBILI)


def scena_cambiata(classi_prima, classi_ora, escludi_ids=None):
    """quota di pixel FERMI (sfondo: strada, muri, pali...) con classe diversa fra due fotogrammi. Le persone/bici/veicoli/animali si
    tolgono (in uno dei due fotogrammi): gente che passa accanto alla bici ferma non e' la bici che si muove (06/12, 155957 soste)."""
    import numpy as np
    if classi_prima is None or classi_ora is None or classi_prima.shape != classi_ora.shape:
        return None
    if escludi_ids:
        ok = ~(np.isin(classi_prima, escludi_ids) | np.isin(classi_ora, escludi_ids))
        if ok.mean() < 0.2:
            return None                                   # quasi tutta l'immagine coperta da cose mobili: la scena non vota
        return float((classi_prima != classi_ora)[ok].mean())
    return float((classi_prima != classi_ora).mean())


# ------------------------------------------------------------------------------------------------ per il rigioco (Mac)
COLONNE = ("t_ms", "imu_ax_g", "imu_ay_g", "imu_az_g", "imu_gx_dps", "imu_gy_dps", "imu_gz_dps", "gps_speed_ms", "gps_fix")


def carica_sensori(percorso):
    """file sensori di #001 (anche piu' file dello stesso avvio uniti con '+') -> lista di righe (t_s, ax, ay, az, gx, gy, gz, gps_v, gps_fix)
    ordinate per tempo."""
    import os
    d0 = os.path.dirname(percorso); righe = []
    for ff in os.path.basename(percorso).split("+"):
        with open(os.path.join(d0, ff)) as fh:
            h = fh.readline().strip().split(","); ix = [h.index(c) for c in COLONNE]
            for l in fh:
                r = l.rstrip("\n").split(",")
                vals = []
                for i in ix:
                    try:
                        vals.append(float(r[i]))
                    except (ValueError, IndexError):
                        vals.append(float("nan"))
                if math.isfinite(vals[0]):
                    vals[0] /= 1000.0
                    righe.append(vals)
    righe.sort(key=lambda x: x[0])
    return righe
