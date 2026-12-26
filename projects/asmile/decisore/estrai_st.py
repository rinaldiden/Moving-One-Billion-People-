#!/usr/bin/env python3
"""estrai_st.py (v2, 26/12) -- per ogni giro di #001 scaricato ricostruisce lo `st` di OGNI decisione (ingresso di regole_asmile.decidi)
con la catena VERA della v1.3.0: `python -m asmile --replay` (S3n + ciclo, asmile_v1_ombra -> asmile_nuovo -> regole_asmile), NON modificata.
Si aggancia solo in memoria, in questo processo: RA.decidi copia st PRIMA di decidere (decidi puo' toccare gli oggetti), RA.dopo
registra l'uscita finale delle regole 1.3.0 (= la decisione che a bordo va nella riga asmile_v1). Sola lettura sugli alberi.

Alberi:  v130  = ~/asmile_rilasci/sorgente_v130  (regole 1.3.0 = 1.2.22)
         c2    = ~/asmile_rilasci/sorgente_corridoio_sterzo_20261226  (correzione C2: curva senza giroscopio, regole IDENTICHE)
Il giro 26/12 15:42 (giroscopio muto) si fa SOLO con c2 (D091: col v130 il corridoio e' dritto tutto il giro); gli altri con v130.
Sensori del hub: abbinati per orologio (stesso t_ms dal boot + ora del file) o, per i file col nome finto 30/10, per correlazione della
ruota con la v del registro di bordo (abbina.json, fatto da abbina_sensori()).
Uscita (locale, mai git/HF): ~/.asmile_seg_models/decisore/st130/<sessione>.pkl.gz  {meta, recs[i,t,v,st,dec{v130},dec_catena]}
  (stesso formato degli st della 1.2.16: dataset.py / rietichetta.py lo leggono uguale; i tensori npz per giro li fa dataset.tensori())
Uso: ~/.asmile_depth_venv/bin/python decisore/estrai_st.py [--sessioni a,b] [--tutte] [--rifai]
     (interno) estrai_st.py --figlio ALBERO SESSIONE SENSORI REGISTRO USCITA
Disco: si ferma sotto 10 GB liberi; il registro del rigioco va nello scratch e si cancella."""
import argparse, copy, csv, datetime, glob, gzip, json, os, pickle, runpy, shutil, subprocess, sys, time

QUI = os.path.dirname(os.path.abspath(__file__))
ASM = os.path.dirname(QUI)
D001 = os.path.join(ASM, "asmile-loggers.noindex", "asmile-001")
ALBERI = {"v130": os.path.expanduser("~/asmile_rilasci/sorgente_v130"),
          "c2": os.path.expanduser("~/asmile_rilasci/sorgente_corridoio_sterzo_20261226")}
SOLO_C2 = {"session_20261226_154249"}                 # giroscopio muto (D091/D092): solo con la correzione del corridoio
FINTE = ("session_20261030_",)                         # nome con l'orologio finto: giorno vero incerto -> fuori dallo split per giorno
OUT = os.path.expanduser("~/.asmile_seg_models/decisore/st130")
MODELLI = os.path.expanduser("~/.asmile_seg_models/decisore/modelli_v130")   # symlink ai 4 onnx della 1.3.0
ABBINA = os.path.join(OUT, "abbina.json")
CAMPI_DEC = ("azione", "regola", "decel", "sterzo_lato", "sterzo_m", "sterzo_gradi", "precarica", "oid", "s8_lato", "motivo")
MIN_GB = 10


def gb_liberi():
    st = os.statvfs(os.path.expanduser("~"))
    return st.f_bavail * st.f_frsize / 1e9


# ------------------------------------------------------------------------------------------------ figlio: rigioco agganciato
def pulisci(x):
    import numpy as np
    if isinstance(x, dict):
        return {k: pulisci(v) for k, v in x.items()}
    if isinstance(x, (list, tuple)):
        return type(x)(pulisci(v) for v in x)
    if isinstance(x, (set, frozenset)):
        return set(pulisci(v) for v in x)
    if isinstance(x, np.generic):
        return x.item()
    if isinstance(x, np.ndarray):
        return x.tolist()
    return x


