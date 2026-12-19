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

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
ORDINE = {None: 0, "pronto": 1, "stretto": 2, "frenata": 3, "emergenza": 4}


def profili(unita="asmile-001", path=None):
    d = json.load(open(path or os.path.join(ROOT, "config", f"soglie_attuazione_{unita.replace('asmile-', '')}.json")))["profili_frenata"]
    return {k: dict(t=d[k]["t_latenza_s"], a=d[k]["decel_ms2"], c=d[k]["cuscinetto_m"],
                    amax=d[k].get("decel_picco_max_ms2", d[k]["decel_ms2"])) for k in ("frenata", "emergenza")}


def spazio(v, p):
    return v * p["t"] + v * v / (2 * p["a"]) + p["c"]


class Tracce:
    """Daniele 30/11: oggetti FERMI o IN MOVIMENTO non devono fare differenza. Ogni ostacolo e' seguito fra i campioni
    (vicino in distanza e posizione laterale, stessa fonte); vc = velocita' con cui la distanza CALA (m/s, + = si avvicina,
    contiene la nostra velocita' e la sua), vx = velocita' laterale rispetto al percorso (m/s, + = verso destra)."""

    def __init__(self, finestra_s=1.0):
        self.w, self.tr, self.nid = finestra_s, [], 0

    def aggiorna(self, t, blobs):
        liberi = set(range(len(self.tr)))
        for b in blobs:
            xc = 0.5 * (b["xr0"] + b["xr1"])
            best, bd = None, 1e9
            for i in liberi:
                tr = self.tr[i]
                if tr["fonte"] != b.get("fonte", "stereo"):
                    continue
                _, d0, x0 = tr["s"][-1]
                dd = abs(b["d"] - d0) / (1.0 + 0.3 * b["d"]) + abs(xc - x0) / 0.8
                if dd < 1.2 and dd < bd:
                    best, bd = i, dd
            if best is None:
                self.tr.append(dict(id=self.nid, fonte=b.get("fonte", "stereo"), s=deque([(t, b["d"], xc)])))
                self.nid += 1; best = len(self.tr) - 1
            else:
                liberi.discard(best); self.tr[best]["s"].append((t, b["d"], xc))
            s = self.tr[best]["s"]
            while len(s) > 2 and s[0][0] < t - self.w:
                s.popleft()
            b["traccia"] = self.tr[best]["id"]; b["vc"] = None; b["vx"] = 0.0
            if "vc_fissa" in b:            # 02/12: chi misura gia' il moto (piccolino: fermi = nostra v, mobili = filtro suo) lo da' fatto
                b["vc"], b["vx"] = b["vc_fissa"], b.get("vx_fissa", 0.0)
            elif len(s) >= 3 and s[-1][0] - s[0][0] >= 0.3:
                tt = np.array([q[0] for q in s]) - s[0][0]
                b["vc"] = float(-np.polyfit(tt, [q[1] for q in s], 1)[0])
                b["vx"] = float(np.polyfit(tt, [q[2] for q in s], 1)[0])
        self.tr = [tr for tr in self.tr if tr["s"][-1][0] >= t - self.w]
        return blobs


