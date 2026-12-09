#!/usr/bin/env python3
"""
sterzo_fluido_001.py — #001: sterzo LENTO e FLUIDO (5-20 deg/s) e "tieni posizione" fino a 30 A.

=== NOTA 09/12 — MONTAGGIO NUOVO (encoder sull'uscita della 1:5, trasmissione 1:11,25) — DA DECIDERE CON DANIELE ALLA PROVA ===
Motore -> 1:5 -> puleggia 20 denti -> cinghia -> 45 denti sul piantone = 1:11,25. L'AMT22 sta sull'albero della 20 denti:
angolo manubrio = angolo encoder / 2,25 (sterzo_calib.gradi_per_passo). Qui e' cambiato SOLO questo: tutti i gradi e i gradi/s
sono gradi di MANUBRIO dalla calib dell'epoca, e le soglie scritte in count (margini dai finecorsa, verso sbagliato, arrivo,
superamento) sono moltiplicate per 2,25 cosi' restano lo STESSO ANGOLO di manubrio di prima. Guadagni e tetti NON toccati.
Con 1:11,25 la coppia al manubrio a parita' di corrente e' 2,25 volte quella del 09/11 (1:5 diretto): i guadagni in A/grado
(KP, KD, KI, I_COUL0, KP_H...) andrebbero RIDIVISI per 2,25 (= --scala 0.444). NON APPLICATO: con l'encoder sulla 1:5 lo script
RIFIUTA finche' non si scrive --scala a mano (1 = guadagni del 09/11 com'erano, 0.444 = ridivisi): lo decidiamo con Daniele.
In piu', con l'encoder sulla 1:5: rifiuta se l'ultima posizione salvata non torna (sterzo_posizione.py, vedi il daemon SPI).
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
(finecorsa dell'epoca - 200 count, o limite_sw_* della calib) - oltre si puo' solo rientrare -, mai entro 60 count dai
finecorsa veri dell'epoca, |i_motor| > imax + 2 A, encoder vecchio > 100 ms, VESC muto, bici in movimento, stallo, timeout,
surriscaldamento (tieni: > 8 s cumulati sopra 20 A), Ctrl-C, SIGTERM, SIGHUP (SSH caduto).
Il VESC ha anche il suo timeout UART (app_conf timeout_msec, default 1000 ms): se il Pi muore, corrente 0.

07/12 (Daniele): encoder rimontato col VERSO INVERTITO (sale verso SX) e trasmissione nuova 1:18,75 (prima 1:5). Centro,
finecorsa, verso, segno del motore e count per giro elettrico NON sono piu' scritti qui: sterzo_calib.calib_bordo() li legge da
/data/steering_limits_asmile-001.json + ultima epoca di config/epoche_sterzo_001.json e RIFIUTA se mancano o non coincidono.
DA RIVEDERE CON DANIELE (non toccati): con 1:18,75 la coppia al manubrio a pari corrente e' ~3,75 volte quella di prima e la
velocita' a pari erpm ~1/3,75: guadagni KP/KD/KI/I_COUL0/KP_H in A per grado e tetti --imax (30/100 A) erano tarati con 1:5.

Uso:  python3 sterzo_fluido_001.py vai   --target RAW --vel 10 [--imax 30] [--dry-run]
      python3 sterzo_fluido_001.py tieni --imax 15 --durata 20
Log:  /data/logging/vesc/sterzo_fluido_<modo>_<ora>.csv
NON scrive nulla sul VESC (nessuna mcconf): usa solo SET_CURRENT e GET_VALUES_SELECTIVE.
"""
import argparse, json, math, os, signal, struct, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import serial
from vesc_return_to_center_duty import send_duty, send_current, pkt, crc16, UART, BAUD
from safety_001 import uart_libera
import sterzo_calib as SC

