"""stati.py — la piccola STATE MACHINE della policy (voce di Daniele 01/12 notte). Stati e transizioni deterministiche:

  NORMAL_CRUISE   strada libera
  CAUTIOUS        corridoio stretto / rischio medio / bassa confidenza / corridoio che collassa / strisce vicine
  AVOIDING        scanso laterale in corso (ostacolo BASSO, o alto con molto spazio dall'altra parte)
  YIELDING        fermarsi: ostacolo entro lo spazio di frenata che non si scansa, persona/veicolo che taglia, stop line,
                  corridoio libero davanti sotto il minimo (1,8-2,2 m)
  EMERGENCY_BRAKE ostacolo confermato entro lo spazio di EMERGENZA (REGOLA FERREA: da 0,1 km/h)
  RECOVERY        dopo un intervento (emergenza/stop/scanso/blocco) o con corridoio perso (cieco): lento per durata_s
  BLOCKED         fermi davanti a qualcosa che non si scansa da blocco_fermo_s, o progresso minimo non raggiunto -> stop + segnala

Regole di transizione: si SALE subito di priorita'; si SCENDE solo dopo permanenza_min_s nello stato E rilascio_s senza piu'
la condizione che l'ha fatto entrare (isteresi nel tempo); i flag a soglia (stretto, rischio medio, bassa confidenza,
collasso) hanno soglie di entrata e uscita diverse. Uscite rate-limited: v_obiettivo (accel), a_voluta (jerk, salvo
l'emergenza che chiude subito), sterzo_bias (gradi/s). Le regole nuove possono solo aggiungere prudenza: la frenata di
emergenza e' identica nella sostanza a avoid_collision (spazio dai profili_frenata del servo).

Uscita per il livello sotto: v_obiettivo, a_voluta (il servo lo comandano velocita' e decel, regola 25/11), sterzo_bias_deg
(solo registrato finche' L3 non e' pronto). OMBRA di default: nessuno la esegue finche' Daniele non firma D017."""
import math
from collections import deque

from policy import regole as R

RANGO = {"NORMAL_CRUISE": 0, "CAUTIOUS": 1, "RECOVERY": 1, "AVOIDING": 2, "YIELDING": 3, "BLOCKED": 4, "EMERGENCY_BRAKE": 5}
INTERVENTI = ("AVOIDING", "YIELDING", "EMERGENCY_BRAKE", "BLOCKED")


