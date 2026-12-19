#!/usr/bin/env python3
"""rigioca_v1_2_8.py — (16/12, solo Mac, Pi non toccato, niente SAM 3) rigioco VELOCE delle regole v1.2.7 / v1.2.8 sui giri di #001.

Come rigioca_v1_2_7.py (visione di BORDO gia' rifatta sul video: bordo_<giro>_*.npz; righe del sensor_hub ad AsmileV1Ombra.sensore;
v del registro di bordo; E3 col freno di Asmile tenuto), ma:
  - solo i TRATTI IN MOVIMENTO: le decisioni con la bici ferma da piu' di 3 s si saltano (le tracce ripartono 3 s prima della
    ripartenza: la storia che serve alle regole e' di 1,5 s);
  - --finestre a-b,c-d (secondi del giro, orologio t_ms/1000): solo quei tratti (+3 s prima) per le prove mirate;
  - --sterzo-ombra a-b: in quei secondi lo sterzo NON e' disponibile per le regole (come il 16/12 dalle 10:34:02, encoder 'saltato'):
    serve a provare "sterzo non disponibile -> frena" (D038.4);
  - serie per decisione con margini, gradi di sterzo chiesti, oggetti vicini e scarti, e lo scarto della linea di stop.
Giri: g1112 (11/12), g1412c (14/12 18:13), g1612a (16/12 10:29).
Uso: ~/.asmile_depth_venv/bin/python training/virtuale/rigioca_v1_2_8.py g1612a --albero <dir> --tag v128 [--finestre ...]
Uscita: asmile-loggers/_maestro_v1_2_8/rigioco_<giro>_<tag>.json
"""
import argparse, csv, glob, json, os, sys, time
import numpy as np

QUI = os.path.dirname(os.path.abspath(__file__))
ASM = os.path.abspath(os.path.join(QUI, "..", ".."))
RUN = os.path.expanduser("~/.asmile_seg_models/pi/runs/tempo_v5")
LOGS = os.path.join(ASM, "asmile-loggers", "asmile-001")
OUT = os.path.join(ASM, "asmile-loggers", "_maestro_v1_2_8")
GIRI = {
    "g1112": dict(npz="bordo_g1112_*.npz", reg=[os.path.join(LOGS, "giro_20261211_registri", f) for f in ("asmile_20261211_143049.jsonl", "asmile_20261211_145545.jsonl")],
                  sens=os.path.join(LOGS, "giro_20261211_registri", "sensors_20261030_180021_e49ffbba.csv"), quando="2026-12-11T14:30:00"),
    "g1412c": dict(npz="bordo_g1412c_181315_video.npz", reg=[os.path.join(LOGS, "giro_20261214_1813_registri", "asmile_20261214_181315.jsonl")],
                   sens=os.path.join(LOGS, "giro_20261214_1813_registri", "sensors_20261214_175012.csv"), quando="2026-12-14T18:13:00"),
    "g1612a": dict(npz="bordo_g1612a_102929_video.npz", reg=[os.path.join(LOGS, "giro_20261216_1029_registri", "asmile_20261216_102929.jsonl")],
                   sens=os.path.join(LOGS, "giro_20261216_1029_registri", "sensors_20261216_102613.csv"), quando="2026-12-16T10:29:00"),
    # 16/12 sera: giro 15:25 con la v1.2.8 (npz da GIRO=1525 rigioca_giro_1612a.py bordo)
    "g1612b": dict(npz="bordo_g1612b_152540_video.npz", reg=[os.path.join(LOGS, "giro_20261216_1525_registri", "asmile_20261216_152544.jsonl")],
                   sens=os.path.join(LOGS, "giro_20261216_1525_registri", "sensors_20261216_152303.csv"), quando="2026-12-16T15:25:00"),
    # 16/12 sera: giri 16:37 e 16:42 con la v1.2.8b (npz da GIRO=1637/1642 rigioca_giro_1612a.py bordo)
    "g1637": dict(npz="bordo_g1612c_163753_video.npz", reg=[os.path.join(LOGS, "giro_20261216_1637_registri", "asmile_20261216_163757.jsonl")],
                  sens=os.path.join(LOGS, "giro_20261216_1637_registri", "sensors_20261216_162710.csv"), quando="2026-12-16T16:37:00"),
    "g1642": dict(npz="bordo_g1612c_164246_video.npz", reg=[os.path.join(LOGS, "giro_20261216_1642_registri", "asmile_20261216_164246.jsonl")],
                  sens=os.path.join(LOGS, "giro_20261216_1642_registri", "sensors_20261216_162710.csv"), quando="2026-12-16T16:42:00"),
    "g1912": dict(npz="bordo_g1912_144600_video.npz", reg=[os.path.join(LOGS, "giro_20261219_1446_registri", "raw", "asmile", "asmile_20261030_180042.jsonl")],
                  sens=os.path.join(LOGS, "giro_20261219_1446_registri", "raw", "sensors", "sensors_20261030_180026_dccc93f6.csv"), quando="2026-12-19T14:46:00"),
}
FRENI = ("frena_dolce", "stop_linea", "emergenza")
FERMO_S, PRIMA_S = 3.0, 3.0


