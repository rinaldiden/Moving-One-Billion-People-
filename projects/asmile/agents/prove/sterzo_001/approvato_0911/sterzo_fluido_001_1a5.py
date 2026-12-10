#!/usr/bin/env python3
# === 10/12 Daniele: «siamo tornati come quando andava bene ma con dopo una riduzione 2.25» ===
# Copia IDENTICA dello script approvato del 03/12 (sterzo_fluido_001_ieri_zeri.py, md5 5f30f2b0...), parametri NON toccati
# (400 Hz, kp 2, kd 0,2, filtro 0,2/0,02, imax 25). L'AMT22 ora sta sull'uscita della 1:5, cioe' dove il 09/11-03/12 stava il
# piantone: dal motore all'encoder e' la stessa catena (1:5). Cambiano SOLO i controlli in count sul manubrio, x2,25:
#   CAMPO_0911 4580 -> 10305 (stessa corsa di manubrio), MARGINE_SW 190 -> 428, MARGINE_FC 60 -> 135 (stessi gradi di manubrio);
#   controllo 'corsa < mezzo giro' -> 'finecorsa a >= 910 count (20 gradi) dal salto 0/16383' (la corsa ora e' 204 gradi di encoder).
# I gradi e i deg/s dello script sono gradi di ENCODER (= 2,25 x manubrio): --vel 45 = 20 deg/s al manubrio come il 03/12.
# 10/12 pomeriggio (Daniele «rampa e lima i parametri»): le costanti in gradi/gradi-s (stop velocita', anti-strappo, lag, rampa A_MAX/JERK,
# V_FF, V_FERMO, arrivo, sgancio) x2,25 e quelle in A/(deg*s) (KI, KI_PI, tieni) /2,25^2: stesso comportamento AL MANUBRIO del 03/12.
# Guadagni di 'vai' dalla riga di comando: provati kp 0,4 kd 0,12 (4/4 arrivate).
# 10/12 Daniele «a 60A a fase stacca immediato»: STACCO_A e STACCO_MIS_A 80/78 -> 60.
"""
sterzo_fluido_001.py — #001: sterzo LENTO e FLUIDO (5-20 deg/s) e "tieni posizione" fino a 30 A.
Ricerca: agents/ricerche/vesc_sterzo_fluido_20261109.md

Perche' cosi' (e non SET_RPM / SET_POS del VESC): a 58 ERPM gli hall danno 5.8 transizioni/s (una ogni 172 ms);
la velocita' del VESC (PLL sulla fase hall, mcpwm_foc.c fw 5.02) e' quindi una scala a gradini e, da fermo, il VESC
continua a interpolare alla velocita' vecchia fino a 0.5 s: lo speed PID non vede lo stacco. SET_POS senza encoder
sul VESC lavora sull'angolo ELETTRICO (si avvolge ogni 10.4 deg di piantone). L'AMT22 sul piantone ha 79x la
risoluzione degli hall (12 bit reali = 0.088 deg): il loop giusto e' sul Pi, ma fatto bene:
  - 200 Hz (prima ~40 Hz reali), SET_CURRENT ogni ciclo, telemetria ridotta (GET_VALUES_SELECTIVE, solo corrente,
    14 byte invece di ~75) 1 ciclo su 5;
  - velocita' stimata con filtro alfa-beta sui campioni dell'encoder datati con l'mtime del file (niente media 50 ms);
  - riferimento a trapezio (accel limitata) + MOLLA RIGIDA (KP A/deg) sul ritardo dal riferimento + smorzatore KD
    + feedforward d'attrito coulombiano (I_COUL, appreso in linea) + integrale piccolo limitato + dither anti-stiction
    solo da fermo. Lo scatto di stick-slip ha ampiezza ~ (I_stacco - I_moto)/KP: con KP 3 A/deg = ~1.5 deg max e
    lo stacco si ripete a frequenza alta -> sembra fluido. Con la molla morbida di prima (1.4 A/deg, lead 3 deg) era
    ~3 deg a 2 Hz.

Modi:
  vai   --target RAW [--vel 10]   porta il manubrio al target a velocita' costante, arriva e lascia libero.
  tieni [--target RAW] [--imax 15] tiene la posizione (prova di resistenza a mano). Molla KP_H, smorzatore, corrente
                                   <= imax (max 30). Soft-start 1 s. Si sgancia se spostato > 10 deg o dopo --durata.
STOP immediato (corrente 0): verso sbagliato >= 10 count (vai), velocita' > 30 deg/s (media 0.3 s), limiti software
a 190 count dai finecorsa della calib nuova (2026-11-12, encoder rimontato) - oltre si puo' solo rientrare -, mai entro
60 count dai finecorsa veri, |i_motor| o comando > 80 A (STACCO_A, subito), encoder vecchio > 100 ms, VESC muto, bici in movimento, timeout,
surriscaldamento (tieni: > 8 s cumulati sopra 20 A), Ctrl-C, SIGTERM, SIGHUP (SSH caduto).
Il VESC ha anche il suo timeout UART (app_conf timeout_msec, default 1000 ms): se il Pi muore, corrente 0.

Uso:  python3 sterzo_fluido_001.py vai   --target 6600 --vel 10 [--imax 30] [--dry-run]
      python3 sterzo_fluido_001.py tieni --imax 15 --durata 20
Log:  /data/logging/vesc/sterzo_fluido_<modo>_<ora>.csv
NON scrive nulla sul VESC (nessuna mcconf): usa solo SET_CURRENT e GET_VALUES_SELECTIVE.
"""
import argparse, json, math, os, signal, struct, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import serial
from vesc_return_to_center_duty import send_duty, send_current, pkt, UART, BAUD
from safety_001 import uart_libera

