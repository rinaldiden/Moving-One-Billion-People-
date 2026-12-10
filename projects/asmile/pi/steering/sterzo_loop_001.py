"""sterzo_loop_001.py — il loop 'vai' di sterzo_fluido_001_1a5.py (lo script provato il 10/12) estratto in una classe riusabile.

Daniele 10/12 sera: «per lo sterzo il ritardo e' inaccettabile. deve girare qualche ms dopo che viene comandato». Lo script apre
UART/encoder/calib a ogni lancio e aspetta 0,5 s prima di muovere: qui il SOLO corpo del ciclo di controllo (riferimento a
trapezio con jerk, molla KP sul ritardo, smorzatore KD, attrito appreso, integrali KI/KI_PI con LAG_LIBERO/LAG_PI, anti-strappo,
tetto imax) e le sue sicurezze (verso sbagliato, troppo veloce, finecorsa veri, limiti software con spinta verso l'esterno,
stacco a 60 A, temperature, sonda, VESC muto, timeout 25 s, ARRIVATO, superato, comando al tetto 1 s, BLOCCATO -> mollo) sono
copiati riga per riga. TUTTI i numeri vengono dal modulo dello script (import), nessuno e' riscritto qui: se lo script cambia,
cambia anche questo. Il servizio persistente (sterzo_asmile.py) chiama, a ogni ciclo di 2,5 ms:
    i_cmd = corsa.calcola(p, mt, tc)          # prima del SET_CURRENT (come nello script)
    send_current(ser, sign * i_cmd)
    fine = corsa.controlla(p, im)             # dopo la telemetria (im = corrente letta in questo ciclo o None)
fine = None (continua) | dict(esito, motivo). L'ordine calcolo -> comando -> telemetria -> sicurezze e' quello dello script.
Differenze, tutte fuori dal controllo: la telemetria la legge il servizio (40 Hz come lo script); la tabella ripple non si
salva (nello script e' calcolata ma non entra nel comando); il CSV lo scrive il servizio con le stesse colonne.
"""
import math

import sterzo_fluido_001_1a5 as S

COLONNE = "t_ms,t,pos,lag_deg,v_est,v_ref,sp_deg,i_cmd,i_motor,i_coul,i_int,i_batt,v_batt,t_fet,t_mot,id,iq,duty,erpm,tach"


def stop(ser):
    """come stop() dello script: corrente 0, duty 0, corrente 0, corrente 0."""
    for f in (S.send_current, S.send_duty, S.send_current, S.send_current):
        try:
            f(ser, 0)
        except Exception:
            pass


def prepara(p0, tgt, lim):
    """i controlli che lo script fa prima di partire (target nei limiti software, posizione lontana dai finecorsa veri,
    'gia' al target'). -> (None, d) se si puo' partire, altrimenti (dict(esito, motivo), None)."""
    if p0 is None:
        return dict(esito="RIFIUTATO", motivo="encoder sterzo vecchio"), None
    if not lim["hard_lo"] <= p0 <= lim["hard_hi"]:
        return dict(esito="RIFIUTATO", motivo=f"pos {p0} troppo vicina al finecorsa vero [{lim['hard_lo']},{lim['hard_hi']}]"), None
    if not lim["lo"] <= tgt <= lim["hi"]:
        return dict(esito="RIFIUTATO", motivo=f"target {tgt} fuori da [{lim['lo']},{lim['hi']}]"), None
    e0 = tgt - p0
    if abs(e0) < 15:
        return dict(esito="GIA_AL_TARGET", motivo=""), None
    return None, (1 if e0 > 0 else -1)


