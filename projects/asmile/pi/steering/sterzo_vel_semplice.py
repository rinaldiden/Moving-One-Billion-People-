#!/usr/bin/env python3
"""
sterzo_vel_semplice.py
Setpoint di velocità (ERPM) ogni 10 ms + rampa di accel/decel.
(script di Daniele 2026-11-11; aggiunti: limiti sx/dx con rallentamento, UART libera, log CSV, verso sbagliato)
La corrente la decide il VESC (PID di velocità, max l_current_max): il Raspberry manda solo la velocità.
"""

import os
import time
import struct
import signal
import sys
import serial

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from vesc_return_to_center_duty import pkt, UART, BAUD, send_current
from sterzo_fluido_001 import rd_enc, limiti, DEG, calib, target_lato, q_imotor, TEL
import sterzo_calib as SC
from safety_001 import uart_libera

COMM_SET_RPM = 8
ERPM_PER_DEG_S = None   # dall'epoca (SC.erpm_per_deg_s): 1:5 -> 6.09 (36.5 giri el. per giro di manubrio, misurato 11/11); 1:18,75 ~ x3,75
SIGN_SU = None          # segno erpm che fa SALIRE l'encoder, dall'epoca (era -1; dal 07/12, verso invertito, +1)

def send_rpm(ser, erpm):
    ser.write(pkt(struct.pack(">Bi", COMM_SET_RPM, int(round(erpm)))))

