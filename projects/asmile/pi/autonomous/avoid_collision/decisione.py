"""decisione.py — dagli ostacoli al livello di frenata, uguale sul Mac (ombra) e sul Pi.
Due frenate (Daniele 30/11), per QUALSIASI ostacolo nel corridoio:
  FRENATA   dolce, soglie lunghe:   ostacolo confermato entro spazio_frenata(v)
  EMERGENZA morde di piu':          ostacolo confermato entro spazio_emergenza(v)
  spazio(v) = v*t_latenza + v^2/(2*decel) + cuscinetto   (config/soglie_attuazione_<unita>.json, profili_frenata)
  + passaggio stretto (ostacolo di lato entro stretto_entro_m con meno di stretto_lato_m dalla sagoma) -> FRENATA fino a passo d'uomo.
Uscita per il limiter: livello, distanza, v_obiettivo (0 = fermarsi prima dell'ostacolo) e a_voluta = la decel che serve
per fermarsi prima dell'ostacolo, mai sotto quella del profilo. Il servo lo comandano velocita' e decel (regola 25/11)."""
import json
import os
from collections import deque

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
ORDINE = {None: 0, "stretto": 1, "frenata": 2, "emergenza": 3}


def profili(unita="asmile-001", path=None):
    d = json.load(open(path or os.path.join(ROOT, "config", f"soglie_attuazione_{unita.replace('asmile-', '')}.json")))["profili_frenata"]
    return {k: dict(t=d[k]["t_latenza_s"], a=d[k]["decel_ms2"], c=d[k]["cuscinetto_m"],
                    amax=d[k].get("decel_picco_max_ms2", d[k]["decel_ms2"])) for k in ("frenata", "emergenza")}


def spazio(v, p):
    return v * p["t"] + v * v / (2 * p["a"]) + p["c"]


class Decisore:
    def __init__(self, cfg, prof, hw, avvicinamento=None):
        """avvicinamento: None = come in config; True/False = forza la variante (per confrontarle in ombra)."""
        self.d, self.p, self.hw = cfg["decisione"], prof, hw
        self.storia = deque(maxlen=self.d["finestra"])
        self.av = dict(self.d.get("avvicinamento", {"attivo": False}))
        if avvicinamento is not None:
            self.av["attivo"] = bool(avvicinamento)
        self.fila = deque(maxlen=max(2, int(self.av.get("campioni", 3))))   # (t, dmin) consecutivi nel corridoio
        self.livello, self.t_conf = None, None

    def dentro(self, b):
        return b["d"] > 0 and b["xr0"] <= self.hw and b["xr1"] >= -self.hw

    def passo(self, t, v, blobs, cieco):
        """-> dict(livello, d, motivo, v_obiettivo, a_voluta, conferma, spazio_frenata, spazio_emergenza)."""
        D, hw = self.d, self.hw
        dmin = None if cieco else min((b["d"] for b in blobs if self.dentro(b)), default=None)
        self.storia.append(dmin)
        ok = [x for x in self.storia if x is not None]
        conf = dmin if (dmin is not None and len(ok) >= D["conferma_su"]
                        and max(ok) - min(ok) <= D["salto_d_m"] + len(self.storia) * 0.2 * max(v, D["v_min_ms"])) else None
        if dmin is None:
            self.fila.clear()
        else:
            self.fila.append((t, dmin))
        if self.av.get("attivo") and conf is not None:
            # resta nel corridoio mentre ci si avvicina: N campioni di fila e distanza in calo coerente con la nostra velocita'
            A = self.av
            pieno = len(self.fila) == self.fila.maxlen
            if pieno:
                (t0, d0), (t1, d1) = self.fila[0], self.fila[-1]
                cala = d0 - d1 >= max(A["calo_min_m"], A["frazione_v"] * v * (t1 - t0))
            if not (pieno and cala):
                conf = None
        stretto = (not cieco) and any(0 < b["d"] < D["stretto_entro_m"] and
                                      ((b["xr0"] > hw and b["xr0"] - hw < D["stretto_lato_m"]) or
                                       (b["xr1"] < -hw and -hw - b["xr1"] < D["stretto_lato_m"])) for b in blobs)
        sf, se = spazio(v, self.p["frenata"]), spazio(v, self.p["emergenza"])
        nuovo, motivo = None, "libero"
        if v >= D["v_min_ms"] and not cieco:
            if conf is not None and conf < se:
                nuovo, motivo = "emergenza", "ostacolo nel corridoio entro lo spazio di emergenza"
            elif conf is not None and conf < sf:
                nuovo, motivo = "frenata", "ostacolo nel corridoio entro lo spazio di frenata"
            elif stretto:
                nuovo, motivo = "stretto", "passaggio stretto"
        # sale subito, scende solo dopo rilascio_s senza conferma (niente su/giu' a ogni fotogramma)
        if ORDINE[nuovo] >= ORDINE[self.livello]:
            if nuovo:
                self.t_conf = t
            self.livello = nuovo if nuovo else self.livello
            if not nuovo and self.livello is None:
                self.t_conf = None
        elif self.t_conf is None or t - self.t_conf >= D["rilascio_s"]:
            self.livello, self.t_conf = nuovo, (t if nuovo else None)
        else:
            motivo = "tengo (" + str(self.livello) + ")"
        r = dict(livello=self.livello, d=conf, motivo=motivo, cieco=cieco, spazio_frenata=round(sf, 2),
                 spazio_emergenza=round(se, 2), v_obiettivo=None, a_voluta=None)
        if self.livello in ("frenata", "emergenza"):
            p = self.p[self.livello]
            r["v_obiettivo"] = 0.0
            if conf is not None:
                # mai oltre il picco del profilo (30/11: impuntata a 2.48 m/s2): se non basta, si frena comunque al massimo sicuro
                r["a_voluta"] = round(min(p["amax"], max(p["a"], v * v / (2 * max(conf - p["c"], 0.1)))), 2)
            else:
                r["a_voluta"] = p["a"]
        elif self.livello == "stretto":
            r["v_obiettivo"], r["a_voluta"] = 1.25, self.p["frenata"]["a"]
        return r
