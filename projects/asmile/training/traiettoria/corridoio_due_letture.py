#!/usr/bin/env python3
"""corridoio_due_letture.py — PROPOSTA (copia, NON e' in pi/): il corridoio "come le linee della retrocamera Tesla".
Daniele 05/12: "in 50 ms, massimo 80 ms, tra encoder, giroscopio e visione dobbiamo sapere dove stiamo andando come direzione:
se curva, se dritti... come le linee di proiezione in retromarcia della Tesla che si aggiornano in tempo reale".

IDEA (retrocamera auto): angolo volante -> modello a bicicletta/Ackermann -> curvatura k = tan(delta)/passo -> arco proiettato
sulla camera con la calibrazione, ricalcolato a ogni fotogramma. Qui la stessa cosa, ma con TUTTI i sensori di #001 e SOLO le
ultime letture dentro una finestra corta (default 80 ms: con la camera a 15 fps sono due fotogrammi, con il sensor_hub a 50 Hz
sono 4-5 righe; finestra_s = 0.02 = due sole righe consecutive):
  k_sterzo = tan(rapporto * angolo_colonna) / passo          (vale anche da fermo; #001 e' un triciclo con cremagliera Ackermann)
  k_imu    = imbardata / v                                    (la curvatura di ADESSO, misurata; rumorosa sotto ~1 m/s)
  k_vis    = imbardata_visiva / v                             (opzionale: rotazione fra due fotogrammi, vedi vo_due_fotogrammi.py)
  fusione  = media pesata con pesi = 1/varianza attesa di ognuna (varianze dalla tabella parametri, quella di k_imu ~ 1/v^2)
  clotoide = k(s) = k0 + k' * s per s < v * t_clotoide, poi costante; k' = variazione della curvatura di sterzo fra la lettura
             piu' vecchia e la piu' nuova della finestra, diviso i metri fatti (dove STA ANDANDO la curvatura)
  poi (opzionale) la curvatura torna verso 0 con exp(-(s - s_c)/L): "le curve finiscono" (lo stesso prior di corridoio.py).
Stato che resta oltre la finestra (solo tarature lente, mai la dinamica): bias del giroscopio (a bici ferma, e se c'e' la visione
anche in moto) e, se auto_centro, lo scostamento del centro sterzo stimato dal giroscopio sui tratti in moto (serve dopo lo
smontaggio dell'encoder del 04/12: gli zeri vanno comunque rifatti col metodo di Daniele, questo e' solo un controllo).
LARGHEZZA 1,30 m (regola di Daniele), centrata sul percorso, dalla punta del muso. Solo numpy/math.
Uso tipico (stesso schema di pi/autonomous/corridoio.py):
    c = CorridoioDueLetture(calib)      # calib = sterzo_calib.calib_file(file_sensori) (epoca del giro) o calib_bordo (Pi): la SUA unita'
                                        # 07/12: il verso dell'encoder cambia con l'epoca, la conversione passa da pi/steering/sterzo_calib.py
    c.update(t_s, steer_raw, wheel_cum, gz_dps)              # ogni riga del sensor_hub (50 Hz)
    c.visione(t_s, yaw_vis_dps, peso)                         # quando arriva una coppia di fotogrammi (15 fps), opzionale
    z, x = c.percorso(15.0); poly = c.poligono_immagine(K, pitch)
"""
import json
import math
import os
from collections import deque

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__)); ASM = os.path.abspath(os.path.join(HERE, "..", ".."))
import sys  # noqa: E402
if os.path.join(ASM, "pi", "steering") not in sys.path:
    sys.path.insert(0, os.path.join(ASM, "pi", "steering"))
import sterzo_calib as SC  # noqa: E402