def figlio(albero, sess, sensori, registro, uscita):
    tv = os.path.join(albero, "training", "virtuale")
    aut = os.path.join(albero, "pi", "autonomous")
    sys.path.insert(0, tv); sys.path.insert(0, aut)
    os.chdir(aut)
    import regole_asmile as RA
    assert os.path.realpath(RA.__file__).startswith(os.path.realpath(tv)), RA.__file__
    snap, cur = [], {}
    o_dec, o_dopo = RA.decidi, RA.dopo

    def decidi_w(st):
        cur["st"] = copy.deepcopy(st)
        return o_dec(st)

    def dopo_w(dec, st, mem):
        out = o_dopo(dec, st, mem)
        s = cur.pop("st", None)
        if s is not None:
            snap.append((s, {k: out.get(k) for k in CAMPI_DEC}))
        return out
    RA.decidi, RA.dopo = decidi_w, dopo_w
    sys.argv = ["asmile", "--replay", os.path.join(D001, sess), "--sensori", sensori, "--modelli", MODELLI, "--registro", registro]
    t0 = time.time()
    try:
        runpy.run_module("asmile", run_name="__main__", alter_sys=True)
    except SystemExit:
        pass
    recs = []
    for i, (st, d) in enumerate(snap):
        st = pulisci(st); d = pulisci(d)
        recs.append(dict(i=i, t=float(st.get("t") or 0.0), v=float(st.get("v") or 0.0), st=st, dec={"v130": d}, dec_catena=d))
    import hashlib
    sha = {n: hashlib.sha256(open(os.path.join(tv, n), "rb").read()).hexdigest()[:16] for n in ("regole_asmile.py", "guida_v1212.py")}
    meta = dict(sessione=sess, passi=len(recs), versioni=["v130"], albero=albero, sensori=sensori, s_rigioco=round(time.time() - t0, 1),
                regole_file={"v130": dict(cartella=tv, sha256=sha)},
                st_ricostruito_con=f"python -m asmile --replay ({os.path.basename(albero)}: S3n + ciclo a due stadi, regole 1.3.0)")
    with gzip.open(uscita, "wb", 3) as fh:
        pickle.dump(dict(meta=meta, recs=recs), fh, protocol=4)
    print(json.dumps(dict(meta, file=uscita)), flush=True)


# ------------------------------------------------------------------------------------------------ abbinamento sensori
def _righe_frames(sess):
    rows = list(csv.reader(open(os.path.join(D001, sess, "frames_left.csv"))))[1:]
    return int(rows[0][1]), int(rows[-1][1])


def _primo_ultimo(f):
    with open(f, errors="ignore") as fh:
        fh.readline(); a = fh.readline().split(",")
    L = subprocess.run(["tail", "-c", "20000", f], capture_output=True).stdout.replace(b"\x00", b"").decode("utf8", "ignore").strip().split("\n")
    b = [l.split(",") for l in L[1:] if l.split(",")[0].isdigit() and len(l.split(",")) > 1]
    return int(a[0]), a[1].strip()[:23], int(b[-1][0]), b[-1][1].strip()[:23]


def abbina_sensori():
    """{sessione: dict(sens, come, err, copre_fine)}: 1) orologio (t_ms dal boot + ora del file entro 5 min), 2) file col nome finto 30/10:
    correlazione |d ruota|/s del hub con la v del registro di bordo (errore = 1 - r; preso solo se < 0,05 e il secondo > 0,3)."""
    import numpy as np
    S = []
    for f in sorted(glob.glob(D001 + "/_sensors/sensors/sensors_*.csv")):
        try:
            a, wa, b, wb = _primo_ultimo(f); S.append((f, a, wa, b, wb))
        except Exception:
            pass
    out = {}
    for v in sorted(glob.glob(D001 + "/session_*_left.h264")):
        s = os.path.basename(v)[:-10]
        if not os.path.exists(os.path.join(D001, s, "frames_left.csv")):
            continue
        t0, t1 = _righe_frames(s)
        rec = dict(dur_s=round((t1 - t0) / 1000, 1), sens=None, come=None)
        if not s.startswith(FINTE):
            wall = datetime.datetime.strptime(s.split("_")[1] + s.split("_")[2], "%Y%m%d%H%M%S")
            best = None
            for f, a, wa, b, wb in S:
                if "sensors_20261030" in f or not (a <= t0 <= b):
                    continue
                try:
                    w0 = datetime.datetime.fromisoformat(wa) + datetime.timedelta(milliseconds=t0 - a)
                except ValueError:
                    continue
                e = abs((w0 - wall).total_seconds())
                if e < 300 and (best is None or e < best[1]):
                    best = (f, e, b >= t1)
            if best:
                rec.update(sens=[best[0]], come="orologio", err=round(best[1], 1), copre_fine=best[2])
                if not best[2]:                      # il giro continua nel file dopo (stesso boot): si incollano
                    seg = [best[0]]
                    for f, a, wa, b, wb in S:
                        if "sensors_20261030" not in f and f > seg[-1] and a > 0 and a <= t1 and a >= _primo_ultimo(seg[-1])[2] - 60000:
                            seg.append(f)
                            if b >= t1:
                                break
                    rec["sens"] = seg; rec["copre_fine"] = _primo_ultimo(seg[-1])[2] >= t1
        if rec["sens"] is None:
            bordo = _bordo(s)
            V = _vprof(bordo) if bordo else None
            if V is not None and len(V) > 20:
                res = []
                for f, a, wa, b, wb in S:
                    if "sensors_20261030" not in f or not (a <= t0 <= b):
                        continue
                    T, C = [], []
                    with open(f, errors="ignore") as fh:
                        r = csv.reader(fh); h = next(r); it, ic = h.index("t_ms"), h.index("enc_wheel_cum")
                        for row in r:
                            try:
                                t = int(row[it])
                                if t0 - 2000 <= t <= t1 + 2000 and row[ic]:
                                    T.append(t); C.append(float(row[ic]))
                            except (ValueError, IndexError):
                                pass
                    if len(T) < 50:
                        continue
                    g = np.arange(t0, t1, 1000.0); c = np.interp(g, T, C); sp = np.abs(np.diff(c)); vb = np.interp(g[:-1] + 500, V[:, 0], V[:, 1])
                    if sp.std() < 1e-6 or vb.std() < 1e-6:
                        continue
                    res.append((1 - float(np.corrcoef(sp, vb)[0, 1]), f, b >= t1))
                res.sort()
                if res and res[0][0] < 0.05 and (len(res) == 1 or res[1][0] > 0.3):
                    rec.update(sens=[res[0][1]], come="ruota_vs_registro", err=round(res[0][0], 4), copre_fine=res[0][2], bordo=bordo)
        out[s] = rec
    os.makedirs(OUT, exist_ok=True)
    json.dump(out, open(ABBINA, "w"), indent=1)
    return out