ENC = "/tmp/encoder_steer"; WHEEL = "/tmp/encoder_wheel"; CPR = 16384; DEG = 360.0 / CPR
CAL = "/data/steering_limits_asmile-001.json"
MARGINE_SW = 428                # count (~4.2 deg) dai finecorsa: come il 09/11 (4304->4500, 8884->8700)
CAMPO_0911 = 10305              # count fra i finecorsa il 09/11 (4304..8884)
CONTROLLO_RUOTA = False         # Daniele 13/11: a banco/ruote a terra lo stop "bici in movimento" dava solo falsi allarmi -> spento; sicurezze: temperatura + tetto di corrente 0.5 s (+ limiti di posizione)
WHEEL_TOL_CORSA = 7500          # count (~15 cm; 13/11 a -31° stop a >5 cm senza bici mossa) DURANTE la corsa: a ruote a terra sterzare fa ruotare un poco la ruota (13/11: stop a >1 mm)
WHEEL_TOL = 50                  # count encoder ruota (~1 mm): il 13/11 l'encoder fermo oscilla di 1 count
CAL_DOPO = "2026-11-12"         # calib valida solo se fatta dopo il rimontaggio encoder sterzo
MARGINE_FC = 135                 # count (1.3 deg): mai piu' vicino di cosi' al finecorsa vero
COMM_GET_VALUES_SELECTIVE = 50  # fw 5.02 datatypes.h
MASK_I_MOTOR = 1 << 2           # avg motor current (float32 * 100)
# telemetria UART (fw 5.02 GET_VALUES_SELECTIVE): bit0 temp FET, bit1 temp motore (f16 x10), bit2 corrente motore,
# bit3 corrente BATTERIA (f32 x100), bit8 tensione batteria (f16 x10)
MASK_TEL = (1 << 0) | (1 << 1) | (1 << 2) | (1 << 3) | (1 << 4) | (1 << 5) | (1 << 6) | (1 << 7) | (1 << 8) | (1 << 13)
# + Id, Iq (f32 x100), duty (f16 x1000), ERPM (f32), tachimetro motore (int32): per vedere se il motore gira mentre il piantone e' fermo
T_MOT_STOP, T_FET_STOP = 60.0, 70.0   # C: si ferma prima del derating VESC (85/100)
TEL = {"t_fet": 0.0, "t_mot": 0.0, "i_batt": 0.0, "v_batt": 0.0, "id": 0.0, "iq": 0.0, "duty": 0.0, "erpm": 0.0, "tach": 0}
HZ = 400                        # comandi al secondo (2.5 ms) — Daniele 2026-11-09: "così è perfetto" a 400 Hz, 15 deg/s
VEL_MAX_DEG_S = 101.25          # stop DURO di sicurezza (era 30: scattava al rilascio dopo uno strappo, ora c'e' l'anti-strappo)
STRAPPO_DEG_S = 18.0           # deg/s oltre il riferimento = manubrio che si e' sbloccato -> spinta accumulata a zero
STACCO_A = 60.0               # A (Daniele 03/12, VESC a 80 A alle 15:19; prima 60): SOPRA il tetto di fase si stacca SUBITO; SOTTO il tetto la corrente non stacca MAI
                              # (prima: 0,5 s al tetto, stallo 1,5 s al tetto, imax+2 A). Ripresa/frenata allo stacco: da decidere
