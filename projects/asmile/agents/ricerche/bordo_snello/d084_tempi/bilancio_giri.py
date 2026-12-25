"""D084 (Daniele 24/12): dove vanno i ms dal fotogramma al freno, pezzo per pezzo, dai registri di bordo di #001.

Solo lettura. Per ogni decisione di Asmile (riga con 'ms' e 'ritardo_s', stesso seq di asmile_v1):
  A cam->arrivo   = rx_minus_sensor_ms del fotogramma (frames_right.csv della sessione)
  B attesa presa  = t0 del passo - (t_ms + A)            (il ciclo era occupato col fotogramma prima)
  C ingresso+ctl  = ms.totale - ms.depth                  (2 remap + controllo sterzo camera + _ombra)
  D depth         = ms.depth
  E regole v1     = asmile_v1.ms                          (oggetti+tracce+corridoio+regole, Asmile v1.2)
  F scrittura cmd = t_reg(asmile_comando_freno) - t_reg(asmile_v1)  (solo seq che hanno la riga del comando)
  G limiter       = prima riga del limiter (attivo_*.csv, 50 Hz) con av_seq = seq  - t_reg(comando)
  t0 = t_reg(asmile_v1) - E - ms.totale   (orologio CLOCK_BOOTTIME = SensorTimestamp sul Pi, nessuna sospensione)
Totali: fotogramma -> riga asmile_v1, -> comando scritto, -> consumato dal limiter.
Segmentazione: ms.seg, eta_classi_s (maschera piu' vecchia della disparita'), periodo fra decisioni.
Uso: python bilancio_giri.py <cartella_limiter> [giri...]   (giri = asmile_YYYYMMDD_HHMMSS)"""
import csv, json, sys, os, glob
import numpy as np

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "..", ".."))
BORDO = os.path.join(ROOT, "asmile-loggers", "asmile-001", "_asmile_bordo")
SESS = os.path.join(ROOT, "asmile-loggers", "asmile-001")


def pct(a, q):
    a = [x for x in a if x is not None]
    return round(float(np.percentile(a, q)), 1) if a else None


def riga(nome, a):
    a = [x for x in a if x is not None]
    if not a:
        return f"  {nome:28s} n=0"
    return f"  {nome:28s} n={len(a):5d}  p50 {pct(a,50):7.1f}  p90 {pct(a,90):7.1f}  p99 {pct(a,99):7.1f}  max {max(a):7.1f}"


