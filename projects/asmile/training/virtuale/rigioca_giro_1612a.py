#!/usr/bin/env python3
"""rigioca_giro_1612a.py — copia di rigioca_giro_1412.py per il giro delle 18:13 del 14/12 (Asmile v1.2.7 su #001, session_20261216_102929).
(solo Mac, Pi non toccato) rigioco con le REGOLE della v1.2.7 (quella che girava: controllo di quanto il rigioco riproduce il bordo),
negli STESSI istanti delle decisioni di bordo. Zero sterzo dell'epoca 14/12 15:37 (centro 7680).

  bordo     la visione di bordo (s4m + piccolino stereo, codice e modelli del PACCHETTO ~/asmile_rilasci/asmile-v1.2.7/files, uguali
            a quelli che giravano alle 18:13) rifatta sul video registrato negli istanti delle righe 'asmile_v1' del registro di bordo
            (come training/virtuale/asmile_v1_2_3/estrai_giro_bordo.py): Z 36x64 dalle DUE camere + classi vecchie di eta_classi_s.
            -> ~/.asmile_seg_models/pi/runs/tempo_v5/bordo_g1612a_102929_video.npz
  regole    rigioco delle regole (come pi/autonomous/proposte/asmile_v1_2_3/prove/rigioca_giro_unito.py --catena v1: righe del
            sensor_hub del giro ad AsmileV1Ombra.sensore, v = quella del registro di bordo, E3 col freno di Asmile tenuto) col codice
            del pacchetto scelto (--pkg asmile-v1.2.7).
            -> asmile-loggers/_maestro_giro_1612a/rigioco_<pkg>.json (serie per decisione: azione, regola, motivo, sterzo + bordo)
Uso: ~/.asmile_depth_venv/bin/python training/virtuale/rigioca_giro_1612a.py bordo
     ~/.asmile_depth_venv/bin/python training/virtuale/rigioca_giro_1612a.py regole --pkg asmile-v1.2.7
"""
import argparse, csv, json, os, sys, time
from collections import deque
import numpy as np

QUI = os.path.dirname(os.path.abspath(__file__))
ASM = os.path.abspath(os.path.join(QUI, "..", ".."))
RIL = os.path.expanduser("~/asmile_rilasci")
RUN = os.path.expanduser("~/.asmile_seg_models/pi/runs/tempo_v5")
LOGS = os.path.join(ASM, "asmile-loggers", "asmile-001")
B = os.path.join(ASM, "asmile-loggers", "_maestro_giro_1612a")
SESS, MOTO = "session_20261216_102929", "video"
REG = os.path.join(LOGS, "giro_20261216_1029_registri", "asmile_20261216_102929.jsonl")
SENS = os.path.join(LOGS, "giro_20261216_1029_registri", "sensors_20261216_102613.csv")
QUANDO = "2026-12-16T10:29:00"                  # epoca sterzo del giro: 14/12 15:37, centro 7680 (sterzo_calib del registro)
NPZ = os.path.join(RUN, f"bordo_g1612a_{SESS[-6:]}_{MOTO}.npz")
PREF = ""
if os.environ.get("GIRO") == "1412c":            # 16/12: stesso rigioco sul giro 14/12 18:13 (serie dei margini per la proposta sterzo D037)
    SESS = "session_20261214_181315"
    REG = os.path.join(LOGS, "giro_20261214_1813_registri", "asmile_20261214_181315.jsonl")
    SENS = os.path.join(LOGS, "giro_20261214_1813_registri", "sensors_20261214_175012.csv")
    QUANDO = "2026-12-14T18:13:00"
    NPZ = os.path.join(RUN, f"bordo_g1412c_{SESS[-6:]}_{MOTO}.npz")
    PREF = "1412c_"
PKG_BORDO = os.path.join(RIL, "asmile-v1.2.7_corretta_non_firmata_20261216", "files")
if os.environ.get("GIRO") == "1525":             # 16/12 sera: giro 15:25 con la v1.2.8 (visione di bordo del pacchetto v1.2.8)
    SESS = "session_20261216_152540"
    REG = os.path.join(LOGS, "giro_20261216_1525_registri", "asmile_20261216_152544.jsonl")
    SENS = os.path.join(LOGS, "giro_20261216_1525_registri", "sensors_20261216_152303.csv")
    QUANDO = "2026-12-16T15:25:00"
    NPZ = os.path.join(RUN, f"bordo_g1612b_{SESS[-6:]}_{MOTO}.npz")
    PREF = "1525_"
    PKG_BORDO = os.path.join(ASM, "pi", "autonomous", "proposte", "asmile_v1_2_8")
