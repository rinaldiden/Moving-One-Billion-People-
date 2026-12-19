#!/usr/bin/env python3
"""esame_v1_2_11.py — (19/12 sera, solo Mac, Pi non toccato, niente SAM 3, niente MPS) ESAME FISSO delle REGOLE prima della firma v1.2.11.

Rigioca la BASE (v1.2.10, ~/asmile_rilasci/_albero_v1_2_10) e la NUOVA (un albero con i file del lavoro regole) sugli STESSI giri, con la
stessa visione di bordo rifatta sul video (cache), e confronta per episodio e per tratto.

  bordo  <giro>            la visione di bordo (seg + stereo del pacchetto v1.2.10, codice e modelli uguali a #001) rifatta sul video
                           negli istanti delle righe 'asmile_v1' del registro di bordo (come rigioca_giro_1612a.py bordo). UNA volta, su CPU
                           con nice: cache in asmile-loggers/asmile-001/_maestro_v1_2_11/<sessione>/bordo_video.npz (la riusa OMBRA_STRADA)
  regole <giro> --albero <dir> --tag <t>
                           rigioco delle regole (come rigioca_v1_2_8.py: sensor_hub ad AsmileV1Ombra.sensore, v del registro, E3 col
                           freno di Asmile tenuto) -> asmile-loggers/asmile-001/_maestro_v1_2_11/rigiochi_regole/rigioco_<giro>_<tag>.json
  esame  --base <tag> --nuova <tag>
                           episodi fissi del giro di notte (furgone, cordolo, auto ferma, pilastro, Jeep, STOP, persone) e conti di GIORNO
                           (frenate / emergenze / pre-carica / sterzate per regola, frenate di Daniele prese prima/dopo, frenate nuove)
                           -> prove_v1_2_11/regole/esame_v1_2_11.json + .md (con altri tag: esame_v1_2_11_<base>_vs_<nuova>)
Varianti provate e tolte (TIENI IL BUONO): ASMILE_D020_GIRA=1, ASMILE_B1V=1; ASMILE_VT=0 toglie veicolo intero + bordo tenuto.
Giri: n1912 (19/12 18:05 notte, v1.2.10), g1912 (19/12 14:46 giorno, v1.2.9), g1637 / g1642 (16/12 giorno, v1.2.8b).
Tempi del giro di notte = secondi dal primo fotogramma del video (t_ms 11961733).
Uso: nice -n 10 ~/.asmile_depth_venv/bin/python training/virtuale/esame_v1_2_11.py bordo n1912 < /dev/null
"""
import argparse, csv, json, os, sys, time
from collections import deque
import numpy as np

QUI = os.path.dirname(os.path.abspath(__file__))
ASM = os.path.abspath(os.path.join(QUI, "..", ".."))
BASE = os.path.expanduser("~/asmile_rilasci/_albero_v1_2_10")
RUN = os.path.expanduser("~/.asmile_seg_models/pi/runs/tempo_v5")
LOGS = os.path.join(ASM, "asmile-loggers", "asmile-001")
CACHE = os.path.join(LOGS, "_maestro_v1_2_11")
OUT = os.path.join(QUI, "prove_v1_2_11", "regole")          # numeri dell'esame (repo, piccoli)
RIG = os.path.join(CACHE, "rigiochi_regole")                   # serie complete dei rigiochi (fuori dal repo)
T0_NOTTE = 11961733                       # t_ms del primo fotogramma del video session_20261219_180454

