"""Loop UNICO di controllo: leggi encoder -> v,a -> anti-impuntata -> decisione -> comando servo, tutto in passo().
Niente thread separato che comanda il freno. Nessun import hardware (lgpio/smbus/serial sono solo in hw.py)."""
import json
import math
import os
import time

from .fonti import Arbitro, Encoder, Fusione, ImuLong, Campione, sanifica_velocita
from .freno import (TETTO_ASSOLUTO, AntiImpuntata, GuardiaIna, ImpulsoServo, Rampa, Regolatore)
from .validazione import SogliaError, leggi
try:                                               # avoid_collision (30/11) sta accanto: pi/autonomous/avoid_collision
    from avoid_collision.attuazione import FrenoDecel, richiesta_valida
except ImportError:                                # pragma: no cover  (senza il pacchetto: sezione ignorata, avviso)
    FrenoDecel = richiesta_valida = None

# FRENO DI ASMILE (10/12, Daniele: "il freno deve funzionare comandato dalla percezione e visione di asmile; il limiter e' un
# blocco aggiuntivo, non prioritario, che limita la velocita'"). Due interruttori, due file, ognuno con UN solo significato:
FILE_COMANDA_OK = "/data/asmile_comanda_ok"          # c'e' = il freno ESEGUE le richieste di Asmile (lo legge anche Asmile)
FILE_LIMITE_OMBRA = "/data/limite_velocita_ombra"    # c'e' = il limite di velocita' calcola e registra ma NON frena
CONTROLLA_FILE_S = 0.5                               # i file si rileggono ogni 0,5 s: togliere comanda_ok ferma Asmile subito
TETTO_FALLBACK_MAX = 15.0       # gradi: con GPS/BLE come fonte (encoder non usabile) mai oltre
LOOP_LENTO_S = 0.06             # ciclo oltre 60 ms (deve essere 20): niente aumenti del freno
CONFIG_DEFAULT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..",
                              "config", "soglie_speed_limiter_v3.json")


def carica_soglie(path=None):
    """Legge e VALIDA tutto il file soglie (validazione.py). File mancante/corrotto/fuori limiti = SogliaError, mai default."""
    return leggi(path or CONFIG_DEFAULT)