for _g, _s, _r in (("1637", "163753", "163757"), ("1642", "164246", "164246")):     # 16/12 sera: giri v1.2.8b (rapporto v1.2.8c)
    if os.environ.get("GIRO") == _g:
        SESS = f"session_20261216_{_s}"
        REG = os.path.join(LOGS, f"giro_20261216_{_g}_registri", f"asmile_20261216_{_r}.jsonl")
        SENS = os.path.join(LOGS, f"giro_20261216_{_g}_registri", "sensors_20261216_162710.csv")
        QUANDO = "2026-12-16T16:37:00"
        NPZ = os.path.join(RUN, f"bordo_g1612c_{SESS[-6:]}_{MOTO}.npz")
        PREF = f"{_g}_"
        PKG_BORDO = os.path.join(ASM, "pi", "autonomous", "proposte", "asmile_v1_2_8")
if os.environ.get("GIRO") == "1912":            # 19/12 14:46 (v1.2.9 su #001, orologio finto 30/10): rigioco per la v1.2.10 (D049-D050)
    SESS = "giro_20261219_1446_video"            # copia del maestro di session_20261030_180037 (video destro fino a 188 MB su 278)
    _R = os.path.join(LOGS, "giro_20261219_1446_registri", "raw")
    REG = os.path.join(_R, "asmile", "asmile_20261030_180042.jsonl")
    SENS = os.path.join(_R, "sensors", "sensors_20261030_180026_dccc93f6.csv")
    QUANDO = "2026-12-19T14:46:00"
    NPZ = os.path.join(RUN, f"bordo_g1912_144600_{MOTO}.npz")
    PREF = "1912_"
    PKG_BORDO = os.path.expanduser("~/asmile_rilasci/_albero_v1_2_10")
FRENI = ("frena_dolce", "stop_linea", "emergenza")
SCR = os.environ.get("SCRATCH", "/tmp")


def passi_bordo():
    eta, dec = {}, {}
    for l in open(REG):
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


def passo_bordo():
    pkg = PKG_BORDO
    sys.path[:0] = [os.path.join(pkg, "pi", "autonomous"), os.path.join(pkg, "logger", "depth")]
    from stereo_common import Calib
    from asmile import camere, ingresso, depth, segmentazione
    M = json.load(open(os.path.join(pkg, "config", "asmile_001.json"))); P = M["pacchetti"]
    cal = Calib.load(os.path.join(pkg, M["calib"])); R = cal.rectify()
    n = float(np.linalg.norm(cal.T)); fB = R["focal_px"] * n / (1000.0 if n > 10 else 1.0)
    ing = ingresso.Ingresso(R)
    dep = depth.Depth(os.path.join(pkg, "modelli", P["depth"]["modello"]), fB, 4)
    seg = segmentazione.Segmentazione(os.path.join(pkg, "modelli", P["segmentazione"]["modello"]), 4)
    passi = passi_bordo()
    d = os.path.join(SCR, f"replay_g1612a_{PREF}{MOTO}"); os.makedirs(d, exist_ok=True)
    sd = os.path.join(LOGS, SESS)
    for lato in ("left", "right"):                 # camere.Replay vuole <d>_<lato>.h264 e <d>/frames_<lato>.csv
        for src, dst in ((f"{sd}/video_{lato}.h264", f"{d}_{lato}.h264"), (f"{sd}/frames_{lato}.csv", f"{d}/frames_{lato}.csv")):
            if not os.path.lexists(dst):
                os.symlink(src, dst)
    rp = camere.Replay(d)
    buf = deque(maxlen=30)
    T, V, ETA, CL, ZZ, FI = [], [], [], [], [], []
    cache = {}; t0 = time.time()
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
        disp = dep.disparita(rif, ing(gL, "altra"))
        Z = dep.griglia(disp, 64, 36)
        T.append(t_ms); V.append(v); ETA.append(eta); CL.append(cache[fc]); ZZ.append(Z.astype(np.float16)); FI.append(fi)
    rp.chiudi()
    np.savez_compressed(NPZ, t_ms=np.array(T, np.int64), v=np.array(V, np.float32), eta=np.array(ETA, np.float32),
                        classi=np.array(CL, np.uint8), Z=np.array(ZZ, np.float16), fi=np.array(FI, np.int32),
                        f=R["focal_px"], cx=R["P1"][0, 2], cy=R["P1"][1, 2])
    print(f"g1612a: {len(T)} decisioni su {len(passi)} di bordo, {time.time() - t0:.0f} s -> {NPZ}", flush=True)


class RegFinto:
    def __init__(self):
        self.righe = []

    def scrivi(self, cosa, **d):
        self.righe.append(dict(cosa=cosa, **d))