ENC = "/tmp/encoder_steer"; WHEEL = "/tmp/encoder_wheel"; CPR = 16384; DEG = 360.0 / CPR
CAL = "/data/steering_limits_asmile-001.json"
EPOCHE = None                   # None = config/epoche_sterzo_001.json del repo
MARGINE_SW = 200                # count (4.4 deg): limite software = finecorsa vero - questo (come 4500/8700 del 09/11), se la calib non ne ha
MARGINE_FC = 60                 # count (1.3 deg): mai piu' vicino di cosi' al finecorsa vero
COMM_GET_VALUES_SELECTIVE = 50  # fw 5.02 datatypes.h
MASK_I_MOTOR = 1 << 2           # avg motor current (float32 * 100)
# telemetria UART (fw 5.02 GET_VALUES_SELECTIVE): bit0 temp FET, bit1 temp motore (f16 x10), bit2 corrente motore,
# bit3 corrente BATTERIA (f32 x100), bit8 tensione batteria (f16 x10)
MASK_TEL = (1 << 0) | (1 << 1) | (1 << 2) | (1 << 3) | (1 << 4) | (1 << 5) | (1 << 6) | (1 << 7) | (1 << 8) | (1 << 13)
# + Id, Iq (f32 x100), duty (f16 x1000), ERPM (f32), tachimetro motore (int32): per vedere se il motore gira mentre il piantone e' fermo
TEL = {"t_fet": 0.0, "t_mot": 0.0, "i_batt": 0.0, "v_batt": 0.0, "id": 0.0, "iq": 0.0, "duty": 0.0, "erpm": 0.0, "tach": 0}
RER = 1.0                       # 09/12: giri encoder per giro manubrio dell'epoca (1 piantone, 2,25 sulla 1:5), messo da calib()
HZ = 400                        # comandi al secondo (2.5 ms) — Daniele 2026-11-09: "così è perfetto" a 400 Hz, 15 deg/s
VEL_MAX_DEG_S = 30.0
WRONG_COUNTS = 30           # 07/12: 10 count scattava alla partenza per l'assestamento della trasmissione nuova (0,66 gradi)

# --- guadagni (in unita' di MANUBRIO: deg, deg/s; corrente in A che spinge l'encoder in SU) ---
I_COUL0 = 6.5        # A, attrito in moto misurato 2026-11-09 (6-7 A), poi appreso in linea
KP = 3.0             # A/deg molla sul ritardo dal riferimento (vai)
KD = 0.6             # A/(deg/s) — sweep 2026-11-09: 0.5->16-18%, 0.6->12-15%, 0.75 verso SX martella e vibra. Non oltre 0.6 senza filtro velocita migliore
KI = 4.0             # A/(deg*s), integrale piccolo
I_INT_MAX = 3.0      # A
LAG_MAX = 2.5        # deg: il riferimento non scappa mai piu' di cosi' dal manubrio (anti-strappo)
A_MAX = 40.0         # deg/s^2 rampa del riferimento
JERK = 250.0         # deg/s^3: micro-rampa d'accelerazione in partenza (Daniele: "picchia un po' in partenza")
V_FF = 6.0           # deg/s: la spinta d'attrito entra gradualmente fino a questa velocita' di riferimento
I_DITH = 0.0         # A, dither +/- a 100 Hz solo quando dovrebbe muoversi ed e' fermo
V_FERMO = 1.5        # deg/s
# Ripple per giro elettrico (prova 16:58: velocita' 1.7-7.8 deg/s a 5 deg/s, picchi a 1-2 Hz = metà/quarto di giro
# elettrico; hall "significantly misaligned"). Tabella di compensazione per fase elettrica, imparata e salvata in /data.
# EREV (count per giro elettrico) dipende dal rapporto motore:piantone: viene dall'epoca (SC.passi_per_giro_elettrico), la
# tabella salvata vale solo per l'epoca in cui e' stata imparata (rimontaggio = fase diversa).
NB = 36; K_RIP = 0.03        # bin per giro elettrico; A per (deg/s) di errore per ciclo
RIP_MAX = 4.0                # A
RIP_FILE = "/data/sterzo_ripple_001.json"
try:                                    # 07/12: fattori per settore hall misurati dalle corse (vedi /data/sterzo_settori_hall.json)
    CORR_SETT = json.load(open("/data/sterzo_settori_hall.json"))
except (OSError, ValueError):
    CORR_SETT = None
COUL_MIN, COUL_MAX = 3.0, 12.0     # A: limiti dell'attrito appreso (scalati col rapporto, 07/12)
KP_H, KD_H, KI_H = 6.0, 0.30, 6.0   # tieni: 6 A/deg -> 30 A a 5 deg di spostamento
SGANCIO_H = 10.0     # deg: tieni, se spostato oltre -> mollo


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


def d_ruota(w, w0):
    """spostamento dell'encoder ruota in count (14 bit, con giro): None se illeggibile."""
    try:
        x = (int(w) - int(w0)) % 16384
        return min(x, 16384 - x)
    except (TypeError, ValueError):
        return None