_R14 = os.path.join(LOGS, "giro_20261219_1446_registri", "raw")
_R18 = os.path.join(LOGS, "giro_20261219_1805_registri")
GIRI = {
    "n1912": dict(sess=os.path.join(LOGS, "session_20261219_180454"), npz=os.path.join(CACHE, "session_20261219_180454", "bordo_video.npz"),
                  reg=[os.path.join(_R18, "asmile_20261219_180455.jsonl")], sens=os.path.join(_R18, "sensors_20261219_173808.csv"),
                  att=os.path.join(_R18, "attivo_20261219_180453.csv"), quando="2026-12-19T18:05:00", notte=True),
    "g1912": dict(npz=os.path.join(RUN, "bordo_g1912_144600_video.npz"), reg=[os.path.join(_R14, "asmile", "asmile_20261030_180042.jsonl")],
                  sens=os.path.join(_R14, "sensors", "sensors_20261030_180026_dccc93f6.csv"),
                  att=os.path.join(_R14, "limiter_v3", "attivo_20261030_180035.csv"), quando="2026-12-19T14:46:00"),
    "g1637": dict(npz=os.path.join(RUN, "bordo_g1612c_163753_video.npz"),
                  reg=[os.path.join(LOGS, "giro_20261216_1637_registri", "asmile_20261216_163757.jsonl")],
                  sens=os.path.join(LOGS, "giro_20261216_1637_registri", "sensors_20261216_162710.csv"), quando="2026-12-16T16:37:00"),
    "g1642": dict(npz=os.path.join(RUN, "bordo_g1612c_164246_video.npz"),
                  reg=[os.path.join(LOGS, "giro_20261216_1642_registri", "asmile_20261216_164246.jsonl")],
                  sens=os.path.join(LOGS, "giro_20261216_1642_registri", "sensors_20261216_162710.csv"), quando="2026-12-16T16:37:00"),
}
FRENI = ("frena_dolce", "stop_linea", "emergenza")


# ------------------------------------------------------------------------------------------------ bordo (cache della visione)
def passi_bordo(reg):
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


def bordo(giro):
    G = GIRI[giro]
    pkg = BASE
    sys.path[:0] = [os.path.join(pkg, "pi", "autonomous"), os.path.join(pkg, "logger", "depth")]
    from stereo_common import Calib
    from asmile import camere, ingresso, depth, segmentazione
    M = json.load(open(os.path.join(pkg, "config", "asmile_001.json"))); P = M["pacchetti"]
    cal = Calib.load(os.path.join(pkg, M["calib"])); R = cal.rectify()
    n = float(np.linalg.norm(cal.T)); fB = R["focal_px"] * n / (1000.0 if n > 10 else 1.0)
    ing = ingresso.Ingresso(R)
    dep = depth.Depth(os.path.join(pkg, "modelli", P["depth"]["modello"]), fB, 4)
    seg = segmentazione.Segmentazione(os.path.join(pkg, "modelli", P["segmentazione"]["modello"]), 4)
    passi = passi_bordo(G["reg"][0])
    rp = camere.Replay(G["sess"])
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
        if len(T) % 200 == 0:
            print(f"  {len(T)}/{len(passi)} ({time.time() - t0:.0f} s)", flush=True)
    rp.chiudi()
    os.makedirs(os.path.dirname(G["npz"]), exist_ok=True)
    np.savez_compressed(G["npz"], t_ms=np.array(T, np.int64), v=np.array(V, np.float32), eta=np.array(ETA, np.float32),
                        classi=np.array(CL, np.uint8), Z=np.array(ZZ, np.float16), fi=np.array(FI, np.int32),
                        f=R["focal_px"], cx=R["P1"][0, 2], cy=R["P1"][1, 2])
    json.dump(dict(giro=giro, sessione=os.path.basename(G["sess"]), pacchetto=pkg, decisioni=len(T), di_bordo=len(passi),
                   modelli=P, s=round(time.time() - t0)), open(os.path.join(os.path.dirname(G["npz"]), "LEGGIMI_bordo.json"), "w"), indent=1)
    print(f"{giro}: {len(T)} decisioni su {len(passi)} di bordo, {time.time() - t0:.0f} s -> {G['npz']}", flush=True)


# ------------------------------------------------------------------------------------------------ regole (rigioco)
class RegFinto:
    def __init__(self):
        self.righe = []

    def scrivi(self, cosa, **d):
        if cosa != "asmile_v1":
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
                D[d["t_ms"]] = (d["azione"], d["regola"], (d.get("motivo") or "")[:120], bool(d.get("precarica")))
    return D


