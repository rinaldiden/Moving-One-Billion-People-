#!/usr/bin/env python3
"""asmile_v1_ombra.py — ASMILE v1 A BORDO, IN OMBRA (06/12, da firmare da Daniele). Non comanda niente: scrive solo nel registro.

Sorgente unica: questo file vive in training/virtuale/ e il pacchetto di rilascio lo copia cosi' com'e' (stesso sha256), insieme alla
catena del rigioco (asmile_nuovo.CatenaV1, regole_asmile, tracce_asmile, ferma_asmile, corridoio_curva, corridoio_due_letture) con gli
stessi percorsi relativi del repo. Quello che gira a bordo e' QUELLO che e' stato rigiocato sul Mac.

Aggancio (patch nel pacchetto, pi/ del repo NON toccato): pi/autonomous/asmile/guida.py
  - Veicolo (thread del sensor_hub, 50 Hz) passa ogni riga del hub a AsmileV1Ombra.sensore(d)
  - Guida.passo, dopo avoid e la policy, chiama AsmileV1Ombra.passo(seq, t_ms, v, classi, zgriglia)
Regole di sicurezza del modulo:
  - comanda=False sempre: nessuna uscita verso il limiter, nessun servo, nessuno sterzo;
  - non puo' fermare la guida: ogni errore va nel registro (cosa="asmile_v1_errore"); dopo MAX_ERRORI si spegne da solo
    (cosa="asmile_v1_spento") e la guida continua come prima;
  - memoria limitata: la storia della catena si svuota a ogni passo.
"""
import os
import sys
import threading
import time
import traceback
from collections import deque

# 14/12 v1.2.3: COPIA di training/virtuale/asmile_v1_ombra.py (file attivo NON toccato). Cambia: catena asmile_nuovo_v1_2_3
# (regole v1.2.3 + strato con memoria) e l'opzione corridoio="giroscopio" (solo giroscopio, peso encoder 0) per quando lo zero
# dello sterzo non e' affidabile (giro 11/12: +6 gradi a inizio giro, salti a ~1980 s e ~2265 s, cinghia fuori 2062-2254 s).
QUI_V123 = os.path.dirname(os.path.abspath(__file__))
QUI = os.path.dirname(QUI_V123)
ASM = os.path.abspath(os.path.join(QUI, "..", ".."))
for _p in (QUI, os.path.join(ASM, "training", "traiettoria"), os.path.join(ASM, "training", "perception_pipeline"),
           os.path.join(ASM, "pi", "autonomous"), os.path.join(ASM, "logger", "depth")):
    if _p not in sys.path:
        sys.path.insert(0, _p)
if QUI_V123 not in sys.path:
    sys.path.insert(0, QUI_V123)

VERSIONE = "1.2.3"         # 09/12: regole v1.1e (linea di stop a terra, forma del veicolo) + correzioni v1.1c. (1.1 = 07/12 sterzo per epoca)
MAX_ERRORI = 20
PASSO_S = 0.19          # la v1 e' tarata a 5 Hz (conferme "2 su 3", "3 su 5", n_centro >= 3 sono in fotogrammi): a bordo la guida
                        # gira a 15 Hz, qui si prende un fotogramma ogni >= 0,19 s


def parametri_corridoio(par, corridoio="bordo"):
    """14/12 (v1.2.3): "bordo" = parametri della linea Tesla come a bordo nella v1.2.2 (fonte 'sterzo': curvatura dal solo encoder
    sterzo); "giroscopio" = curvatura dal SOLO giroscopio (fonte 'imu', peso encoder 0 sopra 0,3 m/s; sotto resta lo sterzo come
    da sempre), finestra 80 ms (Daniele 05/12: 50-80 ms) per il rumore del giroscopio, niente clotoide (viene dall'encoder)."""
    if corridoio == "bordo":
        return par
    if corridoio == "giroscopio":
        return dict(par, fonte="imu", finestra_s=0.08, clotoide=False)
    raise ValueError(f"corridoio {corridoio!r}: 'bordo' o 'giroscopio'")