def _bordo(s):
    d = s.split("_")[1]; hm = datetime.datetime.strptime(d + s.split("_")[2], "%Y%m%d%H%M%S"); best = None
    for f in glob.glob(D001 + f"/_asmile_bordo/asmile_{d}_*.jsonl") + glob.glob(D001 + f"/_log_{d}_*/asmile_*.jsonl"):
        try:
            t = datetime.datetime.strptime(os.path.basename(f)[7:22], "%Y%m%d_%H%M%S")
        except ValueError:
            continue
        e = abs((t - hm).total_seconds())
        if e < 120 and (best is None or e < best[1]):
            best = (f, e)
    return best and best[0]


def _vprof(f):
    import numpy as np
    out = []
    for l in open(f, errors="ignore"):
        if '"asmile_v1"' not in l:
            continue
        try:
            d = json.loads(l)
        except ValueError:
            continue
        if d.get("cosa") == "asmile_v1" and d.get("v") is not None and d.get("t_ms") is not None:
            out.append((d["t_ms"], d["v"]))
    return np.array(out) if out else None


def sensori_file(rec, scratch):
    """un solo CSV per il rigioco: se il giro sta in piu' file del hub, si incollano (stessa intestazione) nello scratch."""
    if len(rec["sens"]) == 1:
        return rec["sens"][0]
    p = os.path.join(scratch, "sensori_incollati.csv")
    with open(p, "w") as w:
        for j, f in enumerate(rec["sens"]):
            with open(f, errors="ignore") as fh:
                h = fh.readline()
                if j == 0:
                    w.write(h)
                for l in fh:
                    if "\x00" not in l:
                        w.write(l)
    return p


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--figlio", nargs=5)
    ap.add_argument("--sessioni", default="")
    ap.add_argument("--tutte", action="store_true")
    ap.add_argument("--rifai", action="store_true")
    ap.add_argument("--abbina", action="store_true", help="rifai l'abbinamento dei sensori")
    a = ap.parse_args()
    if a.figlio:
        return figlio(*a.figlio)
    os.makedirs(OUT, exist_ok=True)
    if not os.path.isdir(MODELLI):
        os.makedirs(MODELLI)
        for m in glob.glob(os.path.join(ALBERI["v130"], "modelli", "*.onnx")):
            os.symlink(m, os.path.join(MODELLI, os.path.basename(m)))
    A = abbina_sensori() if (a.abbina or not os.path.exists(ABBINA)) else json.load(open(ABBINA))
    ss = sorted(A) if a.tutte else [s for s in a.sessioni.split(",") if s]
    scratch = os.environ.get("ASMILE_SCRATCH", "/tmp")
    for s in ss:
        rec = A.get(s)
        if not rec or not rec.get("sens"):
            print(json.dumps(dict(sessione=s, fuori="nessun file del hub sul Mac")), flush=True); continue
        if s.startswith(FINTE):
            print(json.dumps(dict(sessione=s, fuori="nome con l'orologio finto (giorno vero incerto)")), flush=True); continue
        p = os.path.join(OUT, f"{s}.pkl.gz")
        if os.path.exists(p) and not a.rifai:
            continue
        if gb_liberi() < MIN_GB:
            print(json.dumps(dict(stop=f"disco {gb_liberi():.1f} GB < {MIN_GB}")), flush=True); return
        alb = ALBERI["c2"] if s in SOLO_C2 else ALBERI["v130"]
        tmp = os.path.join(scratch, "st130_" + s); os.makedirs(tmp, exist_ok=True)
        sens = sensori_file(rec, tmp)
        env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1")
        r = subprocess.run([sys.executable, os.path.abspath(__file__), "--figlio", alb, s, sens, tmp, p], capture_output=True, text=True, env=env)
        righe = [l for l in r.stdout.splitlines() if l.startswith("{")]
        print(righe[-1] if righe else json.dumps(dict(sessione=s, errore=(r.stderr or "")[-800:])), flush=True)
        shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    main()