PARAMETRI = {                      # valori di partenza; quelli usati nelle misure sono scritti nel rapporto/JSON delle misure
    "finestra_s": 0.08,            # ultime letture usate (Daniele: 50-80 ms)
    "passo_m": 1.15,               # #001: docs/ackermann_calc.py, config/corridoio_001.json
    "rapporto_ruota_colonna": 0.55,
    "m_per_count_ruota": 2.1219e-05,
    "gz_segno": -1.0,              # gz negativo = imbardata a destra
    "fonte": "fusa",               # "imu" | "sterzo" | "fusa"
    "sigma_k_sterzo": 0.03,        # 1/m: errore tipico di k_sterzo (rapporto e centro incerti, gioco, slittamento)
    "sigma_yaw_dps": 1.5,          # rumore del giroscopio mediato sulla finestra (da fermo: 1 dps per riga)
    "sigma_v_rel": 0.10,
    "sigma_yaw_vis_dps": 3.0,
    "v_min_ms": 0.3,               # sotto: solo sterzo
    "clotoide": True,
    "t_clotoide_s": 0.6,           # per quanto si estende la variazione di curvatura (poi resta costante)
    "dk_ds_max": 0.08,             # 1/m per metro: limite fisico della variazione (sterzata piena in ~3 m)
    "L_decadimento_m": float("inf"),   # inf = arco/clotoide puri come la retrocamera; finito = prior "le curve finiscono"
    "k_max": 0.45,                 # 1/m, tan(0.55*45 gradi)/1.15
    "tabella_gradi_k": None,       # [[GRADI di colonna dal dritto vero, + destra, k 1/m], ...] relazione MISURATA sterzo -> curvatura
                                   # (sterzo_curvatura_001.json); in gradi e non in passi grezzi: vale per tutte le epoche dell'encoder.
                                   # se c'e', sostituisce tan(rapporto*angolo)/passo (lato sx non lineare oltre ~15 gradi di colonna)
    "centro_scostamento_gradi": 0.0,   # dritto VERO - centro della calib, gradi + destra. "epoca" = dall'EPOCA della calib
                                   # (config/epoche_sterzo_001.json dritto_vero_deg: 13/11-04/12 +55 passi = +1,20835 gradi;
                                   # epoca dal 07/12 da rimisurare -> 0 finche' non c'e'). La linea Tesla (tabella) usa "epoca".
    "lean": False,                 # SOLO per bici a due ruote che si inclinano: k = k_sterzo / cos(lean). #001 NON si inclina
    "bias_gz_iniziale_dps": 1.75, "v_fermo_ms": 0.02, "t_fermo_bias_s": 2.0, "tau_bias_s": 5.0, "gz_max_bias_dps": 10.0,
    "tau_bias_vis_s": 20.0,
    "auto_centro": False, "tau_centro_s": 30.0, "v_centro_ms": 1.5,
    "larghezza_m": 1.30, "muso_m": 0.30, "h_cam_m": 0.828, "x_cam_m": 0.0, "ds_m": 0.1,
}


