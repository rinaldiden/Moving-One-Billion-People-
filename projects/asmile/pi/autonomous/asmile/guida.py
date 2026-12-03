"""guida — dagli occhi alla decisione: oggetti nel corridoio di 1,30 m fino a 15 m (piccolino/oggetti.py: classi + distanza
Asmile stereo, piede a terra, spazio libero), fermo/contro/via (Moto), decisione di avoid (frenata dolce/emergenza con lo
spazio d'arresto della bici) e policy del maestro (regole dalle guide di Daniele), tutto nel registro. In OMBRA finche'
Daniele non dice altrimenti: la richiesta al limiter porta comanda=false (il limiter #001 e' in ombra, /data/limiter_ombra)."""
import json
import os
import threading
import time

VERSIONE = "0.1.0"


class Veicolo(threading.Thread):
    """sensor_hub live (50 Hz, /dev/shm/asmile_hub.json) -> velocita' e corridoio aggiornati, stesso orologio t_ms delle camere."""
    def __init__(self, path, cor, vr):
        super().__init__(daemon=True)
        self.path, self.cor, self.vr = path, cor, vr
        self.lock, self.t_ult, self.v = threading.Lock(), None, 0.0

    def aggiorna(self, t, steer, cum, gz):
        with self.lock:
            v = self.vr.update(t, cum); self.cor.update(t, steer, v, gz); self.t_ult, self.v = t, self.cor.v_f

    def run(self):
        m_prec = None
        while True:
            try:
                m = os.stat(self.path).st_mtime_ns
                if m != m_prec:
                    m_prec = m; d = json.load(open(self.path))
                    if all(d.get(k) not in ("", None) for k in ("enc_steer_raw", "enc_wheel_cum", "imu_gz_dps")):
                        self.aggiorna(int(d["t_ms"]) / 1000.0, int(float(d["enc_steer_raw"])), int(float(d["enc_wheel_cum"])),
                                      float(d["imu_gz_dps"]))
            except (OSError, ValueError, KeyError):
                pass
            time.sleep(0.01)


class Guida:
    def __init__(self, unita, f, cx, cy, cor, reg, uscita=None, comanda=False, montaggio_path=None):
        from piccolino.oggetti import Oggetti, Moto, MEZZA_LARGHEZZA_M
        from avoid_collision.decisione import Decisore, profili
        from avoid_collision.percezione import carica_config
        from avoid_collision.servizio import per_limiter, compensa_ritardo, scrivi_atomico
        self.ogg = Oggetti(f, cx, cy, unita=unita, montaggio_path=montaggio_path); self.moto = Moto()
        self.dec = Decisore(carica_config(unita), profili(unita), MEZZA_LARGHEZZA_M)
        self.cor, self.reg, self.uscita, self.comanda = cor, reg, uscita, comanda
        self._lim, self._comp, self._scrivi = per_limiter, compensa_ritardo, scrivi_atomico
        try:
            from policy.ombra import PolicyOmbra
            self.pol = PolicyOmbra(reg, unita)
        except Exception as e:                       # policy assente o rotta: la guida lavora lo stesso, e lo scrive
            self.pol = None; reg.scrivi("policy_spenta", motivo=f"{e!r}"[:300])
        self.seq = 0
        self.wc, self.hc = len(self.ogg.u), len(self.ogg.v)

    def passo(self, t_ms, f, v, classi, zgriglia, ritardo, eta_cls_s, ms):
        from piccolino.oggetti import stato_moto
        t = t_ms / 1000.0
        blobs = self.moto.aggiorna(t, v, self.ogg.misura(classi, zgriglia, self.cor))
        blobs = self._comp(blobs, v, ritardo)
        x = self.dec.passo(t, v, blobs, False)
        self.seq += 1
        msg = dict(t_mono=round(time.monotonic(), 4), seq=self.seq, t_ms=t_ms, f=f, comanda=self.comanda, v=round(v, 3),
                   ritardo_s=None if ritardo is None else round(ritardo, 3), **x, chi="asmile")
        if self.uscita:
            self._scrivi(self.uscita, self._lim(msg))
        self.reg.scrivi(x["livello"] or "campione", seq=self.seq, t_ms=t_ms, f=f, v=round(v, 2), d=x.get("d"), motivo=x.get("motivo"),
                        a_voluta=x.get("a_voluta"), comanda=self.comanda, ritardo_s=msg["ritardo_s"], eta_classi_s=round(eta_cls_s, 2), ms=ms,
                        oggetti=[{k: b.get(k) for k in ("classe", "zona", "d", "xr0", "xr1", "h", "fonte")} | {"moto": stato_moto(b, v)}
                                 for b in blobs[:6]])
        if self.pol is not None:
            try:                                    # la policy in ombra non puo' fermare la guida
                self.pol.passo(self.seq, t_ms, v, blobs, False)
            except Exception:
                pass
        return x, blobs