class RegFinto:
    def __init__(self):
        self.righe = []

    def scrivi(self, cosa, **d):
        self.righe.append(dict(cosa=cosa, **d))


def leggi_sensori(path, t0, t1):
    out = []
    with open(path, errors="ignore") as f:
        for r in csv.DictReader(f):
            try:
                t = float(r["t_ms"])
            except (TypeError, ValueError):
                continue
            if t0 <= t <= t1:
                out.append((t, r))
    return out


def decisioni_bordo(regs):
    D = {}
    for f in regs:
        for l in open(f):
            if '"asmile_v1"' not in l:
                continue
            try:
                d = json.loads(l)
            except ValueError:
                continue
            if d.get("cosa") == "asmile_v1":
                D[d["t_ms"]] = (d["azione"], d["regola"], d["motivo"][:140])
    return D


def intervalli(s):
    out = []
    for p in (s or "").split(","):
        if p.strip():
            a, b = p.split("-")
            out.append((float(a), float(b)))
    return out


def da_tenere(T, V, fin):
    """indici delle decisioni da rigiocare: in moto (o fermi da meno di FERMO_S) e PRIMA_S prima di ogni ripartenza; dentro le finestre."""
    t = T / 1000.0
    n = len(t)
    moto = V >= 0.3
    keep = np.zeros(n, bool)
    ult_moto = -1e9
    for i in range(n):
        if moto[i]:
            ult_moto = t[i]
        keep[i] = moto[i] or (t[i] - ult_moto) <= FERMO_S
    # PRIMA_S prima di ogni ripartenza
    for i in np.where(moto)[0]:
        keep |= (t >= t[i] - PRIMA_S) & (t <= t[i])
    if fin:
        f = np.zeros(n, bool)
        for a, b in fin:
            f |= (t >= a - PRIMA_S) & (t <= b)
        keep &= f
    return keep


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("giro"); ap.add_argument("--albero", required=True); ap.add_argument("--tag", required=True)
    ap.add_argument("--finestre", default=""); ap.add_argument("--sterzo-ombra", default=""); ap.add_argument("--tutti", action="store_true"); ap.add_argument("--dump", default="")
    a = ap.parse_args()
    G = GIRI[a.giro]; T = os.path.abspath(os.path.expanduser(a.albero))
    for p in (os.path.join(T, "pi", "steering"), os.path.join(T, "logger", "depth"), os.path.join(T, "training", "traiettoria"),
              os.path.join(T, "pi", "autonomous"), os.path.join(T, "training", "virtuale")):
        sys.path.insert(0, p)
    import asmile_v1_ombra as OM
    assert os.path.dirname(os.path.abspath(OM.__file__)) == os.path.join(T, "training", "virtuale"), OM.__file__
    from corridoio_due_letture import carica_calib
    pezzi = sorted(glob.glob(os.path.join(RUN, G["npz"])))
    if not pezzi:
        raise SystemExit(f"manca {G['npz']} in {RUN}")
    sess = {}
    for p in pezzi:
        sess.setdefault(os.path.basename(p).split("_")[2], []).append(p)
    fin, s_ombra, dump = intervalli(a.finestre), intervalli(a.sterzo_ombra), intervalli(a.dump)
    BORDO = decisioni_bordo(G["reg"])
    PRESA = {}
    ser = []; t_start = time.time(); errori = []; n_tot = n_fatti = 0
    for s, lista in sorted(sess.items()):
        Z = [np.load(p) for p in lista]
        Z.sort(key=lambda z: int(z["t_ms"][0]))
        t0, t1 = int(Z[0]["t_ms"][0]) - 5000, int(Z[-1]["t_ms"][-1]) + 10
        righe = leggi_sensori(G["sens"], t0, t1)
        reg = RegFinto()
        f, cx, cy = float(Z[0]["f"]), float(Z[0]["cx"]), float(Z[0]["cy"])
        om = OM.AsmileV1Ombra(reg, f, cx, cy, os.path.join(T, "config", "montaggio_camera_001.json"),
                              calib=carica_calib("asmile-001", quando=G["quando"]))
        if not om.attiva:
            raise SystemExit(f"Asmile v1 non partito: {reg.righe}")
        RA = om.AN.RA
        if not getattr(RA.decidi, "_presa", False):
            fn = RA.decidi

            def decidi_e_tieni(st, fn=fn):
                PRESA["st"] = st
                return fn(st)
            decidi_e_tieni._presa = True
            RA.decidi = decidi_e_tieni
        j = 0; seq = 0; freno_da = None; a_chiesta = 0.0; t_ult = None
        for z in Z:
            TT, VV = z["t_ms"].astype(np.int64), z["v"].astype(np.float32)
            keep = np.ones(len(TT), bool) if a.tutti else da_tenere(TT, VV, fin)
            CL, ZZ = z["classi"], z["Z"]
            for n in range(len(TT)):
                n_tot += 1
                tm = int(TT[n]); tt = tm / 1000.0
                if not keep[n]:
                    continue
                if t_ult is not None and tt - t_ult > 1.0:
                    # salto (tratto fermo o fuori finestra): si riparte puliti come un'accensione, ma coi sensori fino a qui
                    om = OM.AsmileV1Ombra(reg, f, cx, cy, os.path.join(T, "config", "montaggio_camera_001.json"),
                                          calib=carica_calib("asmile-001", quando=G["quando"]))
                    RA = om.AN.RA
                    j = max(0, j)
                    while j > 0 and righe[j - 1][0] > tm - 5000:
                        j -= 1
                    freno_da = None
                t_ult = tt
                while j < len(righe) and righe[j][0] <= tm:
                    om.sensore(righe[j][1]); j += 1
                n_fatti += 1
                a_prop = (min(a_chiesta, 1.6) if (freno_da is not None and tt - freno_da >= 1.1) else 0.0)
                om.catena.a_freno_proprio = a_prop
                if hasattr(om, "sterzo_disponibile"):
                    om.sterzo_disponibile(not any(x <= tt <= y for x, y in s_ombra), "rigioco: sterzo in ombra")
                seq += 1
                v = float(VV[n])
                dec = om.passo(seq, tm, v, CL[n], ZZ[n].astype(np.float32))
                if dec is None:
                    continue
                if dec["azione"] in FRENI:
                    freno_da = tt if freno_da is None else freno_da; a_chiesta = dec.get("decel") or 0.68
                else:
                    freno_da = None
                st = PRESA.get("st", {})
                ogg = []
                for o in st.get("oggetti", ()):
                    if o["d"] <= 8.0 and o["xr1"] >= -1.6 and o["xr0"] <= 1.6:
                        ok, rid = RA.filtra(o, st)
                        ogg.append(dict(id=o.get("id"), c=o.get("classe"), cat=o.get("cat"), d=round(o["d"], 2), x=[round(o["xr0"], 2), round(o["xr1"], 2)],
                                        xa=[o.get("xa0"), o.get("xa1")], n=o.get("n"), eta=round(o.get("eta_s", 0), 2), occl=o.get("occlusione_ok"),
                                        ten=ok, perche=rid))
                R = om.catena.R
                if any(x <= tt <= y for x, y in dump):
                    for o in st.get("oggetti", ()):
                        if o["d"] <= 6.0 and o["xr1"] >= -1.6 and o["xr0"] <= 1.6:
                            print(round(tt, 2), round(v, 2), dec["azione"], dec["regola"], RA.filtra(o, st),
                                  {k: (round(x, 2) if isinstance(x, float) else x) for k, x in o.items() if not isinstance(x, (list, dict, np.ndarray))})
                b = BORDO.get(tm)
                ser.append(dict(t=round(tt, 3), v=round(v, 2), az=dec["azione"], reg=dec["regola"], mot=dec["motivo"][:260], decel=dec.get("decel"),
                                oid=dec.get("oid"), pc=bool(dec.get("precarica")), sl=dec.get("sterzo_lato"), sm=round(dec.get("sterzo_m") or 0.0, 2),
                                sg=dec.get("sterzo_gradi"), ten=bool(dec.get("tenuta")), k=round(st.get("k", 0.0), 3),
                                marg=[None if x is None else round(x, 2) for x in st.get("margini", (None, None))],
                                ferma=bool(st.get("ferma")), ogg=ogg[:12], sess=s,
                                stop=dict(L=st.get("linea_stop"), ls=getattr(R, "ls_scarto", None), sc=getattr(R, "sc_scarto", None),
                                          px=int((CL[n] == R.id["linea di stop a terra"]).sum()) if "linea di stop a terra" in R.id else None),
                                bordo=None if b is None else dict(az=b[0], reg=b[1], mot=b[2])))
        errori += [r for r in reg.righe if "errore" in r["cosa"] or "spento" in r["cosa"]]
    os.makedirs(OUT, exist_ok=True)
    out = os.path.join(OUT, f"rigioco_{a.giro}_{a.tag}.json")
    json.dump(dict(giro=a.giro, albero=T, tag=a.tag, regole=os.environ.get("ASMILE_REGOLE"), finestre=a.finestre, sterzo_ombra=a.sterzo_ombra,
                   serie=ser, errori=errori[:20]), open(out, "w"), default=str)
    print(f"{a.giro} {a.tag}: {n_fatti}/{n_tot} fotogrammi rigiocati, {len(ser)} decisioni in {time.time() - t_start:.0f} s; errori {len(errori)} -> {out}", flush=True)
    if errori:
        print("ERRORI:", errori[:3])


if __name__ == "__main__":
    main()