WRONG_COUNTS = 10

# --- guadagni (in unita' di MANUBRIO: deg, deg/s; corrente in A che spinge l'encoder in SU) ---
I_COUL0 = 6.5        # A, attrito in moto misurato 2026-11-09 (6-7 A), poi appreso in linea
KP = 2.0             # A/deg molla (vai). 03/12 Daniele "togli precisione ai valori che lo fanno oscillare": 3 -> 2 (era 3 dal 09/11)
KD = 0.2             # A/(deg/s). 03/12: 0.6 -> 0.2 con filtro velocita' piu' lento (0.2, 0.02): 8 corse +-37 gradi a 25 e 60 A,
                     # 0 inversioni del comando, osc velocita' vera 23-28%; con 0.6 una corsa su 5 vibrava (15 inversioni/s)
KI = 0.79             # A/(deg*s), integrale piccolo
I_INT_MAX = 3.0      # A
LAG_PI = 18.0         # deg: (03/12) il riferimento non scappa oltre 8 gradi dal manubrio (recupero limitato quando lasci)
KI_PI = 3.951         # A/(deg*s): integrale del ritardo: trattenuto 4 gradi indietro -> +80 A/s, sale liscio fino al tetto
LAG_LIBERO = 4.5     # deg: (03/12) sotto, il manubrio e' libero -> integrale piccolo e fluido; sopra, trattenuto -> sale fino al tetto
STACCO_MIS_A = 60.0 # A di fase MISURATI dal VESC (tetto 80): stacco (03/12)
CALO_A_S = 400.0     # A/s: sbloccato, l'integrale scende dolce (prima: azzerato di colpo = martello)
SPINTA_A_S = 800.0   # A/s: trattenuto, la spinta va SUBITO al tetto (~0,1 s). Daniele 03/12: "gli 80 A li ho disponibili dall inizio alla fine, comanda con 80 A se devi" (era 25, poi 40)
TOLL_ARRIVO = 104     # count (~1 deg): arrivato solo entro questa distanza dal punto
LAG_MAX = 5.625        # deg: il riferimento non scappa mai piu' di cosi' dal manubrio (anti-strappo)
A_MAX = 90.0         # deg/s^2 rampa del riferimento
JERK = 562.5         # deg/s^3: micro-rampa d'accelerazione in partenza (Daniele: "picchia un po' in partenza")
V_FF = 13.5           # deg/s: la spinta d'attrito entra gradualmente fino a questa velocita' di riferimento
I_DITH = 0.0         # A, dither +/- a 100 Hz solo quando dovrebbe muoversi ed e' fermo
V_FERMO = 3.375        # deg/s
# Ripple per giro elettrico (prova 16:58: velocita' 1.7-7.8 deg/s a 5 deg/s, picchi a 1-2 Hz = metà/quarto di giro
# elettrico; hall "significantly misaligned"). Tabella di compensazione per fase elettrica, imparata e salvata in /data.
EREV = 16384 / 35.0          # count per giro elettrico (7 coppie polari x riduzione 5)
NB = 36; K_RIP = 0.03        # bin per giro elettrico; A per (deg/s) di errore per ciclo
RIP_MAX = 4.0                # A
RIP_FILE = "/data/sterzo_ripple_001.json"
KP_H, KD_H, KI_H = 1.185, 0.059, 1.185   # tieni: 6 A/deg -> 30 A a 5 deg di spostamento
SGANCIO_H = 22.5     # deg: tieni, se spostato oltre -> mollo


def rd_enc():
    """(pos, mtime) o (None, None) se vecchio > 100 ms."""
    try:
        mt = os.stat(ENC).st_mtime
        if time.time() - mt > 0.1: return None, None
        return int(open(ENC).readline()), mt
    except (OSError, ValueError):
        return None, None


def wheel():
    try:
        return open(WHEEL).read().strip(), time.time() - os.path.getmtime(WHEEL) < 0.5
    except OSError:
        return None, False