class Policy:
    def __init__(self, P):
        self.P = P
        self.stato, self.t_entrata, self.t_cond = "NORMAL_CRUISE", None, None
        self.f = dict(stretto=False, rischio=False, bassa_conf=False, collasso=False, lontano=False)
        self.t_prec, self.s = None, 0.0
        self.v_ob, self.a, self.sterzo = None, 0.0, 0.0
        self.prog = deque()                        # (t, s) in stati non normali con minaccia
        self.t_fermo, self.t_stop_fermo, self.t_stop_fatto = None, None, -1e9
        self.scanso_m = None
        self.segnala = None

    def parametri_per_registro(self):
        return {k: v for k, v in self.P.items() if k not in ("profili",)} | {"profili": self.P["profili"]}

    # ---- un passo: scena del World Model -> decisione
    def passo(self, t, sc):
        P, pr = self.P, self.P["profili"]
        dt = 0.0 if self.t_prec is None else max(0.0, t - self.t_prec)
        self.t_prec = t
        v, mezzo = sc["v"], P["corridoio"]["mezzo_corridoio_m"]
        self.s += v * dt
        regole = []
        C, K, Q = P["corridoio"], P["conferma"], P["confidenza"]

        # flag con isteresi (soglie entra/esce diverse)
        self.f["stretto"] = R.isteresi(self.f["stretto"], sc["larghezza"], C["stretto_entra_m"], C["stretto_esce_m"])
        self.f["rischio"] = R.isteresi(self.f["rischio"], sc["rischio_max"], P["rischio"]["medio_entra"], P["rischio"]["medio_esce"], sotto=False)
        self.f["bassa_conf"] = R.isteresi(self.f["bassa_conf"], sc["conf"], Q["bassa_entra"], Q["bassa_esce"])
        self.f["collasso"] = R.isteresi(self.f["collasso"], sc["collasso_ms"], C["collasso_entra_ms"], C["collasso_esce_ms"])
        extra = Q["cuscinetto_extra_m"] if self.f["bassa_conf"] else 0.0

        crit = sc["critico"]
        vr = R.v_rel(crit, v) if crit else v
        se, sf = R.spazio(vr, pr["emergenza"], extra), R.spazio(vr, pr["frenata"], extra)
        Rk = P["rischio"]
        self.f["lontano"] = R.isteresi(self.f["lontano"], (crit["d"] / sf) if crit else None,
                                       Rk["lontano_entra_x_sf"], Rk["lontano_esce_x_sf"]) if crit else False
        conf_e = crit is not None and crit["eta_s"] >= K["eta_min_emergenza_s"]
        conf_f = crit is not None and crit["eta_s"] >= K["eta_min_s"]
        sc_m = R.scanso(crit, sc["oggetti"], mezzo, P) if crit else None

        # stop line (A7): fermi davanti alla linea per stop_fermo_s -> rispettata, la si ignora per stop_ignora_s
        S = P["segnaletica"]
        stop = sc["stop"] if (sc["stop"] and t - self.t_stop_fatto > S["stop_ignora_s"]) else None
        if stop and v < P["progresso"]["v_fermo_ms"] and stop["d"] < 3.0:
            self.t_stop_fermo = self.t_stop_fermo or t
            if t - self.t_stop_fermo >= S["stop_fermo_s"]:
                self.t_stop_fatto, stop = t, None
                regole.append("stop_rispettato")
        else:
            self.t_stop_fermo = None

        # fermi davanti a qualcosa?
        G = P["progresso"]
        fermo = v < G["v_fermo_ms"]
        vicino = conf_f and crit["dentro"] and crit["d"] < G["tieni_fermo_entro_m"]
        if fermo and vicino and sc_m is None:
            self.t_fermo = self.t_fermo or t
        else:
            self.t_fermo = None

        # ---- stato proposto, per priorita'
        prop, motivo = "NORMAL_CRUISE", "libero"
        if conf_e and vr >= P["v_min_ms"] and crit["d"] < se:
            prop, motivo = "EMERGENCY_BRAKE", f"{crit['cat']} nel corridoio a {crit['d']:.2f} m < spazio emergenza {se:.2f}"
        elif self.t_fermo is not None and t - self.t_fermo >= P["progresso"]["blocco_fermo_s"]:
            prop, motivo = "BLOCKED", f"fermo da {t - self.t_fermo:.1f} s davanti a {crit['cat']} che non si scansa"
        elif self._progresso_fallito(t, crit) and sc_m is None:
            prop, motivo = "BLOCKED", "progresso minimo non raggiunto"
            regole.append("progresso_minimo")
        elif conf_f and crit["d"] < sf and (sc_m is None or crit["d"] < se + 0.5):
            prop, motivo = "YIELDING", f"{crit['cat']} entro lo spazio di frenata ({crit['d']:.2f} < {sf:.2f})"
        elif conf_f and crit["cat"] in ("vulnerabile", "veicolo", "bici") and crit["collide"] and not crit["dentro"]:
            prop, motivo = "YIELDING", f"{crit['cat']} taglia la traiettoria fra {crit['t_coll']:.1f} s"
            regole.append("previsione_collisione")
        elif conf_f and crit["d"] < R.stop_libero_min(v, P):
            prop, motivo = "YIELDING", f"corridoio libero {crit['d']:.2f} m sotto il minimo"
            regole.append("stop_libero_min")
        elif stop and stop["d"] < R.spazio(v, pr["frenata"]) + S["stop_davanti_m"] and v >= P["v_min_ms"]:
            prop, motivo = "YIELDING", f"stop line a {stop['d']:.2f} m"
            regole.append("stop_line")
        elif sc["larghezza"] < C["larghezza_asmile_m"] and v >= P["v_min_ms"]:
            prop, motivo = "YIELDING", f"corridoio {sc['larghezza']:.2f} m piu' stretto della bici"
        elif self.stato in ("YIELDING", "EMERGENCY_BRAKE", "BLOCKED") and fermo and vicino:
            prop, motivo = "YIELDING", f"fermo davanti a {crit['cat']} a {crit['d']:.2f} m: tengo"
            regole.append("tieni_fermo")
        elif conf_f and sc_m is not None and crit["d"] < 1.5 * sf + 2.0:
            prop, motivo = "AVOIDING", f"scanso {crit['cat']} di {sc_m:+.2f} m"
            regole.append("scanso_" + ("alto" if crit["cat"] == "statico_alto" else "basso"))
        elif self._progresso_fallito(t, crit) and sc_m is not None:
            prop, motivo = "AVOIDING", "progresso minimo: cambio strategia, scanso"
            regole.append("progresso_minimo")
        else:
            cause = [k for k in ("stretto", "rischio", "bassa_conf", "collasso") if self.f[k]]
            if sc["strisce"] and sc["strisce"]["d"] < S["strisce_entro_m"]:
                cause.append("strisce")
            if self.f["lontano"]:
                cause.append("ostacolo_lontano")
            if sc.get("angolo_cieco"):
                cause.append("angolo_cieco")
            if cause:
                prop, motivo = "CAUTIOUS", "+".join(cause)
        if sc["cieco"] and RANGO[prop] <= 1:
            prop, motivo = "RECOVERY", "corridoio perso (cieco)"
        regole += [k for k in ("stretto", "rischio", "bassa_conf", "collasso") if self.f[k]]

        self._transizione(t, prop, motivo)
        self.scanso_m = sc_m if self.stato == "AVOIDING" else None
        return self._uscita(t, dt, sc, crit, vr, se, sf, stop, regole)

    def _progresso_fallito(self, t, crit):
        if self.stato in ("CAUTIOUS", "AVOIDING", "YIELDING") and crit is not None:
            self.prog.append((t, self.s))
        else:
            self.prog.clear()
            return False
        G = self.P["progresso"]
        while len(self.prog) > 1 and self.prog[0][0] < t - G["finestra_s"]:
            self.prog.popleft()
        return (self.prog[-1][0] - self.prog[0][0] >= G["finestra_s"] - 0.2 and self.prog[-1][1] - self.prog[0][1] < G["avanzamento_min_m"])

    def _transizione(self, t, prop, motivo):
        cur = self.stato
        self.motivo = motivo
        if self.t_entrata is None:
            self.t_entrata = t
        if prop == cur:
            self.t_cond = t
            return
        perm = t - self.t_entrata >= self.P["stati"][cur]["permanenza_min_s"]
        rilascio = self.t_cond is None or t - self.t_cond >= self.P["conferma"]["rilascio_s"]
        if cur == "RECOVERY":
            if RANGO[prop] >= 2 or (prop == "RECOVERY"):
                self._entra(t, prop)
            elif t - self.t_entrata >= self.P["recovery"]["durata_s"]:
                self._entra(t, prop)
            else:
                self.motivo = f"recupero ({motivo})"
            return
        if RANGO[prop] > RANGO[cur] or (prop == "RECOVERY" and RANGO[cur] <= 1):
            self._entra(t, prop)
        elif perm and rilascio:
            # da un intervento si passa per RECOVERY, salvo scendere a un altro intervento (EMERGENZA -> fermi e tengo)
            self._entra(t, prop if (cur in INTERVENTI and prop in INTERVENTI) else ("RECOVERY" if cur in INTERVENTI else prop))
        else:
            self.motivo = f"tengo {cur} ({motivo})"

    def _entra(self, t, s):
        if s != self.stato:
            self.stato, self.t_entrata = s, t
            self.segnala = "BLOCKED: impossibile proseguire, fermo" if s == "BLOCKED" else None
        self.t_cond = t

    def _uscita(self, t, dt, sc, crit, vr, se, sf, stop, regole):
        P, pr, Rt = self.P, self.P["profili"], self.P["rate"]
        st = self.stato
        vmax = min(P["stati"][st]["v_max_ms"], R.interp(P["corridoio"]["v_max_per_larghezza"], sc["larghezza"]),
                   R.interp(P["rischio"]["v_max_per_rischio"], sc["rischio_max"]))
        if self.f["bassa_conf"]:
            vmax *= P["confidenza"]["fattore_v"]
        if sc.get("angolo_cieco") and st in ("NORMAL_CRUISE", "CAUTIOUS", "RECOVERY"):
            vmax = min(vmax, P["angolo_cieco"]["v_max_ms"])
        v_ob, a = vmax, 0.0
        if st == "EMERGENCY_BRAKE":
            v_ob = 0.0
            a = R.decel_per_fermarsi(vr, crit["d"], pr["emergenza"]) if crit else pr["emergenza"]["a"]
        elif st in ("YIELDING", "BLOCKED"):
            v_ob = 0.0
            d_target = None
            if crit is not None:
                d_target = crit["d"]
            if stop is not None and (d_target is None or stop["d"] - P["segnaletica"]["stop_davanti_m"] < d_target):
                d_target = stop["d"] - P["segnaletica"]["stop_davanti_m"]
            a = R.decel_per_fermarsi(vr, d_target, pr["frenata"]) if d_target is not None else pr["frenata"]["a"]
        elif sc["v"] > vmax + 0.1:
            a = pr["frenata"]["a"]                         # rallenta dolce verso la v ammessa dello stato
        # rate limit
        self.v_ob = R.limita_rate(self.v_ob, v_ob, Rt["accel_ms2"], math.inf, dt)
        if st == "EMERGENCY_BRAKE" and a > self.a:
            self.a = a                                     # l'emergenza chiude subito
        else:
            self.a = R.limita_rate(self.a, a, Rt["jerk_ms3"], Rt["jerk_ms3"], dt)
        if st == "AVOIDING" and self.scanso_m is not None:
            b_m = self.scanso_m
        elif st in ("NORMAL_CRUISE", "CAUTIOUS"):
            b_m = R.bias_margini(sc["margine_sx"], sc["margine_dx"], P)
        else:
            b_m = 0.0
        tgt = max(-Rt["sterzo_max_deg"], min(Rt["sterzo_max_deg"], b_m * Rt["deg_per_m"] * P["stati"][st]["k_sterzo"]))
        self.sterzo = R.limita_rate(self.sterzo, tgt, Rt["sterzo_dps"], Rt["sterzo_dps"], dt)
        return dict(t=round(t, 3), stato=st, motivo=self.motivo, regole=sorted(set(regole)), v=round(sc["v"], 3),
                    v_max=round(vmax, 2), v_obiettivo=round(self.v_ob, 2), a_voluta=round(self.a, 2),
                    sterzo_bias_deg=round(self.sterzo, 2), scanso_m=None if self.scanso_m is None else round(self.scanso_m, 2),
                    spazio_emergenza=round(se, 2), spazio_frenata=round(sf, 2), larghezza=sc["larghezza"],
                    rischio=sc["rischio_max"], conf=round(sc["conf"], 2), cieco=sc["cieco"],
                    critico=None if crit is None else dict(d=crit["d"], cat=crit["cat"], classe=crit["classe"],
                                                          ttc=None if math.isinf(crit["ttc"]) else round(crit["ttc"], 2),
                                                          eta_s=round(crit["eta_s"], 2), collide=crit["collide"]),
                    segnala=self.segnala)