def leggi_selettivo(ser, mask, n_atteso, t_max=0.012):
    """07/12 (dopo i colpi a +-25 A): GET_VALUES_SELECTIVE con controllo COMPLETO della risposta: si scartano i byte
    vecchi, si cerca l'inizio 0x02, lunghezza giusta, codice 50, maschera uguale a quella chiesta, CRC16 giusto e 0x03 finale.
    Una risposta in ritardo di un'altra domanda (era la causa delle velocita' finte a -212 gradi/s) viene SCARTATA: None."""
    try:
        ser.reset_input_buffer()
        ser.write(pkt(struct.pack(">BI", COMM_GET_VALUES_SELECTIVE, mask)))
        t_fine = time.monotonic() + t_max; buf = b""
        while time.monotonic() < t_fine:
            buf += ser.read(max(1, ser.in_waiting or 1))
            k = buf.find(b"\x02")
            if k < 0 or len(buf) < k + 2: continue
            n = buf[k + 1]
            if n != n_atteso: buf = buf[k + 1:]; continue
            if len(buf) < k + 2 + n + 3: continue
            pl = buf[k + 2:k + 2 + n]; crc = struct.unpack(">H", buf[k + 2 + n:k + 4 + n])[0]; fine = buf[k + 4 + n]
            if fine != 3 or crc16(pl) != crc or pl[0] != COMM_GET_VALUES_SELECTIVE or struct.unpack(">I", pl[1:5])[0] != mask:
                buf = buf[k + 1:]; continue
            return pl
        return None
    except (serial.SerialException, OSError, struct.error):
        return None


MASK_RPM = 1 << 7                # erpm (int32)


def q_rpm(ser):
    """07/12: giri del motore + passi hall (tach), risposta controllata: velocita' lato motore per smorzare e SETTORE hall
    (tach mod 6) per la compensazione dell'ondulazione. None se non valida."""
    pl = leggi_selettivo(ser, MASK_RPM | (1 << 13), 13)
    if pl is None: return None
    TEL["tach"] = struct.unpack(">i", pl[9:13])[0]
    return struct.unpack(">i", pl[5:9])[0] / 1.0


def q_imotor(ser):
    """GET_VALUES_SELECTIVE (risposta controllata): corrente motore (ritorno) + batteria, tensione, temperature in TEL."""
    pl = leggi_selettivo(ser, MASK_TEL, 37)
    if pl is None: return None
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


def calib():
    """calib di bordo validata (centro, dx/sx max, VERSO, rapporto): rifiuto se manca qualcosa.
    09/12: mette DEG = gradi di MANUBRIO per count (encoder sulla 1:5: /2,25), RER e il file della sorgente dell'angolo."""
    global DEG, RER, ENC
    try:
        cal = SC.calib_bordo("asmile-001", path=CAL, epoche_path=EPOCHE)
    except SC.CalibSterzoErrore as e:
        sys.exit(f"calib sterzo: {e}")
    RER = SC.rapporto_encoder(cal); ENC = SC.sorgente(cal)["file"] or ENC
    DEG = 360.0 / CPR / RER         # RER 1: identico a prima (360/16384, non lo 0,02197 arrotondato dell'epoca)
    return cal


def cnt(n):
    """soglia scritta in count del piantone -> count dell'encoder dell'epoca, stesso angolo di manubrio (identica con RER 1)."""
    return n if RER == 1.0 else int(round(n * RER))


def limiti(cal=None):
    """(centro, lo_sw, hi_sw, lo_vero+margine, hi_vero-margine) in raw srotolati; lo/hi sono il lato BASSO/ALTO dell'encoder
    (con il verso invertito del 07/12 il lato basso e' la DESTRA). Tutto dalla calib dell'epoca, niente numeri fissi."""
    cal = cal or calib()
    c = cal["encoder_center_raw"]
    sw = SC.limiti_raw(cal, cnt(MARGINE_SW)); fc = SC.limiti_raw(cal, cnt(MARGINE_FC))
    lo, hi = sw["lo"], sw["hi"]
    v = SC.verso(cal)
    for k, lato in (("limite_sw_dx_raw", "dx"), ("limite_sw_sx_raw", "sx")):    # limiti piu' stretti dalla calib, mai piu' larghi
        if isinstance(cal.get(k), (int, float)):
            q = SC.srotola(int(cal[k]), cal)
            if (lato == "dx") == (v > 0): hi = min(hi, q)
            else: lo = max(lo, q)
    return c, lo, hi, fc["lo"], fc["hi"]


def target_lato(lato, cal, lo, hi):
    """limite software dalla parte 'sx'/'dx': con l'encoder che sale verso DX e' hi per dx, con il verso invertito e' lo."""
    return hi if SC.lato_raw(lato, cal) > 0 else lo