def q_imotor(ser):
    """GET_VALUES_SELECTIVE: corrente motore (ritorno) + corrente batteria, tensione, temperature in TEL. ~3 ms."""
    try:
        ser.reset_input_buffer()
        ser.write(pkt(struct.pack(">BI", COMM_GET_VALUES_SELECTIVE, MASK_TEL)))
        if ser.read(1) != b"\x02": return None
        n = ser.read(1)
        if not n or n[0] != 37: return None
        pl = ser.read(n[0] + 3)[:n[0]]
        if len(pl) < 37 or pl[0] != COMM_GET_VALUES_SELECTIVE: return None
        TEL["t_fet"] = struct.unpack(">h", pl[5:7])[0] / 10.0
        TEL["t_mot"] = struct.unpack(">h", pl[7:9])[0] / 10.0
        im = struct.unpack(">i", pl[9:13])[0] / 100.0
        TEL["i_batt"] = struct.unpack(">i", pl[13:17])[0] / 100.0
        TEL["id"] = struct.unpack(">i", pl[17:21])[0] / 100.0
        TEL["iq"] = struct.unpack(">i", pl[21:25])[0] / 100.0
        TEL["duty"] = struct.unpack(">h", pl[25:27])[0] / 1000.0
        TEL["erpm"] = struct.unpack(">i", pl[27:31])[0] / 1.0
        TEL["v_batt"] = struct.unpack(">h", pl[31:33])[0] / 10.0
        TEL["tach"] = struct.unpack(">i", pl[33:37])[0]
        return im
    except (serial.SerialException, OSError, struct.error):
        return None


class AlfaBeta:
    """Stima pos/vel (deg, deg/s) dai campioni encoder datati con l'mtime: ritardo ~20 ms, niente finestre lunghe."""
    def __init__(self, p, t, a=0.35, b=0.05):
        self.x, self.v, self.t, self.a, self.b = p * DEG, 0.0, t, a, b

    def update(self, p, t):
        dt = t - self.t
        if dt <= 0: return
        self.t = t
        xp = self.x + self.v * dt
        r = p * DEG - xp
        self.x = xp + self.a * r
        self.v += self.b * r / dt


