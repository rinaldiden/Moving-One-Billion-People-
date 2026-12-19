"""guida — dagli occhi alla decisione: oggetti nel corridoio di 1,30 m fino a 15 m (piccolino/oggetti.py: classi + distanza
Asmile stereo, piede a terra, spazio libero), fermo/contro/via (Moto), decisione di avoid (frenata dolce/emergenza con lo
spazio d'arresto della bici) e policy del maestro (regole dalle guide di Daniele), tutto nel registro. In OMBRA finche'
Daniele non dice altrimenti: la richiesta al limiter porta comanda=false (il limiter #001 e' in ombra, /data/limiter_ombra)."""
import json
import os
import threading
import time

VERSIONE = "0.3.1"     # 19/12 v1.2.11 (sterzo): velocita' della sterzata nel messaggio (D051), "smetti", tenuta breve in ombra (punto 17)
#                       era "0.3.0"     # 15/12 v1.2.7: con COMANDA regole v1.2 -> limiter/sterzo PRIMA del vecchio avoid (D023). 14/12 v1.2.3 unito: velocita' di riserva + controllo sterzo + encoder ruota fermo + ombra entro 0,3 s
EFR_FINESTRA_S = 0.7           # 14/12 v1.2.3: finestra dell'espansione della camera (velocita.EFR_ESP_FINESTRA_S)
V1_FRESCA_S = 0.5              # 10/12: decisione v1.2 piu' vecchia di cosi' = Asmile muto per il limiter (battito_max_s 0,5)
OMBRA_TIENI_S = 0.5            # v1.2.11 punto 17: nei primi 0,5 s di ombra dichiarata Asmile dice allo sterzo "tieni" (niente nuova
#                                spinta, posizione ferma) invece di tacere; dopo tace come prima (il servizio, muto 0,5 s, rilascia)


def richiesta_v1(dec, v):
    """10/12: decisione di Asmile v1.2 -> richiesta per il limiter (avoid_collision.attuazione.FrenoDecel: frena finche' la
    velocita' scende a v_obiettivo con la decelerazione a_voluta; tetto 50 gradi, rampa e anti-impuntata li fa il limiter)."""
    az = dec.get("azione")
    a = dec.get("decel") or 0.0
    # 14/12 PRE-CARICA (Daniele: frenate in ritardo): ogni decisione che dice "pericolo che si avvicina" (allerta, rallenta, frena) avvisa il limiter, che porta
    # il freno al punto di attesa SOTTO il morso (senza frenare) con le sue rampe. Rilascio 0,5 s dopo che non c'e' piu'.
    # 19/12 v1.2.11 (punto 15, Daniele: precarica nel 47 % del tempo in marcia): NON piu' per la sola "allerta" (oggetto a lato, lontano, tenuto
    # d'occhio): la pre-carica solo quando si frena/rallenta o con un ostacolo VICINO NEL TEMPO (regola PC, regole_asmile.pc_nel_tempo)
    pre = az in ("rallenta", "frena_dolce", "stop_linea", "emergenza")      # NON sterzo_correzione ne' allerta
    # 15/12 D031.6 (b), decisione del capo: anche con un ostacolo CONTATO nel corridoio entro lo spazio di frenata + 1 m (regole: dec['precarica'],
    # regola PC) anche se la decisione non frena ne' avvisa (giro 18:13: 14 frenate su 57 partite col servo a 0). Solo pre-carica: SOTTO il morso
    pre = pre or bool(dec.get("precarica"))
    if az == "emergenza":
        return dict(precarica=pre, livello="emergenza", v_obiettivo=0.0, a_voluta=max(a, 1.5), motivo_v1=dec.get("motivo"), regola_v1=dec.get("regola"))
    if az in ("frena_dolce", "stop_linea"):
        return dict(precarica=pre, livello="frenata", v_obiettivo=0.0, a_voluta=max(a, 0.5), motivo_v1=dec.get("motivo"), regola_v1=dec.get("regola"))
    if az == "rallenta":
        return dict(precarica=pre, livello="frenata", v_obiettivo=max(0.0, v - 1.4), a_voluta=max(a, 0.3), motivo_v1=dec.get("motivo"), regola_v1=dec.get("regola"))
    return dict(precarica=pre, livello=None, v_obiettivo=None, a_voluta=None, motivo_v1=dec.get("motivo"), regola_v1=dec.get("regola"))


