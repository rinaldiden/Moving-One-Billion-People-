#!/usr/bin/env python3
"""impulso_verso_001.py — #001: MICRO-IMPULSO di corrente per vedere da che parte va il manubrio (montaggio 08/12, encoder sulla 1:5).

Perche': dopo il montaggio nuovo l'epoca dichiara motore.corrente_positiva_porta_a = SX (motore e fili non toccati, la cinghia fra
alberi paralleli non inverte), ma va CONFERMATO prima di sterzo_fluido_001 (che si ferma comunque con "VERSO SBAGLIATO").
vesc_return_centro_001 non va bene qui: vuole l_current_max <= 8 A nella VESC, oggi e' a 60 A (07/12).

Cosa fa: SET_CURRENT costante di --i A (default 3, tetto 6) per al massimo --ms (default 60, tetto 150) verso il CENTRO, a 400 Hz;
si ferma appena il manubrio si e' mosso di 2 gradi. Poi corrente 0 ripetuta. Dice da che parte e' andato il manubrio e se torna con
l'epoca. NON scrive nulla (ne' VESC ne' epoca): se non torna, si corregge l'epoca con Daniele.
Se il manubrio non si muove (< 0,3 gradi): si torna da Daniele; nessun aumento automatico (si rilancia con --i piu' alto a mano).
Rifiuta se: calib/epoca incompleta, posizione all'avvio non confermata (sterzo_posizione), UART tenuta da altri, bici in movimento,
manubrio a meno di 6 gradi da un finecorsa, stdin non terminale. Il 'vai' lo scrive Daniele alla bici.
Uso (sul Pi, Daniele alla bici):  python3 impulso_verso_001.py [--i 3] [--ms 60]
"""
import argparse
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import sterzo_calib as SC

I_TETTO, MS_TETTO = 6.0, 150
FERMA_GRADI = 2.0          # gradi di manubrio: appena mosso cosi', corrente a zero
MIN_GRADI = 0.3            # sotto: non si e' mosso
MARGINE_GRADI = 6.0        # dai finecorsa veri
ENC = "/tmp/encoder_steer"
WHEEL = "/tmp/encoder_wheel"


def rd():
    try:
        if time.time() - os.path.getmtime(ENC) > 0.1:
            return None
        return int(open(ENC).readline())
    except (OSError, ValueError):
        return None


def ruota():
    try:
        return int(open(WHEEL).read().strip()), time.time() - os.path.getmtime(WHEEL) < 0.5
    except (OSError, ValueError):
        return None, False


def esito(mosso_passi, i_segno, cal):
    """(lato verso cui la corrente POSITIVA porta il manubrio, coincide con l'epoca?)"""
    lato_mosso = "DX" if mosso_passi > 0 else "SX"                  # passi: + = destra (verso dell'encoder gia' dentro)
    lato_pos = lato_mosso if i_segno > 0 else ("SX" if lato_mosso == "DX" else "DX")
    dich = str((cal.get("motore") or {}).get("corrente_positiva_porta_a", "")).upper()
    return lato_pos, lato_pos in dich