class CorridoioDueLetture:
    def __init__(self, calib, unita="asmile-001", params=None):
        if calib.get("unit") != unita:
            raise ValueError(f"calib di {calib.get('unit')} per {unita}: nessun fallback fra unita'")
        self.p = dict(PARAMETRI); self.p.update(params or {})
        self.calib = calib
        self.centro = int(calib["encoder_center_raw"]); self.deg_step = float(calib["deg_per_step"])
        self.verso = float(SC.verso(calib))                        # rifiuta se il verso non e' dichiarato
        self.giro = 1 << int(calib.get("encoder_bits", 14))
        cs = self.p.get("centro_scostamento_gradi") or 0.0
        if cs == "epoca":
            cs, self.dritto_misurato = SC.dritto_vero_deg(calib)
        else:
            self.dritto_misurato = True
        self.cs_deg = float(cs)
        if self.p.get("tabella_passi_k") or self.p.get("centro_scostamento_passi"):
            raise ValueError("tabella_passi_k / centro_scostamento_passi non esistono piu' (07/12): tabella in GRADI "
                             "(tabella_gradi_k) e dritto vero dall'epoca (centro_scostamento_gradi)")
        self.reset()

    def reset(self):
        self.buf = deque(); self.bias = self.p["bias_gz_iniziale_dps"]; self.t_ferma = 0.0; self.t = None
        self.k = self.k0 = self.dk = 0.0; self.k_st = self.k_imu = self.k_vis = 0.0; self.v = 0.0; self.yaw = 0.0
        self.offset_deg = 0.0; self.gzm = 0.0; self.vis = None; self.pesi = (1.0, 0.0, 0.0); self.deg = 0.0

    def angolo(self, raw):
        """gradi di colonna dal dritto VERO, + destra (verso dell'encoder dall'epoca)."""
        return SC.gradi(int(raw), self.calib) - self.cs_deg - self.offset_deg

    def _k_sterzo(self, deg, v, yaw_rad):
        tb = self.p["tabella_gradi_k"]
        if tb:
            k = float(np.interp(deg, [q[0] for q in tb], [q[1] for q in tb]))
        else:
            k = math.tan(math.radians(self.p["rapporto_ruota_colonna"] * deg)) / self.p["passo_m"]
        if self.p["lean"]:                         # bici che piega: lean ~ atan(v * imbardata / g) (equilibrio in curva)
            k /= max(math.cos(math.atan(v * yaw_rad / 9.81)), 0.5)
        return k

    # -------------------------------------------------------------------------------------------- aggiornamento
    def update(self, t, steer_raw, wheel_cum, gz):
        p = self.p
        dt = 0.0 if self.t is None else min(max(t - self.t, 0.0), 0.5)
        self.t = t
        self.buf.append((t, float(wheel_cum), float(gz), int(steer_raw)))
        while len(self.buf) > 2 and self.buf[1][0] <= t - p["finestra_s"] + 1e-6:
            self.buf.popleft()
        t0, c0, _, s0 = self.buf[0]
        T = t - t0
        v = abs(wheel_cum - c0) * p["m_per_count_ruota"] / T if T > 0 else 0.0
        gzm = sum(b[2] for b in self.buf) / len(self.buf); self.gzm = gzm
        # bias: a bici ferma da t_fermo_bias_s (come corridoio.py)
        al = lambda tau: 1.0 - math.exp(-dt / tau) if dt > 0 else 0.0
        if v < p["v_fermo_ms"]:
            self.t_ferma += dt
            if self.t_ferma >= p["t_fermo_bias_s"] and abs(gz - self.bias) < p["gz_max_bias_dps"]:
                self.bias += al(p["tau_bias_s"]) * (gz - self.bias)
        else:
            self.t_ferma = 0.0
        yaw = p["gz_segno"] * (gzm - self.bias)                     # dps, + destra
        yr = math.radians(yaw)
        deg1 = self.angolo(steer_raw); deg0 = self.angolo(s0)
        k1 = self._k_sterzo(deg1, v, yr); k0s = self._k_sterzo(deg0, v, yr)
        k_imu = yr / v if v > p["v_min_ms"] else 0.0
        # auto_centro: in moto, lo scostamento di colonna che fa coincidere sterzo e giroscopio (taratura lenta, non dinamica)
        if p["auto_centro"] and v > p["v_centro_ms"] and abs(k_imu) < 0.15:
            d_need = math.degrees(math.atan(k_imu * p["passo_m"])) / p["rapporto_ruota_colonna"]
            self.offset_deg += al(p["tau_centro_s"]) * ((deg1 + self.offset_deg - d_need) - self.offset_deg)
        # pesi = 1/varianza
        w_st = 1.0 / p["sigma_k_sterzo"] ** 2
        if v > p["v_min_ms"] and p["fonte"] != "sterzo":
            s_imu = math.hypot(math.radians(p["sigma_yaw_dps"]) / v, p["sigma_v_rel"] * abs(k_imu))
            w_im = 1.0 / max(s_imu, 1e-4) ** 2
        else:
            w_im = 0.0
        w_vi = 0.0
        if self.vis is not None and v > p["v_min_ms"] and t - self.vis[0] <= p["finestra_s"] + 0.07:
            self.k_vis = math.radians(self.vis[1]) / v
            w_vi = self.vis[2] / max(math.radians(p["sigma_yaw_vis_dps"]) / v, 1e-4) ** 2
        if p["fonte"] == "imu":
            w_st = 0.0 if w_im > 0 else w_st
        elif p["fonte"] == "sterzo":
            w_im = w_vi = 0.0
        tot = w_st + w_im + w_vi
        k = (w_st * k1 + w_im * k_imu + w_vi * self.k_vis) / tot
        self.pesi = (w_st / tot, w_im / tot, w_vi / tot)
        # clotoide: dove sta andando la curvatura (dallo sterzo, il segnale piu' pulito; fra la lettura piu' vecchia e la nuova)
        dk = 0.0
        if p["clotoide"] and T > 0 and v > p["v_min_ms"] and p["fonte"] != "imu":
            dk = (k1 - k0s) / max(v * T, 1e-3)
            dk = max(-p["dk_ds_max"], min(p["dk_ds_max"], dk))
        self.k0 = max(-p["k_max"], min(p["k_max"], k)); self.dk = dk
        self.k_st, self.k_imu, self.v, self.yaw, self.deg = k1, k_imu, v, yaw, deg1
        self.k = self.k0
        return self.k0

    def visione(self, t, yaw_vis_dps, peso=1.0):
        """imbardata dai due ultimi fotogrammi (dps, + destra). Corregge anche il bias del giroscopio in moto, lentamente."""
        self.vis = (t, float(yaw_vis_dps), float(peso))
        if peso > 0 and self.v > 1.0 and self.p["tau_bias_vis_s"] > 0:
            # gz misurato = bias + segno * imbardata vera  ->  bias osservato = gz medio - segno * imbardata visiva
            b_obs = self.gzm - self.p["gz_segno"] * float(yaw_vis_dps)
            a = min(1.0, (1.0 / 15.0) / self.p["tau_bias_vis_s"])
            self.bias += a * peso * (b_obs - self.bias)

    # -------------------------------------------------------------------------------------------- percorso
    def curvatura_lungo(self, s, v=None):
        p = self.p; v = self.v if v is None else v
        sc = max(v, 0.5) * p["t_clotoide_s"]
        k = self.k0 + self.dk * np.minimum(s, sc)
        if np.isfinite(p["L_decadimento_m"]):
            k = k * np.exp(-np.maximum(s - sc, 0.0) / p["L_decadimento_m"])
        return np.clip(k, -p["k_max"], p["k_max"])

    def percorso(self, smax=15.0):
        """(z, x, s) del centro del percorso, coordinate camera (z avanti, x + destra), passo ds."""
        ds = self.p["ds_m"]; n = int(smax / ds) + 2
        s = np.arange(n) * ds
        psi = np.concatenate([[0.0], np.cumsum(self.curvatura_lungo(s[:-1] + ds / 2)) * ds])
        z = np.concatenate([[0.0], np.cumsum(np.cos(psi[:-1] + 0.5 * np.diff(psi))) * ds])
        x = np.concatenate([[0.0], np.cumsum(np.sin(psi[:-1] + 0.5 * np.diff(psi))) * ds]) - self.p["x_cam_m"]
        return z, x, s

    def x_percorso(self, Z, smax=20.0):
        """x del percorso alla profondita' Z (come vero(): z resa crescente; nan oltre il punto piu' lontano raggiunto in avanti)."""
        z, x, _ = self.percorso(smax)
        zm = np.maximum.accumulate(z); keep = np.concatenate([[True], np.diff(zm) > 1e-6])
        return np.interp(Z, zm[keep], x[keep], right=np.nan)

    def posizione_fra(self, h):
        """(x, z) dove sara' la bici fra h secondi a velocita' costante sul percorso previsto."""
        z, x, s = self.percorso(max(self.v * h, 0.0) + 1.0)
        return float(np.interp(self.v * h, s, x)), float(np.interp(self.v * h, s, z))

    def bordi(self, Z):
        xp = self.x_percorso(Z); hw = self.p["larghezza_m"] / 2; return xp - hw, xp + hw

    def dentro(self, X, Z, zmax=15.0):
        X = np.asarray(X, float); Z = np.asarray(Z, float); hw = self.p["larghezza_m"] / 2
        return (np.abs(X - self.x_percorso(Z)) <= hw) & (Z >= self.p["muso_m"]) & (Z <= zmax)

    def poligono_immagine(self, K, pitch, zmax=15.0, z_min=None, n=48, h_cam=None):
        """poligono (N,2) in pixel della fascia 1,30 m sul piano strada (stessa proiezione di corridoio.py poligono_immagine)."""
        h = self.p["h_cam_m"] if h_cam is None else h_cam; z_min = max(self.p["muso_m"], 1.0) if z_min is None else z_min
        Zs = np.geomspace(z_min, zmax, n); xp = self.x_percorso(Zs, zmax * 1.3); hw = self.p["larghezza_m"] / 2
        lati = []
        for sg in (-1.0, 1.0):
            X = xp + sg * hw
            zc = Zs * math.cos(pitch) + h * math.sin(pitch); yc = h * math.cos(pitch) - Zs * math.sin(pitch)
            ok = (zc > 0.1) & (yc > 0) & np.isfinite(X)
            lati.append(np.stack([K[0, 0] * X / zc + K[0, 2], K[1, 1] * yc / zc + K[1, 2]], 1)[ok])
        return np.concatenate([lati[0], lati[1][::-1]]) if len(lati[0]) and len(lati[1]) else np.zeros((0, 2))

    def stato(self):
        return dict(t=self.t, k0=self.k0, dk_ds=self.dk, k_sterzo=self.k_st, k_imu=self.k_imu, k_vis=self.k_vis, v=self.v,
                    imbardata_dps=self.yaw, angolo_sterzo_deg=self.deg, pesi=dict(zip(("sterzo", "imu", "visione"), self.pesi)),
                    bias_gz_dps=self.bias, offset_centro_deg=self.offset_deg, finestra_s=self.p["finestra_s"])


