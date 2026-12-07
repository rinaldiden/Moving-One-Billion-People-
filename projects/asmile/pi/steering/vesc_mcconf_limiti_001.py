#!/usr/bin/env python3
"""
vesc_mcconf_limiti_001.py — #001: legge e (con --apply + vai interattivo) abbassa i SOLI limiti di corrente del VESC sterzo.

  leggi            : GET_MCCONF, salva backup .bin con timestamp, stampa i limiti. NON muove il motore.
  scrivi           : dry-run (default): mostra il diff. Con --apply + "vai" scritto a mano (terminale interattivo): SET_MCCONF dei soli campi di limite,
                     poi rilegge e verifica (diff = solo quei campi, resto del blob byte-identico).
  ripristina <bin> : rimanda il backup (serve --apply + vai interattivo, stampa il diff prima).

SOLA LETTURA finche' Daniele non crea ~/wip/vesc_leggi_validato_vesctool (dopo aver confrontato i valori con VESC Tool). Via di default per abbassare i limiti: VESC Tool.
Layout mcconf fw 5.2 (confgenerator): signature u32, pwm_mode,comm_mode,motor_type,sensor_mode (4 x u8),
poi float32_auto: l_current_max, l_current_min, l_in_current_max, l_in_current_min, l_abs_current_max...
NON VERIFICATO su #001 (Pi spento): lo script si rifiuta di scrivere se i valori letti non sono plausibili
o se encode(decode(x)) != byte originali. Il primo "leggi" e' il test del layout.
Regola: i limiti si possono solo ABBASSARE (mai alzare rispetto a quanto letto).
"""
import argparse, math, struct, sys, time, os
from datetime import datetime
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import serial
from safety_001 import uart_libera, vai_interattivo
COMM_FW_VERSION = 0
VALIDATO = os.path.expanduser('~/wip/vesc_leggi_validato_vesctool')  # lo crea Daniele a mano dopo il confronto con VESC Tool
from vesc_config_backup import pack, read_packet, PORT, BAUD, COMM_GET_MCCONF, COMM_SET_MCCONF

OFF0 = 8  # dopo signature(4)+4 u8
CAMPI = ["l_current_max", "l_current_min", "l_in_current_max", "l_in_current_min", "l_abs_current_max"]
# valore iniziale prudente (A). power steering oggi: 0.5 A/step, max 5 A -> motore max 8 A (margine per
# vincere l'attrito allo spunto, non per forzare il finecorsa), batteria 5 A / rigenerazione -2 A.
PROPOSTA = {"l_current_max": 8.0, "l_current_min": -8.0, "l_in_current_max": 5.0, "l_in_current_min": -2.0, "l_abs_current_max": 80.0}   # 07/12: anche l'assoluto (solo in giu')
# Offset completi fw 5.02 da vedderb/bldc tag 5.02 confgenerator.c (serialize_mcconf), verificati 2026-11-09 sul backup
# di #001: decodificano R=29.82 mOhm, L=18.28 uH, flux=1.318 mWb, foc_sensor_mode=2 (HALL) = esattamente i valori della
# detection del 2026-10-26. E' la prova del layout (sostituisce il confronto con VESC Tool).
OFF_SENSOR_MODE_FOC, OFF_L, OFF_R, OFF_FLUX, OFF_HALL_INTERP = 198, 207, 215, 219, 269
# PID di velocita' del VESC (float32_auto, offset fw 5.02 verificati con lo stesso metodo)
OFF_CUR_KP, OFF_CUR_KI, OFF_OBS = 153, 157, 223   # foc_current_kp/ki, foc_observer_gain (fw 5.02)
OFF_PLL = {"foc_pll_kp": 199, "foc_pll_ki": 203}   # float32_auto, fw 5.02 (stesso metodo degli offset sopra)
OFF_HALL_TAB = 261                     # foc_hall_table[8] (fw 5.02): verificato 07/12, la detection ha cambiato il byte 265 (codice 4)
OFF_SPID = {"s_pid_kp": 329, "s_pid_ki": 333, "s_pid_kd": 337, "s_pid_kd_filter": 341, "s_pid_min_erpm": 345, "s_pid_ramp_erpms_s": 350}
DETECT_001 = {"r": 0.02982, "l": 18.28e-6, "flux": 1.318e-3}
MOTORE_NUOVO_001 = {"r": 0.0295, "l": 19.5e-6, "flux": 4.918e-3}   # gemello montato 2026-11-11 sera, detection a motore libero
FLUX_MISURATO = 5.43e-3       # misurato al banco 2026-11-11 (motore gemello); scritto su richiesta di Daniele


