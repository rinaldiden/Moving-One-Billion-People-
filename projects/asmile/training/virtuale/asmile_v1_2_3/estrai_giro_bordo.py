#!/usr/bin/env python3
"""estrai_giro_bordo.py — (v1.2.3, 14/12, solo Mac) la VISIONE DI BORDO della v1.2.2 rifatta sul video registrato di un giro di #001,
negli STESSI istanti in cui a bordo Asmile v1 ha deciso (righe 'asmile_v1' del registro), cosi' le regole si rigiocano in secondi.

Codice e modelli presi dal PACCHETTO v1.2.2 (~/asmile_rilasci/asmile-v1.2.2/files: ingresso, depth, segmentazione, camere.Replay,
calib di #001, modelli s4m + piccolino stereo fine4_v3d), cioe' quello che girava sul Pi l'11/12. Niente del repo attivo e' toccato.
Per ogni decisione di bordo (t_ms del fotogramma sinistro):
  Z 36x64     distanza dalle DUE camere (depth.griglia sulla disparita' del modello stereo) del fotogramma della decisione
  classi      segmentazione s4m del fotogramma di riferimento preso a t_ms - eta_classi_s (a bordo la segmentazione gira a 3 Hz in
              parallelo: la decisione usa classi vecchie di eta_classi_s, scritto nel registro alla stessa seq)
  v           velocita' della decisione di bordo (registro)
Uscita (fuori da git): ~/.asmile_seg_models/pi/runs/tempo_v5/bordo_<tag>_<pezzo>.npz
Uso: ~/.asmile_depth_venv/bin/python training/virtuale/asmile_v1_2_3/estrai_giro_bordo.py g1112|g1012
"""
import json, os, sys, time
from collections import deque
import numpy as np

QUI = os.path.dirname(os.path.abspath(__file__))
ASM = os.path.abspath(os.path.join(QUI, "..", "..", ".."))
PKG = os.path.expanduser("~/asmile_rilasci/asmile-v1.2.2/files")
OUT = os.path.expanduser("~/.asmile_seg_models/pi/runs/tempo_v5")
LOGS = os.path.join(ASM, "asmile-loggers", "asmile-001")
SCR = os.environ.get("SCRATCH", "/tmp")

GIRI = {
    "g1112": dict(pezzi=[("session_20261211_143045", m, "giro_20261211_registri/asmile_20261211_143049.jsonl")
                         for m in ("moto_71_109", "moto_277_300", "moto_502_1252")] +
                        [("session_20261211_145544", m, "giro_20261211_registri/asmile_20261211_145545.jsonl")
                         for m in ("moto_0_40", "moto_57_140")]),
    "g1012": dict(pezzi=[("session_20261210_173437", "moto_45_324", "session_20261210_173437_registri/asmile_20261210_173438.jsonl")]),
}


def passi_bordo(reg):
    """t_ms -> (v, eta_classi_s) delle decisioni asmile_v1 del registro di bordo."""
    eta, dec = {}, {}
    for l in open(reg):
        try:
            d = json.loads(l)
        except ValueError:
            continue
        c = d.get("cosa")
        if c == "asmile_v1":
            dec[d["t_ms"]] = d
        elif c in ("campione", "stretto", "emergenza", "pronto", "frenata") and "eta_classi_s" in d:
            eta[d["t_ms"]] = d["eta_classi_s"]
    return {t: (d["v"], eta.get(t, 0.25), d) for t, d in dec.items()}


def estrai(tag, sess, moto, reg_rel):
    sys.path[:0] = [os.path.join(PKG, "pi", "autonomous"), os.path.join(PKG, "logger", "depth")]
    from stereo_common import Calib
    from asmile import camere, ingresso, depth, segmentazione
    M = json.load(open(os.path.join(PKG, "config", "asmile_001.json"))); P = M["pacchetti"]
    cal = Calib.load(os.path.join(PKG, M["calib"])); R = cal.rectify()
    n = float(np.linalg.norm(cal.T)); fB = R["focal_px"] * n / (1000.0 if n > 10 else 1.0)
    ing = ingresso.Ingresso(R)
    dep = depth.Depth(os.path.join(PKG, "modelli", P["depth"]["modello"]), fB, 4)
    seg = segmentazione.Segmentazione(os.path.join(PKG, "modelli", P["segmentazione"]["modello"]), 4)
    passi = passi_bordo(os.path.join(LOGS, reg_rel))
    # camere.Replay vuole <s>_right.h264 e <s>/frames_*.csv: cartella di link nello scratchpad
    d = os.path.join(SCR, f"replay_{tag}_{moto}"); os.makedirs(d, exist_ok=True)
    sd = os.path.join(LOGS, sess)
    for lato in ("left", "right"):
        for src, dst in ((f"{sd}/{moto}_{lato}.h264", f"{d}_{lato}.h264"), (f"{sd}/{moto}_frames_{lato}.csv", f"{d}/frames_{lato}.csv")):
            if not os.path.lexists(dst):
                os.symlink(src, dst)
    rp = camere.Replay(d)
    buf = deque(maxlen=30)                                       # (t_ms, rif) ultimi 2 s per le classi vecchie di eta
    T, V, ETA, CL, ZZ, FI = [], [], [], [], [], []
    cache = {}
    t0 = time.time()
    while True:
        c = rp.coppia()
        if c is None:
            break
        gR, gL, t_ms, fi = c
        rif = ing(gR, "rif"); buf.append((t_ms, fi, rif))
        if t_ms not in passi:
            continue
        v, eta, _ = passi[t_ms]
        tc = t_ms - 1000.0 * float(eta)
        tm, fc, img = min(buf, key=lambda q: abs(q[0] - tc))
        if fc not in cache:
            cache = {fc: seg.classi(img).astype(np.uint8)}
        cls = cache[fc]
        disp = dep.disparita(rif, ing(gL, "altra"))
        Z = dep.griglia(disp, 64, 36)
        T.append(t_ms); V.append(v); ETA.append(eta); CL.append(cls); ZZ.append(Z.astype(np.float16)); FI.append(fi)
    rp.chiudi()
    out = os.path.join(OUT, f"bordo_{tag}_{sess[-6:]}_{moto}.npz")
    np.savez_compressed(out, t_ms=np.array(T, np.int64), v=np.array(V, np.float32), eta=np.array(ETA, np.float32),
                        classi=np.array(CL, np.uint8), Z=np.array(ZZ, np.float16), fi=np.array(FI, np.int32),
                        f=R["focal_px"], cx=R["P1"][0, 2], cy=R["P1"][1, 2])
    print(f"{tag} {sess} {moto}: {len(T)} decisioni su {sum(1 for t in passi if T and T[0] <= t <= T[-1])} di bordo nel pezzo, "
          f"{time.time() - t0:.0f} s -> {out}", flush=True)


if __name__ == "__main__":
    for tag in sys.argv[1:]:
        for sess, moto, reg in GIRI[tag]["pezzi"]:
            estrai(tag, sess, moto, reg)