def da_tenere(T, V, fermo_s=3.0, prima_s=3.0):
    t = T / 1000.0
    moto = V >= 0.3
    keep = np.zeros(len(t), bool); ult = -1e9
    for i in range(len(t)):
        if moto[i]:
            ult = t[i]
        keep[i] = moto[i] or (t[i] - ult) <= fermo_s
    for i in np.where(moto)[0]:
        keep |= (t >= t[i] - prima_s) & (t <= t[i])
    return keep


def regole(giro, albero, tag):
    G = GIRI[giro]; T = os.path.abspath(os.path.expanduser(albero))
    for p in (os.path.join(T, "pi", "steering"), os.path.join(T, "logger", "depth"), os.path.join(T, "training", "traiettoria"),
              os.path.join(T, "pi", "autonomous"), os.path.join(T, "training", "virtuale")):
        sys.path.insert(0, p)
    import asmile_v1_ombra as OM
    assert os.path.dirname(os.path.abspath(OM.__file__)) == os.path.join(T, "training", "virtuale"), OM.__file__
    from corridoio_due_letture import carica_calib
    z = np.load(G["npz"])
    TT, VV = z["t_ms"].astype(np.int64), z["v"].astype(np.float32)
    CL, ZZ = z["classi"], z["Z"]
    f, cx, cy = float(z["f"]), float(z["cx"]), float(z["cy"])
    righe = leggi_sensori(G["sens"], int(TT[0]) - 5000, int(TT[-1]) + 10)
    reg = RegFinto()
    mont = os.path.join(T, "config", "montaggio_camera_001.json")
    nuovo = lambda: OM.AsmileV1Ombra(reg, f, cx, cy, mont, calib=carica_calib("asmile-001", quando=G["quando"]))
    om = nuovo()
    if not om.attiva:
        raise SystemExit(f"Asmile v1 non partito: {reg.righe}")
    PRESA = {}
    RA = om.AN.RA
    fn = RA.decidi

    def decidi_e_tieni(st, fn=fn):
        PRESA["st"] = st
        return fn(st)
    RA.decidi = decidi_e_tieni
    BORDO = decisioni_bordo(G["reg"])
    keep = da_tenere(TT, VV)
    ser = []; j = 0; seq = 0; freno_da = None; a_chiesta = 0.0; t_ult = None; t0s = time.time()
    for n in range(len(TT)):
        if not keep[n]:
            continue
        tm = int(TT[n]); tt = tm / 1000.0
        if t_ult is not None and tt - t_ult > 1.0:
            om = nuovo()
            while j > 0 and righe[j - 1][0] > tm - 5000:
                j -= 1
            freno_da = None
        t_ult = tt
        while j < len(righe) and righe[j][0] <= tm:
            om.sensore(righe[j][1]); j += 1
        om.catena.a_freno_proprio = (min(a_chiesta, 1.6) if (freno_da is not None and tt - freno_da >= 1.1) else 0.0)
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
            if o["d"] <= 15.0 and o["xr1"] >= -2.5 and o["xr0"] <= 2.5:
                ok, rid = RA.filtra(o, st)
                ogg.append([o.get("id"), o.get("classe"), round(o["d"], 1), round(o["xr0"], 2), round(o["xr1"], 2), o.get("zona", "")[:1],
                            int(o.get("n", 0)), round(o.get("eta_s", 0), 1), int(bool(ok)), rid, int(bool(o.get("_tenuta"))),
                            o.get("x0c"), o.get("x1c")])
        b = BORDO.get(tm)
        ser.append(dict(t=round(tt, 3), v=round(v, 2), az=dec["azione"], reg=dec["regola"], mot=dec["motivo"][:220], dc=dec.get("decel"),
                        pc=dec.get("precarica_motivo"), sl=dec.get("sterzo_lato"), sm=round(dec.get("sterzo_m") or 0.0, 2), sg=dec.get("sterzo_gradi"),
                        ten=bool(dec.get("tenuta")), k=round(float(st.get("k", 0.0)), 3),
                        marg=[None if x is None else round(x, 2) for x in st.get("margini", (None, None))],
                        ferma=bool(st.get("ferma")), ogg=ogg[:14],
                        bordo=None if b is None else dict(az=b[0], reg=b[1], mot=b[2], pc=b[3])))
    errori = [r for r in reg.righe if "errore" in r["cosa"] or "spento" in r["cosa"]]
    os.makedirs(RIG, exist_ok=True)
    out = os.path.join(RIG, f"rigioco_{giro}_{tag}.json")
    json.dump(dict(giro=giro, albero=T, tag=tag, serie=ser, errori=errori[:20]), open(out, "w"), default=str)
    print(f"{giro} {tag}: {len(ser)} decisioni in {time.time() - t0s:.0f} s; errori {len(errori)} -> {out}", flush=True)
    if errori:
        print("ERRORI:", errori[:3])


