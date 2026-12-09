#!/usr/bin/env python3
"""attrito_sterzo_001.py — #001 (07/12, Daniele "prova"): misura l'attrito dello sterzo con la trasmissione nuova (1:18,75).
Corrente che sale PIANO (--rampa A/s) da 0 fino a --imax in un verso; registra a quanti A il manubrio comincia a muoversi
(stacco, > 0,3 gradi dalla partenza) e la corrente media mentre si muove; si ferma appena si e' spostato di --corsa gradi.
STOP (corrente 0): spostamento raggiunto, troppo veloce (> 15 gradi/s), verso sbagliato (> 10 count), fuori dai limiti
software dell'epoca, encoder vecchio, bici in movimento, tetto corrente raggiunto senza muoversi, timeout, Ctrl-C.
Usa la calib dell'epoca (sterzo_calib.calib_bordo): verso, finecorsa e segno dalla fonte unica.
Uso: python3 attrito_sterzo_001.py --verso sx|dx [--imax 8] [--rampa 2] [--corsa 3]
"""
import argparse, os, signal, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import serial
from vesc_return_to_center_duty import send_current, UART, BAUD
from safety_001 import uart_libera
from sterzo_fluido_001 import rd_enc, limiti, DEG, calib, wheel, d_ruota, q_imotor
import sterzo_calib as SC


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--verso", choices=["sx", "dx"], required=True)
    ap.add_argument("--imax", type=float, default=8.0)
    ap.add_argument("--rampa", type=float, default=2.0, help="A/s")
    ap.add_argument("--corsa", type=float, default=3.0, help="gradi")
    a = ap.parse_args()
    if not 0 < a.imax <= 12: sys.exit("--imax in (0, 12]")
    cal = calib(); c, lo, hi, hard_lo, hard_hi = limiti(cal)
    SC.esci_se_non_piantone(cal, __file__)           # 09/12: soglie in count/gradi 360/16384 scritte qui
    su = 1 if cal["encoder_pos_increases_to"].upper().startswith("SX") else -1     # +1 = l'encoder sale verso SX
    d = su if a.verso == "sx" else -su                                             # verso in count
    segno = SC.segno_su(cal) * d                                                   # segno della corrente
    p0, ok = rd_enc()
    if not ok or p0 is None: sys.exit("encoder non pronto")
    if not lo + 100 <= p0 <= hi - 100: sys.exit(f"pos {p0} troppo vicina ai limiti [{lo},{hi}]")
    if not lo <= p0 + d * int(a.corsa / DEG) + d * 50 <= hi: sys.exit("la corsa uscirebbe dai limiti")
    ok_u, why = uart_libera(UART)
    if not ok_u: sys.exit(f"UART non libera: {why}")
    w0, fresh = wheel()
    if not fresh: sys.exit("encoder ruota assente/vecchio")
    ser = serial.Serial(UART, BAUD, timeout=0.02)
    signal.signal(signal.SIGTERM, lambda *_: (_ for _ in ()).throw(KeyboardInterrupt()))
    os.makedirs("/data/logging/vesc", exist_ok=True)
    log = open(time.strftime(f"/data/logging/vesc/attrito_{a.verso}_%Y%m%d_%H%M%S.csv"), "w")
    log.write("t,pos,i_cmd,i_motor\n")
    print(f"pos {p0}, verso {a.verso} (count {d:+d}), corrente fino a {a.imax} A a {a.rampa} A/s, corsa {a.corsa} gradi")
    t0 = time.monotonic(); i = 0.0; i_mot = 0.0; stacco = None; mov = []; reason = None; hist = [(t0, p0)]; k = 0
    try:
        while True:
            tc = time.monotonic(); p, ok = rd_enc()
            if not ok or p is None: reason = "encoder vecchio"; break
            spost = (p - p0) * d * DEG
            if spost * 1.0 < -10 * DEG: reason = f"verso sbagliato ({p - p0:+d} count)"; break
            if spost >= a.corsa: reason = "corsa raggiunta"; break
            if not lo <= p <= hi: reason = "limite software"; break
            hist.append((tc, p)); hist = [h for h in hist if tc - h[0] <= 0.2]
            v = (hist[-1][1] - hist[0][1]) * DEG / max(hist[-1][0] - hist[0][0], 0.05)
            if abs(v) > 15: reason = f"troppo veloce {v:+.0f} gradi/s"; break
            if stacco is None and spost > 0.3: stacco = i
            if stacco is not None: mov.append(i)
            if stacco is None: i = min(i + a.rampa * 0.005, a.imax)
            if stacco is None and i >= a.imax and tc - t0 > a.imax / a.rampa + 1.0: reason = "tetto raggiunto senza muoversi"; break
            send_current(ser, segno * i)
            k += 1
            if k % 8 == 0:
                im = q_imotor(ser)
                if im is not None: i_mot = im
                dw = d_ruota(wheel()[0], w0)
                if dw is None or dw > 4000: reason = "bici in movimento"; break
            log.write(f"{tc - t0:.4f},{p},{segno * i:.2f},{i_mot:.2f}\n")
            if tc - t0 > 12: reason = "timeout"; break
            time.sleep(0.005)
    except KeyboardInterrupt:
        reason = "interrotto"
    finally:
        for _ in range(3): send_current(ser, 0.0); time.sleep(0.01)
        ser.close(); log.close()
    print(f"[{reason}] stacco a {stacco if stacco is None else round(stacco, 2)} A, in moto media "
          f"{(sum(mov) / len(mov)) if mov else float('nan'):.2f} A, pos {rd_enc()[0]}")


if __name__ == "__main__":
    main()