class Veicolo(threading.Thread):
    """sensor_hub live (50 Hz, /dev/shm/asmile_hub.json) -> velocita' e corridoio aggiornati, stesso orologio t_ms delle camere.
    PROPOSTA 14/12 (Daniele: «sulla velocita' ok»): con fv (asmile/velocita.FonteVelocita) la velocita' viene dalla STESSA scelta
    delle fonti del limiter (speed_limiter_v3/fonti.py). Con fonte ENC i conteggi ruota sono quelli veri (come la v1.2.2); con una
    riserva (GPS_IMU, BLE_IMU, IMU_SOLO) avanzano con la v di riserva: corridoio, VelRuota e Asmile v1 ricevono quella v.
    fv=None = esattamente la v1.2.2 (solo encoder ruota).
    v1.2.3 UNITO (14/12): ctl = controllo_sterzo.ControlloSterzo (encoder sterzo saltato -> peso encoder 0, curva da giroscopio +
    camera nel corridoio di bordo, e il corridoio delle regole di Asmile v1 passa al solo giroscopio); efr = velocita.EncoderFermoRapido
    (encoder ruota fermo con la bici in moto, visto da IMU + camera prima dell'Arbitro); vigile = funzione chiamata ogni 10 ms dal
    thread (Visione._vigila): sensor_hub fermo -> ombra dichiarata anche senza fotogrammi."""
    def __init__(self, path, cor, vr, fv=None, reg=None, avviso=None, ctl=None):
        super().__init__(daemon=True)
        self.path, self.cor, self.vr = path, cor, vr
        self.lock, self.t_ult, self.v = threading.Lock(), None, 0.0
        self.v1 = None                               # 06/12: Asmile v1 in ombra (lo collega Visione dopo aver creato la Guida)
        self.fv, self.reg = fv, reg
        self.t_hub = None                            # t (s, orologio del hub) dell'ultima riga NUOVA, qualunque colonna
        self.fonte, self.v_fonte = ("ENC_SOLO" if fv is None else "NESSUNA"), None
        if fv is not None:
            from asmile import velocita as _vel
            self._camp = _vel.CampioneDaHub()
            self.cr = _vel.ContatoreRuota(cor.par["m_per_count_ruota"])
            self.avvisi = _vel.AvvisiVelocita(fv, avviso)
            self.efr = _vel.EncoderFermoRapido(fv)
        else:
            self._camp = self.cr = self.avvisi = self.efr = None
        self.ctl = ctl                               # 14/12 v1.2.3: controllo encoder sterzo (None = come la v1.2.2)
        self._v1_saltato = False                     # il corridoio delle regole e' gia' passato al solo giroscopio?
        self.vigile = None                           # 14/12 v1.2.3: guardia del sensor_hub ogni 10 ms (la mette Visione)

    def aggiorna(self, t, steer, cum, gz):
        with self.lock:
            v = self.vr.update(t, cum)
            if self.ctl is None:
                self.cor.update(t, steer, v, gz)
            else:                                    # encoder saltato -> peso encoder 0, curva da giroscopio + camera (Daniele 14/12)
                st = self.ctl.update(t, self.cor.angolo_sterzo(steer), v, gz)
                self.cor.update(t, steer, v, gz, peso_encoder=st["peso_encoder"], yaw_fuso_dps=self.ctl.yaw_fuso(t),
                                zero_corr_deg=st["zero_corretto_deg"])
            self.t_ult, self.v = t, self.cor.v_f
        if self.ctl is not None and self.v1 is not None:          # 16/12 v1.2.8 (D038.4): sterzo in ombra per l'encoder -> le regole frenano
            try:
                self.v1.sterzo_disponibile(not self.ctl.sterzo_in_ombra, f"encoder sterzo: {self.ctl.motivo}", chi="encoder")
            except Exception:
                pass
        if self.ctl is not None and self.ctl.stato == "SALTATO" and not self._v1_saltato and self.v1 is not None:
            try:                                     # anche il corridoio delle REGOLE (Asmile v1) smette di usare l'encoder sterzo
                self.v1.encoder_sterzo_saltato(int(round(t * 1000)), self.ctl.motivo)
            except Exception:
                pass
            self._v1_saltato = True

    def espansione(self, t):
        """14/12 v1.2.3: la camera dice che la bici va avanti? espansione mediana (1/s) dal controllo sterzo, None se non c'e'."""
        if self.ctl is None or self.ctl.cam is None:
            return None
        with self.lock:
            return self.ctl.cam.espansione_a(t, EFR_FINESTRA_S)

    def _scrivi(self, cosa, **d):
        if self.reg is not None:
            try:
                self.reg.scrivi(cosa, **d)
            except Exception:
                pass

    def riga(self, d):
        """una riga del sensor_hub (dict con le colonne di sensors_*.csv): stato live sul Pi, riga del CSV nel rigioco."""
        try:
            t = float(d["t_ms"]) / 1000.0
        except (KeyError, TypeError, ValueError):
            return
        cum_a = None
        if self.fv is not None:
            c = self._camp(d)
            with self.lock:
                v_f, _, fonte = self.fv.passo(c)
                self.fonte, self.v_fonte = fonte, v_f
            for (te, da, a, motivo) in self.fv.nuovi_eventi():     # ogni cambio di fonte col motivo nel registro di Asmile
                self._scrivi("asmile_fonte_v", t_ms=int(round(te * 1000)), da=da, a=a, motivo=motivo,
                             v=None if v_f is None else round(v_f, 2))
            for kind, motivo in self.avvisi.passo(t):
                self._scrivi("asmile_avviso_velocita", t_ms=int(round(t * 1000)), avviso=kind, motivo=motivo, fonte=fonte,
                             v=None if v_f is None else round(v_f, 2), v_encoder=round(self.fv.enc.v, 2))
            for ev in self.efr.passo(t, self.espansione(t)):        # encoder ruota fermo visto da IMU + camera: entra/esce (Asmile in ombra)
                self._scrivi("asmile_encoder_ruota_fermo", t_ms=int(round(t * 1000)), fonte=fonte, **ev)
        self.t_hub = t
        if all(d.get(k) not in ("", None) for k in ("enc_steer_raw", "enc_wheel_cum", "imu_gz_dps")):
            cum = int(float(d["enc_wheel_cum"]))
            if self.cr is not None:
                cum = cum_a = self.cr.passo(t, cum, self.fonte, self.v_fonte)
            self.aggiorna(t, int(float(d["enc_steer_raw"])), cum, float(d["imu_gz_dps"]))
        if cum_a is not None:
            d = dict(d, enc_wheel_cum=cum_a)
        if self.ctl is not None and self.ctl.stato in ("ZERO_FUORI", "RIZERATO") and self.ctl.zero_corr_deg and d.get("enc_steer_raw") not in ("", None):
            try:                                     # v1.2.3 (9510) + v1.2.8c (RIZERATO): anche le REGOLE vedono lo sterzo corretto in corsa
                import sterzo_calib as _SC
                cal = self.cor.calib
                d = dict(d, enc_steer_raw=_SC.raw_da_gradi(_SC.gradi(int(float(d["enc_steer_raw"])), cal) - self.ctl.zero_corr_deg, cal))
            except Exception:
                pass
        if self.v1 is not None:
            try:                                     # Asmile v1 riceve gli stessi conteggi "di Asmile" (veri o di riserva)
                self.v1.sensore(d)
            except Exception:
                pass

    def run(self):
        m_prec = None
        while True:
            try:
                m = os.stat(self.path).st_mtime_ns
                if m != m_prec:
                    m_prec = m; self.riga(json.load(open(self.path)))
            except (OSError, ValueError, KeyError):
                pass
            if self.vigile is not None:              # 14/12 v1.2.3: sensor_hub fermo -> ombra entro 0,3 s anche fra un fotogramma e l'altro
                try:
                    self.vigile(time.monotonic())
                except Exception:
                    pass
            time.sleep(0.01)