def giro(nome, dir_lim):
    f = os.path.join(BORDO, nome + ".jsonl")
    dec, v1, cmd, sess, cons = {}, {}, {}, None, {}
    for l in open(f):
        try:
            r = json.loads(l)
        except Exception:
            continue
        c = r.get("cosa")
        if c == "sessione":
            sess = r.get("sessione")
        if isinstance(r.get("ms"), dict) and "ritardo_s" in r and r.get("seq") is not None:
            dec[r["seq"]] = r
        elif c == "asmile_v1" and r.get("seq") is not None:
            v1[r["seq"]] = r
        elif c == "asmile_comando_freno" and r.get("scritto") and r.get("regola") != "HUB":
            cmd.setdefault(r["seq"], r)
        elif c == "asmile_freno_consumato" and r.get("seq") is not None:
            cons.setdefault(r["seq"], r)
    rx = {}
    if sess:
        p = os.path.join(SESS, sess, "frames_right.csv")
        if os.path.exists(p):
            for d in csv.DictReader(open(p)):
                try:
                    rx[int(d["frame"])] = float(d["rx_minus_sensor_ms"])
                except Exception:
                    pass
    lim = {}
    stamp = nome.split("_", 1)[1]
    cand = sorted(glob.glob(os.path.join(dir_lim, "attivo_%s*.csv" % stamp[:-2])) +
                  glob.glob(os.path.join(dir_lim, "attivo_%s*.csv" % stamp[:-4])))
    for p in cand:
        for d in csv.DictReader(open(p)):
            s = d.get("av_seq")
            if s not in ("", None):
                s = int(float(s))
                lim.setdefault(s, []).append(int(d["t_ms_reg"]))   # lo stesso seq torna se Asmile riparte: si sceglie dopo
    A, B, C, D, E, F, G, T_v1, T_cmd, T_lim, SEG, ETA, PER, MOTO = ([] for _ in range(14))
    prec = None
    for s in sorted(dec):
        r = dec[s]
        if s not in v1:
            continue
        ms = r["ms"]; e = v1[s].get("ms")
        if ms.get("depth") is None or ms.get("totale") is None or e is None:
            continue
        a = rx.get(r.get("f"))
        t0 = v1[s]["t_ms_reg"] - e - ms["totale"]
        moto = (r.get("v") or 0) > 1.0
        if prec is not None and 0 < r["t_ms"] - prec < 2000:
            PER.append(r["t_ms"] - prec)
        prec = r["t_ms"]
        A.append(a); B.append(None if a is None else t0 - r["t_ms"] - a)
        C.append(ms["totale"] - ms["depth"]); D.append(ms["depth"]); E.append(e)
        T_v1.append(v1[s]["t_ms_reg"] - r["t_ms"]); SEG.append(ms.get("seg")); ETA.append(None if r.get("eta_classi_s") is None else r["eta_classi_s"] * 1000)
        MOTO.append(moto)
        if s in cmd:
            F.append(cmd[s]["t_ms_reg"] - v1[s]["t_ms_reg"]); T_cmd.append(cmd[s]["t_ms_reg"] - r["t_ms"])
            tl = [t for t in lim.get(s, []) if 0 <= t - cmd[s]["t_ms_reg"] < 1000]
            if tl:
                G.append(min(tl) - cmd[s]["t_ms_reg"]); T_lim.append(min(tl) - r["t_ms"])
    # in moto
    sel = lambda X: [x for x, m in zip(X, MOTO) if m]
    print(f"\n=== {nome}  (sessione {sess}, decisioni {len(D)}, in moto {sum(MOTO)}, comandi {len(T_cmd)}, limiter {len(T_lim)})")
    for tag, f_ in (("TUTTE", lambda X: X), ("IN MOTO (v>1 m/s)", sel)):
        print(" ", tag)
        for n, X in (("A cam->arrivo", A), ("B attesa presa", B), ("C ingresso+ctl+ombra", C), ("D depth", D),
                     ("E regole v1", E), ("= fotogr->decisione v1", T_v1), ("seg ms", SEG), ("eta maschera (ms)", ETA),
                     ("periodo decisioni (ms)", PER if tag == "TUTTE" else [])):
            print(riga(n, f_(X)) if n != "periodo decisioni (ms)" else riga(n, X))
    print(riga("F scrittura comando", F)); print(riga("= fotogr->comando scritto", T_cmd))
    print(riga("G comando->limiter", G)); print(riga("= fotogr->limiter", T_lim))
    return dict(A=A, B=B, C=C, D=D, E=E, T_v1=T_v1, T_cmd=T_cmd, T_lim=T_lim, G=G, F=F, SEG=SEG, ETA=ETA, PER=PER, MOTO=MOTO)


if __name__ == "__main__":
    dir_lim = sys.argv[1]
    giri = sys.argv[2:] or ["asmile_20261224_172623", "asmile_20261224_170818", "asmile_20261224_162611", "asmile_20261223_190629",
                            "asmile_20261223_191154"]
    tutti = {}
    for g in giri:
        try:
            r = giro(g, dir_lim)
        except FileNotFoundError as e:
            print(g, "manca", e); continue
        for k, v in r.items():
            tutti.setdefault(k, []).extend(v)
    print("\n=== TUTTI I GIRI, IN MOTO")
    m = tutti["MOTO"]
    for k in ("A", "B", "C", "D", "E", "T_v1", "SEG", "ETA"):
        print(riga(k, [x for x, mm in zip(tutti[k], m) if mm]))
    for k in ("PER", "F", "T_cmd", "G", "T_lim"):
        print(riga(k, tutti[k]))