def main(argv=None):
    global KI, I_INT_MAX, I_COUL0, KP_H, KD_H, KI_H, COUL_MIN, COUL_MAX, A_MAX, JERK, LAG_MAX, V_FF, V_FERMO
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
    ap.add_argument("--ab", type=float, nargs=2, default=(0.35, 0.05), help="filtro velocita' alfa beta")
    ap.add_argument("--sign", type=int, default=None, choices=(-1, 1),
                    help="segno corrente VESC per far SALIRE l'encoder: lo da' l'epoca (verso encoder + motore); se lo scrivi deve coincidere")
    ap.add_argument("--come-prima", action="store_true", help="motore comandato come il 03/12, manubrio rapporto/5 volte piu' lento (07/12)")
    ap.add_argument("--coul-su", type=float, default=None, help="A: attrito di partenza quando l'encoder SALE (07/12)")
    ap.add_argument("--coul-giu", type=float, default=None, help="A: attrito di partenza quando l'encoder SCENDE (07/12)")
    ap.add_argument("--k-rip", type=float, default=0.003, help="A per (grado/s) di errore, apprendimento della compensazione per settore hall")
    ap.add_argument("--fusione", type=float, default=0.0, help="s: filtro complementare encoder manubrio + giri motore (0 = solo motore)")
    ap.add_argument("--anelli", action="store_true", help="doppio anello: posizione fuori, velocita' motore dentro (07/12; usa --vmot)")
    ap.add_argument("--kx", type=float, default=2.5, help="anelli: (gradi/s) per grado di ritardo, anello esterno")
    ap.add_argument("--kv", type=float, default=0.3, help="anelli: A per (grado/s) di errore di velocita', anello interno")
    ap.add_argument("--kiw", type=float, default=1.0, help="anelli: integrale dell'errore di velocita' (A per grado)")
    ap.add_argument("--iw-max", type=float, default=3.0, help="anelli: tetto dell'integrale (A)")
    ap.add_argument("--slew", type=float, default=0.0, help="A per ciclo: variazione massima della corrente (0 = libera)")
    ap.add_argument("--vmot-alfa", type=float, default=0.4, help="filtro della velocita' motore (1 = nessun filtro)")
    ap.add_argument("--vmot", action="store_true", help="smorza con la velocita' del motore dalla VESC invece che dall'encoder (07/12)")
    ap.add_argument("--scala", type=float, default=None, help="scala dei guadagni in A (default 5/rapporto dell'epoca, 07/12)")
    ap.add_argument("--toll-ruota", type=int, default=300, help="count encoder ruota oltre cui la bici e' in movimento (07/12)")
    ap.add_argument("--da-finecorsa", action="store_true", help="vai: parte anche appoggiato al finecorsa, solo per rientrare (07/12)")
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args(argv)
    imax = a.imax if a.imax is not None else (30.0 if a.modo == "vai" else 15.0)
    vmax_ok, vel_stop = (35, 45.0) if a.prova_veloce else (20, VEL_MAX_DEG_S)
    if not 0 < a.vel <= vmax_ok: sys.exit(f"--vel in (0, {vmax_ok}] deg/s")
    if not 0 < imax <= 100: sys.exit("--imax in (0, 100] A")  # 100 A: Daniele 2026-11-10 (prova resistenza, prima 45)
    if not 0 < a.durata <= 60: sys.exit("--durata in (0, 60] s")
    if not 0 <= a.dither <= 3: sys.exit("--dither in [0, 3] A")
    cal = calib()
    c, lo, hi, hard_lo, hard_hi = limiti(cal)
    s_su = SC.segno_su(cal)
    if a.sign is not None and a.sign != s_su:
        sys.exit(f"--sign {a.sign:+d} contro l'epoca {cal['epoca']} (encoder sale verso {cal['encoder_pos_increases_to']}: "
                 f"per salire serve {s_su:+d}): rifiuto")
    a.sign = s_su
    EREV = SC.passi_per_giro_elettrico(cal)
    if RER != 1.0:
        # 09/12: encoder sulla 1:5. Guadagni in A/grado: decide Daniele (vedi NOTA in testa), nessun default automatico.
        if a.scala is None and not a.come_prima:
            sys.exit(f"epoca {cal['epoca']} (1:{cal['rapporto_motore_piantone']:g}, encoder x{RER:g}): scrivi --scala a mano, deciso con "
                     f"Daniele: 1 = guadagni del 09/11 com'erano (coppia al manubrio x2,25), {5.0 / float(cal['rapporto_motore_piantone']):.3f} = "
                     f"ridivisi per 2,25. Rifiuto")
        import sterzo_posizione as SP
        ok_p, why_p = SP.via_libera(cal)
        if not ok_p: sys.exit(f"posizione sterzo: {why_p}")

    ok, why = uart_libera(UART)
    if not ok: sys.exit(f"UART non libera: {why}")
    w0, fresh = wheel()
    if not fresh: sys.exit("encoder ruota assente/vecchio: rifiuto")
    time.sleep(0.5)
    dw0 = d_ruota(wheel()[0], w0)
    if dw0 is None or dw0 > a.toll_ruota: sys.exit(f"bici in movimento: rifiuto (ruota {dw0} count in 0,5 s)")   # 07/12: tolleranza per l'assestamento dopo una sterzata
    p0, mt0 = rd_enc()
    if p0 is None: sys.exit("encoder sterzo vecchio")
    # 07/12 (Daniele: "portalo in centro forza!"): --da-finecorsa permette di PARTIRE appoggiati a un finecorsa solo per
    # rientrare verso il centro; se l'encoder si sposta verso il fermo oltre la partenza (+5 count) -> STOP subito.
    fuori = not hard_lo <= p0 <= hard_hi
    if fuori and not (a.da_finecorsa and a.modo == "vai"):
        sys.exit(f"pos {p0} troppo vicina al finecorsa vero [{hard_lo},{hard_hi}]: muovere a mano (o --da-finecorsa per rientrare)")

    if a.modo == "vai":
        tgt = c if a.target is None else a.target
        kp = KP if a.kp is None else a.kp
    else:
        tgt = p0 if a.target is None else a.target
        kp = KP_H if a.kp is None else a.kp
        if abs(tgt - p0) * DEG > 1.0: sys.exit("tieni: target a piu' di 1 deg dalla posizione attuale: usa prima 'vai'")
    # 07/12 (Daniele: "deve fare uguale a prima senza il pilota, cambia le impostazioni che portano a far girare bene lo script
    # che andava prima"): i guadagni in A erano tarati con 1:5. Con la cinghia nuova (1:18,75) la stessa corrente da' 3,75 volte
    # la coppia al manubrio: guadagni e spinte in A si scalano di 5/rapporto, cosi' al manubrio torna lo stesso comportamento.
    # Il tetto di corrente (--imax) resta quello di prima.
    # 07/12 sera (Daniele: "il motore non e' cambiato e neanche la prima riduzione, c'e' solo uno stadio 3,75 in piu': lo script
    # di prima puro deve andare, solo 3,75 volte piu' lento"): COME PRIMA = il motore vede esattamente lo stesso comando del
    # 03/12. Si lavora in "gradi equivalenti 1:5": 1 grado di manubrio oggi = q gradi di prima (q = rapporto/5 = 3,75).
    # Correnti e tetti identici; guadagni per grado x q; velocita', accelerazioni, ritardo e soglie in gradi / q.
    q = float(cal["rapporto_motore_piantone"]) / 5.0 if a.come_prima else 1.0
    if a.come_prima:
        kp *= q; a.kd *= q; KI *= q; KP_H *= q; KD_H *= q; KI_H *= q
        a.vel /= q; A_MAX /= q; JERK /= q; LAG_MAX /= q; V_FF /= q; V_FERMO /= q
        vel_stop /= q                                  # come prima: stop a 30 gradi/s di prima = 8 di oggi
        print(f"COME PRIMA (q={q:g}): motore come il 03/12, manubrio {q:g} volte piu' lento: vel {a.vel:.2f} deg/s, kp {kp:.2f} A/deg, kd {a.kd:.3f}")
    scala = a.scala if a.scala is not None else (1.0 if a.come_prima else 5.0 / float(cal["rapporto_motore_piantone"]))
    if not 0.1 <= scala <= 1.0: sys.exit("--scala in [0.1, 1]")
    kp *= scala; a.kd *= scala; KI *= scala; I_INT_MAX *= scala; I_COUL0 *= scala; KP_H *= scala; KD_H *= scala; KI_H *= scala
    COUL_MIN, COUL_MAX = 3.0 * scala, 12.0 * scala
    print(f"scala guadagni {scala:.3f} (rapporto 1:{cal['rapporto_motore_piantone']:g}): kp {kp:.2f} A/deg kd {a.kd:.3f} I_coul0 {I_COUL0:.2f} A")
    if not 0 < kp <= 10: sys.exit("--kp in (0, 10] A/deg")

    if not lo <= tgt <= hi: sys.exit(f"target {tgt} fuori da [{lo},{hi}]")
    e0 = tgt - p0
    d = 1 if e0 > 0 else -1
    print(f"epoca {cal['epoca']}: centro {c}, limiti sw [{lo},{hi}], finecorsa-margine [{hard_lo},{hard_hi}], encoder sale verso "
          f"{cal['encoder_pos_increases_to']}, segno corrente per salire {a.sign:+d}, rapporto 1:{cal['rapporto_motore_piantone']:g}")
    print(f"modo={a.modo} pos={p0} ({SC.gradi(p0, cal):+.1f} deg, + = destra) target={tgt} errore={e0 * DEG:+.1f} deg "
          f"vel={a.vel} deg/s imax={imax} A kp={kp} A/deg dither={a.dither} A")
    if a.modo == "vai":
        print("verso atteso: encoder deve " + ("SALIRE" if d > 0 else "SCENDERE") + f" (manubrio verso {SC.nome_lato(d, cal)})")
        if abs(e0) < cnt(15): print("gia' al target"); return
    if a.dry_run: print("dry-run: nessun comando"); return

    os.makedirs("/data/logging/vesc", exist_ok=True)
    log = open(time.strftime(f"/data/logging/vesc/sterzo_fluido_{a.modo}_%Y%m%d_%H%M%S{a.tag}.csv"), "w")
    log.write("t,pos,lag_deg,v_est,v_ref,sp_deg,i_cmd,i_motor,i_coul,i_int,i_batt,v_batt,t_fet,t_mot,id,iq,duty,erpm,tach\n")
    ser = serial.Serial(UART, BAUD, timeout=0.01)

    def stop():
        # 07/12: una volta lo zero di fine non e' arrivato e il manubrio ha continuato a muoversi -> zero ripetuto per 0,2 s
        # e controllo che la corrente misurata scenda sotto 1 A (altrimenti si insiste fino a 1 s)
        for _ in range(20):
            for f in (send_current, send_duty):
                try: f(ser, 0)
                except Exception: pass
            time.sleep(0.01)
        t_fine = time.monotonic() + 1.0
        while time.monotonic() < t_fine:
            im = q_imotor(ser)
            if im is not None and abs(im) < 1.0: break
            try: send_current(ser, 0)
            except Exception: pass
            time.sleep(0.02)

    def _kill(*_): raise KeyboardInterrupt
    signal.signal(signal.SIGTERM, _kill); signal.signal(signal.SIGHUP, _kill)

    ab = AlfaBeta(p0, mt0, a.ab[0], a.ab[1]); last_mt = mt0
    hist = [(time.monotonic(), p0)]
    # 07/12: attrito misurato diverso nei due versi (rampa lenta: verso SX 0,6 A, verso DX 2,0 A con 1:18,75): spinta di
    # partenza per verso, se data; poi si impara in linea come prima
    i_coul0 = (a.coul_su if d > 0 else a.coul_giu) if (a.coul_su and a.coul_giu) else I_COUL0
    sp = p0 * DEG; v_ref = 0.0; acc = 0.0; i_int = 0.0; i_coul = i_coul0; i_cmd = 0.0; i_mot = 0.0
    k = 0; t0 = t_prev = time.monotonic(); reason = None; t_stallo = None; t_caldo = 0.0; q_fail = 0
    tgt_deg = tgt * DEG
    try: rip = json.load(open(RIP_FILE))
    except (OSError, ValueError): rip = {}
    if rip.get("epoca") != cal["epoca"]:                 # tabella di un'altra epoca (fase elettrica diversa): si riparte da zero
        rip = {"epoca": cal["epoca"], "+1": [0.0] * NB, "-1": [0.0] * NB}
    kd_ = "+1" if d > 0 else "-1"
    rt = rip.get(kd_, [0.0] * NB) if a.modo == "vai" else [0.0] * NB
    t_arr = None
    erpm_deg = SC.erpm_per_deg_s(cal); v_mot = None; i_prev = 0.0; i_w = 0.0; lp_enc = lp_mot = None
    try:
        while True:
            tc = time.monotonic()
            dt = min(tc - t_prev, 0.02); t_prev = tc
            p, mt = rd_enc()
            if p is None: reason = "encoder vecchio"; break
            if mt != last_mt: ab.update(p, mt); last_mt = mt
            v = ab.v
            if a.vmot:                                     # 07/12: smorzo sulla velocita' del MOTORE (gioco della cinghia fuori dal loop)
                er = q_rpm(ser)
                if er is not None:
                    TEL["erpm"] = er
                    v_m = er * a.sign / erpm_deg                       # deg/s di encoder (stesso verso di lag/v_ref)
                    if CORR_SETT:                                  # 07/12: correzione per settore hall (ampiezze diverse)
                        v_m *= CORR_SETT["su" if d > 0 else "giu"][int(TEL["tach"]) % 6]
                    if abs(v_m) > max(3 * a.vel, 30.0): v_m = None             # 07/12: valore impossibile -> scartato
                    if v_m is not None:
                        v_mot = v_m if v_mot is None else (1 - a.vmot_alfa) * v_mot + a.vmot_alfa * v_m
                if v_mot is not None:
                    if a.fusione > 0:
                        # 07/12 (Daniele: "prova con la 2", controllo fine dall'encoder): FILTRO COMPLEMENTARE. L'encoder del
                        # manubrio (0,022 gradi, preciso ma dietro alla cinghia) da' la velocita' "lenta" giusta; i giri del motore
                        # (hall, 0,46 gradi per passo ma subito, senza gioco) danno solo le variazioni rapide.
                        g = min(1.0, dt / a.fusione)
                        lp_enc = ab.v if lp_enc is None else lp_enc + g * (ab.v - lp_enc)
                        lp_mot = v_mot if lp_mot is None else lp_mot + g * (v_mot - lp_mot)
                        v = lp_enc + (v_mot - lp_mot)
                    else:
                        v = v_mot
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
                sp = x + max(min(sp - x, LAG_MAX), -LAG_MAX)              # mai piu' di LAG_MAX dal manubrio
                lag = sp - x
                moving = abs(v) > V_FERMO
                if moving and abs(v - v_ref) < 3 and v * d > 0:           # apprendo l'attrito in moto
                    i_coul = min(max(0.99 * i_coul + 0.01 * abs(i_cmd - kp * lag - i_int), COUL_MIN), COUL_MAX)
                ff = d * i_coul * min(1.0, abs(v_ref) / V_FF) if abs(v_ref) > 0.1 else 0.0
                # manubrio trattenuto (ritardo al massimo): la spinta sale fino al tetto imax a 25 A/s, cosi' si usano
                # davvero i 45 A (prova 17:52: si fermava a ~29 A = somma dei termini, mai al tetto). Libero: integrale piccolo.
                if abs(lag) >= 0.9 * LAG_MAX:
                    i_int = max(min(i_int + 25.0 * dt * (1 if lag > 0 else -1), imax), -imax)
                else:
                    i_int = max(min(i_int + KI * lag * dt, max(I_INT_MAX, abs(i_int) - 50.0 * dt)), -max(I_INT_MAX, abs(i_int) - 50.0 * dt))
                dith = (a.dither if k % 2 else -a.dither) if (not moving and abs(v_ref) > 0.1) else 0.0
                b = int((p % EREV) / EREV * NB) % NB
                if moving and abs(v_ref) > 0.1 and v * d > 0:         # imparo il ripple della fase elettrica
                    rt[b] = rt[b] if not a.rip else max(min(rt[b] + K_RIP * (v_ref - v) * d, RIP_MAX), -RIP_MAX)
                i_cmd = ff + kp * lag + a.kd * (v_ref - v) + i_int + dith + (d * rt[b] if (abs(v_ref) > 0.1 and a.rip) else 0.0)
                if a.anelli:
                    # 07/12 DOPPIO ANELLO (Daniele "fai sto doppio anello!"): FUORI la posizione del manubrio (encoder, preciso
                    # ma dietro alla trasmissione) da' la velocita' voluta; DENTRO la velocita' del MOTORE (VESC, prima del
                    # gioco) la insegue. Attrito in avanti col verso della velocita' voluta (misurato per verso). Niente
                    # rampa da 25 A/s del ritardo: era quella a dare gli strappi quando il manubrio restava indietro.
                    w_cmd = v_ref + a.kx * lag
                    w_cmd = max(min(w_cmd, a.vel + 10.0), -(a.vel + 10.0))
                    e_w = w_cmd - v
                    i_w = max(min(i_w + a.kiw * e_w * dt, a.iw_max), -a.iw_max)
                    s_w = 1.0 if w_cmd > 0.3 else (-1.0 if w_cmd < -0.3 else 0.0)
                    ff_w = s_w * (a.coul_su if s_w > 0 else a.coul_giu) if (a.coul_su and a.coul_giu) else s_w * i_coul
                    i_cmd = ff_w * min(1.0, abs(w_cmd) / 2.0) + a.kv * e_w + i_w
                    if a.rip and abs(v_ref) > 0.1:
                        # 07/12: 56-78% della variazione rimasta segue la FASE ELETTRICA del motore (ondulazione di coppia degli
                        # hall): compensazione per fase, imparata con la velocita' dell'ENCODER (precisa) e salvata per verso
                        e_enc = (v_ref - ab.v) * d
                        bs = int(TEL["tach"]) % 6                      # settore hall = fase vera del motore
                        if abs(ab.v) > V_FERMO and ab.v * d > 0:
                            rt[bs] = max(min(rt[bs] + a.k_rip * e_enc, RIP_MAX), -RIP_MAX)
                        i_cmd += d * rt[bs]
                cap = imax
            else:
                lag = tgt_deg - x
                i_int = max(min(i_int + KI_H * lag * dt, I_INT_MAX), -I_INT_MAX)
                i_cmd = kp * lag - KD_H * v + i_int
                cap = imax * min(1.0, (tc - t0) / 1.0)                    # soft-start 1 s
            i_cmd = max(min(i_cmd, cap), -cap)
            if a.slew:                                      # 07/12: corrente senza scalini (meno vibrazione)
                i_cmd = max(min(i_cmd, i_prev + a.slew), i_prev - a.slew)
            i_prev = i_cmd
            send_current(ser, a.sign * i_cmd)
            k += 1

            if k % max(5, int(a.hz / 40)) == 1:                                                # telemetria 40 Hz
                im = q_imotor(ser)
                if im is None:
                    q_fail += 1
                    if q_fail >= 3: reason = "VESC muto"; break
                else:
                    q_fail = 0; i_mot = im
            log.write(f"{tc - t0:.4f},{p},{lag:.3f},{v:.2f},{v_ref:.2f},{sp:.3f},{i_cmd:.2f},{i_mot:.2f},{i_coul:.2f},{i_int:.2f},{TEL['i_batt']:.2f},{TEL['v_batt']:.1f},{TEL['t_fet']:.1f},{TEL['t_mot']:.1f},{TEL['id']:.2f},{TEL['iq']:.2f},{TEL['duty']:.3f},{TEL['erpm']:.0f},{TEL['tach']}\n")

            # ---------------- sicurezze ----------------
            if a.modo == "vai" and (p - p0) * d <= -cnt(WRONG_COUNTS): reason = f"VERSO SBAGLIATO: encoder {p - p0:+d} count"; break
            if abs(rate_safe) > vel_stop: reason = f"troppo veloce {rate_safe:+.0f} deg/s"; break
            if not hard_lo <= p <= hard_hi:
                verso_fermo = (p > p0 + cnt(5)) if p0 > hard_hi else (p < p0 - cnt(5)) if p0 < hard_lo else True
                if not fuori or verso_fermo: reason = f"vicino al finecorsa vero: {p}"; break
            if (p < lo and i_cmd < 0) or (p > hi and i_cmd > 0): reason = f"limite software {p} (spinta verso l'esterno)"; break
            if abs(i_mot) > imax + 2.0: reason = f"corrente {i_mot:.1f} A"; break
            if TEL["t_fet"] > 75 or TEL["t_mot"] > 80: reason = f"CALDO fet {TEL['t_fet']:.0f} C motore {TEL['t_mot']:.0f} C"; break
            # 07/12: con lo sterzo Ackermann la ruota gira un poco sul perno mentre si sterza: l'encoder ruota cambia di
            # qualche count anche a bici ferma. Bici in movimento = spostamento > TOLL_RUOTA count (~3 cm), non "diverso".
            if k % 20 == 0:
                dw = d_ruota(wheel()[0], w0)
                if dw is None or dw > a.toll_ruota: reason = f"bici in movimento (ruota {dw} count)"; break
            if a.modo == "vai":
                if tc - t0 > 25: reason = "timeout 25 s"; break
                # ARRIVO: riferimento al centro -> entro 1 deg e fermo, oppure 0.8 s dopo: corrente a ZERO (Daniele)
                if abs(v_ref) < 0.1 and sp == tgt_deg: t_arr = t_arr or tc
                if t_arr and ((abs(tgt - p) < cnt(46) and abs(v) < V_FERMO) or tc - t_arr > 0.8):
                    print(f"ARRIVATO pos={p} err={(tgt - p) * DEG:+.2f} deg in {tc - t0:.1f} s: corrente rilasciata"); break
                if (tgt - p) * d < -cnt(20): print(f"superato di {(p - tgt) * d * DEG:.2f} deg: mollo"); break
                stuck = abs(v) < V_FERMO and abs(i_cmd) >= 0.95 * cap          # stallo solo AL TETTO di corrente
                t_stallo = (t_stallo or tc) if stuck else None
                if t_stallo and tc - t_stallo > 1.5: reason = f"STALLO a {i_cmd:.1f} A"; break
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
        print(f"fine: pos={rd_enc()[0]} i_cmd_finale={i_cmd:.2f} A i_coul_appreso={i_coul:.2f} A cicli={k} "
              f"({k / max(time.monotonic() - t0, 1e-3):.0f} Hz)")


if __name__ == "__main__":
    main()