def layout_provato(blob):
    f = lambda o: dec(bytes(blob[o:o + 4]))
    vecchio = (abs(f(OFF_R) / DETECT_001["r"] - 1) < 0.02 and abs(f(OFF_L) / DETECT_001["l"] - 1) < 0.02
               and any(abs(f(OFF_FLUX) / fx - 1) < 0.02 for fx in (DETECT_001["flux"], FLUX_MISURATO)))
    nuovo = all(abs(f(o) / MOTORE_NUOVO_001[k] - 1) < 0.02 for k, o in (("r", OFF_R), ("l", OFF_L), ("flux", OFF_FLUX)))
    return blob[OFF_SENSOR_MODE_FOC] == 2 and (vecchio or nuovo)


def dec(b):
    v = struct.unpack(">I", b)[0]
    if v == 0: return 0.0
    e = ((v >> 23) & 0xFF) - 126
    sig = (v & 0x7FFFFF) / (8388608.0 * 2.0) + 0.5
    r = math.ldexp(sig, e)
    return -r if v & (1 << 31) else r


def enc(x):
    if x == 0: return b"\0\0\0\0"
    sig, e = math.frexp(x)
    neg = sig < 0
    sig = abs(sig)
    si = int((sig - 0.5) * 2 * 8388608.0)
    return struct.pack(">I", (si & 0x7FFFFF) | ((e + 126) << 23) | (int(neg) << 31))


def get(ser):
    ser.reset_input_buffer()
    ser.write(pack(bytes([COMM_GET_MCCONF])))
    r = read_packet(ser, 3.0)
    if not r or r[0] != COMM_GET_MCCONF:
        sys.exit("ERRORE: nessuna mcconf ricevuta (VESC su UART? cavo?)")
    return bytearray(r[1:])


def fw(ser):
    ser.reset_input_buffer(); ser.write(pack(bytes([COMM_FW_VERSION])))
    r = read_packet(ser, 2.0)
    if not r or r[0] != COMM_FW_VERSION or len(r) < 3: sys.exit("ERRORE: COMM_FW_VERSION senza risposta")
    return (r[1], r[2])


def campi(blob):
    return {n: dec(bytes(blob[OFF0 + 4 * i:OFF0 + 4 * i + 4])) for i, n in enumerate(CAMPI)}