def passo_regole(nome_pkg):
    T = os.path.join(RIL, nome_pkg, "files")
    for p in (os.path.join(T, "pi", "steering"), os.path.join(T, "logger", "depth"), os.path.join(T, "training", "traiettoria"),
              os.path.join(T, "pi", "autonomous"), os.path.join(T, "training", "virtuale")):
        sys.path.insert(0, p)
    import asmile_v1_ombra as OM
    assert os.path.dirname(OM.__file__) == os.path.join(T, "training", "virtuale"), OM.__file__
    from corridoio_due_letture import carica_calib
    z = np.load(NPZ)
    BORDO = {}
    for t, (v, eta, d) in passi_bordo().items():
        BORDO[t] = (d["azione"], d["regola"], d["motivo"], d.get("sterzo_lato"), d.get("sterzo_m"))
    t0, t1 = int(z["t_ms"][0]) - 5000, int(z["t_ms"][-1]) + 10
    righe = []
    with open(SENS, errors="ignore") as f:
        for r in csv.DictReader(f):
            try:
                t = float(r["t_ms"])
            except (TypeError, ValueError):
                continue
            if t0 <= t <= t1:
                righe.append((t, r))
    reg = RegFinto()
    f, cx, cy = float(z["f"]), float(z["cx"]), float(z["cy"])
    om = OM.AsmileV1Ombra(reg, f, cx, cy, os.path.join(T, "config", "montaggio_camera_001.json"), calib=carica_calib("asmile-001", quando=QUANDO))
    if not om.attiva:
        raise SystemExit(f"Asmile v1 non partito: {reg.righe}")
    PRESA = {}
    RA = om.AN.RA
    fn = RA.decidi

    def decidi_e_tieni(st):
        PRESA["st"] = st
        return fn(st)
    RA.decidi = decidi_e_tieni
    j = 0; seq = 0; freno_da = None; a_chiesta = 0.0; ser = []; ts = time.time()
    for n in range(len(z["t_ms"])):
        tm = int(z["t_ms"][n])
        while j < len(righe) and righe[j][0] <= tm:
            om.sensore(righe[j][1]); j += 1
        tt = tm / 1000.0
        a_prop = (min(a_chiesta, 1.6) if (freno_da is not None and tt - freno_da >= 1.1) else 0.0)
        om.catena.a_freno_proprio = a_prop
        seq += 1
        v = float(z["v"][n])
        dec = om.passo(seq, tm, v, z["classi"][n], z["Z"][n].astype(np.float32))
        if dec is None:
            continue
        if dec["azione"] in FRENI:
            freno_da = tt if freno_da is None else freno_da; a_chiesta = dec.get("decel") or 0.68
        else:
            freno_da = None
        st = PRESA.get("st", {})
        b = BORDO.get(tm)
        ser.append(dict(t=round(tt, 3), v=round(v, 2), az=dec["azione"], reg=dec["regola"], mot=dec["motivo"][:220], decel=dec.get("decel"),
                        sl=dec.get("sterzo_lato"), sm=round(dec.get("sterzo_m") or 0.0, 2), ten=bool(dec.get("tenuta")),
                        k=round(st.get("k", 0.0), 3),
                        # 16/12: perche' lo STOP non e' stato preso (pixel della classe linea di stop, scarti di linea_stop_terra / scritta_stop)
                        stop_px=int((z["classi"][n] == om.catena.R.id["linea di stop a terra"]).sum()),
                        ls_scarto=getattr(om.catena.R, "ls_scarto", None), sc_scarto=getattr(om.catena.R, "sc_scarto", None),
                        ls_forma=getattr(om.catena.R, "ls_forma", None), ls_dentro=getattr(om.catena.R, "ls_dentro", None),
                        cartello_px=int((z["classi"][n] == om.catena.R.id["cartello stop"]).sum()),
                        margini=st.get("margini"),
                        bordo=None if b is None else dict(az=b[0], reg=b[1], mot=b[2][:160], sl=b[3], sm=b[4])))
    out = os.path.join(B, f"rigioco_{PREF}{nome_pkg}.json")
    json.dump(dict(pkg=nome_pkg, serie=ser), open(out, "w"), default=str)
    ug = [x for x in ser if x["bordo"]]
    same = sum(1 for x in ug if x["az"] == x["bordo"]["az"] and x["reg"] == x["bordo"]["reg"])
    print(f"{nome_pkg}: {len(ser)} decisioni in {time.time() - ts:.0f} s; uguali al bordo {same}/{len(ug)} = {same / max(len(ug), 1):.1%} -> {out}")


if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("passo"); ap.add_argument("--pkg", default="asmile-v1.2.7")
    a = ap.parse_args()
    passo_bordo() if a.passo == "bordo" else passo_regole(a.pkg)