# ------------------------------------------------------------------------------------------------ esame
FRENA_O_RALL = ("rallenta", "frena_dolce", "stop_linea", "emergenza")
# episodi fissi del giro di notte 19/12 18:05 (secondi del video): (nome, t0, t1, cosa si misura, migliorare | non peggiorare)
EPISODI_NOTTE = [
    ("furgone fermo", 133.0, 139.5, "veicolo", "migliorare"),
    ("auto ferma", 243.0, 250.0, "veicolo", "migliorare"),
    ("veicolo 277-285", 276.0, 281.0, "veicolo", "migliorare"),
    ("cordolo di sbieco", 289.0, 295.0, "freno", "migliorare"),
    ("Jeep a destra", 262.0, 268.0, "sterzo", "migliorare"),
    ("pilastro del portico", 331.0, 339.0, "sterzo", "migliorare"),
    ("STOP piazza", 303.0, 312.0, "stop", "non peggiorare (visione di notte: altro lavoro)"),
    ("persone 280 s", 279.0, 283.0, "persona", "non peggiorare"),
    ("persone 342 s", 340.0, 346.0, "persona", "non peggiorare"),
    ("STOP 152 s", 148.0, 155.0, "stop", "non peggiorare"),
]


def _carica(giro, tag):
    return json.load(open(os.path.join(RIG, f"rigioco_{giro}_{tag}.json")))["serie"]


def _d_classe(s, classe):
    ds = [o[2] for o in s["ogg"] if (classe in str(o[1]) or (classe == "veicolo" and o[1] == "ostacolo (non auto: forma)")) and o[8]
          and o[3] <= 1.2 and o[4] >= -1.2]
    return min(ds) if ds else None