class AsmileV1Ombra:
    def __init__(self, reg, f, cx, cy, montaggio_path, unita="asmile-001", calib=None, corridoio="bordo"):
        """calib: calib sterzo (formato steering_limits). None = a bordo, ULTIMA epoca. Al banco su un giro registrato: la calib
        dell'epoca del giro (corridoio_due_letture.carica_calib(file_sensori=...)), come il rigioco del Mac."""
        self.reg, self.errori, self.attiva, self.lock = reg, 0, True, threading.Lock()
        try:
            import json
            import asmile_nuovo_v1_2_3 as AN
            import corridoio_curva as CC
            import ferma_asmile as FA
            from corridoio_due_letture import CorridoioDueLetture, PARAMETRI, carica_calib, linea_tesla
            RIS = json.load(open(os.path.join(ASM, "training", "traiettoria", "risultati_linea_tesla.json")))
            par = dict(PARAMETRI, **{k: (float("inf") if v == "inf" else v) for k, v in RIS["varianti"]["T4_tesla_clotoide_ritorno_migliore"].items()})
            par = linea_tesla(par)                      # tabella in gradi + dritto vero dall'epoca (07/12)
            par = parametri_corridoio(par, corridoio)   # 14/12: "bordo" (come la v1.2.2) o "giroscopio"
            self.corridoio = corridoio
            self.AN, self.CC, self.FA = AN, CC, FA
            self.cor = CorridoioDueLetture(calib if calib is not None else carica_calib(unita), params=par)   # a bordo: ULTIMA epoca sterzo (verso dal 07/12 invertito)
            self.ferma = FA.BiciFerma()
            self.catena = AN.CatenaV1(float(f), float(cx), float(cy), montaggio_path)
            self.mob = FA.ids_mobili(os.path.join(ASM, "training", "segmentation", "modello_pi", "classi_pi.json"))
            self.mpc = AN.PC.MPC
            self.ruota = deque()            # (t, s metri) per la velocita' su 0,2 s, come prove_corridoio.vel
            self.s, self.cum_prec = 0.0, None
            self.v_prec = self.t_prec = None
            self.classi_prec = None
            self.t_passo = None; self.gps_t_prec = None
            reg.scrivi("asmile_v1_avvio", versione=VERSIONE, regole=len(AN.RA.TABELLA), comanda=False, corridoio=corridoio)
        except Exception as e:
            self.attiva = False
            reg.scrivi("asmile_v1_spento", motivo=f"avvio: {e!r}"[:300])

    # -------------------------------------------------------------------------------------------- sensor_hub (thread Veicolo)
    def sensore(self, d):
        """una riga del sensor_hub (dict con le colonne di sensors_*.csv)."""
        if not self.attiva:
            return
        try:
            def num(k):
                x = d.get(k)
                return None if x in ("", None) else float(x)
            t = num("t_ms")
            if t is None:
                return
            t /= 1000.0
            with self.lock:
                st, cum, gz = num("enc_steer_raw"), num("enc_wheel_cum"), num("imu_gz_dps")
                if st is not None and cum is not None and gz is not None:
                    self.cor.update(t, int(st), cum, gz)
                if cum is not None:
                    if self.cum_prec is not None:
                        self.s += abs(cum - self.cum_prec) * self.mpc
                    self.cum_prec = cum
                    self.ruota.append((t, self.s))
                    while len(self.ruota) > 1 and self.ruota[0][0] < t - 0.2:
                        self.ruota.popleft()
                    t0, s0 = self.ruota[0]
                    self.ferma.aggiorna_ruota(t, (self.s - s0) / (t - t0) if t > t0 else 0.0)
                self.ferma.aggiorna_imu(t, num("imu_ax_g"), num("imu_ay_g"), num("imu_az_g"), num("imu_gx_dps"), num("imu_gy_dps"), gz)
                g, tg = num("gps_speed_ms"), num("gps_t_ms")
                # lo stato live del hub tiene SEMPRE l'ultimo GPS: vale solo un campione nuovo (gps_t_ms cambiato), col suo tempo
                if g is not None and tg is not None and tg != self.gps_t_prec:
                    self.gps_t_prec = tg
                    fx = d.get("gps_fix")
                    self.ferma.aggiorna_gps(tg / 1000.0, g, 1 if fx in (True, "True", "1", 1, 1.0, "1.0", "2", 2) or (isinstance(fx, (int, float)) and fx >= 1) else 0)
        except Exception as e:
            self._errore(None, None, e)

    # -------------------------------------------------------------------------------------------- un fotogramma
    def passo(self, seq, t_ms, v, classi, zgriglia):
        if not self.attiva:
            return None
        try:
            import numpy as np
            t = t_ms / 1000.0
            if self.t_passo is not None and t - self.t_passo < PASSO_S:
                return None                                   # 5 Hz come nel rigioco
            self.t_passo = t
            t0 = time.perf_counter()
            with self.lock:
                s_row = (self.cor.k0, self.cor.dk, self.cor.v, self.cor.deg); yaw = self.cor.yaw
                self.ferma.aggiorna_scena(t, self.FA.scena_cambiata(self.classi_prec, classi, self.mob))
                fs = self.ferma.stato(t)
            self.classi_prec = classi
            acc = 0.0 if self.t_prec is None or t <= self.t_prec else (v - self.v_prec) / (t - self.t_prec)
            self.v_prec, self.t_prec = v, t
            XC, *_ = self.CC.x_su_griglia(np.array([s_row[0]]), np.array([s_row[1]]), np.array([s_row[2]]), self.CC.NUOVO, self.AN.ZG)
            dec = self.catena.fotogramma(t, v, acc, yaw, classi, np.asarray(zgriglia, dtype=np.float32), XC[0], s_row,
                                         ferma=fs["ferma"], ferma_vista=fs["ferma"])
            viste = self.catena.viste[-1] if self.catena.viste else []
            self.catena.ser.clear(); self.catena.viste.clear(); del self.catena.us[:-50]
            self.reg.scrivi("asmile_v1", seq=seq, t_ms=t_ms, v=round(v, 2), azione=dec["azione"], regola=dec["regola"], motivo=dec["motivo"],
                            decel=dec["decel"], sterzo_lato=dec["sterzo_lato"], sterzo_m=dec["sterzo_m"], ferma=fs["ferma"],
                            ferma_voti=fs["voti"], senza_ferma=dec.get("senza_ferma"), scartati=dec.get("scartati", [])[:20],
                            occhio=[{k: q.get(k) for k in ("id", "entra", "misurato")} for q in dec.get("occhio", [])][:10],
                            oggetti=[{k: b.get(k) for k in ("classe", "d", "xr0", "xr1", "tenuto", "perche")} for b in viste
                                     if isinstance(b, dict) and "classe" in b][:8],
                            ms=round((time.perf_counter() - t0) * 1000, 2), comanda=False)
            return dec
        except Exception as e:
            self._errore(seq, t_ms, e)
            return None

    def _errore(self, seq, t_ms, e):
        self.errori += 1
        try:
            self.reg.scrivi("asmile_v1_errore", seq=seq, t_ms=t_ms, errore=repr(e)[:300], dove=traceback.format_exc(limit=2)[-300:])
            if self.errori >= MAX_ERRORI:
                self.attiva = False
                self.reg.scrivi("asmile_v1_spento", motivo=f"{MAX_ERRORI} errori: la guida continua senza Asmile v1 in ombra")
        except Exception:
            self.attiva = False

