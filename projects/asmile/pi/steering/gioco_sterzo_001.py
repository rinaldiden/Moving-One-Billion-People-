#!/usr/bin/env python3
"""gioco_sterzo_001.py — #001 (07/12, Daniele "fallo"): gioco ed elasticita' fra motore e manubrio con la trasmissione 1:18,75.
Impulsi PICCOLI di corrente (--i A per --ms ms, poi 0) nel mezzo della corsa, nei due versi; durante e dopo l'impulso legge a
ritmo massimo i giri del motore (tach della VESC, GET_VALUES_SELECTIVE) e l'encoder del manubrio.
Ricava: quanto gira il motore prima che il manubrio si muova (gioco, in gradi di manubrio equivalenti) e se il manubrio
"balla" dopo l'impulso (frequenza dell'oscillazione). Corrente massima 6 A, impulsi da 20-200 ms, stop se il manubrio si sposta
oltre 3 gradi o esce dai limiti software dell'epoca.
Uso: python3 gioco_sterzo_001.py [--i 3] [--ms 80] [--ripeti 3]
"""
import argparse, os, struct, sys, time, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import serial
from vesc_return_to_center_duty import send_current, pkt, UART, BAUD
from safety_001 import uart_libera
from sterzo_fluido_001 import rd_enc, limiti, DEG, calib, COMM_GET_VALUES_SELECTIVE
import sterzo_calib as SC

MASK = (1 << 7) | (1 << 13)            # erpm + tach


def q(ser):
    try:
        ser.reset_input_buffer()
        ser.write(pkt(struct.pack(">BI", COMM_GET_VALUES_SELECTIVE, MASK)))
        if ser.read(1) != b"\x02": return None
        n = ser.read(1)
        if not n: return None
        pl = ser.read(n[0] + 3)[:n[0]]
        if len(pl) < 13: return None
        return struct.unpack(">i", pl[5:9])[0], struct.unpack(">i", pl[9:13])[0]   # erpm, tach
    except (serial.SerialException, OSError, struct.error):
        return None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--i", type=float, default=3.0); ap.add_argument("--ms", type=float, default=80.0)
    ap.add_argument("--ripeti", type=int, default=3)
    a = ap.parse_args()
    if not 0 < a.i <= 6 or not 20 <= a.ms <= 200: sys.exit("--i in (0,6] A, --ms in [20,200]")
    cal = calib(); c, lo, hi, hard_lo, hard_hi = limiti(cal); su = SC.segno_su(cal)
    SC.esci_se_non_piantone(cal, __file__)           # 09/12: soglie in count/gradi 360/16384 scritte qui
    ok_u, why = uart_libera(UART)
    if not ok_u: sys.exit(f"UART non libera: {why}")
    rap = float(cal["rapporto_motore_piantone"]); erpm_deg = SC.erpm_per_deg_s(cal)
    # tach = passi elettrici (6 per giro elettrico); gradi di manubrio per passo tach = 360/(6*poli_coppie*rapporto) ~ dai giri el.
    deg_tach = 1.0 / (erpm_deg / 60.0 * 6.0) * 1.0          # (deg manubrio / s) per (erpm) -> per passo tach
    ser = serial.Serial(UART, BAUD, timeout=0.01)
    out = []
    try:
        for r in range(a.ripeti):
            for d in (+1, -1):
                p0, ok = rd_enc()
                if not ok or p0 is None or not lo + 150 <= p0 <= hi - 150: sys.exit(f"pos {p0} non nel mezzo")
                z = q(ser); t0 = time.monotonic(); rows = []
                tach0 = z[1] if z else 0
                while time.monotonic() - t0 < 0.6:
                    tc = time.monotonic() - t0
                    send_current(ser, su * d * a.i if tc < a.ms / 1000 else 0.0)
                    z = q(ser); p, _ = rd_enc()
                    if z: rows.append((round(tc, 4), p, z[0], z[1] - tach0))
                    if p is None or abs(p - p0) * DEG > 3 or not lo <= p <= hi: break
                for _ in range(10): send_current(ser, 0.0); time.sleep(0.005)
                mosso = [x for x in rows if abs(x[1] - p0) >= 3]
                t_m = mosso[0][0] if mosso else None
                tach_prima = next((x[3] for x in rows if x[0] >= t_m), None) if t_m else None
                fine = rows[-1] if rows else None
                ris = dict(verso=d, i=a.i, ms=a.ms, pos0=p0, manubrio_parte_s=t_m, tach_prima_che_parta=tach_prima,
                           gioco_gradi_manubrio=round(abs(tach_prima) * deg_tach * 0 + abs(tach_prima or 0) * 360 / (6 * 7 * rap), 2) if tach_prima is not None else None,
                           spost_finale_gradi=round((fine[1] - p0) * DEG, 2) if fine else None,
                           tach_finale=fine[3] if fine else None, campioni=len(rows))
                out.append(dict(ris, righe=rows)); print({k: v for k, v in ris.items()})
                time.sleep(0.8)
    finally:
        for _ in range(10): send_current(ser, 0.0); time.sleep(0.005)
        ser.close()
    os.makedirs("/data/logging/vesc", exist_ok=True)
    json.dump(out, open(time.strftime("/data/logging/vesc/gioco_%Y%m%d_%H%M%S.json"), "w"))


if __name__ == "__main__":
    main()
