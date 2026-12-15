#!/usr/bin/env python3
"""rigioca_v1_2_7.py — (15/12, solo Mac, Pi SPENTO, niente SAM 3) PROVA delle regole/filtri della v1.2.7 (D028) sui giri di #001.

Stesso rigioco di rigioca_giro_1412c.py / proposte/asmile_v1_2_3/prove/rigioca_giro_unito.py --catena v1: la visione di BORDO
(bordo_<giro>_*.npz: segmentazione + distanza stereo di bordo rifatte sul video registrato negli istanti delle decisioni di bordo),
le righe del sensor_hub del giro ad AsmileV1Ombra.sensore, v = quella del registro di bordo, E3 col freno di Asmile tenuto.
Cambia solo l'ALBERO del codice (--albero): il pacchetto v1.2.6 vero, o la proposta v1.2.7 (con ASMILE_REGOLE=v126 rifa' la v1.2.6).

Giri: g1112 (11/12 14:30 + 14:55), g1412 (14/12 14:26), g1412b (14/12 16:38), g1412c (14/12 18:13).
Uscita: asmile-loggers/_maestro_v1_2_7/rigioco_<giro>_<tag>.json (serie per decisione + oggetti tenuti vicini + tratto).
Uso: ~/.asmile_depth_venv/bin/python training/virtuale/rigioca_v1_2_7.py g1412 --albero <dir> --tag v127
"""
import argparse, csv, glob, json, os, sys, time
import numpy as np

QUI = os.path.dirname(os.path.abspath(__file__))
ASM = os.path.abspath(os.path.join(QUI, "..", ".."))
RUN = os.path.expanduser("~/.asmile_seg_models/pi/runs/tempo_v5")
LOGS = os.path.join(ASM, "asmile-loggers", "asmile-001")
OUT = os.path.join(ASM, "asmile-loggers", "_maestro_v1_2_7")
GIRI = {
    "g1112": dict(npz="bordo_g1112_*.npz", reg=[os.path.join(LOGS, "giro_20261211_registri", f) for f in ("asmile_20261211_143049.jsonl", "asmile_20261211_145545.jsonl")],
                  sens=os.path.join(LOGS, "giro_20261211_registri", "sensors_20261030_180021_e49ffbba.csv"), quando="2026-12-11T14:30:00"),
    "g1412": dict(npz="bordo_g1412_142603_video.npz", reg=[os.path.join(LOGS, "giro_20261214_registri", "asmile_20261214_142604.jsonl")],
                  sens=os.path.join(LOGS, "giro_20261214_registri", "sensors_20261030_180026_d6a83f9d.csv"), quando="2026-12-14T14:26:00"),
    "g1412b": dict(npz="bordo_g1412b_163805_video.npz", reg=[os.path.join(LOGS, "giro_20261214_1638_registri", "asmile_20261214_163806.jsonl")],
                   sens=os.path.join(LOGS, "giro_20261214_1638_registri", "sensors_20261214_155012.csv"), quando="2026-12-14T16:38:00"),
    "g1412c": dict(npz="bordo_g1412c_181315_video.npz", reg=[os.path.join(LOGS, "giro_20261214_1813_registri", "asmile_20261214_181315.jsonl")],
                   sens=os.path.join(LOGS, "giro_20261214_1813_registri", "sensors_20261214_175012.csv"), quando="2026-12-14T18:13:00"),
}
FRENI = ("frena_dolce", "stop_linea", "emergenza")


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


def tratto(st):
    """curva (|k| >= 0,12), vicolo (muri a < 1 m dal corridoio da entrambi i lati a 1,5-4 m), rettilineo."""
    if abs(st.get("k", 0.0)) >= 0.12:
        return "curva"
    m = st.get("margini") or (None, None)
    if m[0] is not None and m[1] is not None and m[0] < 1.0 and m[1] < 1.0:
        return "vicolo"
    return "rettilineo"


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("giro"); ap.add_argument("--albero", required=True); ap.add_argument("--tag", required=True)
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
    BORDO = decisioni_bordo(G["reg"])
    PRESA = {}
    ser = []; t_start = time.time(); errori = []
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
        j = 0; seq = 0; freno_da = None; a_chiesta = 0.0
        for z in Z:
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
                ogg = []
                for o in st.get("oggetti", ()):
                    if o["d"] <= 8.0 and o["xr1"] >= -1.2 and o["xr0"] <= 1.2:
                        ok, rid = RA.filtra(o, st)
                        ogg.append(dict(id=o.get("id"), c=o.get("classe"), cat=o.get("cat"), d=o["d"], x=[o["xr0"], o["xr1"]],
                                        xa=[o.get("xa0"), o.get("xa1")], n=o.get("n"), eta=o.get("eta_s"), vp=o.get("vp"), vx=o.get("vx"),
                                        vm=[o.get("vm_lat"), o.get("vm_lat_sig"), o.get("vm_lon"), o.get("vm_lon_sig"), o.get("vm_n"),
                                            o.get("vm_lat0"), o.get("vm_lat0_sig"), o.get("vm_lat1"), o.get("vm_lat1_sig"), o.get("vm_salto")],
                                        ten=ok, perche=rid))
                b = BORDO.get(tm)
                ser.append(dict(t=round(tt, 3), v=round(v, 2), az=dec["azione"], reg=dec["regola"], mot=dec["motivo"][:240], decel=dec.get("decel"),
                                oid=dec.get("oid"), pc=bool(dec.get("precarica")), sl=dec.get("sterzo_lato"), sm=round(dec.get("sterzo_m") or 0.0, 2), ten=bool(dec.get("tenuta")),
                                k=round(st.get("k", 0.0), 3), kst=st.get("k_stabile"), kmax=st.get("k_max_1s"), tratto=tratto(st),
                                marg=[None if x is None else round(x, 2) for x in st.get("margini", (None, None))],
                                ferma=bool(st.get("ferma")), ogg=ogg[:10], sess=s,
                                bordo=None if b is None else dict(az=b[0], reg=b[1], mot=b[2])))
        errori += [r for r in reg.righe if "errore" in r["cosa"] or "spento" in r["cosa"]]
    os.makedirs(OUT, exist_ok=True)
    out = os.path.join(OUT, f"rigioco_{a.giro}_{a.tag}.json")
    json.dump(dict(giro=a.giro, albero=T, tag=a.tag, regole=os.environ.get("ASMILE_REGOLE"), serie=ser, errori=errori[:20]), open(out, "w"), default=str)
    ug = [x for x in ser if x["bordo"]]
    same = sum(1 for x in ug if x["az"] == x["bordo"]["az"] and x["reg"] == x["bordo"]["reg"])
    print(f"{a.giro} {a.tag}: {len(ser)} decisioni in {time.time() - t_start:.0f} s; uguali al bordo {same}/{len(ug)} = {same / max(len(ug), 1):.1%}; "
          f"errori {len(errori)} -> {out}", flush=True)
    if errori:
        print("ERRORI:", errori[:3])


if __name__ == "__main__":
    main()