def main(argv=None, ser=None, send_current=None, vai=None, uart_libera=None, dormi=time.sleep):
    ap = argparse.ArgumentParser()
    ap.add_argument("--i", type=float, default=3.0, help=f"A, (0, {I_TETTO}]")
    ap.add_argument("--ms", type=int, default=60, help=f"durata massima, (0, {MS_TETTO}]")
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args(argv)
    if not 0 < a.i <= I_TETTO: sys.exit(f"--i in (0, {I_TETTO}] A")
    if not 0 < a.ms <= MS_TETTO: sys.exit(f"--ms in (0, {MS_TETTO}]")
    try:
        cal = SC.calib_bordo("asmile-001")
    except SC.CalibSterzoErrore as e:
        sys.exit(f"calib sterzo: {e}")
    if SC.rapporto_encoder(cal) != 1.0:
        import sterzo_posizione as SP
        ok, why = SP.via_libera(cal)
        if not ok: sys.exit(f"posizione sterzo: {why}")
    if uart_libera is None:
        from safety_001 import uart_libera
    if vai is None:
        from safety_001 import vai_interattivo as vai
    from vesc_return_to_center_duty import UART
    ok, why = uart_libera(UART)
    if not ok: sys.exit(f"UART non libera: {why}")
    w0, f0 = ruota()
    if w0 is None or not f0: sys.exit("encoder ruota assente/vecchio: non so se la bici e' ferma, rifiuto")
    dormi(0.5)
    w1, f1 = ruota()
    if w1 is None or not f1 or min((w1 - w0) % 16384, (w0 - w1) % 16384) > 20: sys.exit("bici in movimento: rifiuto")
    p0 = rd()
    if p0 is None: sys.exit("encoder sterzo vecchio/assente")
    fc = SC.limiti_raw(cal, SC.passi_da_gradi_manubrio(MARGINE_GRADI, cal))
    q0 = SC.srotola(p0, cal)
    if not fc["lo"] <= q0 <= fc["hi"]: sys.exit(f"manubrio a meno di {MARGINE_GRADI:g} gradi da un finecorsa: portalo verso il centro a mano")
    g0 = SC.gradi(p0, cal)
    verso_centro = "SX" if g0 > 0 else "DX"                           # verso il centro (a 0 gradi: verso SX)
    s_su = SC.segno_su(cal)                                          # corrente che fa SALIRE l'encoder, dall'epoca
    i_segno = s_su * SC.lato_raw(verso_centro.lower(), cal)          # segno della corrente che DOVREBBE portare verso il centro
    print(f"epoca {cal['epoca']}: manubrio a {g0:+.1f} gradi (+ = destra). Impulso {i_segno * a.i:+.1f} A per <= {a.ms} ms: "
          f"atteso manubrio verso {verso_centro} (epoca: corrente positiva porta a {cal['motore'].get('corrente_positiva_porta_a')})")
    if a.dry_run: print("dry-run: nessun comando"); return None
    if not vai(f"sei ALLA BICI? micro-impulso {i_segno * a.i:+.1f} A, {a.ms} ms, atteso verso {verso_centro}"): print("niente fatto"); return None
    if ser is None:
        import serial
        from vesc_return_to_center_duty import BAUD
        ser = serial.Serial(UART, BAUD, timeout=0.01)
    if send_current is None:
        from vesc_return_to_center_duty import send_current
    ferma = SC.passi_da_gradi_manubrio(FERMA_GRADI, cal)
    p_fine, motivo = p0, "fine durata"
    t_fine = time.monotonic() + a.ms / 1000.0
    try:
        while time.monotonic() < t_fine:
            send_current(ser, i_segno * a.i)
            p = rd()
            if p is None: motivo = "encoder vecchio"; break
            p_fine = p
            if abs(SC.passi(p, cal) - SC.passi(p0, cal)) >= ferma: motivo = f"mosso di {FERMA_GRADI:g} gradi"; break
            dormi(0.0025)
    except KeyboardInterrupt:
        motivo = "Ctrl-C"
    finally:
        for _ in range(20):
            try: send_current(ser, 0)
            except Exception: pass
            dormi(0.01)
    dormi(0.3)
    p2 = rd(); p2 = p_fine if p2 is None else p2
    mosso = SC.passi(p2, cal) - SC.passi(p0, cal)
    mg = mosso * SC.gradi_per_passo(cal)
    print(f"[{motivo}] encoder {p0} -> {p2}: manubrio {mg:+.2f} gradi")
    if abs(mg) < MIN_GRADI:
        print(f"non si e' mosso (< {MIN_GRADI} gradi): si torna da Daniele (rilanciare a mano con --i piu' alto, max {I_TETTO:g})")
        return None
    lato_pos, torna = esito(mosso, i_segno, cal)
    print(f"RISULTATO: corrente POSITIVA porta il manubrio a {lato_pos}. Epoca: {cal['motore'].get('corrente_positiva_porta_a')} -> "
          + ("TORNA" if torna else "NON TORNA: correggere motore.corrente_positiva_porta_a nell'epoca con Daniele, niente sterzo_fluido prima"))
    return lato_pos, torna


if __name__ == "__main__":
    main()