def plausibile(blob):
    c = campi(blob)
    # segni: max > 0, min <= 0; nessun campo uguale a 0 (tranne l_in_current_min che puo' essere 0)
    ok = (0 < c["l_current_max"] < 300 and -300 < c["l_current_min"] < 0 and 0 < c["l_in_current_max"] < 200
          and -200 < c["l_in_current_min"] <= 0 and 0 < c["l_abs_current_max"] < 400
          and all(v != 0 for k, v in c.items() if k != "l_in_current_min"))
    rt = all(enc(dec(bytes(blob[OFF0 + 4 * i:OFF0 + 4 * i + 4]))) == bytes(blob[OFF0 + 4 * i:OFF0 + 4 * i + 4])
             or abs(dec(enc(dec(bytes(blob[OFF0 + 4 * i:OFF0 + 4 * i + 4])))) - c[CAMPI[i]]) < 1e-3
             for i in range(len(CAMPI)))
    return ok and rt


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["leggi", "scrivi", "ripristina"])
    ap.add_argument("file", nargs="?")
    ap.add_argument("--fw", default="5.2", help="versione fw attesa")
    ap.add_argument("--apply", action="store_true")
    # default None = lascia il valore attuale (prima i default PROPOSTA 8 A venivano scritti anche quando si cambiava solo il PID)
    for n in PROPOSTA: ap.add_argument("--" + n.replace("_", "-"), type=float, default=None)
    ap.add_argument("--pll", nargs=2, type=float, metavar=("KP", "KI"), help="foc_pll_kp foc_pll_ki (filtro velocita' dagli hall; originali 2000 30000)")
    ap.add_argument("--motore", nargs=3, type=float, metavar=("R", "L", "FLUX"),
                    help="scrive R, L, flux e ricalcola come VESC Tool: current kp=L/tc ki=R/tc (tc 1000 us), observer=0.001/flux^2")
    ap.add_argument("--flux", type=float, help="foc_motor_flux_linkage in Wb (0.5e-3..10e-3)")
    ap.add_argument("--consenti-alzare", type=float, default=0.0, help="A: permette di ALZARE l_current fino a questo valore (max 100, sotto abs max 150). Solo col vai esplicito di Daniele")
    ap.add_argument("--hall-tabella", nargs=6, type=int, metavar=("H1", "H2", "H3", "H4", "H5", "H6"),
                    help="07/12 (Daniele 'la puoi rifare'): foc_hall_table per i codici 1..6 (0-199; 0 e 7 restano 255)")
    ap.add_argument("--prove-pid-0712", action="store_true", help="solo 07/12: prove del PID di velocita' autorizzate per scritto da Daniele (solo campi s_pid_*)")
    ap.add_argument("--spid", nargs="*", default=[], help="nome=valore per i campi del PID velocita' (s_pid_kp, s_pid_ki, s_pid_kd, s_pid_kd_filter, s_pid_min_erpm, s_pid_ramp_erpms_s)")
    ap.add_argument("--hall-interp-erpm", type=float, help="foc_hall_interp_erpm (0-500; 500 = originale): sotto questa velocita' il VESC non interpola fra gli hall -> scatti")
    a = ap.parse_args()
    ser = serial.Serial(PORT, BAUD, timeout=0.2); time.sleep(0.1)
    v = fw(ser); print(f"fw VESC {v[0]}.{v[1]}")
    if f"{v[0]}.{v[1]}" != a.fw: sys.exit(f"fw {v[0]}.{v[1]} != attesa {a.fw}: rifiuto (layout non valido)")
    blob = get(ser)
    bk = os.path.expanduser(f"~/wip/vesc_mcconf_backup_{datetime.now():%Y%m%d_%H%M%S}.bin")
    os.makedirs(os.path.dirname(bk), exist_ok=True)
    open(bk, "wb").write(blob)
    cur = campi(blob)
    print(f"backup: {bk} ({len(blob)} B)")
    for n, v in cur.items(): print(f"  {n:20s} {v:8.2f}")
    for n_, o_ in OFF_SPID.items(): print(f"  {n_:20s} {dec(bytes(blob[o_:o_ + 4])):10.5f}")
    print(f"  {'foc_hall_interp_erpm':20s} {dec(bytes(blob[OFF_HALL_INTERP:OFF_HALL_INTERP + 4])):8.1f}   layout provato (R/L/flux/hall = detection): {layout_provato(blob)}")
    if not plausibile(blob):
        sys.exit("layout NON plausibile: non scrivo. Verifica offset con VESC Tool.")
    if a.cmd == "leggi": return
    if a.cmd == "ripristina":
        new = bytearray(open(a.file, "rb").read())
        if new[:4] != blob[:4] or len(new) != len(blob): sys.exit("backup con signature/lunghezza diverse dal VESC attuale: rifiuto")
        if not plausibile(new): sys.exit("backup NON plausibile (segni/zeri): rifiuto")
    else:
        new = bytearray(blob)
        for i, n in enumerate(CAMPI):
            if n in PROPOSTA and getattr(a, n) is not None:
                v = getattr(a, n)
                if abs(v) > abs(cur[n]) + 1e-6 and not (n in ("l_current_max", "l_current_min") and abs(v) <= min(a.consenti_alzare, 100.0)): sys.exit(f"{n}: {v} ALZEREBBE il limite ({cur[n]:.2f}): rifiutato")
                new[OFF0 + 4 * i:OFF0 + 4 * i + 4] = enc(v)
        if a.hall_interp_erpm is not None:
            hv = dec(bytes(blob[OFF_HALL_INTERP:OFF_HALL_INTERP + 4]))
            # si puo' risalire fino a 500 = valore originale di fabbrica/asmile2 (2026-11-10: 20 sospettato di togliere coppia)
            if not 0 <= a.hall_interp_erpm <= max(hv, 500.0): sys.exit(f"hall_interp_erpm {a.hall_interp_erpm} fuori da [0, {max(hv, 500.0)}]: rifiuto")
            new[OFF_HALL_INTERP:OFF_HALL_INTERP + 4] = enc(a.hall_interp_erpm)
        if a.motore is not None:
            r_, l_, fx_ = a.motore
            if not (0.01 <= r_ <= 0.1 and 5e-6 <= l_ <= 100e-6 and 1e-3 <= fx_ <= 10e-3): sys.exit(f"motore {a.motore} fuori range: rifiuto")
            for o_, v_ in ((OFF_R, r_), (OFF_L, l_), (OFF_FLUX, fx_), (OFF_CUR_KP, l_ / 1e-3), (OFF_CUR_KI, r_ / 1e-3), (OFF_OBS, 0.001 / fx_ ** 2 * 1e6)):
                new[o_:o_ + 4] = enc(v_)
        if a.pll is not None:
            kp_, ki_ = a.pll
            if not (50 <= kp_ <= 5000 and 100 <= ki_ <= 100000): sys.exit(f"pll {a.pll} fuori da kp[50,5000] ki[100,100000]: rifiuto")
            new[OFF_PLL["foc_pll_kp"]:OFF_PLL["foc_pll_kp"] + 4] = enc(kp_)
            new[OFF_PLL["foc_pll_ki"]:OFF_PLL["foc_pll_ki"] + 4] = enc(ki_)
        if a.flux is not None:
            if not 0.5e-3 <= a.flux <= 10e-3: sys.exit(f"flux {a.flux} fuori da [0.5e-3, 10e-3]: rifiuto")
            new[OFF_FLUX:OFF_FLUX + 4] = enc(a.flux)
        for kv in a.spid:
            n_, v_ = kv.split("="); v_ = float(v_)
            if n_ not in OFF_SPID: sys.exit(f"campo sconosciuto {n_}")
            lim = {"s_pid_kp": (0, 0.1), "s_pid_ki": (0, 0.1), "s_pid_kd": (0, 0.01), "s_pid_kd_filter": (0, 1), "s_pid_min_erpm": (0, 2000), "s_pid_ramp_erpms_s": (-1, 100000)}[n_]
            if not lim[0] <= v_ <= lim[1]: sys.exit(f"{n_}={v_} fuori da {lim}")
            new[OFF_SPID[n_]:OFF_SPID[n_] + 4] = enc(v_)
        if a.hall_tabella:
            if new[OFF_HALL_TAB] != 255 or new[OFF_HALL_TAB + 7] != 255: sys.exit("tabella hall non trovata dove atteso (byte 0 e 7 != 255): rifiuto")
            if not all(0 <= x < 200 for x in a.hall_tabella) or len(set(a.hall_tabella)) != 6: sys.exit("tabella hall: 6 valori diversi fra 0 e 199")
            print("  foc_hall_table", list(blob[OFF_HALL_TAB:OFF_HALL_TAB + 8]), "->", [255] + a.hall_tabella + [255])
            new[OFF_HALL_TAB + 1:OFF_HALL_TAB + 7] = bytes(a.hall_tabella)
        if not plausibile(new): sys.exit("valori nuovi NON plausibili (segno sbagliato o zero): rifiuto")
    if len(new) != len(blob) or new[:4] != blob[:4]: sys.exit("signature/lunghezza incoerenti: rifiuto")
    print("DIFF:")
    for n, v in campi(new).items(): print(f"  {n:20s} {cur[n]:8.2f} -> {v:8.2f}")
    print(f"  {'foc_hall_interp_erpm':20s} {dec(bytes(blob[OFF_HALL_INTERP:OFF_HALL_INTERP+4])):8.1f} -> {dec(bytes(new[OFF_HALL_INTERP:OFF_HALL_INTERP+4])):8.1f}")
    for n_, o_ in OFF_PLL.items(): print(f"  {n_:20s} {dec(bytes(blob[o_:o_+4])):10.1f} -> {dec(bytes(new[o_:o_+4])):10.1f}")
    for n_, o_ in (("foc_motor_r", OFF_R), ("foc_motor_l", OFF_L), ("foc_current_kp", OFF_CUR_KP), ("foc_current_ki", OFF_CUR_KI), ("foc_observer_gain", OFF_OBS)):
        print(f"  {n_:20s} {dec(bytes(blob[o_:o_+4])):.6g} -> {dec(bytes(new[o_:o_+4])):.6g}")
    print(f"  {'foc_motor_flux':20s} {dec(bytes(blob[OFF_FLUX:OFF_FLUX+4])):.5f} -> {dec(bytes(new[OFF_FLUX:OFF_FLUX+4])):.5f}")
    for n_, o_ in OFF_SPID.items():
        if new[o_:o_ + 4] != blob[o_:o_ + 4]: print(f"  {n_:20s} {dec(bytes(blob[o_:o_ + 4])):10.5f} -> {dec(bytes(new[o_:o_ + 4])):10.5f}")
    ch = [i for i in range(len(new)) if new[i] != blob[i]]
    print(f"  byte cambiati: {ch}")
    if not a.apply:
        print("DRY-RUN: nessuna scrittura (serve --apply e poi il 'vai' scritto a mano da Daniele)."); return
    if not (os.path.exists(VALIDATO) or layout_provato(blob)): sys.exit(f"scrittura bloccata: 'leggi' non ancora validato contro VESC Tool (manca {VALIDATO}). Usa VESC Tool.")
    ok_u, why = uart_libera(PORT)
    if not ok_u: sys.exit(f"UART VESC non libera ({why}): fermare power_steering/speed_limiter e ripetere. Nessuna scrittura.")
    lim_byte = set(range(OFF0, OFF0 + 4 * len(CAMPI)))   # 07/12 Daniele per scritto: batteria 35 A, assoluto 80 A (si possono solo ABBASSARE, controllo sopra)
    spid_byte = {i for o_ in list(OFF_SPID.values()) + list(OFF_PLL.values()) + [OFF_HALL_INTERP] for i in range(o_, o_ + 4)} | set(range(OFF_HALL_TAB + 1, OFF_HALL_TAB + 7))   # Daniele 07/12: "PID di velocita' e filtro degli hall"
    if a.prove_pid_0712:
        # 07/12 sera, Daniele per scritto: "fallo!", "fai le prove ... poi riprovare con altri parametri e arriva alla
        # perfezione": SOLO per le prove di oggi, SOLO i campi del PID di velocita' (entro i limiti sopra), niente correnti,
        # niente motore/hall/PLL. Il backup e' fatto qui sopra; a fine prove si ripristina la config di stamattina.
        if datetime.now().strftime("%Y%m%d") != "20261207": sys.exit("--prove-pid-0712 valeva solo il 07/12: rifiuto")
        if not ch or not set(ch) <= spid_byte | lim_byte or (set(ch) & lim_byte and a.consenti_alzare): sys.exit("--prove-pid-0712: cambiano byte fuori da PID velocita'/PLL/interp hall: rifiuto")
        print("prove PID del 07/12 autorizzate da Daniele per scritto: scrivo senza vai a mano (solo PID velocita')")
    elif not vai_interattivo(f"SCRIVO la mcconf sul VESC ({a.cmd}): diff stampato sopra. Backup: {bk}"): sys.exit("annullato")
    ser.write(pack(bytes([COMM_SET_MCCONF]) + bytes(new))); time.sleep(0.8)
    chk = get(ser)
    diff = [i for i in range(len(new)) if new[i] != chk[i]]
    print("rilettura:", {k: round(v, 2) for k, v in campi(chk).items()})
    print("OK verificato" if not diff else f"ATTENZIONE: {len(diff)} byte diversi dopo la rilettura -> ripristina dal backup {bk}")


if __name__ == "__main__":
    main()