def main():
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("--target", type=int, help="posizione encoder target")
    ap.add_argument("--verso", choices=["sx", "dx"], help="vai fino al limite software da quella parte")
    ap.add_argument("--vel", type=float, default=10.0, help="velocità a regime [°/s]")
    ap.add_argument("--ms", type=float, default=10.0, help="intervallo comando [ms]")
    ap.add_argument("--rampa", type=float, default=0.6, help="secondi di rampa accel/decel (0.5-0.8)")
    ap.add_argument("--tag", default="")
    ap.add_argument("--kick", type=float, default=0.0, help="07/12 (Daniele): impulso fisso di corrente [A] per staccare l'attrito alla partenza, poi SET_RPM (max 8)")
    ap.add_argument("--kick-ms", type=float, default=80.0, help="durata massima dell'impulso; finisce prima appena il manubrio si muove (3 count)")
    ap.add_argument("--kpos", type=float, default=0.0, help="07/12 (Daniele): il Pi corregge dall'encoder del manubrio: v_cmd = v_set + kpos*(posizione voluta - posizione) [1/s]; 0 = spento")
    ap.add_argument("--rientra", action="store_true", help="07/12: partenza oltre i finecorsa sicuri permessa SOLO per tornare verso il centro (stop se si allontana)")
    ap.add_argument("--campiona", action="store_true", help="07/12: a velocita' costante arma il campionamento interno del VESC (1,6 s di correnti a 1250 Hz) e a motore fermo lo scarica: misura la vibrazione che l'encoder non vede")
    ap.add_argument("--imax", type=float, default=80.0, help="A: stop se la corrente del motore (fasi) supera; 07/12 sera Daniele: 80 A di fase (la VESC ha tetto 60, assoluto 80, batteria 35)")
    args = ap.parse_args()
    if not 0 < args.vel <= 30: sys.exit("--vel fra 0 e 30 °/s")

    global ERPM_PER_DEG_S, SIGN_SU
    cal = calib()                            # rifiuto se calib/epoca incompleta, verso o rapporto non dichiarati
    SC.esci_se_non_piantone(cal, __file__)           # 09/12: soglie in count/gradi 360/16384 scritte qui
    ERPM_PER_DEG_S = SC.erpm_per_deg_s(cal); SIGN_SU = SC.segno_su(cal)
    c, lo, hi, hard_lo, hard_hi = limiti(cal)
    if args.verso: target = target_lato(args.verso, cal, lo, hi)
    elif args.target is not None: target = max(lo, min(hi, args.target))   # limiti sx e dx
    else: sys.exit("serve --target o --verso")

    p0, ok = rd_enc()
    if not ok or p0 is None:
        sys.exit("Encoder non pronto")
    fuori = not (hard_lo <= p0 <= hard_hi)
    if fuori and not (args.rientra and lo <= target <= hi and abs(p0 - c) > abs(target - c)):
        sys.exit(f"pos {p0} fuori dai finecorsa sicuri [{hard_lo}, {hard_hi}] (per rientrare: --rientra con target dentro i limiti)")
    ok_u, why = uart_libera(UART)
    if not ok_u: sys.exit(f"UART non libera: {why}")

    d = 1 if target > p0 else -1
    print(f"Da {p0} a {target}  ({(target-p0)*DEG:+.1f}°)  a {args.vel}°/s  rampa={args.rampa}s  limiti [{lo}, {hi}]")

    ser = serial.Serial(UART, BAUD, timeout=0.02)
    os.makedirs("/data/logging/vesc", exist_ok=True)
    log = open(time.strftime(f"/data/logging/vesc/sterzo_semplice_%Y%m%d_%H%M%S{args.tag}.csv"), "w", buffering=1)
    log.write("t,pos,v_set,erpm,i_motor,erpm_mis\n")
    hist = [(time.monotonic(), p0)]; i_mot = 0.0; k = 0; t_fermo = None

    def stop():
        send_rpm(ser, 0)
        send_current(ser, 0)

    signal.signal(signal.SIGINT, lambda *_: sys.exit(0))
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(0))
    signal.signal(signal.SIGHUP, lambda *_: sys.exit(0))      # 07/12: ssh chiuso -> SIGHUP uccideva lo script SENZA stop() e il VESC teneva l'ultimo SET_RPM (manubrio a fine corsa)

    if not 0 <= args.kick <= 8 or not 0 <= args.kick_ms <= 200 or not 0 <= args.kpos <= 20: sys.exit("--kick [0,8] A, --kick-ms [0,200], --kpos [0,20]")
    if args.kick > 0:
        tk = time.monotonic()
        while time.monotonic() - tk < args.kick_ms / 1000.0:
            send_current(ser, SIGN_SU * d * args.kick)
            pk, okk = rd_enc()
            if okk and pk is not None and (pk - p0) * d >= 3: break
            time.sleep(0.004)
        print(f"impulso {args.kick} A per {1000 * (time.monotonic() - tk):.0f} ms")
    t0 = time.monotonic()
    armato = False
    p_ref = float(p0); t_prec = t0
    v_set = 0.0          # velocità comandata attuale (°/s)

    try:
        while True:
            now = time.monotonic()
            p, ok = rd_enc()
            if not ok or p is None:
                print("Encoder perso")
                break

            remaining = (target - p) * d * DEG
            rem_lim = ((hi if d > 0 else lo) - p) * d * DEG     # gradi al limite sx/dx da quella parte

            # arrivato
            if remaining < 0.4:
                print(f"Arrivato a {p} in {now - t0:.1f}s")
                break
            if rem_lim < 0 or (not (hard_lo <= p <= hard_hi) and not (args.rientra and abs(p - c) < abs(p0 - c) + 5)):
                print(f"Limite raggiunto ({p})")
                break
            if (p - p0) * d < -15:
                print(f"Verso sbagliato ({p - p0:+d})")
                break

            # --- calcolo velocità desiderata ---
            # decelerazione in arrivo (stessa durata della rampa), anche verso il limite sx/dx
            dist_rampa = args.vel * args.rampa          # spazio percorso durante la rampa
            dist = min(remaining, rem_lim)
            if dist < dist_rampa:
                v_target = args.vel * (dist / dist_rampa)
            else:
                v_target = args.vel

            v_target = max(v_target, 0.8)               # minima 0.8°/s (VESC: s_pid_min_erpm 3 = 0.5°/s)

            # rampa di accelerazione/decelerazione (limita la derivata)
            max_delta = args.vel * (args.ms / 1000.0) / args.rampa
            if v_set < v_target:
                v_set = min(v_set + max_delta, v_target)
            else:
                v_set = max(v_set - max_delta, v_target)

            p_ref += d * v_set * (now - t_prec) / DEG; t_prec = now
            if (target - p_ref) * d < 0: p_ref = float(target)
            v_cmd = v_set
            if args.kpos > 0:                           # il Pi tiene il manubrio sulla traiettoria voluta (encoder fine), la VESC fa l'anello veloce
                v_cmd = min(max(v_set + args.kpos * (p_ref - p) * d * DEG, 0.0), 2 * args.vel)
            erpm = SIGN_SU * d * v_cmd * ERPM_PER_DEG_S
            if args.campiona and not armato and v_set >= args.vel * 0.95 and now - t0 > args.rampa + 0.1:
                import vesc_campiona_001 as VC
                VC.arma(ser, pre=1, dec=10); armato = True; print(f"campionamento armato a {now - t0:.2f}s, pos {p}")
            send_rpm(ser, erpm)
            log.write(f"{now - t0:.4f},{p},{d * v_set:.2f},{erpm:.0f},{i_mot:.2f},{TEL['erpm']:.0f}\n")

            # 07/12 sicurezze (Daniele: comando in velocita'): la corrente la decide il VESC fino al suo tetto (60 A) ->
            # qui stop se |i_motor| > --imax (25 A come prima), se il manubrio va oltre 2x la velocita', se spinge e non si muove
            k += 1
            if k % 4 == 0:
                im = q_imotor(ser)
                if im is not None: i_mot = im
                if abs(i_mot) > args.imax: print(f"STOP corrente {i_mot:.1f} A > {args.imax} A"); break
            hist.append((now, p)); hist = [h for h in hist if now - h[0] <= 0.3]
            v_mis = (hist[-1][1] - hist[0][1]) * DEG / max(hist[-1][0] - hist[0][0], 0.05)
            if abs(v_mis) > max(2 * args.vel, 12): print(f"STOP troppo veloce {v_mis:+.0f} deg/s"); break
            if v_set > 3 and abs(v_mis) < 0.5 and now - t0 > 0.6:
                t_fermo = t_fermo or now
                if now - t_fermo > 0.6: print("STOP spinge ma il manubrio non si muove"); break
            else:
                t_fermo = None
            if now - t0 > 25:
                print("Timeout")
                break

            time.sleep(max(0.0, args.ms / 1000.0 - (time.monotonic() - now)))

    finally:
        stop()
        ser.close()
        log.close()
        print("Motore fermato")
        if args.campiona and armato:
            import vesc_campiona_001 as VC
            time.sleep(0.5)
            s2 = serial.Serial(UART, BAUD, timeout=0.02)
            try:
                camp, _lt = VC.scarica(s2)
            finally:
                s2.close()
            if camp:
                VC.salva_csv(camp, 10, 1, tag=args.tag)
                VC.analizza(camp, 10, pre=1)
            else:
                print("campionamento: nessun campione")

if __name__ == "__main__":
    main()