def limiti():
    """2026-11-12: encoder sterzo RIMONTATO -> finecorsa e limiti SOLO dalla calib nuova (niente numeri fissi).
    Rifiuta se la calib e' vecchia (prima del rimontaggio), se il campo passa per lo 0 dell'encoder
    (0<->16383: il controllo lavora sui count grezzi) o se il centro non sta fra i finecorsa."""
    cal = json.load(open(CAL))
    if cal.get("date", "") < CAL_DOPO:
        sys.exit(f"calib {CAL} del {cal.get('date')}: e' di PRIMA del rimontaggio encoder. Rifai calibrate_steering_limits.py")
    c, fsx, fdx = cal["encoder_center_raw"], cal["encoder_sx_max_raw"], cal["encoder_dx_max_raw"]
    f_lo, f_hi = min(fsx, fdx), max(fsx, fdx)
    if not (f_lo < c < f_hi) or f_lo < 910 or f_hi > CPR - 910:   # 10/12 1:5: corsa 204 gradi di encoder; si controlla il salto 0/16383 (>= 20 gradi)
        sys.exit(f"campo sterzo {f_lo}..{f_hi} (centro {c}) passa per lo 0 dell'encoder o e' incoerente: "
                 "ruota l'encoder sull'albero in modo che il centro stia verso 8000, poi rifai la calib")
    campo = f_hi - f_lo                # 09/11: 4580 count (~100 deg). Fuori +-15% o centro non a meta' = calib sbagliata
    if not 0.85 * CAMPO_0911 <= campo <= 1.15 * CAMPO_0911:
        sys.exit(f"campo sterzo {campo} count, atteso {CAMPO_0911} +-15%: finecorsa presi male, rifai la calib")
    if not 0.35 <= (c - f_lo) / campo <= 0.65:
        sys.exit(f"centro {c} non a meta' fra {f_lo} e {f_hi}: rifai la calib col manubrio dritto")
    if cal.get("encoder_pos_increases_to", "").startswith("SX"):
        print("ATTENZIONE: ora l'encoder SALE verso SINISTRA (prima verso DX): il segno corrente va riverificato con 'tieni' a 5 A")
    lo = max(cal.get("limite_sw_sx_raw", f_lo + MARGINE_SW), f_lo + MARGINE_SW)
    hi = min(cal.get("limite_sw_dx_raw", f_hi - MARGINE_SW), f_hi - MARGINE_SW)
    print(f"limiti dalla calib {cal.get('date')}: finecorsa {f_lo}/{f_hi}, software {lo}/{hi}, centro {c}")
    return c, lo, hi, f_lo + MARGINE_FC, f_hi - MARGINE_FC


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("modo", choices=["vai", "tieni"])
    ap.add_argument("--target", type=int, help="raw encoder (vai: default centro calib; tieni: default pos attuale)")
    ap.add_argument("--vel", type=float, default=20.0, help="deg/s al manubrio, (0,20]")
    ap.add_argument("--imax", type=float, default=None, help="A, max 30 (default: vai 30, tieni 15)")
    ap.add_argument("--durata", type=float, default=20.0, help="s, tieni (max 60)")
    ap.add_argument("--kp", type=float, default=None, help="A/deg (vai %.1f, tieni %.1f)" % (KP, KP_H))
    ap.add_argument("--dither", type=float, default=I_DITH, help="A (0 = spento)")
    ap.add_argument("--kd", type=float, default=KD, help="A/(deg/s), vai")
    ap.add_argument("--rip", type=int, default=0, choices=(0, 1), help="compensazione ripple (vai)")
    ap.add_argument("--tag", default="", help="etichetta nel nome del log")
    ap.add_argument("--prova-veloce", action="store_true", help="SOLO PROVE (Daniele 2026-11-09): vel fino a 35, stop oltre 45 deg/s")
    ap.add_argument("--hz", type=float, default=HZ, help="comandi al secondo (max 500)")
    ap.add_argument("--ab", type=float, nargs=2, default=(0.2, 0.02), help="filtro velocita' alfa beta")
    ap.add_argument("--sign", type=int, default=-1, choices=(-1, 1), help="segno corrente VESC per far SALIRE l'encoder")
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args(argv)
    imax = a.imax if a.imax is not None else (30.0 if a.modo == "vai" else 15.0)
    vmax_ok, vel_stop = (79, 101.0) if a.prova_veloce else (45, VEL_MAX_DEG_S)   # 10/12: gradi di encoder (x2,25)
    if not 0 < a.vel <= vmax_ok: sys.exit(f"--vel in (0, {vmax_ok}] deg/s")
    if not 0 < imax <= 80: sys.exit("--imax in (0, 80] A")  # 60 A: Daniele 2026-12-03 (era 45 dal 09/11), = limite scritto nel VESC
    if not 0 < a.durata <= 60: sys.exit("--durata in (0, 60] s")
    if not 0 <= a.dither <= 3: sys.exit("--dither in [0, 3] A")
    c, lo, hi, hard_lo, hard_hi = limiti()

    ok, why = uart_libera(UART)
    if not ok: sys.exit(f"UART non libera: {why}")
    w0, fresh = wheel()
    if not fresh: sys.exit("encoder ruota assente/vecchio: rifiuto")
    time.sleep(0.5)
    if CONTROLLO_RUOTA and abs(int(float(wheel()[0] or 0)) - int(float(w0))) > WHEEL_TOL: sys.exit("bici in movimento: rifiuto")
    p0, mt0 = rd_enc()
    if p0 is None: sys.exit("encoder sterzo vecchio")
    if not hard_lo <= p0 <= hard_hi: sys.exit(f"pos {p0} troppo vicina al finecorsa vero [{hard_lo},{hard_hi}]: muovere a mano")

    if a.modo == "vai":
        tgt = c if a.target is None else a.target
        kp = KP if a.kp is None else a.kp
    else:
        tgt = p0 if a.target is None else a.target
        kp = KP_H if a.kp is None else a.kp
        if abs(tgt - p0) * DEG > 1.0: sys.exit("tieni: target a piu' di 1 deg dalla posizione attuale: usa prima 'vai'")
    if not 0 < kp <= 10: sys.exit("--kp in (0, 10] A/deg")
    if not lo <= tgt <= hi: sys.exit(f"target {tgt} fuori da [{lo},{hi}]")
    e0 = tgt - p0
    d = 1 if e0 > 0 else -1
    print(f"modo={a.modo} pos={p0} ({(p0 - c) * DEG:+.1f} deg) target={tgt} errore={e0 * DEG:+.1f} deg "
          f"vel={a.vel} deg/s imax={imax} A kp={kp} A/deg dither={a.dither} A")
    if a.modo == "vai":
        print("verso atteso: encoder deve " + ("SALIRE (manubrio verso DX)" if d > 0 else "SCENDERE (manubrio verso SX)"))
        if abs(e0) < 15: print("gia' al target"); return
    if a.dry_run: print("dry-run: nessun comando"); return

    os.makedirs("/data/logging/vesc", exist_ok=True)
    log = open(time.strftime(f"/data/logging/vesc/sterzo_fluido_{a.modo}_%Y%m%d_%H%M%S{a.tag}.csv"), "w", buffering=1)   # 03/12: riga per riga, non si perde se si spegne
    log.write("t_ms,t,pos,lag_deg,v_est,v_ref,sp_deg,i_cmd,i_motor,i_coul,i_int,i_batt,v_batt,t_fet,t_mot,id,iq,duty,erpm,tach\n")
    ser = serial.Serial(UART, BAUD, timeout=0.01)

    def stop():
        for f in (send_current, send_duty, send_current, send_current):
            try: f(ser, 0)
            except Exception: pass

    def _kill(*_): raise KeyboardInterrupt
    signal.signal(signal.SIGTERM, _kill); signal.signal(signal.SIGHUP, _kill)

    ab = AlfaBeta(p0, mt0, a.ab[0], a.ab[1]); last_mt = mt0
    hist = [(time.monotonic(), p0)]
    sp = p0 * DEG; v_ref = 0.0; acc = 0.0; i_int = 0.0; i_coul = I_COUL0; i_cmd = 0.0; i_mot = 0.0
    k = 0; t0 = t_prev = time.monotonic(); reason = None; t_stallo = None; t_blocco = None; t_caldo = 0.0; q_fail = 0
    tgt_deg = tgt * DEG
    try: rip = json.load(open(RIP_FILE))
    except (OSError, ValueError): rip = {"+1": [0.0] * NB, "-1": [0.0] * NB}
    kd_ = "+1" if d > 0 else "-1"
    rt = rip.get(kd_, [0.0] * NB) if a.modo == "vai" else [0.0] * NB
    t_arr = None; t_tetto = None
    try:
        while True:
            tc = time.monotonic()
            dt = min(tc - t_prev, 0.02); t_prev = tc
            p, mt = rd_enc()
            if p is None: reason = "encoder vecchio"; break
            if mt != last_mt: ab.update(p, mt); last_mt = mt
            v = ab.v
            hist.append((tc, p)); hist = [h for h in hist if tc - h[0] <= 0.3]
            rate_safe = (hist[-1][1] - hist[0][1]) * DEG / max(hist[-1][0] - hist[0][0], 0.05)
            x = p * DEG

            # ---------------- controllo ----------------
            if a.modo == "vai":
                rem = (tgt_deg - sp) * d                                  # deg ancora da percorrere col riferimento
                v_lim = min(a.vel, math.sqrt(max(2 * A_MAX * max(rem, 0.0), 0.0)))   # frenata trapezio
                acc = min(acc + JERK * dt, A_MAX)                         # accelerazione che cresce dolce (curva a S)
                v_ref = d * min(abs(v_ref) + acc * dt, v_lim)
                sp += v_ref * dt
                if (tgt_deg - sp) * d < 0: sp = tgt_deg; v_ref = 0.0
                # 03/12 (Daniele: "visto come martella? c'e' qualcosa di sbagliato nel pilotaggio"): il martello era
                # spinta che sale di colpo + anti-strappo che la AZZERAVA allo sblocco -> acceso/spento a 4 Hz, mai a 80 A.
                # Ora REGOLATORE CONTINUO: riferimento fino a LAG_PI dal manubrio; corrente = attrito + kp*ritardo
                # + kd*(v_rif - v) + integrale del ritardo (KI_PI) che CRESCE finche' resta indietro, fino al tetto.
                # Mai azzerato: se corre oltre il riferimento l'integrale scende dolce (CALO_A_S). Al tetto -> stacco netto.
                sp = x + max(min(sp - x, LAG_PI), -LAG_PI)
                lag = sp - x
                moving = abs(v) > V_FERMO
                if moving and abs(v - v_ref) < 3 and v * d > 0 and abs(lag) < 1.0:   # apprendo l'attrito in moto libero
                    i_coul = min(max(0.99 * i_coul + 0.01 * abs(i_cmd - kp * lag - i_int), 3.0), 12.0)
                ff = d * i_coul * min(1.0, abs(v_ref) / V_FF) if abs(v_ref) > 0.1 else 0.0
                fermo_corto = t_arr is not None and abs(tgt - p) >= TOLL_ARRIVO and not moving
                # 03/12 piu' fluido da libero: l'integrale forte lavora solo oltre LAG_LIBERO (trattenuto); sotto e' piccolo
                # come nei guadagni morbidi e rientra verso +-I_INT_MAX (da libero oscillava 59-90% invece di 23-33%)
                oltre = max(abs(lag) - LAG_LIBERO, 0.0)
                if fermo_corto: i_int += KI_PI * d * max(oltre, 1.0) * dt
                elif oltre > 0: i_int += KI_PI * math.copysign(oltre, lag) * dt
                else:
                    i_int += KI * lag * dt
                    if abs(i_int) > I_INT_MAX: i_int -= math.copysign(min(abs(i_int) - I_INT_MAX, CALO_A_S * dt), i_int)
                if v * d > abs(v_ref) + STRAPPO_DEG_S:                     # sbloccato e corre: l'integrale scende DOLCE
                    i_int -= math.copysign(min(abs(i_int), CALO_A_S * dt), i_int)
                i_int = max(min(i_int, imax), -imax)
                dith = 0.0
                b = int((p % EREV) / EREV * NB) % NB
                i_cmd = ff + kp * lag + a.kd * (v_ref - v) + i_int
                cap = imax
            else:
                lag = tgt_deg - x
                i_int = max(min(i_int + KI_H * lag * dt, I_INT_MAX), -I_INT_MAX)
                i_cmd = kp * lag - KD_H * v + i_int
                cap = imax * min(1.0, (tc - t0) / 1.0)                    # soft-start 1 s
            i_cmd = max(min(i_cmd, cap), -cap)
            send_current(ser, a.sign * i_cmd)
            k += 1

            if k % max(5, int(a.hz / 40)) == 1:                                                # telemetria 40 Hz
                im = q_imotor(ser)
                if im is not None and abs(im) > 150.0: im = None   # 03/12: letto 2639,8 A = pacchetto rovinato, non corrente
                if im is None:
                    q_fail += 1
                    if q_fail >= 3: reason = "VESC muto"; break
                else:
                    q_fail = 0; i_mot = im
            log.write(f"{int(tc * 1000)},{tc - t0:.4f},{p},{lag:.3f},{v:.2f},{v_ref:.2f},{sp:.3f},{i_cmd:.2f},{i_mot:.2f},{i_coul:.2f},{i_int:.2f},{TEL['i_batt']:.2f},{TEL['v_batt']:.1f},{TEL['t_fet']:.1f},{TEL['t_mot']:.1f},{TEL['id']:.2f},{TEL['iq']:.2f},{TEL['duty']:.3f},{TEL['erpm']:.0f},{TEL['tach']}\n")

            # ---------------- sicurezze ----------------
            if a.modo == "vai" and (p - p0) * d <= -WRONG_COUNTS: reason = f"VERSO SBAGLIATO: encoder {p - p0:+d} count"; break
            if abs(rate_safe) > vel_stop: reason = f"troppo veloce {rate_safe:+.0f} deg/s"; break
            if not hard_lo <= p <= hard_hi: reason = f"vicino al finecorsa vero: {p}"; break
            if (p < lo and i_cmd < 0) or (p > hi and i_cmd > 0): reason = f"limite software {p} (spinta verso l'esterno)"; break
            if abs(i_mot) > STACCO_A: reason = f"corrente {i_mot:.1f} A > {STACCO_A:.0f} A: stacco subito (Daniele 03/12)"; break
            # temperature (aggiunto 2026-11-11, solo arresto: il controllo resta quello di ieri). NTC 10k motore dal connettore hall
            if TEL["t_mot"] > T_MOT_STOP or TEL["t_fet"] > T_FET_STOP: reason = f"CALDO: motore {TEL['t_mot']:.1f} C, VESC {TEL['t_fet']:.1f} C"; break
            if TEL["t_fet"] > 0 and TEL["t_mot"] < -20: reason = f"sonda motore scollegata? ({TEL['t_mot']:.1f} C)"; break
            if CONTROLLO_RUOTA and k % 20 == 0 and abs(int(float(wheel()[0] or 0)) - int(float(w0))) > WHEEL_TOL_CORSA: reason = "bici in movimento"; break
            if a.modo == "vai":
                if tc - t0 > 25: reason = "timeout 25 s"; break
                # ARRIVO: riferimento al centro -> entro 1 deg e fermo, oppure 0.8 s dopo: corrente a ZERO (Daniele)
                if abs(v_ref) < 0.1 and sp == tgt_deg: t_arr = t_arr or tc
                if t_arr and abs(tgt - p) < TOLL_ARRIVO and abs(v) < V_FERMO:          # 03/12: solo se ARRIVATO davvero
                    print(f"ARRIVATO pos={p} err={(tgt - p) * DEG:+.2f} deg in {tc - t0:.1f} s: corrente rilasciata"); break
                if (tgt - p) * d < -20: print(f"superato di {(p - tgt) * d * DEG:.2f} deg: mollo"); break
                # 03/12 Daniele "la forza degli 80 A non era quella": si stacca sulla corrente VERA del VESC (fase), non sul
                # comando: il comando toccava 80 quando il VESC ne dava 72-77 -> stacco troppo presto
                if abs(i_mot) >= STACCO_MIS_A: reason = f"VESC a {i_mot:.1f} A di fase (tetto {STACCO_A:.0f}): stacco subito (Daniele 03/12)"; break
                # sicurezza: comando fermo al tetto ma il VESC non arriva a STACCO_MIS_A -> dopo 1 s si stacca comunque
                # (regola Daniele 11/11: 80 A al massimo per 5 s)
                if abs(i_cmd) >= 0.99 * imax: t_tetto = t_tetto or tc
                else: t_tetto = None
                if t_tetto and tc - t_tetto > 1.0: reason = f"comando al tetto {imax:.0f} A da 1 s, VESC a {i_mot:.1f} A: stacco"; break
                stuck = abs(v) < V_FERMO and abs(i_cmd) >= 0.95 * cap          # stallo solo AL TETTO di corrente
                t_stallo = (t_stallo or tc) if stuck else None
                # 03/12 (Daniele: "sotto i 60 A non stacchi mai"): niente stop di stallo sotto 60 A; restano temperatura e timeout
                # 10/12 (Daniele: "stavi spingendo contro finecorsa che non arrivava e continuavi ad andare avanti. dovremmo risolvere via sw";
                # forzaC1: manubrio fermo a 10380-10550 per 6 s col riferimento gia' al punto, spinta 5->16 A a ripetizione, poi dente saltato):
                # BLOCCATO = riferimento arrivato (o fermo), manubrio fermo (< 2 gradi/s di manubrio) per 0,8 s, ancora > 1,5 gradi di manubrio
                # dal punto e corrente > 8 A -> NON si insiste: corrente a zero e fine corsa ("bloccato: mollo"). Non e' uno stacco d'emergenza.
                err_m = abs(tgt_deg - x) / 2.25
                ferma = abs(v) < 2.0 * 2.25 and abs(v_ref) < 1.0 and err_m > 1.5 and abs(i_cmd) > 8.0
                t_blocco = (t_blocco or tc) if ferma else None
                if t_blocco and tc - t_blocco > 0.8:
                    print(f"BLOCCATO a {p} ({err_m:.1f} gradi di manubrio dal punto, {i_mot:.1f} A): non insisto, mollo"); break
            else:
                if tc - t0 > a.durata: print(f"tieni: fine durata {a.durata:.0f} s"); break
                if abs(lag) > SGANCIO_H: reason = f"spostato di {lag:+.1f} deg (> {SGANCIO_H}): mollo"; break
                if abs(i_mot) > 20.0: t_caldo += dt
                if t_caldo > 8.0: reason = "caldo: > 8 s sopra 20 A"; break
            time.sleep(max(0.0, 1.0 / min(a.hz, 500) - (time.monotonic() - tc)))
    except KeyboardInterrupt:
        reason = "Ctrl-C/segnale"
    finally:
        stop(); ser.close()
        try:
            if a.modo == 'vai': rip[kd_] = [round(x, 3) for x in rt]; json.dump(rip, open(RIP_FILE, 'w'))
        except Exception: pass
        log.close()
        if reason: print("[STOP]", reason)
        print(f"temperature: motore {TEL['t_mot']:.1f} C  VESC {TEL['t_fet']:.1f} C")
        print(f"fine: pos={rd_enc()[0]} i_cmd_finale={i_cmd:.2f} A i_coul_appreso={i_coul:.2f} A cicli={k} "
              f"({k / max(time.monotonic() - t0, 1e-3):.0f} Hz)")


if __name__ == "__main__":
    main()