class Controllo:
    def __init__(self, cfg, backend_servo, log_eventi=None, stato_contatto=None, adesso=time.time, registro=None,
                 file_comanda_ok=None, file_limite_ombra=None):
        self.cfg = cfg
        # file_* = None (simulazione, test): nessun controllo del file (Asmile eseguito se comanda=true, limite attivo).
        # Sul Pi hw.main passa FILE_COMANDA_OK e FILE_LIMITE_OMBRA.
        self.file_comanda_ok, self.file_limite_ombra = file_comanda_ok, file_limite_ombra
        self._file_cache = {}
        # avoid_collision (Daniele 30/11): prende SEMPRE il comando del freno quando chiede di frenare (precedenza sul limiter)
        self.av_cfg = cfg.get("avoid_collision") if cfg.get("avoid_collision", {}).get("attiva") else None
        self.av_fd = FrenoDecel(self.av_cfg) if (self.av_cfg and FrenoDecel) else None
        self.av_t_vivo, self.av_comandava, self.av_prec = None, False, None
        self.av_ult_req = None                    # ultima richiesta di frenata APPLICATA (per il buco di battito, 10/12)
        self.registro = registro                  # registro unico con timestamp (avoid_collision/registro.py) o None
        self.enc = Encoder(cfg["encoder"])
        self.imu = ImuLong(cfg["imu"], cfg["anti_impuntata"], cfg["fallback"]["imu_scala_vs_enc"])
        self.fus = Fusione(cfg["fusione_gps_imu"])
        self.arb = Arbitro(cfg, cfg["imu"], self.enc, self.imu, self.fus)
        self.adesso = adesso
        self.stato_contatto = stato_contatto      # file (es. /data/speed_limiter_v3_contatto.json) o None = niente persistenza
        c0 = self._carica_contatto()
        self.reg = Regolatore(cfg, *(c0 if c0 else (None, 0)))
        self._t_salvato = -1e9
        self.rampa = Rampa(cfg["freno"])
        self.servo = ImpulsoServo(backend_servo, cfg["freno"])
        self.ina = GuardiaIna(cfg["ina219"])
        self.anti = AntiImpuntata(cfg["anti_impuntata"], cfg["freno"]["tetto_deg"])
        self.t_prec = None
        self._t_fermo = None
        self.log_eventi = log_eventi or (lambda *a: None)
        self._n_eventi_arb = 0
        self.imu_ever = False
        self.dati_scartati = {"gps": 0, "ble": 0}
        self.t_inizio = None
        self._t_rilascio_alto = None

    def _carica_contatto(self):
        """(contatto, conferme) del giro prima, oppure None. Qualunque problema = nessuna stima (default prudente): file
        assente/rotto/fuori limiti, scaduto (contatto_scadenza_s, 7 giorni), flag di reset (<file>.reset: cambio pastiglie)."""
        if not self.stato_contatto:
            return None
        try:
            flag = self.stato_contatto + ".reset"
            if os.path.exists(flag):
                self.reset_contatto()
                return None
            with open(self.stato_contatto) as f:
                d = json.load(f)
            x, t0 = d.get("contatto_deg"), d.get("t_unix")
            fr = self.cfg["freno"]
            if not (isinstance(x, (int, float)) and fr["contatto_min_deg"] <= x <= fr["contatto_max_deg"]):
                return None
            if not (isinstance(t0, (int, float)) and math.isfinite(t0)) or not (0 <= self.adesso() - t0 <= fr["contatto_scadenza_s"]):
                return None
            n = d.get("conferme", 0)
            return (float(x), int(n) if isinstance(n, int) and 0 <= n <= 100 else 0)
        except (OSError, ValueError, AttributeError, TypeError, OverflowError):
            return None

    def reset_contatto(self):
        """reset ESPLICITO (cambio pastiglie, sospetto): cancella file e flag, la stima riparte da zero."""
        if self.stato_contatto:
            for p in (self.stato_contatto, self.stato_contatto + ".reset", self.stato_contatto + ".tmp"):
                try:
                    os.remove(p)
                except OSError:
                    pass
        if hasattr(self, "reg"):
            self.reg.contatto, self.reg.g, self.reg.conferme, self.reg.n_stime, self.reg._scan = None, None, 0, 0, None

    def _salva_contatto(self, t, subito=False):
        if not self.stato_contatto or self.reg.contatto is None or (not subito and t - self._t_salvato < 20.0):
            return
        self._t_salvato = t
        try:
            tmp = self.stato_contatto + ".tmp"
            with open(tmp, "w") as f:
                json.dump({"contatto_deg": round(self.reg.contatto, 2), "n_stime": self.reg.n_stime,
                           "conferme": self.reg.conferme, "t_unix": self.adesso()}, f)
            os.replace(tmp, self.stato_contatto)
        except OSError:
            pass

    def _file(self, path, t, se_none):
        """esiste il file? (riletto al massimo ogni CONTROLLA_FILE_S). path None = se_none."""
        if path is None:
            return se_none
        v = self._file_cache.get(path)
        if v is None or t - v[0] >= CONTROLLA_FILE_S or t < v[0]:
            v = (t, os.path.exists(path))
            self._file_cache[path] = v
        return v[1]

    def passo(self, c: Campione):
        t = c.t
        if self.t_inizio is None:
            self.t_inizio = t
        dt_vero = 0.02 if self.t_prec is None else t - self.t_prec
        dt = max(1e-3, min(0.2, dt_vero))
        self.t_prec = t
        cfg = self.cfg

        # 1) encoder
        self.enc.aggiorna(t, c.enc)
        # bici ferma da almeno 1 s -> ricalibra riposo/bias IMU
        if self.enc.fresco(t) and self.enc.v < 0.05:
            self._t_fermo = t if self._t_fermo is None else self._t_fermo
        else:
            self._t_fermo = None
        fermo = self._t_fermo is not None and t - self._t_fermo >= 1.0
        # 2) IMU + fusione GPS/BLE (dati esterni sanificati: finiti e 0-15 m/s, altrimenti ignorati)
        self.imu.aggiorna(t, c.imu, fermo)
        imu_ok = self.imu.viva(t)
        self.fus.predici(t, self.imu.a_avanti if imu_ok else 0.0)
        vmax = cfg["fusione_gps_imu"]["v_max_valida_ms"]
        try:
            if c.gps is not None and bool(c.gps[1]):
                vg = sanifica_velocita(c.gps[0], vmax)
                if vg is None:
                    self.dati_scartati["gps"] += 1
                else:
                    self.fus.misura(t, vg, "gps")
        except (TypeError, IndexError, ValueError):
            self.dati_scartati["gps"] += 1
        if c.ble is not None:
            vb = sanifica_velocita(c.ble, vmax)
            if vb is None:
                self.dati_scartati["ble"] += 1
            else:
                self.fus.misura(t, vb, "ble")
        if imu_ok and self.enc.fresco(t) and not self.arb.enc_implausibile:
            self.fus.suggerisci_bias(t, self.imu.a_avanti, self.enc.a)
        # 3) fonte + v, a
        v, a, fonte = self.arb.stato(t)
        while self._n_eventi_arb < len(self.arb.eventi):
            self.log_eventi(*self.arb.eventi[self._n_eventi_arb])
            self._n_eventi_arb += 1
        dec = -a if a is not None else 0.0
        # 4) anti-impuntata (sopra tutto)
        nuovo, no_aum, su_max, cap_anti = self.anti.passo(t, v, self.imu, self.rampa.angolo, dec if fonte == "ENC" else None)
        rilascia = nuovo is not None
        if rilascia:                       # IMMEDIATO, stesso ciclo: qualche grado, non per forza 0
            self.rampa.angolo = nuovo
        # 5) decisione
        self.reg.fonte = fonte
        self.reg.ina_ma = c.ina_ma                        # corrente servo = sensore del morso (25/11)
        lim_target = self.reg.passo(v, a, self.rampa.angolo, dt)
        if self.reg.appreso_ora:
            self._salva_contatto(t, subito=self.reg.corretto_ora)
        # LIMITE DI VELOCITA' = blocco SECONDARIO (10/12): in ombra (FILE_LIMITE_OMBRA) calcola e registra, non frena
        lim_ombra = self._file(self.file_limite_ombra, t, False)
        target = 0.0 if lim_ombra else lim_target
        if c.emergenza:
            target = TETTO_ASSOLUTO
        # 5b) FRENO DI ASMILE (avoid_collision.json): PRIORITARIO, target = max(Asmile, limite); ridondanza 1 se tace mentre comandava
        av = self._avoid(c, t, v, dec, dt)
        if av["av_applicato"] and av["av_target"] > target:
            target = av["av_target"]
        # chi ha vinto in questo ciclo (registro): anti-impuntata e tetti stanno comunque sopra (vedi motivi)
        if rilascia:
            vince = "anti_impuntata"
        elif c.emergenza:
            vince = "flag_emergenza"
        elif av["av_applicato"] and av["av_target"] is not None and av["av_target"] >= target - 1e-9 and av["av_target"] > 0:
            vince = "asmile"
        elif target > 0:
            vince = "limite"
        else:
            vince = "nessuno"
        av_emergenza = av["av_applicato"] and av["av_req"] == "emergenza"
        # 6) tetti
        fr = cfg["freno"]
        tetto = min(fr["tetto_deg"], TETTO_ASSOLUTO)
        motivi = []
        avvisi = []
        if c.emergenza:
            avvisi.append("emergenza")
        elif fonte in ("GPS_IMU", "BLE_IMU", "IMU_SOLO"):
            # redteam 23/11: una fonte di riserva che mente non deve poter fermare la bici: al massimo 15 gradi
            tetto = min(tetto, cfg["fallback"]["tetto_deg"], TETTO_FALLBACK_MAX)
        if dt_vero > LOOP_LENTO_S:
            # loop lento (CPU piena, I2C bloccato): l'anti-impuntata vede peggio -> niente aumenti, avviso visibile
            tetto = min(tetto, self.rampa.angolo)
            motivi.append("loop_lento")
            avvisi.append("loop lento: %.0f ms" % (dt_vero * 1000))
        if not imu_ok:
            # DECISIONE PER DANIELE: IMU morta = anti-impuntata cieca -> fuori emergenza tetto 0 (rilascio); in emergenza 25
            # 10/12: l'EMERGENZA di Asmile vale come il flag di emergenza (tetto 25 invece di 0 a IMU morta)
            tetto = min(tetto, fr["tetto_imu_morta_emergenza_deg"] if (c.emergenza or av_emergenza) else fr["tetto_imu_morta_deg"])
            motivi.append("imu_morta")
            avvisi.append("IMU morta/congelata: " + (self.imu.motivo_scarto or "nessun dato"))
        if cap_anti is not None:
            tetto = min(tetto, cap_anti)
        # 25/11 Daniele: "togli la guardia quando il master e' su 1": la corrente non abbassa piu' il tetto; resta solo la
        # lettura (avviso INA assente). La guardia di stazionamento (master su 0) e' nel master e resta.
        self.ina.passo(t, c.ina_ma, self.servo.fermo_da(t), self.rampa.angolo)
        if self.ina.assente:
            avvisi.append("INA219 assente: guardia corrente spenta")
        if self.arb.avviso_failopen:
            avvisi.append("fail-open: velocita' ferma/ignota con bici che vibra e nessun GPS/BLE")
        if self.enc.indietro:
            avvisi.append("retromarcia")
        if self.arb.enc_implausibile:
            avvisi.append("encoder non plausibile")
        if no_aum:
            target = min(target, self.rampa.angolo)
        if rilascia:
            target = min(target, self.rampa.angolo)
            motivi.append("anti_impuntata")
        elif no_aum:
            motivi.append("ripresa_attesa")
        r_su, r_giu = (None, None) if c.emergenza else (self.reg.rate_su, self.reg.rate_giu)
        if av["av_applicato"] and not c.emergenza and target >= av["av_target"]:
            r_su, r_giu = av["_rate"]
        angolo = self.rampa.passo(target, tetto, dt, su_max, self.reg.livello == "sopra15" or c.emergenza, r_su, r_giu)
        # 7) comando servo: stesso ciclo (nota_servo: va nel log uscite del sensor_hub con l'impulso)
        self.nota_servo = "vince=%s av=%s fase=%s lim=%s v=%s" % (
            vince, av["av_req"], av["av_fase"] if vince == "asmile" else self.reg.fase,
            "ombra" if lim_ombra else "%.1f" % lim_target, "-" if v is None else "%.2f" % v)
        self.servo.tick(t, angolo)
        # 8) guardia di rilascio (24/11): comandato 0, impulso finito, ma il servo assorbe ancora > ma_rilascio_max per
        # rilascio_tempo_s -> il freno NON si e' aperto: nuovo impulso lungo a 0 e avviso visibile.
        gi = cfg["ina219"]
        if (self.servo.ultimo == 0.0 and not self.servo.attivo and c.ina_ma is not None and math.isfinite(c.ina_ma)
                and c.ina_ma > gi["ma_rilascio_max"]):
            if self._t_rilascio_alto is None:
                self._t_rilascio_alto = t
            elif t - self._t_rilascio_alto >= gi["rilascio_tempo_s"]:
                fatto = self.servo.riprova_zero(t)
                self._t_rilascio_alto = None
                if fatto:
                    avvisi.append("freno non si apre: %.0f mA a 0 gradi, nuovo impulso lungo a 0 (%d)"
                                  % (c.ina_ma, self.servo.n_riprova_zero))
        else:
            self._t_rilascio_alto = None
            if self.servo.ultimo != 0.0 or (c.ina_ma is not None and math.isfinite(c.ina_ma) and not self.servo.attivo):
                self.servo.n_riprova_zero = 0     # freno aperto davvero (corrente bassa) o nuova frenata: si riparte da 0
        if self.servo.n_riprova_zero:
            motivi.append("riprova_zero")
            if self.servo.n_riprova_zero >= 3:
                avvisi.append("FRENO NON SI APRE: %d impulsi di rilascio ripetuti" % self.servo.n_riprova_zero)
        return {
            "t": t, "fonte": fonte, "v": v, "a": a, "dec": dec, "v_enc": self.enc.v, "a_enc": self.enc.a,
            "enc_fresco": self.enc.fresco(t), "v_fus": self.fus.v, "sigma_v": self.fus.sigma_v,
            "dec_imu": self.imu.dec, "d03": self.imu.d03, "imu_ok": imu_ok,
            "frena": self.reg.frena, "livello": self.reg.livello, "fase": self.reg.fase, "contatto": self.reg.contatto, "a_nat": self.reg.a_nat, "a_des": self.reg.a_des,
            "target": target, "angolo": angolo, "tetto": tetto, "rilascia_ora": rilascia, "bloccato": no_aum,
            "motivi": ",".join(motivi), "emergenza": c.emergenza, "avvisi": avvisi, "ina_ma": c.ina_ma,
            "lim_target": lim_target, "lim_ombra": lim_ombra, "vince": vince,
            **{k: v_ for k, v_ in av.items() if not k.startswith("_")},
        }

    def _avoid(self, c, t, v, dec, dt):
        """avoid_collision -> richiesta di frenata. LIVELLO 2 della catena: il limiter (padrone unico del servo) esegue le
        richieste con la precedenza; se avoid_collision COMANDAVA e ora tace (morto, camera ferma) con la bici sopra
        visione_persa_v_max, frena da solo fino a passo d'uomo (ridondanza 1). Tutto nel registro unico."""
        out = dict(av_vivo=False, av_comanda=False, av_comanda_ok=None, av_livello=None, av_d=None, av_req=None, av_fase=None,
                   av_target=None, av_applicato=False, av_seq=None, av_t_ms=None, av_t_mono=None, av_v_obiettivo=None,
                   av_a_voluta=None, av_regola=None, _rate=(None, None))
        if self.av_fd is None:
            return out
        A = self.av_cfg
        vivo, comanda, liv = richiesta_valida(c.avoid, t, A["battito_max_s"])
        # 10/12: interruttore UNICO del freno di Asmile = FILE_COMANDA_OK, controllato anche qui (non solo da Asmile)
        ok = self._file(self.file_comanda_ok, t, True)
        comanda = comanda and ok
        out.update(av_vivo=vivo, av_comanda=comanda, av_comanda_ok=ok, av_livello=liv if vivo else None)
        if c.avoid:                                       # per allineare col registro di Asmile (seq, t_ms) e col sensor_hub
            m = c.avoid
            out.update(av_seq=m.get("seq"), av_t_ms=m.get("t_ms"), av_t_mono=m.get("t_mono"), av_v_obiettivo=m.get("v_obiettivo"),
                       av_a_voluta=m.get("a_voluta"), av_regola=m.get("regola_v1"))
        req = None
        tieni = False
        muto_s = None if self.av_t_vivo is None else t - self.av_t_vivo
        if vivo:
            self.av_t_vivo, self.av_comandava = t, comanda
            out["av_d"] = c.avoid.get("d")
            if liv in ("frenata", "emergenza", "stretto"):
                req = (c.avoid.get("v_obiettivo"), c.avoid.get("a_voluta"), liv, comanda)
            else:
                self.av_ult_req = None                # Asmile vivo dice libero: si rilascia
        elif not ok:
            self.av_ult_req = None                    # interruttore tolto: niente tenuta, niente visione persa
        elif self.av_comandava and muto_s is not None:
            # 10/12 (asmile-sicurezza): Asmile lento/muto A META' FRENATA. Prima: dopo 0,5 s la richiesta scadeva e il freno
            # RILASCIAVA, la visione persa entrava solo a 1,0 s. Ora: fino a battito_max_s + visione_persa_dopo_s l'angolo resta
            # TENUTO (niente rilascio, niente salita); poi visione persa (sopra visione_persa_v_max) oppure, se stava gia'
            # frenando e la bici e' sotto quella velocita', continua l'ultima richiesta fino a v_obiettivo (regola ferrea).
            if muto_s < A["battito_max_s"] + A["visione_persa_dopo_s"]:
                tieni = self.av_ult_req is not None
            elif v is not None and v > A["visione_persa_v_max_ms"]:
                req = (A["visione_persa_v_max_ms"], A["visione_persa_decel_ms2"], "visione_persa", True)
            elif self.av_ult_req is not None:
                u = self.av_ult_req
                req = (u[0], u[1], "muto_continua_" + str(u[2]), True)
        if tieni:
            out.update(av_req="muto_tieni", av_fase="tiene_muto", av_target=self.rampa.angolo, av_applicato=True,
                       _rate=(0.0, 0.0))
        elif req is not None:
            out["av_req"] = req[2]
            r = self.av_fd.passo(v, dec, self.rampa.angolo, dt, req[0], req[1])
            out["av_fase"] = self.av_fd.fase
            if r is not None:
                out.update(av_target=r[0], av_applicato=bool(req[3]), _rate=(r[1], r[2]))
                if req[3] and vivo:
                    self.av_ult_req = req
            elif vivo or req[2] != "visione_persa":
                self.av_ult_req = None                # arrivato (v <= v_obiettivo): fine frenata
        else:
            self.av_fd.passo(None, None, 0.0, dt, None, None)
        stato = (out["av_req"], out["av_applicato"], out["av_vivo"], out["av_comanda_ok"], out["av_fase"])
        if self.registro is not None and stato != self.av_prec:
            self.registro.scrivi(out["av_req"] or ("avoid_vivo" if vivo else "avoid_muto"), applicato=out["av_applicato"],
                                 livello=liv, d=out["av_d"], v=v, dec=dec, angolo=self.rampa.angolo, target=out["av_target"],
                                 fase=out["av_fase"], comanda_ok=ok, seq=out["av_seq"], t_ms_asmile=out["av_t_ms"],
                                 v_obiettivo=out["av_v_obiettivo"], a_voluta=out["av_a_voluta"], regola=out["av_regola"])
        self.av_prec = stato
        return out

    def chiudi(self):
        self.servo.chiudi()