class Decisore:
    def __init__(self, cfg, prof, hw, avvicinamento=None):
        """avvicinamento: None = come in config; True/False = forza la variante (per confrontarle in ombra)."""
        self.d, self.p, self.hw = cfg["decisione"], prof, hw
        self.storia = deque(maxlen=self.d["finestra"])
        self.av = dict(self.d.get("avvicinamento", {"attivo": False}))
        if avvicinamento is not None:
            self.av["attivo"] = bool(avvicinamento)
        self.fila = deque(maxlen=max(2, int(self.av.get("campioni", 3))))   # (t, dmin) consecutivi nel corridoio
        self.pr = dict(self.d.get("pronto", {"attivo": False}))
        self.livello, self.t_conf = None, None
        self.tracce = Tracce()
        self._tv, self._vv, self._af = None, 0.0, 0.0   # velocita' prevista (previsione): ultimo t, v, accelerazione filtrata
        self._t_slot = None                 # inizio della casella di storia corrente (periodo_storia_s)
        self.t_stop_fatto = -1e9            # A7: fermi alla linea di stop -> si riparte (linee ignorate per 10 s)
        self._v = 0.0
        # v1.2.10 (D048 + emergenze false del 19/12): oggetti BASSI (< h_max_m) contati per traccia; accelerazione filtrata per
        # sapere se Daniele sta gia' rallentando (arrivo dosato)
        self.basso = dict(self.d.get("basso", {"attivo": False}))
        self._basso_n = {}
        self._tb, self._vb, self._ab = None, 0.0, 0.0

    def e_basso(self, b):
        B = self.basso
        return (B.get("attivo") and b.get("fonte") != "stop" and b.get("classe") in B.get("classi", ("ostacolo", None))
                and b.get("h") is not None and float(b["h"]) < B.get("h_max_m", 0.25))

    def _bassi(self, t, v, blobs):
        """D048: un oggetto basso conta solo se la stereo lo vede sopra il piano strada per 'campioni' fotogrammi DI FILA (stessa
        traccia, h >= h_min_m); prima non e' un ostacolo (tombini, canaletta, riflessi: 19/12)."""
        B = self.basso
        if self._tb is not None and t > self._tb:
            self._ab += min(1.0, (t - self._tb) / B.get("a_filtro_s", 0.5)) * ((v - self._vb) / (t - self._tb) - self._ab)
        self._tb, self._vb = t, v
        visti = set()
        for b in blobs:
            if not self.e_basso(b):
                continue
            tid = b.get("traccia")
            sopra = float(b["h"]) >= B.get("h_min_m", 0.08)
            n = (self._basso_n.get(tid, 0) + 1) if sopra else 0
            self._basso_n[tid] = n; visti.add(tid)
            b["_basso"], b["_basso_ok"] = True, n >= B.get("campioni", 3)
        for tid in [k for k in self._basso_n if k not in visti]:
            del self._basso_n[tid]

    def arrivo_dosato(self, v):
        """D048: Daniele ci arriva piano o sta gia' rallentando (lo sta affrontando apposta)."""
        B = self.basso
        return v < B.get("v_dosato_ms", 1.4) or self._ab <= -B.get("decel_dosato_ms2", 0.3)

    def fuori_sagoma(self, b):
        """D048: ostacolo fermo (paletto, cartello) col bordo fuori dalla sagoma della bici (1,10 m) ma dentro il corridoio 1,30."""
        hs = self.basso.get("mezza_sagoma_m", 0.55)
        return (b.get("classe") not in ("persona", "veicolo", "bici", "animale") and b.get("moto", "fermo") == "fermo"
                and not (b["xr0"] <= hs and b["xr1"] >= -hs))

    def dentro(self, b):
        return b["d"] > 0 and b["xr0"] <= self.hw and b["xr1"] >= -self.hw

    def v_rel(self, b, v):
        """velocita' di avvicinamento all'ostacolo: la nostra, o di piu' se lui viene verso di noi (mai meno: un oggetto che
        si allontana non ci autorizza ad andare piu' forte)."""
        return max(v, b.get("vc") or 0.0)

    def in_arrivo(self, b, v):
        """di lato ora, ma al nostro arrivo sara' nella sagoma (si sposta verso il corridoio)."""
        vx = b.get("vx") or 0.0
        if abs(vx) < 0.15 or b["d"] <= 0:
            return False
        ta = min(b["d"] / max(self.v_rel(b, v), 0.3), 2.5)
        return (b["xr0"] + vx * ta) <= self.hw and (b["xr1"] + vx * ta) >= -self.hw

    def minaccia(self, b, v):
        if b.get("fonte") == "stop" and b.get("_ignora"):
            return False
        return self.dentro(b) or self.in_arrivo(b, v)

    def passo(self, t, v, blobs, cieco):
        """-> dict(livello, d, motivo, v_obiettivo, a_voluta, conferma, spazio_frenata, spazio_emergenza)."""
        D, hw = self.d, self.hw
        if not cieco:
            self.tracce.aggiorna(t, blobs)
        if v < 0.3 and any(b.get("fonte") == "stop" and 0 < b["d"] < 3.0 for b in blobs):
            self.t_stop_fatto = t                      # fermi davanti alla linea: stop rispettato (A7)
        for b in blobs:
            if b.get("fonte") == "stop" and t - self.t_stop_fatto < 10.0:
                b["_ignora"] = True
        # VELOCITA' PREVISTA come nello speed limiter (vp = v + a * ritardo_comando_decel, a filtrata): se si sta accelerando
        # (30/11, partenza da ferma a 2,65 m dal muro: +0,3 m/s dopo l'ordine) lo spazio si calcola sulla velocita' che si avra'
        # quando il freno morde. Solo l'accelerazione (mai meno della v vera: se si rallenta lo spazio non si accorcia).
        v_vero = v
        pv = self.d.get("previsione", {})
        if pv.get("attivo"):
            if self._tv is not None and t > self._tv:
                a_ist = (v - self._vv) / (t - self._tv)
                self._af += min(1.0, (t - self._tv) / pv["a_filtro_s"]) * (a_ist - self._af)
            self._tv, self._vv = t, v
            v = v + max(0.0, self._af) * pv["ritardo_s"]
        if self.basso.get("attivo") and not cieco:
            self._bassi(t, v_vero, blobs)
        cand = [] if cieco else [b for b in blobs if self.minaccia(b, v) and not (b.get("_basso") and not b.get("_basso_ok"))]
        # l'ostacolo che conta e' quello col minor tempo all'impatto (fermo o in movimento, stessa regola)
        crit = min(cand, key=lambda b: b["d"] / max(self.v_rel(b, v), 0.3), default=None)
        dmin = crit["d"] if crit else None
        vr = self.v_rel(crit, v) if crit else v
        self._v = vr
        # URTO AL MURO 30/11 16:01 (camere dirette, 19 decisioni/s): conferma e avvicinamento contavano CAMPIONI tarati a 5/s;
        # a 19/s 3 campioni = 0,15 s, a 5 km/h il calo era 0,2 m < 0,3 -> 'si avvicina' mai vero, il muro visto da 3,3 m non
        # faceva frenare. Ora la storia va a INTERVALLI di tempo >= periodo_storia_s: dentro l'intervallo si aggiorna l'ultima
        # casella con la misura piu' fresca (un fotogramma vuoto non cancella). A 5/s ogni campione e' una casella (come prima).
        nuova = self._t_slot is None or t - self._t_slot >= D.get("periodo_storia_s", 0.15)
        if nuova:
            self._t_slot = t
            self.storia.append(dmin)
        elif dmin is not None:
            self.storia[-1] = dmin
        ok = [x for x in self.storia if x is not None]
        conf = dmin if (dmin is not None and len(ok) >= D["conferma_su"]
                        and max(ok) - min(ok) <= D["salto_d_m"] + len(self.storia) * 0.2 * max(vr, D["v_min_ms"])) else None
        if dmin is None:
            if nuova:
                self.fila.clear()
        elif nuova or not self.fila:
            self.fila.append((t, dmin))
        else:
            self.fila[-1] = (t, dmin)
        if self.av.get("attivo") and conf is not None:
            # resta nel corridoio mentre ci si avvicina: N campioni di fila e distanza in calo coerente con la nostra velocita'
            A = self.av
            pieno = len(self.fila) == self.fila.maxlen
            if pieno:
                (t0, d0), (t1, d1) = self.fila[0], self.fila[-1]
                vr_vero = self.v_rel(crit, v_vero) if crit else v_vero      # il calo si confronta con la velocita' VERA
                cala = d0 - d1 >= max(A["calo_min_m"], A["frazione_v"] * vr_vero * (t1 - t0))
            if not (pieno and cala):
                conf = None
        stretto = (not cieco) and any(0 < b["d"] < D["stretto_entro_m"] and
                                      ((b["xr0"] > hw and b["xr0"] - hw < D["stretto_lato_m"]) or
                                       (b["xr1"] < -hw and -hw - b["xr1"] < D["stretto_lato_m"])) for b in blobs)
        sf, se = spazio(vr, self.p["frenata"]), spazio(vr, self.p["emergenza"])      # sulla velocita' prevista
        nuovo, motivo = None, "libero"
        if vr >= D["v_min_ms"] and not cieco:
            if conf is not None and conf < se:
                nuovo, motivo = "emergenza", "ostacolo nel corridoio entro lo spazio di emergenza"
            elif conf is not None and conf < sf:
                nuovo, motivo = "frenata", "ostacolo nel corridoio entro lo spazio di frenata"
            elif stretto:
                nuovo, motivo = "stretto", "passaggio stretto"
            elif self.pr.get("attivo") and dmin is not None and dmin < self.pr["entro_m"] and len(self.fila) >= 2:
                # PRONTO (Daniele 30/11, muro da 2,65 m partendo da fermo): ostacolo nel corridoio e bici in moto verso di lui
                # -> freno a 25 gradi (prepara, NON frena) cosi' se arriva l'emergenza il morso non aspetta la corsa a vuoto.
                nuovo, motivo = "pronto", "ostacolo nel corridoio: freno pronto"
        if self.basso.get("attivo") and crit is not None and nuovo in ("frenata", "emergenza"):
            if crit.get("_basso"):                    # D048: mai emergenza su un oggetto basso; dipende da come ci si arriva
                if self.arrivo_dosato(v_vero):
                    nuovo, motivo = ("stretto", "oggetto basso, arrivo dosato: rallenta (D048)") if v_vero > 1.25 else (None, "oggetto basso, arrivo dosato (D048)")
                else:
                    nuovo, motivo = "frenata", "oggetto basso confermato, arrivo senza rallentare: frena dosato (D048)"
            elif nuovo == "emergenza" and self.fuori_sagoma(crit):
                nuovo, motivo = "frenata", "ostacolo fermo fuori dalla sagoma 1,10 m: frena dosato, niente emergenza (D048)"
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
        r = dict(livello=self.livello, d=conf, motivo=motivo, cieco=cieco, v_rel=round(vr, 2),
                 classe=(crit or {}).get("classe"), fonte=(crit or {}).get("fonte"), spazio_frenata=round(sf, 2),
                 spazio_emergenza=round(se, 2), v_obiettivo=None, a_voluta=None)
        if self.livello in ("frenata", "emergenza"):
            p = self.p[self.livello]
            r["v_obiettivo"] = 0.0
            if conf is not None:
                # mai oltre il picco del profilo (30/11: impuntata a 2.48 m/s2): se non basta, si frena comunque al massimo sicuro
                r["a_voluta"] = round(min(p["amax"], max(p["a"], vr * vr / (2 * max(conf - p["c"], 0.1)))), 2)
            else:
                r["a_voluta"] = p["a"]
        elif self.livello == "stretto":
            r["v_obiettivo"], r["a_voluta"] = 1.25, self.p["frenata"]["a"]
        elif self.livello == "pronto":
            r["v_obiettivo"], r["a_voluta"] = 0.0, 0.0           # a_voluta 0 = solo pronto a 25 gradi (attuazione.py)
        return r