def misura_episodio(S, t0n, ep):
    nome, a, b, cosa, scopo = ep
    W = [s for s in S if a <= s["t"] - t0n <= b]
    r = dict(episodio=nome, finestra=[a, b], scopo=scopo, decisioni=len(W))
    def primo(f):
        return next((s for s in W if f(s)), None)
    if cosa in ("veicolo", "persona", "freno"):
        f1 = primo(lambda s: s["az"] in FRENA_O_RALL and s["v"] > 0.5)
        f2 = primo(lambda s: s["az"] in ("frena_dolce", "stop_linea", "emergenza") and s["v"] > 0.5)
        em = primo(lambda s: s["az"] == "emergenza")
        for k, s in (("primo_rallenta_o_frena", f1), ("prima_frenata", f2), ("prima_emergenza", em)):
            r[k] = None if s is None else dict(t=round(s["t"] - t0n, 1), kmh=round(s["v"] * 3.6, 1), regola=s["reg"], az=s["az"],
                                               d=_d_classe(s, "persona" if cosa == "persona" else "veicolo"), motivo=s["mot"][:120])
        r["n_frena_o_rallenta"] = sum(s["az"] in FRENA_O_RALL for s in W)
        r["n_emergenza"] = sum(s["az"] == "emergenza" for s in W)
    elif cosa == "sterzo":
        st = [s for s in W if s.get("sl")]
        r["prima_sterzata"] = None if not st else dict(t=round(st[0]["t"] - t0n, 1), lato=st[0]["sl"], regola=st[0]["reg"], gradi=st[0].get("sg"),
                                                         margini=st[0]["marg"])
        r["n_sterzo"] = len(st); r["gradi_max"] = max((s.get("sg") or 0) for s in st) if st else 0
        mb = [min(x for x in s["marg"] if x is not None) for s in W if any(x is not None for x in s["marg"])]
        r["margine_min_misurato"] = round(min(mb), 2) if mb else None
        r["n_frena"] = sum(s["az"] in ("frena_dolce", "emergenza") for s in W)
    elif cosa == "stop":
        f = primo(lambda s: s["az"] == "stop_linea")
        r["primo_stop"] = None if f is None else dict(t=round(f["t"] - t0n, 1), kmh=round(f["v"] * 3.6, 1), motivo=f["mot"][:100])
    return r


def episodi_freno(S, gap=0.6):
    eps, cur = [], None
    for s in S:
        if s["az"] in ("frena_dolce", "stop_linea", "emergenza") and s["v"] >= 0.5:
            if cur and s["t"] - cur["t1"] <= gap:
                cur["t1"] = s["t"]; cur["em"] |= s["az"] == "emergenza"; cur["regole"].add(s["reg"])
            else:
                cur = dict(t0=s["t"], t1=s["t"], em=s["az"] == "emergenza", regole={s["reg"]}, kmh=round(s["v"] * 3.6, 1), mot=s["mot"][:120]); eps.append(cur)
    return eps


def frenate_vere(S, a_min=0.6, dv_min=1.0):
    """frenate VERE dalla ruota (Daniele o Asmile a bordo): la velocita' scende di >= 1 m/s con decel media >= 0,6 m/s2, partendo da >= 1,5 m/s."""
    out = []; i = 0; n = len(S)
    while i < n - 1:
        if S[i]["v"] < 1.5:
            i += 1; continue
        j = i
        while j + 1 < n and S[j + 1]["v"] <= S[j]["v"] + 0.05 and S[j + 1]["t"] - S[j]["t"] < 0.6:
            j += 1
        dv, dt = S[i]["v"] - S[j]["v"], S[j]["t"] - S[i]["t"]
        if dv >= dv_min and dt > 0 and dv / dt >= a_min:
            out.append(dict(t0=S[i]["t"], t1=S[j]["t"], v0=round(S[i]["v"] * 3.6, 1), v1=round(S[j]["v"] * 3.6, 1), a=round(dv / dt, 2)))
        i = j + 1
    return out


def precarica(S, nuova, tieni=0.5):
    """% del tempo in marcia (v >= 0,5) con la pre-carica: base = guida.richiesta_v1 della v1.2.10 (allerta/rallenta/frena/stop/emergenza
    o PC); nuova = PATCH_guida (solo rallenta/frena/stop/emergenza o PC nel tempo). Rilascio 0,5 s dopo l'ultima."""
    acc = tot = 0.0; ult = -1e9; on = []
    for s0, s1 in zip(S, S[1:]):
        dt = min(s1["t"] - s0["t"], 0.5)
        az = s0["az"]
        trig = (az in (("rallenta", "frena_dolce", "stop_linea", "emergenza") if nuova else ("allerta", "rallenta", "frena_dolce", "stop_linea", "emergenza"))
                or bool(s0.get("pc")))
        if trig:
            ult = s0["t"]
        p = s0["t"] - ult <= tieni
        on.append((s0["t"], p))
        if s0["v"] >= 0.5:
            tot += dt; acc += dt * p
    return (round(100.0 * acc / tot, 1) if tot else 0.0), on