class CorsaVai:
    """una corsa 'vai' dello script: stessi parametri della riga di comando di oggi (vel 45, kp 0.4, kd 0.12, imax 30 default
    vai, filtro alfa-beta 0.2/0.02, hz 400). tc = time.monotonic() del ciclo; mt = mtime del campione encoder."""
    def __init__(self, p0, mt0, tc0, tgt, lim, vel=45.0, kp=0.4, kd=0.12, imax=30.0, ab=(0.2, 0.02)):
        _, d = prepara(p0, tgt, lim)
        assert d is not None
        self.p0, self.tgt, self.lim, self.d = p0, tgt, lim, d
        self.vel, self.kp, self.kd, self.imax = vel, kp, kd, imax
        self.vel_stop = S.VEL_MAX_DEG_S
        self.ab = S.AlfaBeta(p0, mt0, ab[0], ab[1]); self.last_mt = mt0
        self.hist = [(tc0, p0)]
        self.sp = p0 * S.DEG; self.v_ref = 0.0; self.acc = 0.0; self.i_int = 0.0; self.i_coul = S.I_COUL0
        self.i_cmd = 0.0; self.i_mot = 0.0
        self.k = 0; self.t0 = self.t_prev = tc0
        self.t_stallo = None; self.t_blocco = None; self.t_arr = None; self.t_tetto = None; self.q_fail = 0
        self.tgt_deg = tgt * S.DEG
        self.v = 0.0; self.lag = 0.0; self.rate_safe = 0.0; self.cap = imax; self.tc = tc0

    def calcola(self, p, mt, tc):
        """ramo 'vai' del controllo dello script, identico. -> i_cmd (A, da moltiplicare per il segno)."""
        S_ = S; d = self.d
        dt = min(tc - self.t_prev, 0.02); self.t_prev = tc; self.tc = tc
        if mt != self.last_mt:
            self.ab.update(p, mt); self.last_mt = mt
        v = self.ab.v; self.v = v
        self.hist.append((tc, p)); self.hist = [h for h in self.hist if tc - h[0] <= 0.3]
        self.rate_safe = (self.hist[-1][1] - self.hist[0][1]) * S_.DEG / max(self.hist[-1][0] - self.hist[0][0], 0.05)
        x = p * S_.DEG
        rem = (self.tgt_deg - self.sp) * d
        v_lim = min(self.vel, math.sqrt(max(2 * S_.A_MAX * max(rem, 0.0), 0.0)))
        self.acc = min(self.acc + S_.JERK * dt, S_.A_MAX)
        self.v_ref = d * min(abs(self.v_ref) + self.acc * dt, v_lim)
        self.sp += self.v_ref * dt
        if (self.tgt_deg - self.sp) * d < 0:
            self.sp = self.tgt_deg; self.v_ref = 0.0
        self.sp = x + max(min(self.sp - x, S_.LAG_PI), -S_.LAG_PI)
        lag = self.sp - x; self.lag = lag
        moving = abs(v) > S_.V_FERMO
        if moving and abs(v - self.v_ref) < 3 and v * d > 0 and abs(lag) < 1.0:
            self.i_coul = min(max(0.99 * self.i_coul + 0.01 * abs(self.i_cmd - self.kp * lag - self.i_int), 3.0), 12.0)
        ff = d * self.i_coul * min(1.0, abs(self.v_ref) / S_.V_FF) if abs(self.v_ref) > 0.1 else 0.0
        fermo_corto = self.t_arr is not None and abs(self.tgt - p) >= S_.TOLL_ARRIVO and not moving
        oltre = max(abs(lag) - S_.LAG_LIBERO, 0.0)
        if fermo_corto:
            self.i_int += S_.KI_PI * d * max(oltre, 1.0) * dt
        elif oltre > 0:
            self.i_int += S_.KI_PI * math.copysign(oltre, lag) * dt
        else:
            self.i_int += S_.KI * lag * dt
            if abs(self.i_int) > S_.I_INT_MAX:
                self.i_int -= math.copysign(min(abs(self.i_int) - S_.I_INT_MAX, S_.CALO_A_S * dt), self.i_int)
        if v * d > abs(self.v_ref) + S_.STRAPPO_DEG_S:
            self.i_int -= math.copysign(min(abs(self.i_int), S_.CALO_A_S * dt), self.i_int)
        self.i_int = max(min(self.i_int, self.imax), -self.imax)
        i_cmd = ff + self.kp * lag + self.kd * (self.v_ref - v) + self.i_int
        self.cap = self.imax
        self.i_cmd = max(min(i_cmd, self.cap), -self.cap)
        self.k += 1
        return self.i_cmd

    def controlla(self, p, im, tel, telemetria_letta):
        """sicurezze e fine corsa dello script, identiche. im = corrente letta in questo ciclo (None se non letta o rovinata),
        telemetria_letta = in questo ciclo si e' interrogato il VESC. -> None | dict(esito, motivo)."""
        S_ = S; d = self.d; tc = self.tc; v = self.v; x = p * S_.DEG; lim = self.lim
        if telemetria_letta:
            if im is not None and abs(im) > 150.0:
                im = None
            if im is None:
                self.q_fail += 1
                if self.q_fail >= 3:
                    return dict(esito="STOP", motivo="VESC muto")
            else:
                self.q_fail = 0; self.i_mot = im
        i_mot, i_cmd = self.i_mot, self.i_cmd
        if (p - self.p0) * d <= -S_.WRONG_COUNTS:
            return dict(esito="STOP", motivo=f"VERSO SBAGLIATO: encoder {p - self.p0:+d} count")
        if abs(self.rate_safe) > self.vel_stop:
            return dict(esito="STOP", motivo=f"troppo veloce {self.rate_safe:+.0f} deg/s")
        if not lim["hard_lo"] <= p <= lim["hard_hi"]:
            return dict(esito="STOP", motivo=f"vicino al finecorsa vero: {p}")
        if (p < lim["lo"] and i_cmd < 0) or (p > lim["hi"] and i_cmd > 0):
            return dict(esito="STOP", motivo=f"limite software {p} (spinta verso l'esterno)")
        if abs(i_mot) > S_.STACCO_A:
            return dict(esito="STACCO", motivo=f"corrente {i_mot:.1f} A > {S_.STACCO_A:.0f} A: stacco subito (Daniele 03/12)")
        if tel["t_mot"] > S_.T_MOT_STOP or tel["t_fet"] > S_.T_FET_STOP:
            return dict(esito="STOP", motivo=f"CALDO: motore {tel['t_mot']:.1f} C, VESC {tel['t_fet']:.1f} C")
        if tel["t_fet"] > 0 and tel["t_mot"] < -20:
            return dict(esito="STOP", motivo=f"sonda motore scollegata? ({tel['t_mot']:.1f} C)")
        if tc - self.t0 > 25:
            return dict(esito="STOP", motivo="timeout 25 s")
        if abs(self.v_ref) < 0.1 and self.sp == self.tgt_deg:
            self.t_arr = self.t_arr or tc
        if self.t_arr and abs(self.tgt - p) < S_.TOLL_ARRIVO and abs(v) < S_.V_FERMO:
            return dict(esito="ARRIVATO", motivo=f"pos={p} err={(self.tgt - p) * S_.DEG:+.2f} deg in {tc - self.t0:.2f} s")
        if (self.tgt - p) * d < -20:
            return dict(esito="SUPERATO", motivo=f"superato di {(p - self.tgt) * d * S_.DEG:.2f} deg: mollo")
        if abs(i_mot) >= S_.STACCO_MIS_A:
            return dict(esito="STACCO", motivo=f"VESC a {i_mot:.1f} A di fase (tetto {S_.STACCO_A:.0f}): stacco subito (Daniele 03/12)")
        if abs(i_cmd) >= 0.99 * self.imax:
            self.t_tetto = self.t_tetto or tc
        else:
            self.t_tetto = None
        if self.t_tetto and tc - self.t_tetto > 1.0:
            return dict(esito="STOP", motivo=f"comando al tetto {self.imax:.0f} A da 1 s, VESC a {i_mot:.1f} A: stacco")
        stuck = abs(v) < S_.V_FERMO and abs(i_cmd) >= 0.95 * self.cap
        self.t_stallo = (self.t_stallo or tc) if stuck else None
        err_m = abs(self.tgt_deg - x) / 2.25
        ferma = abs(v) < 2.0 * 2.25 and abs(self.v_ref) < 1.0 and err_m > 1.5 and abs(i_cmd) > 8.0
        self.t_blocco = (self.t_blocco or tc) if ferma else None
        if self.t_blocco and tc - self.t_blocco > 0.8:
            return dict(esito="BLOCCATO", motivo=f"BLOCCATO a {p} ({err_m:.1f} gradi di manubrio dal punto, {i_mot:.1f} A): non insisto, mollo")
        return None

    def riga(self, p, tel):
        """riga del CSV con le colonne dello script."""
        return (f"{int(self.tc * 1000)},{self.tc - self.t0:.4f},{p},{self.lag:.3f},{self.v:.2f},{self.v_ref:.2f},{self.sp:.3f},"
                f"{self.i_cmd:.2f},{self.i_mot:.2f},{self.i_coul:.2f},{self.i_int:.2f},{tel['i_batt']:.2f},{tel['v_batt']:.1f},"
                f"{tel['t_fet']:.1f},{tel['t_mot']:.1f},{tel['id']:.2f},{tel['iq']:.2f},{tel['duty']:.3f},{tel['erpm']:.0f},{tel['tach']}")
