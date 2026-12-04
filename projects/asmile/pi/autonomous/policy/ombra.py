"""ombra.py — la policy deterministica in OMBRA dentro avoid_collision, sul Pi (REGOLA Daniele 02/12: "le decisioni e azioni
prese dal piccolino o altro, che attuano o no sul raspi, devono essere sempre loggate e ispezionabili").

Stesso processo e stesso orologio di avoid: a ogni campione riceve gli stessi blob della stereo e scrive nel registro di
avoid una riga cosa="policy" con t_ms (sensor_hub), stato, motivo, regole attive e in ombra, comando voluto (v_obiettivo,
a_voluta), ostacolo critico, comanda=False. NON comanda niente: nessuna uscita verso il limiter.
Non puo' fermare avoid: ogni errore viene registrato (cosa="policy_errore") e dopo MAX_ERRORI la policy si spegne da sola
(cosa="policy_spenta"); avoid continua come prima."""
import traceback

MAX_ERRORI = 20


class PolicyOmbra:
    def __init__(self, reg, unita="asmile-001"):
        self.reg, self.errori, self.attiva = reg, 0, True
        try:
            from policy.parametri import carica
            from policy.mondo import Mondo
            from policy.stati import Policy
            self.P = carica(unita); self.mondo, self.pol = Mondo(self.P), Policy(self.P)
            reg.scrivi("policy_avvio", parametri=self.P.get("_file"), stati=list(self.P["stati"]), comanda=False)
        except Exception as e:
            self.attiva = False
            reg.scrivi("policy_spenta", motivo=f"avvio: {e!r}"[:300])

    def passo(self, seq, t_ms, v, blobs, cieco):
        if not self.attiva:
            return None
        try:
            # 04/12 (redteam): vc_fissa/vx_fissa del piccolino (tracciamento a 15 fps) passano alla policy, cosi' il moto relativo
            # usa il vc di bordo e non quello rifatto da Tracce sui campioni
            bl = [dict(d=b["d"], xr0=b["xr0"], xr1=b["xr1"], h=b.get("h"), classe=b.get("classe"), fonte=b.get("fonte", "stereo"),
                       **{k: b[k] for k in ("vc_fissa", "vx_fissa") if b.get(k) is not None})
                  for b in blobs]
            o = self.pol.passo(t_ms / 1000.0, self.mondo.aggiorna(t_ms / 1000.0, v, bl, cieco=cieco))
            self.reg.scrivi("policy", seq=seq, t_ms=t_ms, stato=o["stato"], motivo=o["motivo"], regole=o["regole"], ombra=o["ombra"],
                            v=o["v"], v_obiettivo=o["v_obiettivo"], a_voluta=o["a_voluta"], spazio_frenata=o["spazio_frenata"],
                            spazio_emergenza=o["spazio_emergenza"], critico=o["critico"], allerta=o.get("allerta", False), comanda=False)
            return o
        except Exception as e:
            self.errori += 1
            self.reg.scrivi("policy_errore", seq=seq, t_ms=t_ms, errore=repr(e)[:300], dove=traceback.format_exc(limit=2)[-300:])
            if self.errori >= MAX_ERRORI:
                self.attiva = False
                self.reg.scrivi("policy_spenta", motivo=f"{MAX_ERRORI} errori: avoid continua senza la policy in ombra")
            return None