def conti(S, nuova):
    from collections import Counter
    m = [s for s in S if s["v"] >= 0.5]
    c = Counter((s["az"], s["reg"]) for s in m if s["az"] not in ("niente", "allerta"))
    ep = episodi_freno(S)
    pc, _ = precarica(S, nuova)
    return dict(decisioni_in_marcia=len(m), per_regola={f"{a}/{r}": n for (a, r), n in sorted(c.items())},
                episodi_frenata=len(ep), episodi_emergenza=sum(e["em"] for e in ep), precarica_pct=pc,
                sterzate=sum(1 for s in m if s.get("sl")))


def confronta(giro, tb, tn, t0n=None):
    B, N = _carica(giro, tb), _carica(giro, tn)
    t0n = t0n if t0n is not None else 0.0
    eb, en = episodi_freno(B), episodi_freno(N)
    def sov(x, L):
        return any(y["t0"] - 0.5 <= x["t1"] and x["t0"] <= y["t1"] + 0.5 for y in L)
    fmt = lambda e: dict(t=round(e["t0"] - t0n, 1), dur=round(e["t1"] - e["t0"], 1), kmh=e["kmh"], emergenza=e["em"], regole=sorted(e["regole"]), motivo=e["mot"])
    FV = frenate_vere(B)
    _, onb = precarica(B, False); _, onn = precarica(N, True)
    def presa(S, f):
        return any(f["t0"] - 3.0 <= s["t"] <= f["t0"] + 0.5 and s["az"] in FRENA_O_RALL for s in S)
    def pre_prima(on, f):
        return any(f["t0"] - 1.5 <= t <= f["t0"] and p for t, p in on)
    fv = [dict(t=round(f["t0"] - t0n, 1), da_kmh=f["v0"], a_kmh=f["v1"], decel=f["a"], presa_base=presa(B, f), presa_nuova=presa(N, f),
               precarica_base=pre_prima(onb, f), precarica_nuova=pre_prima(onn, f)) for f in FV]
    return dict(base=conti(B, False), nuova=conti(N, True),
                frenate_nuove=[fmt(e) for e in en if not sov(e, eb)], frenate_tolte=[fmt(e) for e in eb if not sov(e, en)],
                emergenze_nuove=[fmt(e) for e in en if e["em"] and not any(y["em"] and y["t0"] - 0.5 <= e["t1"] and e["t0"] <= y["t1"] + 0.5 for y in eb)],
                emergenze_tolte=[fmt(e) for e in eb if e["em"] and not any(y["em"] and y["t0"] - 0.5 <= e["t1"] and e["t0"] <= y["t1"] + 0.5 for y in en)],
                frenate_vere=dict(n=len(fv), prese_base=sum(x["presa_base"] for x in fv), prese_nuova=sum(x["presa_nuova"] for x in fv),
                                  perse_dalla_nuova=[x for x in fv if x["presa_base"] and not x["presa_nuova"]],
                                  precarica_prima_base=sum(x["precarica_base"] for x in fv), precarica_prima_nuova=sum(x["precarica_nuova"] for x in fv),
                                  precarica_persa=[x for x in fv if x["precarica_base"] and not x["precarica_nuova"]], tutte=fv))


