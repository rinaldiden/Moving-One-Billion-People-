#!/usr/bin/env python3
"""geometria_stop.py — DOVE si ferma Daniele rispetto alla LINEA DI STOP (Daniele 06/12: "mi fermo pochi cm prima della linea con le
ruote"; dai dati sembrava 1-2 m OLTRE). Controlla la geometria camera -> ruote anteriori e la stima della distanza della linea.

1) GEOMETRIA (config/corridoio_001.json, follow_me/asmile_config.yaml, training/traiettoria/traiettoria_vera.py):
   punta del muso = 0,30 m davanti alla camera (misurato); camera sopra l'asse anteriore [presunto in traiettoria_vera.py];
   ruote anteriori: raggio non scritto nei config -> la gomma davanti all'asse sta fra 0,20 e 0,30 m (ruote da 16-24"): le ruote
   toccano la linea quando la linea e' a ~0,25 m dalla camera = ~0,05 m DIETRO la punta del muso (d dal muso ~ -0,05 m, NON VERIFICATO
   col metro). Quindi "ruote pochi cm prima della linea" = linea a d ~ 0,0-0,1 m dalla punta del muso, NON 1-2 m oltre: la geometria
   del muso non spiega il -1,7 m.
2) STIMA DELLA LINEA: per ogni frenata 'stop' di Daniele che arriva a fermo (giri gia' usati per tarare: 114254, 171330, 173452),
   gli avvistamenti della linea di Asmile (catena di bordo, ricca_<sess>.npz) negli 8 s prima della fermata, riportati
   sull'odometro della ruota: s_linea = s(t) + d; residuo = s_linea - s(fermo) (> 0 = fermo PRIMA della linea). Tre stime di d:
   stereo (quella che usano le regole), piano strada del bordo VICINO della linea (riga piu' bassa della maschera, altezza camera e
   pitch di montaggio), piano strada mediano.
Uscita: training/virtuale/geometria_stop.json + stampa.
Uso: nice -n 10 ~/.asmile_depth_venv/bin/python training/virtuale/geometria_stop.py
"""
import json, os, sys
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import asmile_nuovo as AN                   # noqa: E402
import rigioca_corridoio_v5 as V5           # noqa: E402
import prove_corridoio as PC                # noqa: E402

GIRI = ["session_20261203_114254", "session_20261203_171330", "session_20261203_173452"]


def piano_bordo(R, classi, xcor):
    """distanza dalla camera sul piano strada del bordo VICINO (riga piu' bassa) e mediana della linea/scritta stop nel corridoio."""
    o = R.o
    ids = [R.id["linea di stop a terra"]] + R.id_linee
    m = np.isin(classi, ids)
    if m.sum() < 20:
        return None, None
    rr, cc = np.nonzero(m)
    zr = o.z_riga[np.minimum(rr, len(o.z_riga) - 1)]
    u = o.x0 + (cc + 0.5) / o.sc
    ok = np.isfinite(zr) & (zr > 0.5) & (zr < 20)
    X = (u - o.cx) * zr / o.f
    xp = np.interp(np.clip(zr, AN.ZG[0], AN.ZG[-1]), AN.ZG, xcor)
    ok &= np.abs(X - xp) <= AN.HW + 0.3
    if ok.sum() < 20:
        return None, None
    return float(np.percentile(zr[ok], 3)), float(np.median(zr[ok]))


def main():
    out = dict(_nota=__doc__.split("\n\n")[0], frenate=[])
    for sess in GIRI:
        testa, fot, ev, tf, *_ = V5.leggi(sess)
        R0 = np.load(os.path.join(V5.RUN, f"ricca_{sess}.npz"))
        R = AN.OggettiRicchi(float(R0["f"]), float(R0["cx"]), float(R0["cy"]), os.path.join(V5.ASM, testa["montaggio"]))
        S = AN.stati_sensori(testa, fot)
        import corridoio_curva as CC
        XC, *_ = CC.x_su_griglia(S[:, 0], S[:, 1], S[:, 2], CC.NUOVO, AN.ZG)
        D = PC.prepara(PC.carica(os.path.join(V5.ASM, "asmile-loggers", "asmile-001", "_sensors", "sensors", testa["sensori"])))
        sdi = lambda t: float(np.interp(t, D["t"], D["s"]))
        vdi = lambda t: float(np.interp(t, D["t"], D["v"]))
        for e in ev:
            if e["causa"] != "stop":
                continue
            t0 = e["t_ms"] / 1000.0
            tt = np.arange(t0, t0 + e["durata_s"] + 4.0, 0.05)
            vv = np.array([vdi(x) for x in tt]); k = np.nonzero(vv < 0.15)[0]
            rec = dict(sessione=sess, video=f"{int(e['t_video_s'] // 60):02d}:{e['t_video_s'] % 60:04.1f}", v0_kmh=e["v0_kmh"])
            if not len(k):
                rec["esito"] = "non arriva a fermo"; out["frenate"].append(rec); continue
            tfermo = tt[k[0]]; sf = sdi(tfermo)
            av = []
            for n, r in enumerate(fot):
                t = r["t_ms"] / 1000.0
                if not (tfermo - 8.0 <= t <= tfermo):
                    continue
                s1 = AN.stop_classi(R, R0["classi"][n], R0["Z"][n].astype(np.float32), XC[n])
                s2 = R.riga_trasversale(R0["classi"][n], R0["Z"][n].astype(np.float32), XC[n])
                pb, pm = piano_bordo(R, R0["classi"][n], XC[n])
                for q in (s1, s2):
                    if q is None:
                        continue
                    av.append(dict(t=round(t - tfermo, 1), da=q.get("da"), d_stereo=round(q["d"], 2),
                                   res_stereo=round(sdi(t) + q["d"] - sf, 2),
                                   res_piano_bordo=round(sdi(t) + pb - AN.MUSO - sf, 2) if pb else None,
                                   res_piano_mediana=round(sdi(t) + pm - AN.MUSO - sf, 2) if pm else None))
            rec.update(fermo_dopo_s=round(tfermo - t0, 1), avvistamenti=len(av))
            if av:
                for kk in ("res_stereo", "res_piano_bordo", "res_piano_mediana"):
                    xs = [a[kk] for a in av if a[kk] is not None]
                    rec[kk + "_mediana"] = round(float(np.median(xs)), 2) if xs else None
                rec["d_ultimo_avvistamento"] = av[-1]["d_stereo"]; rec["dettaglio"] = av[-6:]
            out["frenate"].append(rec)
            print({k: v for k, v in rec.items() if k != "dettaglio"}, flush=True)
    for kk in ("res_stereo", "res_piano_bordo", "res_piano_mediana"):
        xs = [f[kk + "_mediana"] for f in out["frenate"] if f.get(kk + "_mediana") is not None]
        out[kk + "_p50"] = round(float(np.median(xs)), 2) if xs else None; out[kk + "_n"] = len(xs)
    json.dump(out, open(os.path.join(HERE, "geometria_stop.json"), "w"), indent=1, ensure_ascii=False)
    print({k: v for k, v in out.items() if k.endswith(("_p50", "_n"))})


if __name__ == "__main__":
    main()