class Guida:
    def __init__(self, unita, f, cx, cy, cor, reg, uscita=None, comanda=False, montaggio_path=None, sterzo=None):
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
        # PROPOSTA 14/12: le imposta Visione a ogni passo. ombra = motivo (str) se Asmile e' in OMBRA DICHIARATA (sensor_hub fermo
        # > 0,3 s o velocita' ignota): niente messaggi al limiter ne' allo sterzo, solo registro. fonte_v = fonte della velocita'.
        self.ombra, self.fonte_v = None, None
        # 10/12 sera (v1.2.2): la correzione di sterzo di Asmile v1.2 -> piccolo angolo di manubrio (asmile/sterzo.py, con tetto)
        # -> messaggio al servizio sterzo_asmile (pi/steering/sterzo_asmile.py) su sterzo["uscita"]; None = solo registro (Mac)
        self.sterzo = dict(sterzo or {})
        self.sterzo_uscita = self.sterzo.get("uscita")
        self._canale = None
        if self.sterzo_uscita:                       # socket Unix a datagrammi verso il servizio (letto a 400 Hz, niente file)
            from asmile.sterzo import Canale
            self._canale = Canale(self.sterzo_uscita)
        self.wc, self.hc = len(self.ogg.u), len(self.ogg.v)
        self.v1 = None                               # 06/12: Asmile v1 (regole + tracce + corridoio + bici ferma) in OMBRA, comanda=False
        try:
            import sys as _s
            _root = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", ".."))
            _p = os.path.join(_root, "training", "virtuale")
            if _p not in _s.path:
                _s.path.insert(0, _p)
            from asmile_v1_ombra import AsmileV1Ombra
            self.v1 = AsmileV1Ombra(reg, f, cx, cy, montaggio_path, unita)
        except Exception as e:                       # v1 assente o rotta: la guida lavora lo stesso, e lo scrive
            self.v1 = None; reg.scrivi("asmile_v1_spento", motivo=f"{e!r}"[:300])

    def passo(self, t_ms, f, v, classi, zgriglia, ritardo, eta_cls_s, ms):
        """v1.2.7 (15/12, D023 «azionamento max 0,2 s dopo il fotogramma»): quando COMANDA, le regole di Asmile v1.2 girano PRIMA e
        la richiesta al limiter e il comando allo sterzo partono SUBITO; il vecchio percorso di avoid (oggetti, moto, Decisore: non
        comanda dal 10/12, D024), il registro e la policy in ombra vengono DOPO. Il limiter legge dal messaggio solo seq, t_mono,
        comanda, livello, v_obiettivo, a_voluta, precarica (+ 'd' solo per il suo registro: qui vuoto). Giro 14/12 18:13: il vecchio
        percorso costava ~45 ms sul Pi fra la depth e le regole. Senza COMANDA (ombra, rigioco) l'ordine resta quello della v1.2.6."""
        if self.comanda and self.v1 is not None:
            return self._passo_veloce(t_ms, f, v, classi, zgriglia, ritardo, eta_cls_s, ms)
        t = t_ms / 1000.0
        blobs = self.moto.aggiorna(t, v, self.ogg.misura(classi, zgriglia, self.cor))
        blobs = self._comp(blobs, v, ritardo)
        x = self.dec.passo(t, v, blobs, False)
        self.seq += 1
        msg = dict(t_mono=round(time.monotonic(), 4), seq=self.seq, t_ms=t_ms, f=f, comanda=self.comanda, v=round(v, 3),
                   ritardo_s=None if ritardo is None else round(ritardo, 3), **x, chi="asmile")
        # 10/12 (Daniele: «adesso in strada metti freno funzionante ... con tutte le regole e il comportamento che vediamo in
        # simulato»; «in ombra la sterzata»): quando COMANDA, al limiter va la decisione di ASMILE v1.2 (regole_asmile), non quella
        # di avoid. Lo sterzo resta in ombra (solo registro). Se la decisione v1.2 manca o e' vecchia (> V1_FRESCA_S) il messaggio
        # NON si scrive: il limiter vede Asmile muto e, se comandava e la bici va oltre 1,5 m/s, frena da solo a passo d'uomo.
        self._v1_passo(t_ms, v, classi, zgriglia)
        self._richiesta(msg, t_ms, v)
        try:                                        # lo sterzo non puo' fermare la guida (ne' il freno)
            self._sterzo(t_ms, v)
        except Exception as e:
            self.reg.scrivi("errore", motivo=f"sterzo: {e!r}"[:300])
        self._registro_e_policy(x, blobs, msg, t_ms, f, v, eta_cls_s, ms)
        return x, blobs

    def _passo_veloce(self, t_ms, f, v, classi, zgriglia, ritardo, eta_cls_s, ms):
        """v1.2.7: regole v1.2 -> richiesta al limiter -> sterzo, poi il vecchio avoid (solo registro) e la policy."""
        t = t_ms / 1000.0
        self.seq += 1
        self._v1_passo(t_ms, v, classi, zgriglia)
        msg = dict(t_mono=round(time.monotonic(), 4), seq=self.seq, t_ms=t_ms, f=f, comanda=self.comanda, v=round(v, 3),
                   ritardo_s=None if ritardo is None else round(ritardo, 3), d=None, chi="asmile")
        self._richiesta(msg, t_ms, v)
        try:                                        # lo sterzo non puo' fermare la guida (ne' il freno)
            self._sterzo(t_ms, v)
        except Exception as e:
            self.reg.scrivi("errore", motivo=f"sterzo: {e!r}"[:300])
        blobs = self.moto.aggiorna(t, v, self.ogg.misura(classi, zgriglia, self.cor))
        blobs = self._comp(blobs, v, ritardo)
        x = self.dec.passo(t, v, blobs, False)
        self._registro_e_policy(x, blobs, msg, t_ms, f, v, eta_cls_s, ms)
        return x, blobs

    def _v1_passo(self, t_ms, v, classi, zgriglia):
        dv1 = None
        if self.v1 is not None and self.comanda:
            try:                                    # 16/12 v1.2.8 (D038.4): canale sterzo spento o Asmile in ombra = sterzo non disponibile
                self.v1.sterzo_disponibile(bool(self.sterzo_uscita) and not self.ombra,
                                           "canale sterzo spento" if not self.sterzo_uscita else f"ombra: {self.ombra}", chi="guida")
            except Exception:
                pass
        if self.v1 is not None:
            try:                                    # Asmile v1 non puo' fermare la guida (errori nel registro, poi si spegne)
                dv1 = self.v1.passo(self.seq, t_ms, v, classi, zgriglia)
            except Exception:
                dv1 = None
        if dv1:
            self.v1_ult = (time.monotonic(), dv1)
        return dv1

    def _richiesta(self, msg, t_ms, v):
        """richiesta al limiter (se COMANDA, dalla decisione v1.2 fresca) + riga asmile_comando_freno quando cambia. -> scritta?"""
        scrivi = True
        if self.ombra:                              # PROPOSTA 14/12: ombra dichiarata = Asmile MUTO per il limiter (come la decisione
            scrivi = False                          # v1.2 vecchia): il limiter applica la sua ridondanza, nessuna strada di freno nuova
        if self.comanda:
            ult = getattr(self, "v1_ult", None)
            if ult is None or time.monotonic() - ult[0] > V1_FRESCA_S:
                scrivi = False
            elif self.ombra:
                pass
            else:
                rq = richiesta_v1(ult[1], v)
                # rallenta: il bersaglio si fissa all'inizio dell'episodio (v - 1,4) e non scende con la velocita' (sicurezza 10/12)
                if ult[1].get("azione") == "rallenta":
                    if getattr(self, "_v_rall", None) is None:
                        self._v_rall = rq["v_obiettivo"]
                    rq["v_obiettivo"] = self._v_rall
                else:
                    self._v_rall = None
                msg.update(rq, fonte="asmile_v1_2")
            # registro: cosa Asmile ha scelto di chiedere al freno (t_ms = stesso orologio di camere e sensor_hub; cosa ha ATTUATO
            # lo scrive il limiter nel suo registro e sensor_hub nelle colonne brake_*). Una riga quando cambia, e almeno 1 al secondo.
            chiave = (msg.get("livello") if scrivi else ("ombra" if self.ombra else "muto"), msg.get("regola_v1"), self.fonte_v)
            if chiave != getattr(self, "_cmd_prec", None) or time.monotonic() - getattr(self, "_cmd_t", 0.0) >= 1.0:
                self._cmd_prec, self._cmd_t = chiave, time.monotonic()
                self.reg.scrivi("asmile_comando_freno", seq=self.seq, t_ms=t_ms, v=round(v, 2), scritto=scrivi,
                                livello=msg.get("livello") if scrivi else None, v_obiettivo=msg.get("v_obiettivo") if scrivi else None,
                                a_voluta=msg.get("a_voluta") if scrivi else None, regola=msg.get("regola_v1"), motivo=msg.get("motivo_v1"),
                                sterzo_ombra=None if ult is None else {k: ult[1].get(k) for k in ("sterzo_lato", "sterzo_m")},
                                fonte_v=self.fonte_v, ombra=self.ombra)
        if self.uscita and scrivi:
            self._scrivi(self.uscita, self._lim(msg))
        self._suono_emergenza(msg.get("livello") if (scrivi and self.comanda and v >= 1.0) else None, t_ms, v, msg)   # capo 19/12: sotto 1 m/s (bici quasi ferma, 5 su 9 nel rigioco) niente suono   # v1.2.11 D052, DOPO la richiesta
        return scrivi

    def _suono_emergenza(self, livello, t_ms, v, msg):
        """v1.2.11 (D052): suono della frenata di EMERGENZA (asmile/suoni.py "emergenza", scala che sale x 3) all'INIZIO di ogni episodio
        in cui Asmile manda al limiter il livello "emergenza" (non precarica, non frenata); una volta per episodio (fine = 2 s senza).
        Riga 'emergenza_suono' nel registro anche sul Mac; suona solo sul Pi (uscita al limiter presente). Mai un'eccezione verso la guida."""
        try:
            from asmile import suoni
            ep = getattr(self, "_ep_emerg", None)
            if ep is None:
                ep = self._ep_emerg = suoni.EpisodiEmergenza()
            if ep.passo(t_ms / 1000.0, livello):
                self.reg.scrivi("emergenza_suono", seq=self.seq, t_ms=t_ms, v=round(v, 2), episodio=ep.n, regola=msg.get("regola_v1"),
                                motivo=msg.get("motivo_v1"), suona=bool(self.uscita))
                if self.uscita:
                    suoni.avvisa("frenata_emergenza", evento=lambda cosa, **k: self.reg.scrivi("emergenza_" + cosa, t_ms=t_ms, **k))
        except Exception as e:
            try:
                self.reg.scrivi("errore", motivo=f"suono emergenza: {e!r}"[:300])
            except Exception:
                pass

    def _registro_e_policy(self, x, blobs, msg, t_ms, f, v, eta_cls_s, ms):
        from piccolino.oggetti import stato_moto
        self.reg.scrivi(x["livello"] or "campione", seq=self.seq, t_ms=t_ms, f=f, v=round(v, 2), d=x.get("d"), motivo=x.get("motivo"),
                        a_voluta=x.get("a_voluta"), comanda=self.comanda, ritardo_s=msg["ritardo_s"], eta_classi_s=round(eta_cls_s, 2), ms=ms,
                        fonte_v=self.fonte_v, ombra=self.ombra,
                        oggetti=[{k: b.get(k) for k in ("classe", "zona", "d", "xr0", "xr1", "h", "fonte")} | {"moto": stato_moto(b, v)}
                                 for b in blobs[:6]])
        if self.pol is not None:
            try:                                    # la policy in ombra non puo' fermare la guida
                self.pol.passo(self.seq, t_ms, v, blobs, False)
            except Exception:
                pass
        return x, blobs

    def _sterzo(self, t_ms, v):
        """10/12 sera (v1.2.2, Daniele: «ogni azione di asmile deve essere registrata nel log di cos'ha scelto di fare»).
        Ogni passo, se la decisione di Asmile v1.2 e' fresca (<= V1_FRESCA_S): sterzo_lato/sterzo_m -> gradi di manubrio (tetto)
        -> datagramma al servizio sterzo (battito: se tace > 0,5 s il servizio mette la corrente a zero). Decisione vecchia o
        assente = nessun messaggio (= Asmile muto per lo sterzo). Nel registro di Asmile 'asmile_comando_sterzo' quando cambia la
        scelta, e almeno 1 al secondo; t_ms = stesso orologio di camere e sensor_hub. Cosa ha ATTUATO lo scrive il servizio."""
        from asmile.sterzo import gradi_da_correzione, TETTO_DURO, velocita_sterzata, T_MANOVRA
        ult = getattr(self, "v1_ult", None)
        fresca = ult is not None and time.monotonic() - ult[0] <= V1_FRESCA_S
        if self.ombra:                               # PROPOSTA 14/12: ombra dichiarata = nessun messaggio allo sterzo (il servizio,
            if getattr(self, "_st_prec", None) != "ombra":     # senza battito per 0,5 s, mette la corrente a zero)
                self._st_prec, self._st_t = "ombra", time.monotonic()
                self._ombra_da = time.monotonic()
                self.reg.scrivi("asmile_comando_sterzo", seq=self.seq, t_ms=t_ms, v=round(v, 2), scritto=False,
                                motivo="Asmile in ombra dichiarata: " + str(self.ombra))
            # v1.2.11 punto 17: per i primi OMBRA_TIENI_S un messaggio "tieni" (nessuna correzione nuova, la corsa aperta tiene la
            # posizione); poi silenzio come prima
            if self._canale is not None and time.monotonic() - (getattr(self, "_ombra_da", None) or 0.0) <= OMBRA_TIENI_S:
                self._canale.invia(dict(t_mono=round(time.monotonic(), 6), t_ms=t_ms, seq=self.seq, v=round(v, 3), lato=None, gradi=0.0,
                                        tieni=True, ombra=str(self.ombra)[:120], comanda=self.comanda, fonte="asmile_v1_2", chi="asmile"))
            return
        if not fresca:
            if getattr(self, "_st_prec", None) != "muto":
                self._st_prec, self._st_t = "muto", time.monotonic()
                self.reg.scrivi("asmile_comando_sterzo", seq=self.seq, t_ms=t_ms, v=round(v, 2), scritto=False, motivo="decisione v1.2 assente o vecchia")
            return
        d1 = ult[1]
        par = getattr(self.cor, "par", {}) or {}
        c = gradi_da_correzione(d1.get("sterzo_lato"), d1.get("sterzo_m"), v, rapporto=par.get("rapporto_ruota_colonna", 0.55),
                                passo=getattr(self.cor, "passo", 1.15), tetto=self.sterzo.get("tetto_gradi", 6.0))
        if c["gradi"] > 0 and d1.get("sterzo_gradi"):   # 16/12 v1.2.8 (D037.1/D038.4): gradi proporzionali al margine che manca (3-8), stesso tetto
            g = min(float(d1["sterzo_gradi"]), float(self.sterzo.get("tetto_gradi", 6.0)), TETTO_DURO)   # v1.2.10 D047: tetto duro da sterzo.py (20)
            c = dict(c, gradi=round(g, 2), limitato_da="margine")
        # v1.2.11 (D051): velocita' della sterzata scelta da Asmile (<= 20 gradi/s; il servizio la limita comunque al tetto duro).
        # Urgente (20 gradi/s) se le regole lo dicono (sterzo_urgente) o se e' un'emergenza.
        vel = velocita_sterzata(c["gradi"], urgente=bool(d1.get("sterzo_urgente")) or d1.get("azione") == "emergenza",
                                t_manovra=self.sterzo.get("t_manovra_s", T_MANOVRA), vmin=self.sterzo.get("vel_min_gradi_s", 6.0),
                                vmax=self.sterzo.get("vel_max_gradi_s", 20.0)) if c["gradi"] > 0 else None
        ms = dict(t_mono=round(time.monotonic(), 4), t_ms=t_ms, seq=self.seq, t_mono_decisione=round(ult[0], 4), v=round(v, 3),
                  lato=d1.get("sterzo_lato") if c["gradi"] > 0 else None, metri=d1.get("sterzo_m"), gradi=c["gradi"],
                  gradi_cinematica=c["gradi_cinematica"], limitato_da=c["limitato_da"], L=c["L"], k=c["k"], segno=c["segno"],
                  azione=d1.get("azione"), regola=d1.get("regola"), motivo=d1.get("motivo"), ferma=d1.get("regola") == "Z0",
                  comanda=self.comanda, fonte="asmile_v1_2", chi="asmile", vel_gradi_s=vel)
        if c["gradi"] <= 0 and d1.get("sterzo_smetti"):   # v1.2.11 punto 3: le regole possono dire esplicitamente "smetti" (rilascio subito)
            ms["smetti"] = True
        if self._canale is not None:
            ms["t_mono"] = round(time.monotonic(), 6)  # istante d'invio: il servizio misura il ritardo richiesta -> primo comando
            self._canale.invia(ms)
        self._ombra_da = None
        chiave = (ms["lato"], round(ms["gradi"], 1), ms["regola"])
        if chiave != getattr(self, "_st_prec", None) or time.monotonic() - getattr(self, "_st_t", 0.0) >= 1.0:
            self._st_prec, self._st_t = chiave, time.monotonic()
            self.reg.scrivi("asmile_comando_sterzo", scritto=bool(self.sterzo_uscita),
                            **{k: ms[k] for k in ("seq", "t_ms", "v", "lato", "metri", "gradi", "gradi_cinematica", "limitato_da", "L",
                                                  "azione", "regola", "motivo", "ferma", "comanda", "vel_gradi_s")})