def esame(tb, tn, giri):
    out = dict(base=tb, nuova=tn, giri={})
    for g in giri:
        if not os.path.exists(os.path.join(RIG, f"rigioco_{g}_{tn}.json")):
            continue
        t0n = T0_NOTTE / 1000.0 if g == "n1912" else 0.0
        out["giri"][g] = confronta(g, tb, tn, t0n)
        if g == "n1912":
            B, N = _carica(g, tb), _carica(g, tn)
            out["giri"][g]["episodi"] = [dict(base=misura_episodio(B, t0n, e), nuova=misura_episodio(N, t0n, e)) for e in EPISODI_NOTTE]
    os.makedirs(OUT, exist_ok=True)
    nome = "esame_v1_2_11" if (tb, tn) == ("base", "nuova") else f"esame_v1_2_11_{tb}_vs_{tn}"
    json.dump(out, open(os.path.join(OUT, nome + ".json"), "w"), indent=1, ensure_ascii=False, default=str)
    righe = [f"# Esame v1.2.11 REGOLE — base {tb} / nuova {tn}", ""]
    for g, R in out["giri"].items():
        righe.append(f"## {g}")
        for k in ("base", "nuova"):
            c = R[k]
            righe.append(f"- {k}: frenate {c['episodi_frenata']} (emergenze {c['episodi_emergenza']}), sterzate {c['sterzate']}, precarica {c['precarica_pct']} %")
        fv = R["frenate_vere"]
        righe.append(f"- frenate vere (ruota) {fv['n']}: prese base {fv['prese_base']}, nuova {fv['prese_nuova']}; perse dalla nuova {len(fv['perse_dalla_nuova'])}; "
                     f"precarica prima base {fv['precarica_prima_base']} nuova {fv['precarica_prima_nuova']}")
        righe.append(f"- frenate nuove {len(R['frenate_nuove'])}, tolte {len(R['frenate_tolte'])}; emergenze nuove {len(R['emergenze_nuove'])}, tolte {len(R['emergenze_tolte'])}")
        for e in R["frenate_nuove"]:
            righe.append(f"  - NUOVA t {e['t']} s {e['kmh']} km/h {e['regole']} {e['motivo'][:90]}")
        for e in R["frenate_tolte"]:
            righe.append(f"  - TOLTA t {e['t']} s {e['kmh']} km/h {e['regole']} {e['motivo'][:90]}")
        for e in R.get("episodi", []):
            righe.append(f"- EPISODIO {e['base']['episodio']} ({e['base']['scopo']}): base {_breve(e['base'])} | nuova {_breve(e['nuova'])}")
        righe.append("")
    open(os.path.join(OUT, nome + ".md"), "w").write("\n".join(righe))
    print("\n".join(righe))


def _breve(r):
    if "primo_rallenta_o_frena" in r:
        f = r["primo_rallenta_o_frena"]; e = r["prima_emergenza"]; f2 = r["prima_frenata"]
        return (f"rall/frena {('-' if f is None else str(f['t']) + ' s ' + f['regola'] + ' d ' + str(f['d']))}, "
                f"frena {('-' if f2 is None else str(f2['t']) + ' s d ' + str(f2['d']))}, emerg {('-' if e is None else str(e['t']) + ' s d ' + str(e['d']))}")
    if "prima_sterzata" in r:
        p = r["prima_sterzata"]
        return f"sterzo da {('-' if p is None else str(p['t']) + ' s ' + p['regola'])}, n {r['n_sterzo']}, gradi max {r['gradi_max']}, frena {r['n_frena']}"
    p = r.get("primo_stop")
    return f"stop {('-' if p is None else str(p['t']) + ' s')}"


if __name__ == "__main__" and len(sys.argv) > 1 and sys.argv[1] == "esame":
    ap = argparse.ArgumentParser(); ap.add_argument("cmd"); ap.add_argument("--base", default="base"); ap.add_argument("--nuova", default="nuova")
    ap.add_argument("--giri", default="n1912,g1912,g1637,g1642")
    a = ap.parse_args()
    esame(a.base, a.nuova, a.giri.split(","))
    sys.exit(0)
if __name__ == "__main__" and len(sys.argv) > 1 and sys.argv[1] == "bordo":
    bordo(sys.argv[2])
    sys.exit(0)
if __name__ == "__main__" and len(sys.argv) > 1 and sys.argv[1] == "regole":
    ap = argparse.ArgumentParser(); ap.add_argument("cmd"); ap.add_argument("giro"); ap.add_argument("--albero", required=True); ap.add_argument("--tag", required=True)
    a = ap.parse_args()
    regole(a.giro, a.albero, a.tag)
    sys.exit(0)
