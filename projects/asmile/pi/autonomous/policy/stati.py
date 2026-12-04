"""stati.py — la STATE MACHINE della policy, RIDOTTA AL FRENO (Daniele 02/12: "così va bene"). 4 stati:

  NORMALE    strada libera
  CAUTO      solo regola 5: poca confidenza / corridoio perso / angolo cieco (auto o muro alto di lato: si rallenta, non ci
             si ferma; banco 02/12: senza, il bambino che sbuca dall'auto viene urtato). Rischio medio e ostacolo lontano
             (decelerazione preventiva) = speed policy rimandata: solo registrati in 'ombra' (redteam 02/12)
  STOP       ostacolo confermato entro lo spazio di FRENATA (dolce), o persona/veicolo/bici che con la previsione a 2 s
             taglia la traiettoria, o passaggio piu' stretto della bici confermato (corridoio che si stringe); da fermi
             davanti all'ostacolo si tiene (per TENERE un ostacolo fermo non serve che si avvicini)
  EMERGENZA  ostacolo confermato entro lo spazio di EMERGENZA (REGOLA FERREA: da 0,1 km/h)

Le 6 regole tenute: 1) distanza libera nel corridoio 1,30 m contro lo spazio d'arresto da velocita' e decel (profili_frenata);
2) TTC e avvicinamento con previsione a 2 s; 3) margini per classe (persona/bambino/animale piu' larghi: entrano prima nel
corridoio); 4) isteresi e conferma in SECONDI; 5) poca confidenza -> rallenta; 6) frenata dolce o d'emergenza.
MURO (Daniele 02/12): un ostacolo FERMO (muro, cancello, cordolo...) conta solo se resta visto nel corridoio per
eta_min_fermo_s e la distanza CALA davvero (vc della traccia > avvicina_frazione_v * v, minimo avvicina_min_ms), non in curva o per un attimo.
Rimandate (agents/piani/TODO_sterzo_speed_policy.md, codice nel commit 35ceca2d): scanso/AVOIDING, RECOVERY, BLOCKED,
progresso minimo, stop line, corridoio che collassa (calcolati e registrati in 'ombra', non agiscono).

Transizioni: si SALE subito; si SCENDE solo dopo permanenza_min_s E rilascio_s senza la condizione (isteresi nel tempo).
Uscita: v_obiettivo, a_voluta (il servo lo comandano velocita' e decel, regola 25/11), rate-limited; sterzo 0.
OMBRA di default: nessuno la esegue finche' Daniele non firma D017."""
import math
from collections import deque

from policy import regole as R

RANGO = {"NORMALE": 0, "CAUTO": 1, "STOP": 2, "EMERGENZA": 3}
FERMI = ("STATICO_ALTO", "STATICO_BASSO")