def tabella_misurata(path=os.path.join(HERE, "sterzo_curvatura_001.json")):
    """tabella [[gradi di colonna dal dritto vero (+ destra), k 1/m]] dalla misura sui giri registrati; estremi prolungati in linea
    fino a +-46,137 gradi (= +-2100 passi da 0,02197). In GRADI: vale per ogni epoca dell'encoder (il dritto vero sta nell'epoca)."""
    d = json.load(open(path)); t = [[r["gradi_mediani"], r["k_vera_mediana"]] for r in d["tabella_per_angolo"]]
    t.sort()
    g = float(d["gradi_estremi"])
    def est(a, b, x): return [x, a[1] + (b[1] - a[1]) * (x - a[0]) / (b[0] - a[0])]
    return [est(t[0], t[1], -g)] + t + [est(t[-2], t[-1], g)]


def linea_tesla(par):
    """parametri della linea Tesla: tabella sterzo->curvatura in GRADI + dritto vero dall'EPOCA della calib. Toglie le chiavi vecchie
    in passi (tabella_passi_k, centro_scostamento_passi) che restano nei risultati JSON salvati prima del 07/12."""
    par = {k: v for k, v in par.items() if k not in ("tabella_passi_k", "centro_scostamento_passi")}
    par.update(tabella_gradi_k=tabella_misurata(), centro_scostamento_gradi="epoca")
    return par


def carica_calib(unita="asmile-001", file_sensori=None, quando=None):
    """calib sterzo dell'EPOCA giusta: del file sensori (data vera dalla colonna wall), di una data, o l'ultima (oggi).
    07/12: mai piu' il file fleet/ a occhi chiusi, che dice solo gli zeri di ADESSO (verso invertito rispetto ai giri vecchi)."""
    if file_sensori:
        return SC.calib_file(file_sensori, unita)
    return SC.calib(quando, unita)