class Policy:
    def __init__(self, P):
        self.P = P
        self.stato, self.t_entrata, self.t_cond, self.motivo = "NORMALE", None, None, "libero"
        self.f = dict(rischio=False, bassa_conf=False, lontano=False, stretto=False, collasso=False)
        self.t_prec = None
        self.v_ob, self.a = None, 0.0
        self.t_troppo_stretto = None
        self.offset_varco = None                   # Daniele 04/12: offset laterale (m, + = destra) per centrarsi nel varco 1,10-1,30
        self.d_ingresso = None                     # distanza dell'ostacolo quando si e' entrati in STOP/EMERGENZA
        self.storia = {}                           # traccia -> deque[(t, vc, classe, v)]: coerenza e decelerazione di chi precede
        self.t_rallenta = {}                       # traccia -> t da cui la stima lenta e' sopra dec_seguire (persistenza)
        self.t_in_sf = {}                          # traccia -> t da cui un oggetto in moto e' entro lo spazio di frenata (isteresi)
        self.d_storia = {}                         # traccia -> deque[(t, d)]: mediana della distanza per la frenata dolce
        self.t_dec_veloce = {}                     # traccia -> t da cui la stima veloce e' sopra dec_dolce (persistenza)
        self.coerenti = set()                      # tracce coerenti (isteresi sulla deviazione standard di vc)
        self.segui = None                          # Daniele 04/12: seguire chi ci precede (a_voluta, v_obiettivo) nello stato STOP

    def registra_traccia(self, o, t, v):
        tid, vc = o.get("traccia"), o.get("vc")
        if tid is None or vc is None:
            return
        M = self.P["moto_relativo"]
        h = self.storia.setdefault(tid, deque())
        h.append((t, vc, o.get("classe"), v))
        while h and h[0][0] < t - max(M["dec_finestra_s"], M["dec_seguire_finestra_s"], M["coerenza_s"], M["coerenza_tenere_s"]):
            h.popleft()

    def coerente(self, o, t, tenere):
        """redteam 04/12: R3 solo da una traccia coerente: negli ultimi coerenza_s (coerenza_tenere_s se c'e' una frenata in corso)
        almeno coerenza_n campioni con vc, stessa classe, deviazione standard di vc <= coerenza_vc_std_ms."""
        M = self.P["moto_relativo"]
        w = M["coerenza_tenere_s"] if tenere else M["coerenza_s"]
        h = [q for q in self.storia.get(o.get("traccia"), ()) if q[0] >= t - w]
        if len(h) < M["coerenza_n"] or h[-1][0] - h[0][0] < 0.8 * w or len({q[2] for q in h}) > 1:
            self.coerenti.discard(o.get("traccia"))
            return False
        mv = sum(q[1] for q in h) / len(h)
        sd = math.sqrt(sum((q[1] - mv) ** 2 for q in h) / len(h))
        tid = o.get("traccia")
        ok = sd <= (M["coerenza_vc_std_esce_ms"] if tid in self.coerenti else M["coerenza_vc_std_ms"])   # isteresi
        (self.coerenti.add if ok else self.coerenti.discard)(tid)
        return ok

    def decel_oggetto(self, o, t, v, finestra=None):
        """04/12 Daniele: decelerazione (m/s2, + = rallenta) di un oggetto IN MOTO davanti, dalla sua velocita' propria lungo il
        percorso vp = v - vc (traccia matura, vc misurato) su dec_finestra_s. None se non stimabile o se non va nel nostro verso."""
        M = self.P["moto_relativo"]
        vc = o.get("vc")
        if vc is None or o["cat"] not in M["categorie"] or o["eta_s"] < M["eta_min_s"] \
                or v - vc > M["v_propria_max_ms"].get(o["cat"], 0.0):
            return None                            # non stimabile o traccia non credibile (velocita' propria troppo alta)
        w = finestra or M["dec_finestra_s"]
        h = [(q[0], q[3] - q[1]) for q in self.storia.get(o.get("traccia"), ()) if q[0] >= t - w]
        if len(h) < 4 or h[-1][0] - h[0][0] < 0.5 * w or max(q[1] for q in h) < 0.5:
            return None                            # troppo pochi campioni, o fermo / ci viene contro: logica di sempre
        t0 = h[0][0]; n = len(h)
        mt = sum(q[0] - t0 for q in h) / n; mv = sum(q[1] for q in h) / n
        den = sum((q[0] - t0 - mt) ** 2 for q in h)
        return -sum((q[0] - t0 - mt) * (q[1] - mv) for q in h) / den if den > 0 else None

    def conta(self, o, eta_min, v, tenere=False):
        """regola 4 + muro: confermato da eta_min; se e' FERMO anche visto da eta_min_fermo_s e in avvicinamento vero: la
        distanza cala almeno avvicina_frazione_v della nostra velocita' (relativo, cosi' vale anche a 0,1 km/h: regola ferrea)."""
        K = self.P["conferma"]
        if o["eta_s"] < eta_min:
            return False
        if o["cat"].upper() in FERMI and not tenere:    # l'avvicinamento serve per ENTRARE in frenata; per tenere basta che resti
            soglia = max(K["avvicina_min_ms"], K["avvicina_frazione_v"] * v)
            return o["eta_s"] >= K["eta_min_fermo_s"] and (o.get("vc") or 0.0) > soglia
        return True

    def passo(self, t, sc):
        P, pr = self.P, self.P["profili"]
        dt = 0.0 if self.t_prec is None else max(0.0, t - self.t_prec)
        self.t_prec = t
        v, C, K, Q, Rk = sc["v"], P["corridoio"], P["conferma"], P["confidenza"], P["rischio"]
        regole, ombra = [], []

        self.f["rischio"] = R.isteresi(self.f["rischio"], sc["rischio_max"], Rk["medio_entra"], Rk["medio_esce"], sotto=False)
        self.f["bassa_conf"] = R.isteresi(self.f["bassa_conf"], sc["conf"], Q["bassa_entra"], Q["bassa_esce"])
        # solo registrati (TODO speed policy / sterzo): corridoio stretto e corridoio che collassa
        self.f["stretto"] = R.isteresi(self.f["stretto"], sc["larghezza"], C["stretto_entra_m"], C["stretto_esce_m"])
        self.f["collasso"] = R.isteresi(self.f["collasso"], sc["collasso_ms"], C["collasso_entra_ms"], C["collasso_esce_ms"])
        ombra += [k for k in ("stretto", "collasso") if self.f[k]]
        if sc.get("stop"):
            ombra.append("stop_line")
        extra = Q["cuscinetto_extra_m"] if self.f["bassa_conf"] else 0.0

        crit = sc["critico"]
        tenere = self.stato in ("STOP", "EMERGENZA")
        # Daniele 04/12: "rallenta e si centra. se non ci sta si ferma": STOP solo sotto la sagoma della bici (1,10); fra 1,10 e
        # il corridoio (1,30) si rallenta e ci si centra nel varco (CAUTO 'passaggio_stretto', offset registrato)
        stretto_vero = sc["larghezza"] < C["larghezza_asmile_m"] and not sc["cieco"]
        lv = sc.get("larghezza_varco", sc["larghezza"])
        varco = C["larghezza_asmile_m"] <= lv < 2 * C["mezzo_corridoio_m"] and not sc["cieco"] and not stretto_vero
        self.offset_varco = (round((sc.get("margine_dx_varco", 0.0) - sc.get("margine_sx_varco", 0.0)) / 2, 2) if varco else None)
        sag = C["larghezza_asmile_m"] / 2

        def bordo_varco(o):
            # dentro un varco 1,10-1,30 una parete FERMA conta solo se entra nella sagoma 1,10 centrata nel varco
            return varco and o["cat"].upper() in FERMI and (o["xr1"] < self.offset_varco - sag or o["xr0"] > self.offset_varco + sag)
        Mr = P["moto_relativo"]; ferma_mob = Mr["distanza_ferma_mobili_m"] + Mr["margine_ferma_m"]

        def chiusura(o):
            # un ostacolo FERMO si avvicina alla nostra velocita' (ruota): la vc della stereo a 16 m e' rumorosa (4,8 m/s a
            # 3,3 m/s, banco 40 semi 02/12) e gonfiava lo spazio di frenata -> STOP troppo presto, rilascio, ripartenza.
            # Chi si muove: REGOLA Daniele 04/12 (R3) -> R.v_chiusura (va come noi o si allontana = ALLERTA, rete gap_min)
            if o is None or o["cat"].upper() in FERMI:
                return v, False
            return R.v_chiusura(o, v, P, coerente=self.coerente(o, t, tenere))

        # 04/12: le regole di DISTANZA guardano ogni minaccia nel corridoio con la sua velocita' di chiusura, vince la piu'
        # grave (prima solo il 'critico' = minimo d/max(v,vc): un ciclista davanti a vc~0 avrebbe nascosto un muro dietro)
        azione, allerte, segui_az = None, [], None
        for o in sc["minacce"]:
            segui_o = None
            if not o["dentro"]:
                continue
            if bordo_varco(o):
                continue                             # bordo del varco: fuori dalla sagoma 1,10 centrata nel varco, non e' un ostacolo
            self.registra_traccia(o, t, v)
            vr_o, all_o = chiusura(o)
            se_o, sf_o = R.spazio(vr_o, pr["emergenza"], extra), R.spazio(vr_o, pr["frenata"], extra)
            mob_o = o["cat"] in Mr["categorie"]
            if mob_o:                                # FIRMATO Daniele 04/12: ci si ferma ad almeno 3 m da chi si muove (obiettivo 3,3)
                sf_o += max(0.0, ferma_mob - pr["frenata"]["c"])
                # isteresi (redteam 04/12): entra dopo stop_mobili_conferma_s con d < spazio, tiene fino a spazio + banda
                tid0 = o.get("traccia")
                sf_o += v * (Mr["stop_mobili_conferma_s"] + Mr["stop_mobili_mediana_s"] / 2)   # ritardo di conferma e mediana
                hd = self.d_storia.setdefault(tid0, deque()); hd.append((t, o["d"]))
                while hd and hd[0][0] < t - Mr["stop_mobili_mediana_s"]:
                    hd.popleft()
                ds = sorted(q[1] for q in hd); d_med = ds[len(ds) // 2]
                in_sf = d_med < sf_o
                if in_sf:
                    self.t_in_sf.setdefault(tid0, t)
                else:
                    self.t_in_sf.pop(tid0, None)
                stop_ok = in_sf and (self.stato == "STOP" or t - self.t_in_sf[tid0] >= Mr["stop_mobili_conferma_s"])
            p_o = None
            if self.conta(o, K["eta_min_emergenza_s"], v, tenere) and vr_o >= P["v_min_ms"] and o["d"] < se_o:
                p_o, m_o = "EMERGENZA", f"{o['cat']} nel corridoio a {o['d']:.2f} m < spazio emergenza {se_o:.2f}"
            elif self.conta(o, K["eta_min_s"], v, tenere) and vr_o >= P["v_min_ms"] and (stop_ok if mob_o else o["d"] < sf_o):
                p_o, m_o = "STOP", f"{o['cat']} nel corridoio a {o['d']:.2f} m < spazio frenata {sf_o:.2f}"
            M = P["moto_relativo"]
            mobile = o["cat"] in M["categorie"]
            a_ob = self.decel_oggetto(o, t, v) if mobile else None                       # veloce: inchiodate
            a_lento = self.decel_oggetto(o, t, v, M["dec_seguire_finestra_s"]) if mobile else None
            tid = o.get("traccia")
            vc_o = o.get("vc") or 0.0
            if a_lento is not None and a_lento >= M["dec_seguire_ms2"]:
                self.t_rallenta.setdefault(tid, t)
            else:
                self.t_rallenta.pop(tid, None)
            # stima veloce: persistente e con la distanza che cala davvero (redteam 04/12: rumore 0,3 m -> falsi)
            if a_ob is not None and a_ob >= M["dec_dolce_ms2"] and vc_o > M["dec_veloce_vc_min_ms"]:
                self.t_dec_veloce.setdefault(tid, t)
            else:
                self.t_dec_veloce.pop(tid, None)
                a_ob = None
            if a_ob is not None and t - self.t_dec_veloce[tid] < M["dec_veloce_persistenza_s"]:
                a_ob = None
            rallenta = (tid in self.t_rallenta and t - self.t_rallenta[tid] >= M["dec_seguire_persistenza_s"]
                        and vc_o > M["segui_vc_min_ms"] and self.coerente(o, t, False)) or a_ob is not None
            sf_v = R.spazio(v, pr["frenata"], extra) + ferma_mob                       # se si fermasse, 3,3 m dietro di lui
            if mobile and o["d"] < sf_v and self.conta(o, K["eta_min_s"], v, tenere) and RANGO.get(p_o or "NORMALE", 0) < 3:
                # Daniele 04/12: frenata DRITTA, dosata su chi ci precede: inchioda -> EMERGENZA; rallenta (anche poco) -> lo SEGUIAMO
                if a_ob is not None and a_ob >= M["dec_emergenza_ms2"]:
                    p_o, m_o, vr_o = "EMERGENZA", f"{o['cat']} davanti a {o['d']:.2f} m rallenta forte ({a_ob:.1f} m/s2)", v
                    se_o, sf_o = R.spazio(v, pr["emergenza"], extra), sf_v
                elif rallenta and p_o is None:
                    a_l = max(a_lento or 0.0, a_ob or 0.0, 0.05); vL = max(0.0, v - o["vc"])
                    ferma = o["d"] + vL * vL / (2 * a_l) - ferma_mob - v * pr["frenata"]["t"]
                    a_seg = min(pr["frenata"]["amax"], max(a_l, v * v / (2 * max(ferma, 0.1))))
                    p_o, m_o, vr_o = "STOP", f"segui {o['cat']} a {o['d']:.2f} m che rallenta ({a_l:.2f} m/s2): freno come lui ({a_seg:.2f})", v
                    se_o, sf_o = R.spazio(v, pr["emergenza"], extra), sf_v
                    segui_o = dict(a=a_seg, v=vL, o=o)
            if p_o is None and all_o and self.conta(o, K["eta_min_s"], v, tenere):
                allerte.append(o)
            if p_o and (azione is None or RANGO[p_o] > RANGO[azione[0]] or (p_o == azione[0] and o["d"] < azione[2]["d"])):
                azione = (p_o, m_o, o, vr_o, se_o, sf_o)
                segui_az = segui_o
        self.segui = segui_az                      # solo se l'azione che vince e' "segui" (una distanza piu' grave la scavalca)
        vivi = {o.get("traccia") for o in sc["minacce"]}
        self.t_rallenta = {k: tv for k, tv in self.t_rallenta.items() if k in vivi}
        self.t_in_sf = {k: tv for k, tv in self.t_in_sf.items() if k in vivi}
        self.d_storia = {k: h for k, h in self.d_storia.items() if k in vivi}
        self.t_dec_veloce = {k: tv for k, tv in self.t_dec_veloce.items() if k in vivi}
        self.coerenti &= vivi
        self.storia = {k: h for k, h in self.storia.items() if k in vivi}
        if azione is not None:
            crit_d, vr, se, sf = azione[2], azione[3], azione[4], azione[5]
        else:
            crit_d = crit
            vr = chiusura(crit)[0]
            se, sf = R.spazio(vr, pr["emergenza"], extra), R.spazio(vr, pr["frenata"], extra)
        conf_f = crit is not None and self.conta(crit, K["eta_min_s"], v, tenere)
        # passaggio piu' stretto della bici (corridoio che si stringe), confermato per eta_min_fermo_s contro i fantasmi
        self.t_troppo_stretto = (self.t_troppo_stretto or t) if stretto_vero else None
        troppo_stretto = self.t_troppo_stretto is not None and t - self.t_troppo_stretto >= K["eta_min_fermo_s"]
        self.f["lontano"] = R.isteresi(self.f["lontano"], (crit["d"] / sf) if (conf_f and crit["dentro"]) else None,
                                       Rk["lontano_entra_x_sf"], Rk["lontano_esce_x_sf"]) if conf_f and crit["dentro"] else False
        fermo = v < K["v_fermo_ms"]
        entro = K["tieni_fermo_entro_m"]
        if v < K["v_quasi_fermo_ms"]:          # quasi fermi: si tiene fin dove lo STOP era scattato (banco 02/12, sasso a 4,8 m)
            entro = max(entro, (self.d_ingresso or 0.0) + 0.5)
        vicini = sorted((o for o in sc["minacce"] if o["dentro"] and o["d"] < entro and not bordo_varco(o)), key=lambda o: o["d"])

        prop, motivo = "NORMALE", "libero"
        if azione is not None:
            prop, motivo = azione[0], azione[1]
        elif conf_f and crit["cat"] in ("vulnerabile", "veicolo", "bici") and crit["collide"] and not crit["dentro"]:
            # regola 2: collisione prevista entro l'orizzonte (2 s) con chi si muove -> ci si ferma subito (banco 40 semi 02/12:
            # aspettando che il punto d'incontro entrasse nello spazio di frenata la persona da destra veniva urtata 6/40)
            # persona/bambino/animale: frenata d'EMERGENZA (Daniele 01/12: decelerazione piu' aggressiva; banco 40 semi: con la
            # dolce, fra tempo morto del freno e 3 m/s, la persona da destra veniva urtata)
            prop = "EMERGENZA" if crit["cat"] == "vulnerabile" else "STOP"
            motivo = f"{crit['cat']} taglia la traiettoria fra {crit['t_coll']:.1f} s"
            regole.append("previsione_collisione")
        elif troppo_stretto and vr >= P["v_min_ms"]:
            prop, motivo = "STOP", f"passaggio {sc['larghezza']:.2f} m piu' stretto della bici"
            regole.append("troppo_stretto")
        elif tenere and (vicini or (fermo and stretto_vero)):    # anche mentre si rallenta: niente CAUTO a 0,4 m/s e ripartenza
            # da fermi si TIENE finche' nel corridoio vicino c'e' qualcosa (qualunque traccia: la stereo da ferma le rifa' e
            # la conferma ripartirebbe -> rilascio e urto piano, banco 02/12) o il passaggio resta piu' stretto della bici
            prop, motivo = "STOP", ("fermo davanti a " + (f"{vicini[0]['cat']} a {vicini[0]['d']:.2f} m" if vicini else "passaggio stretto") + ": tengo")
            regole.append("tieni_fermo")
        else:
            # CAUTO solo regola 5 (redteam 02/12: "rischio medio" e "ostacolo lontano" = speed policy rimandata, frenavano
            # dolce sopra 7,9 km/h quasi sempre in citta'); restano calcolati e registrati in 'ombra'
            cause = [k for k in ("bassa_conf",) if self.f[k]]
            if sc["cieco"]:
                cause.append("cieco")
            if sc.get("angolo_cieco"):              # regola 5: auto/muro alto di lato vicino = visibilita' scarsa -> rallenta
                cause.append("angolo_cieco")
            if varco:                               # Daniele 04/12: passaggio fra 1,10 e 1,30 m -> rallenta e centrati
                cause.append("passaggio_stretto")
                regole.append("varco_centra")
            if cause:
                prop, motivo = "CAUTO", "+".join(cause)
            elif allerte:                          # R3 Daniele 04/12: va come noi o si allontana -> allerta, nessuna azione
                a0 = min(allerte, key=lambda o: o["d"])
                motivo = f"allerta: {a0['cat']} a {a0['d']:.2f} m va come noi o si allontana (vc {a0['vc']:.2f} m/s)"
        if allerte:
            ombra.append("allerta_moto_concorde")
            regole.append("moto_relativo")
        regole += [k for k in ("bassa_conf",) if self.f[k]]
        ombra += [k for k in ("rischio", "lontano") if self.f[k]]

        self._transizione(t, prop, motivo)
        if self.stato in ("STOP", "EMERGENZA"):
            if self.d_ingresso is None and crit_d is not None:
                self.d_ingresso = crit_d["d"]
        else:
            self.d_ingresso = None
        out = self._uscita(t, dt, sc, crit_d, vr, se, sf, regole, ombra)
        out["allerta"] = bool(allerte)
        return out

    def _transizione(self, t, prop, motivo):
        cur = self.stato
        self.motivo = motivo
        if self.t_entrata is None:
            self.t_entrata = t
        if prop == cur or (RANGO[prop] >= 2 and RANGO[cur] >= 2):
            # STOP proposto mentre si e' in EMERGENZA (o viceversa) = la condizione d'intervento c'e' ancora: rinfresca il
            # rilascio (redteam 02/12: senza, un fotogramma vuoto da fermi in EMERGENZA faceva ripartire e urtare)
            self.t_cond = t
            if prop == cur or RANGO[prop] < RANGO[cur]:
                if prop != cur:
                    self.motivo = f"tengo {cur} ({motivo})"
                return
        perm = t - self.t_entrata >= self.P["stati"][cur]["permanenza_min_s"]
        rilascio = self.t_cond is None or t - self.t_cond >= self.P["conferma"]["rilascio_s"]
        if RANGO[prop] > RANGO[cur] or (perm and rilascio):
            self.stato, self.t_entrata = prop, t
            self.t_cond = t
        else:
            self.motivo = f"tengo {cur} ({motivo})"

    def _uscita(self, t, dt, sc, crit, vr, se, sf, regole, ombra):
        P, pr, Rt = self.P, self.P["profili"], self.P["rate"]
        st = self.stato
        vmax = P["stati"][st]["v_max_ms"]                  # niente v massima dal rischio: speed policy rimandata (TODO)
        if self.f["bassa_conf"] or sc["cieco"]:
            vmax = min(vmax, P["stati"]["CAUTO"]["v_max_ms"]) * P["confidenza"]["fattore_v"]
        if sc.get("angolo_cieco"):
            vmax = min(vmax, P["angolo_cieco"]["v_max_ms"])
        if self.offset_varco is not None:                  # passaggio stretto 1,10-1,30: rallenta (Daniele 04/12)
            vmax = min(vmax, P["corridoio"]["varco_v_max_ms"])
        v_ob, a = vmax, 0.0
        if st == "EMERGENZA":
            v_ob = 0.0
            pe = pr["emergenza"]
            if crit is not None and crit["cat"] in P["moto_relativo"]["categorie"]:     # anche in emergenza si punta a 3,3 m (fin dove amax basta)
                pe = dict(pe, c=max(pe["c"], P["moto_relativo"]["distanza_ferma_mobili_m"] + P["moto_relativo"]["margine_ferma_m"]))
            a = R.decel_per_fermarsi(vr, crit["d"], pe) if crit else pe["a"]
            if crit is not None and crit["collide"] and not crit["dentro"]:
                a = pr["emergenza"]["amax"]                # chi taglia la strada: il punto d'incontro e' piu' vicino di d
        elif st == "STOP" and self.segui is not None:
            # Daniele 04/12: seguire chi ci precede: la sua velocita' e la sua decelerazione (o quella per fermarsi 3 m dietro di lui)
            v_ob, a = self.segui["v"], self.segui["a"]
        elif st == "STOP":
            v_ob = 0.0
            prof = pr["frenata"]
            if crit is not None and crit["cat"] in P["moto_relativo"]["categorie"]:     # 3 m da chi si muove (firmato 04/12), obiettivo 3,3
                prof = dict(prof, c=max(prof["c"], P["moto_relativo"]["distanza_ferma_mobili_m"] + P["moto_relativo"]["margine_ferma_m"]))
            a = R.decel_per_fermarsi(vr, crit["d"], prof) if crit else prof["a"]
        elif sc["v"] > vmax + 0.1:
            a = pr["frenata"]["a"]                         # bici a pedali: oltre la v ammessa si frena dolce
        if self.segui is not None and st == "STOP":
            self.v_ob = v_ob                               # seguire: la velocita' di chi precede, senza rampa
        else:
            self.v_ob = R.limita_rate(self.v_ob, v_ob, Rt["accel_ms2"], math.inf, dt)
        if st == "EMERGENZA" and a > self.a:
            self.a = a                                     # l'emergenza chiude subito
        else:
            self.a = R.limita_rate(self.a, a, Rt["jerk_ms3"], Rt["jerk_ms3"], dt)
        return dict(t=round(t, 3), stato=st, motivo=self.motivo, regole=sorted(set(regole)), ombra=sorted(set(ombra)),
                    v=round(sc["v"], 3), v_max=round(vmax, 2), v_obiettivo=round(self.v_ob, 2), a_voluta=round(self.a, 2),
                    sterzo_bias_deg=0.0, sterzo_offset_m=self.offset_varco, spazio_emergenza=round(se, 2), spazio_frenata=round(sf, 2), larghezza=sc["larghezza"],
                    rischio=sc["rischio_max"], conf=round(sc["conf"], 2), cieco=sc["cieco"],
                    critico=None if crit is None else dict(d=crit["d"], cat=crit["cat"], classe=crit["classe"],
                                                          ttc=None if math.isinf(crit["ttc"]) else round(crit["ttc"], 2),
                                                          eta_s=round(crit["eta_s"], 2), vc=crit.get("vc"), collide=crit["collide"]),
                    segnala=None)
